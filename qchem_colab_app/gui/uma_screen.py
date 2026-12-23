"""
qchem_colab_app.gui.uma_screen
------------------------------
UMA(機械学習ポテンシャル)版のGUI組み立て(ColabApp_UMA.ipynb から呼び出される画面)。

PySCF版の gui/pyscf_screen.py とは別ファイルになっており、お互いに影響しない。
計算の流れ(アクセス権の確認 → モデルの読み込み → 構造最適化 → 振動数解析 → 出力ファイルの書き出し)は
qchem_colab_app/uma_backend/uma_pipeline.py に委譲し、このファイルは、入力値の収集、アップロードされた
ファイルの読み込みと検証、結果の表示、例外の利用者向けメッセージへの変換だけを行う。
(画面の層(gui)のうち、計算エンジン(uma_backend)を呼び出す「画面」。計算エンジンを呼び出してよいのは、
このファイルと pyscf_screen.py だけで、共通の画面部品(parts.py など)は、計算エンジンのパッケージを
importしない。tests/test_package_layering.py で検査している。)

【PySCF版との違い】
    - 計算手法・基底関数の代わりに「UMAモデル」を選ぶ。
    - UMAのライセンス・引用などの情報は、このGUIには表示しない(ノートブック冒頭にまとめて表示する)。
    - 分子軌道・原子電荷・moldenの出力はない(UMAは電子状態を返さないため)。
    - 振動数計算は、構造最適化の後処理として行う(PySCF版と同じ位置づけ)。
    - Hugging Faceのトークンは、このGUIでは一切扱わない。ノートブックの「2.」のセルが
      環境変数 HF_TOKEN に設定し、uma_hf がそれを読み取る(入力欄をGUIに置くと、
      入力値がウィジェットの状態として保持され、保存されるノートブックに残りうるため)。

【ipywidgetsの版について】
    Colabのランタイムにはipywidgets 7.7.1が入っており、Colab標準のGUI表示の仕組みは7.x向け
    (8.xに更新すると、GUI部品が表示されず「コードスニペット」のパネルが開くだけになる)。
    このファイルは7.x・8.xのどちらでも動くように書いてあり、requirements-uma.txt では
    ipywidgetsの版を指定していない。8.xが入っている場合の対処は ColabApp_UMA.ipynb の
    「4.」のセルを参照。

【PySCF版と共通の部品】
    画面の組み立てと実行の手順は、gui/calculation_screen.py の CalculationScreen にある。
    画面部品(gui/): 構造ファイルの入力(ドラッグ&ドロップ)・エネルギーグラフ(点のクリック)・
              振動アニメーション・ダウンロード・電荷とスピン多重度の入力欄(gui/parts.py)
    構造ビルダー(gui/builder_screen.py): 「① 構造ファイルと計算条件」の直前に置く。「初期構造として設定する」と、
              .inpの電荷・スピン多重度の反映(ConditionSync)も、PySCF版と同じ。
    補助関数(gui/): アップロードされたファイルの取り出し・読み込みと検証・ダウンロードのファイル名・
              電荷の表示と読み取り(gui/inputs.py・gui/outputs.py)、構造・振動の3D表示(gui/plot_common.py)
    バックエンドの共通部品(common_backend/): 構造ファイルの読み込み・検証(io_reader.py)、
              xyz出力(writer_xyz.py)
    このファイルには、UMA版にしかない部分(モデルの選択、UMAの呼び出し)だけを残している。

使い方(ColabApp_UMA.ipynbから):
    from qchem_colab_app.gui import uma_screen
    app = uma_screen.build_app()
    display(app)
"""

import traceback

from qchem_colab_app.common_backend import config_loader, io_reader, version
from qchem_colab_app.gui import calculation_screen, parts
from qchem_colab_app.uma_backend import uma_hf, uma_pipeline


class UmaScreen(calculation_screen.CalculationScreen):
    """UMA版の画面。"""

    CALLBACK_PREFIX = "qchem_uma"
    DOWNLOAD_DESCRIPTION_WIDTH = "340px"

    def __init__(self, defaults: dict, models: list):
        super().__init__(defaults)
        self._models = models

    def title_html(self):
        return (f"<h2>UMA版 構造最適化・振動数解析 (qchem_colab_app v{version.__version__})</h2>"
                "<p>機械学習ポテンシャルUMAによる高速な構造最適化を行います。</p>")

    def create_engine_widgets(self):
        self._model_dd = parts.dropdown_from_list(self._models, "UMAモデル")
        default_model = self.defaults["gui_defaults"].get("model")
        if default_model in [m["key"] for m in self._models]:
            self._model_dd.value = default_model
        return [self._model_dd]

    @staticmethod
    def energy_step_label(step_index, relative_energy_kcal, result):
        """構造表示の見出し。UMA版では力の最大値(fmax)も添える。"""
        return (f"ステップ {step_index}: 相対エネルギー {relative_energy_kcal:+.2f} kcal/mol"
                f"  (力の最大値 fmax = {result.fmax_history[step_index]:.4f} eV/Å)")

    def run_calculation(self, structure, charge, multiplicity, filename):
        settings = uma_pipeline.CalculationSettings(
            charge=charge, multiplicity=multiplicity, model_key=self._model_dd.value,
            do_frequency=bool(self.freq_checkbox.value), input_filename=filename)
        return uma_pipeline.run_calculation(structure, settings, self.defaults)

    def report_completion(self, result):
        if result.opt_result.converged:
            print("\n計算が完了しました。下の「③ 可視化」「④ ダウンロード」をご確認ください。")
        else:
            print("\n⚠️ 計算は終了しましたが、構造最適化が収束していません。上の[注意]をご確認ください。")

    def report_error(self, error):
        if isinstance(error, (io_reader.StructureError, ValueError)):
            print("\n❌ 入力内容にエラーがあります:")
            print(str(error))
        elif isinstance(error, uma_hf.UmaSetupError):
            print("\n❌ UMAを使うための準備に問題があります:")
            print(str(error))
        elif isinstance(error, ImportError):
            print("\n❌ 必要なライブラリを読み込めませんでした:")
            print(f"{error}\n「3. 依存ライブラリのインストール」のセルを実行し直してください。")
        elif isinstance(error, RuntimeError):
            print("\n❌ 計算エラー:")
            print(str(error))
        else:
            print("\n❌ 予期しないエラーが発生しました:")
            print(f"{type(error).__name__}: {error}")
            traceback.print_exc()

    def extra_download_items(self, result):
        return [("計算ログ(条件・履歴・振動数・UMAに関する情報)", result.log_path, "_log.txt", "計算ログ")]


def build_app():
    """UMA版の画面を組み立てて返す。"""
    return UmaScreen(
        defaults=config_loader.load_yaml("uma_defaults.yaml"),
        models=config_loader.load_yaml("uma_models.yaml"),
    ).build()
