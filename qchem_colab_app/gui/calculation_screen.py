"""
qchem_colab_app.gui.calculation_screen
--------------------------------------
計算の画面(PySCF版・UMA版)に共通する部分。画面の組み立てと、実行ボタンを押したあとの手順を持つ。
計算エンジンごとに違う部分は、子クラス(gui/pyscf_screen.py・gui/uma_screen.py)が定める。

画面は次の4ブロックに分かれる(①の直前に、構造ビルダー[gui/builder_screen.py]を置く):
    ① 入力(構造ファイルのドラッグ&ドロップ/選択・計算条件)
    ② 実行ボタンとログ出力
    ③ 可視化(計算目的ごとの表示[gui/purpose_views.py]・エンジン固有の表示)
    ④ ダウンロード

構造ファイルの入力(ドラッグ&ドロップ)・エネルギーグラフ(点のクリック)・振動アニメーション・
ダウンロード・電荷入力の画面部品は、gui/parts.py にある。これらは、ブラウザ側JavaScript →
Colabのコールバック → Python の仕組み(gui/colab_widgets.py)で実現している(ipywidgets.FileUploadや
PlotlyのFigureWidgetはColab上で動作しない場合があったため)。Colab以外の環境では、ドロップ領域を
出さず通常のファイル選択ボタンとスライダーだけで動作する。

計算エンジンのパッケージは、importしない。
"""

import abc

import ipywidgets as widgets
from IPython.display import clear_output

from qchem_colab_app.gui import builder_screen, parts, inputs, outputs, purpose_views


class CalculationScreen(abc.ABC):
    """計算の画面の基底クラス。build() で、画面全体のウィジェットを組み立てる。

    子クラスは、CALLBACK_PREFIX・DOWNLOAD_DESCRIPTION_WIDTH と、抽象メソッドを定める。
    画面に表示する文面(進捗・エラー)は、エンジンごとに別々に変えられるように、子クラスが持つ。
    """

    CALLBACK_PREFIX: str              # ブラウザから呼ぶ関数名・作業フォルダ名の先頭
    DOWNLOAD_DESCRIPTION_WIDTH: str   # ダウンロード欄の見出しの幅
    energy_step_label = None          # 構造表示の見出しを作る関数(None なら parts の既定)

    def __init__(self, defaults: dict, purposes: list = None):
        """purposes(config/purposes.yaml の項目)を渡すと、「計算目的」の選択欄を置く。
        省略した画面は、構造最適化だけを行う。"""
        self.defaults = defaults
        self.purposes = purposes or []
        self._frequency_choice = False   # 振動数計算ができない計算目的を選ぶ前の、チェックボックスの値

    @property
    def purpose_key(self) -> str:
        """選ばれている計算目的の key。"""
        return self.purpose_dd.value if self.purposes else "geometry_optimization"

    # --- 子クラスが定める部分 ------------------------------------------------
    @abc.abstractmethod
    def title_html(self) -> str:
        """画面の先頭に表示する見出し(HTML)。"""

    @abc.abstractmethod
    def create_engine_widgets(self) -> list:
        """エンジン固有の計算条件の入力欄を作り、画面に並べる順で返す。"""

    @abc.abstractmethod
    def run_calculation(self, structure, charge: int, multiplicity: int, filename: str):
        """入力欄の条件で計算し、結果を返す。"""

    @abc.abstractmethod
    def report_completion(self, result):
        """計算の終了を、ログ欄に表示する。"""

    @abc.abstractmethod
    def report_error(self, error: Exception):
        """計算中に起きた例外を、利用者向けの文面でログ欄に表示する(except の中で呼ぶ)。"""

    @abc.abstractmethod
    def extra_download_items(self, result) -> list:
        """xyz ファイルのほかにダウンロードできる項目を返す。"""

    def create_result_widgets(self) -> list:
        """「③ 可視化」に足す、エンジン固有の表示欄を作る。"""
        return []

    def show_engine_results(self, result):
        """エンジン固有の結果を表示する。"""

    def reset_results(self):
        """前回の計算結果の表示を、すべて消す(新しい結果と混ざらないように、計算の開始時に呼ぶ)。"""
        for view in self.views.values():
            view.reset()
        self._select_view()
        self.downloads.reset()

    # --- 組み立て -----------------------------------------------------------
    def build(self) -> widgets.VBox:
        input_box = self._build_input_box()
        self.run_button = widgets.Button(description="計算を実行する", button_style="primary",
                                         layout=widgets.Layout(width="200px"))
        self.log_output = widgets.Output(layout=widgets.Layout(border="1px solid #ccc", padding="6px"))
        viz_box = self._build_result_box()
        self.downloads = parts.DownloadPanel(tmp_prefix=f"{self.CALLBACK_PREFIX}_dl_",
                                             description_width=self.DOWNLOAD_DESCRIPTION_WIDTH)
        self.run_button.on_click(self._on_run_clicked)
        return widgets.VBox([
            input_box,
            widgets.HTML("<h4>② 実行</h4>"),
            self.run_button,
            self.log_output,
            viz_box,
            self.downloads.widget,
        ])

    def _build_input_box(self):
        gui_defaults = self.defaults["gui_defaults"]
        title = widgets.HTML(self.title_html())
        # 電荷の入力欄は「+1」の形で表示し、−1/+1ボタンを持つ
        self.charge_input = parts.ChargeInput(value=int(gui_defaults["charge"]))
        self.mult_input = parts.MultiplicityInput(value=gui_defaults["multiplicity"])
        # .inpと構造ビルダーが指定した電荷・スピン多重度を、入力欄に反映する
        self.sync = builder_screen.ConditionSync(self.charge_input, self.mult_input, gui_defaults["charge"],
                                                 gui_defaults["multiplicity"])
        file_preview = builder_screen.StructurePreview(callback_prefix=f"{self.CALLBACK_PREFIX}_preview")
        self.file_input = parts.StructureFileInput(
            callback_prefix=f"{self.CALLBACK_PREFIX}_drop", on_received=self.sync.on_input_file,
            structure_renderer=file_preview.render_structure)
        builder = builder_screen.BuilderPanel(on_apply=self._apply_built_structure)
        engine_widgets = self.create_engine_widgets()
        self.freq_checkbox = widgets.Checkbox(value=gui_defaults["do_frequency"], description="振動数計算も実行する")
        purpose_widgets = []
        if self.purposes:
            self.purpose_dd = parts.dropdown_from_list(self.purposes, "計算目的")
            self.purpose_dd.observe(self._on_purpose_changed, names="value")
            self._on_purpose_changed()
            purpose_widgets = [self.purpose_dd]
        return widgets.VBox([
            title,
            builder.widget,
            widgets.HTML("<h4>① 構造ファイルと計算条件</h4>"),
            *self.file_input.widgets,
            *purpose_widgets,
            *engine_widgets,
            widgets.HBox([self.charge_input.controls, self.mult_input.widget]),
            self.charge_input.message,
            self.freq_checkbox,
        ])

    def _build_result_box(self):
        header = widgets.HTML("<h4>③ 可視化</h4>")
        preview = builder_screen.StructurePreview(callback_prefix=f"{self.CALLBACK_PREFIX}_result_preview")
        self.views = purpose_views.create_views(
            callback_prefix=f"{self.CALLBACK_PREFIX}_plot", step_label=self.energy_step_label,
            structure_renderer=preview.render)
        self._select_view()
        return widgets.VBox([header, *(view.widget for view in self.views.values()),
                             *self.create_result_widgets()])

    def _select_view(self):
        """「③ 可視化」に、選ばれている計算目的の表示だけを出す。"""
        for key, view in self.views.items():
            view.widget.layout.display = None if key == self.purpose_key else "none"

    # --- 操作 ---------------------------------------------------------------
    def _on_purpose_changed(self, change=None):
        """振動数計算ができない計算目的では、チェックを外して無効にする。戻したら、前の値にする。"""
        supported = next(p["supports_frequency"] for p in self.purposes if p["key"] == self.purpose_dd.value)
        if not supported and not self.freq_checkbox.disabled:
            self._frequency_choice = self.freq_checkbox.value
            self.freq_checkbox.value = False
        elif supported and self.freq_checkbox.disabled:
            self.freq_checkbox.value = self._frequency_choice
        self.freq_checkbox.disabled = not supported

    def _apply_built_structure(self, content, filename, charge, multiplicity):
        """構造ビルダーの「初期構造として設定する」で、①の入力を置き換える。"""
        self.file_input.set_file(content, filename)
        self.sync.apply_built(charge, multiplicity)

    def _on_run_clicked(self, _):
        # 計算中にもう一度押されても、二重に実行しない
        if self.run_button.disabled:
            return
        self.run_button.disabled = True
        try:
            self._run()
        finally:
            self.run_button.disabled = False

    def _run(self):
        with self.log_output:
            clear_output(wait=True)
            self.reset_results()
            try:
                charge = int(self.charge_input.value)
                multiplicity = int(self.mult_input.value)

                content_bytes, filename = self.file_input.read()
                structure = inputs.load_uploaded_structure(
                    content_bytes, filename, charge, multiplicity,
                    self.defaults["validation"]["min_interatomic_distance_angstrom"])

                result = self.run_calculation(structure, charge, multiplicity, filename)
                self.report_completion(result)
                self._show_results(result, filename)
            except Exception as e:
                self.report_error(e)

    def _show_results(self, result, filename):
        view = self.views[self.purpose_key]
        view.show(result)
        self.show_engine_results(result)
        self.downloads.show(
            [*view.download_items(result), *self.extra_download_items(result)],
            default_stem=outputs.default_download_stem(filename))
