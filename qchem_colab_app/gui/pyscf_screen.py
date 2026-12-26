"""
qchem_colab_app.gui.pyscf_screen
--------------------------------
ipywidgets を使って、ColabApp.ipynb の Execution Section から呼び出す
PySCF版のGUI一式を組み立てるモジュール。

設計方針:
    - 画面の組み立てと実行の手順は gui/calculation_screen.py(UMA版と共通)にあり、
      このファイルには、PySCF版にしかない部分(計算手法・基底関数の選択、MO・原子電荷の可視化、
      PySCFの呼び出し、表示する文面)だけを置く。
    - 計算目的ごとの計算の流れ(構造最適化・エネルギー一点計算)は
      pyscf_backend/pipeline.py に委譲する(GUIと計算ロジックを分離し、どちらか一方だけを
      差し替えやすく、また、PySCFやColabなしで計算の流れを単体テストできるようにするため)。

パッケージ内での位置づけ: 画面の層(gui)のうち、計算エンジン(pyscf_backend)を呼び出す「画面」。
計算エンジンを呼び出してよいのは、このファイルと uma_screen.py だけで、共通の画面部品(parts.py など)は、
計算エンジンのパッケージをimportしない(tests/test_package_layering.py で検査)。

使い方(ColabApp.ipynbから):
    from qchem_colab_app.gui import pyscf_screen
    app = pyscf_screen.build_app()
    display(app)
"""

import traceback

import ipywidgets as widgets
from IPython.display import display, clear_output

from qchem_colab_app.common_backend import config_loader, io_reader, purposes as purpose_module, version
from qchem_colab_app.gui import calculation_screen, parts, plot_common
from qchem_colab_app.pyscf_backend import engine, pipeline, visualizer_pyscf, analysis_pyscf


class OrbitalChargeViewer:
    """「③ 可視化」の、分子軌道と原子電荷(Mulliken電荷)の表示欄。

    widgets : 画面に並べるウィジェットのリスト
    show(result) で操作を有効にし、reset() で表示を消して無効にする。
    """

    def __init__(self):
        self._result = None
        self._charges = None
        self._mo_dd = widgets.Dropdown(description="分子軌道", options=[], disabled=True,
                                       style={"description_width": "140px"}, layout=widgets.Layout(width="420px"))
        self._mo_button = widgets.Button(description="分子軌道を表示", disabled=True)
        self._mo_note = widgets.HTML()
        self._mo_output = widgets.Output()
        self._charge_button = widgets.Button(description="原子電荷を表示", disabled=True)
        self._table_output = widgets.Output()
        self._labels_checkbox = widgets.Checkbox(
            value=True, description="図中の原子に電荷の数値ラベルも表示する", disabled=True)
        self._view_output = widgets.Output()

        self.widgets = [
            widgets.HTML("<b>分子軌道</b>"), widgets.HBox([self._mo_dd, self._mo_button]),
            self._mo_note, self._mo_output,
            widgets.HTML("<b>原子電荷(Mulliken電荷)</b>"), self._charge_button,
            self._table_output, self._labels_checkbox, self._view_output,
        ]
        self._mo_button.on_click(self._on_mo_button_clicked)
        self._charge_button.on_click(self._on_charge_button_clicked)
        self._labels_checkbox.observe(self._on_labels_toggled, names="value")

    def reset(self):
        self._result = None
        self._charges = None
        self._mo_dd.options = []
        self._mo_dd.disabled = True
        self._mo_button.disabled = True
        self._mo_note.value = ""
        self._charge_button.disabled = True
        self._labels_checkbox.disabled = True
        for output in (self._mo_output, self._table_output, self._view_output):
            with output:
                clear_output()

    def show(self, result):
        """計算結果(pipeline の CalculationResult・SinglePointCalculationResult)の分子軌道の一覧を作り、
        ボタンを有効にする。"""
        self._result = result
        choices = analysis_pyscf.orbital_choices(result.final_mol, result.mf_final)
        self._mo_dd.options = choices.options
        self._mo_dd.value = choices.default_index
        self._mo_note.value = ("<small>開殻分子のため、αスピンの軌道を表示します"
                               "(SOMO: 電子が1個だけ入っている軌道)。</small>") if choices.open_shell else ""
        self._mo_dd.disabled = False
        self._mo_button.disabled = False
        self._charge_button.disabled = False

    def _on_mo_button_clicked(self, _):
        with self._mo_output:
            clear_output(wait=True)
            view = visualizer_pyscf.render_orbital(self._result.final_mol, self._result.mf_final,
                                                   self._mo_dd.value)
            view.show()

    def _on_charge_button_clicked(self, _):
        self._charges = analysis_pyscf.compute_mulliken_charges(self._result.final_mol, self._result.mf_final)
        with self._table_output:
            clear_output(wait=True)
            display(widgets.HTML(
                "<b>原子ごとのMulliken電荷</b>"
                "(球の色: 正電荷=青 ・ 中性付近=緑 ・ 負電荷=赤 のグラデーション)" +
                plot_common.atomic_charges_table_html(self._charges)))
        self._labels_checkbox.disabled = False
        self._render_charges()

    def _on_labels_toggled(self, change):
        if change["name"] == "value" and self._charges is not None:
            self._render_charges()

    def _render_charges(self):
        with self._view_output:
            clear_output(wait=True)
            view = plot_common.render_charges(
                self._result.final_symbols, self._result.final_coords, self._charges,
                show_labels=self._labels_checkbox.value)
            view.show()


class PyscfScreen(calculation_screen.CalculationScreen):
    """PySCF版の画面。"""

    CALLBACK_PREFIX = "qchem"
    DOWNLOAD_DESCRIPTION_WIDTH = "280px"

    def __init__(self, defaults: dict, purposes: list, functionals: list, basis_items: list):
        super().__init__(defaults, purposes)
        self._functionals = functionals
        self._basis_items = basis_items

    def title_html(self):
        return (f"<h2>量子化学計算プロトタイプ (qchem_colab_app v{version.__version__})</h2>"
                f"<p>対応している計算手法・基底関数は「① 構造ファイルと計算条件」の"
                f"ドロップダウンからご確認ください。</p>")

    def create_engine_widgets(self):
        self._method_dd = parts.dropdown_from_list(self._functionals, "計算手法")
        self._basis_dd = parts.dropdown_from_list(self._basis_items, "基底関数")
        return [self._method_dd, self._basis_dd]

    def create_result_widgets(self):
        self._orbital_charge_viewer = OrbitalChargeViewer()
        return self._orbital_charge_viewer.widgets

    def reset_results(self):
        super().reset_results()
        self._orbital_charge_viewer.reset()

    def run_calculation(self, structure, charge, multiplicity, filename):
        settings = pipeline.CalculationSettings(
            charge=charge, multiplicity=multiplicity,
            functional_key=self._method_dd.value, basis_key=self._basis_dd.value,
            do_frequency=bool(self.freq_checkbox.value), purpose_key=self.purpose_key)
        return pipeline.run_calculation(structure, settings, self.defaults)

    def report_completion(self, result):
        # 一点計算は、SCFが収束しないと例外になるため、結果があれば完了している
        if isinstance(result, pipeline.SinglePointCalculationResult) or result.opt_result.converged:
            print("\n計算が完了しました。下の「③ 可視化」「④ ダウンロード」をご確認ください。")
        else:
            print("\n⚠️ 計算は終了しましたが、構造最適化が収束していません。上の[注意]をご確認ください。")

    def report_error(self, error):
        if isinstance(error, (io_reader.StructureError, ValueError)):
            print("\n❌ 入力内容にエラーがあります:")
            print(str(error))
        elif isinstance(error, engine.SCFConvergenceError):
            print("\n❌ SCF計算エラー:")
            print(str(error))
        elif isinstance(error, RuntimeError):
            print("\n❌ 計算エラー:")
            print(str(error))
        else:
            print("\n❌ 予期しないエラーが発生しました:")
            print(f"{type(error).__name__}: {error}")
            traceback.print_exc()

    def show_engine_results(self, result):
        self._orbital_charge_viewer.show(result)

    def extra_download_items(self, result):
        return [("分子軌道・構造(molden)", result.molden_path, ".molden", "molden")]


def build_app():
    """PySCF版の画面を組み立てて返す。"""
    basis_cfg = config_loader.load_yaml("basis_sets.yaml")
    purpose_list = config_loader.load_yaml("purposes.yaml")
    purpose_module.validate_purpose_handlers(purpose_list, pipeline.PURPOSE_HANDLERS)
    return PyscfScreen(
        defaults=config_loader.load_yaml("defaults.yaml"),
        purposes=purpose_list,
        functionals=config_loader.load_yaml("functionals.yaml"),
        basis_items=basis_cfg.get("main_group") or [],
    ).build()
