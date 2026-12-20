"""
uma_backend.uma_engine
------------------
UMA(fairchem-core)で計算するための土台となるモジュール。

    - 計算デバイスの説明文(ログ表示用)
    - 学習済みモデル(predictor)の読み込み(同じモデル・デバイス・推論モードなら使い回す)
    - ASEのAtomsとCalculatorの構築

Hugging Faceのトークン管理・UMAへのアクセス権の確認・UmaSetupError は、役割が違うため
qchem_colab_app/uma_backend/uma_hf.py にある(v0.2.1で、このファイルから分けた)。

fairchem・torch・aseは、このファイルを読み込んだだけではimportしない
(各関数の中でimportする)。これにより、これらがインストールされていない環境でも
このモジュール自体は読み込め、単体テストできる。
"""

from qchem_colab_app.common_backend import ase_bridge, config_loader
from qchem_colab_app.uma_backend import uma_hf

# fairchem-core 2.27.0以降が受け付ける推論モード(inference_settings)。2.27.0から、指定が必須になった。
#   md / md_high_precision : UMA Nitro(同じ1つの系のMD・緩和用)。A100・H100・H200・GB200・GB300のGPUだけで動く
#   single_point           : FP32。個々の構造・異なる系の混在・大きな系に使える(T4でも動く)。このアプリの既定
#   single_point_fp64      : FP64。数値の確認用
#   md_multigpu            : 複数GPUでのMD用
INFERENCE_SETTINGS = ("md", "md_high_precision", "single_point", "single_point_fp64", "md_multigpu")


# -----------------------------------------------------------------------------
# デバイス・モデル・Calculator
# -----------------------------------------------------------------------------

def describe_device(device):
    """ログ表示用のデバイス説明文。"""
    if device == "cuda":
        try:
            import torch
            return f"GPU({torch.cuda.get_device_name(0)})"
        except Exception:
            return "GPU"
    return "CPU(GPUランタイムではないため、計算に時間がかかります)"


_PREDICTOR_CACHE = {}


def load_predictor(model_name, device, inference_settings=None):
    """学習済みモデル(predict unit)を読み込む。同じモデル・デバイス・推論モードなら使い回す。

    inference_settings は、fairchemの推論モード(INFERENCE_SETTINGS のどれか)。省略すると、
    config/uma_defaults.yaml の uma.inference_settings を使う。
    初回はHugging Faceからモデルファイルをダウンロードするため、時間がかかる。
    """
    if inference_settings is None:
        inference_settings = config_loader.load_yaml("uma_defaults.yaml")["uma"]["inference_settings"]
    if inference_settings not in INFERENCE_SETTINGS:
        raise uma_hf.UmaSetupError(
            f"推論モード(inference_settings)の指定が正しくありません: {inference_settings!r}\n"
            f"次のどれかを指定してください: {', '.join(INFERENCE_SETTINGS)}"
            "(config/uma_defaults.yaml の uma.inference_settings)")
    key = (model_name, device, inference_settings)
    if key not in _PREDICTOR_CACHE:
        try:
            from fairchem.core import pretrained_mlip
        except ImportError as e:
            raise uma_hf.UmaSetupError(
                "fairchem-core がインストールされていません。"
                "「3. 依存ライブラリのインストール」のセルを実行してください。"
                f"(内部エラー: {e})") from e
        try:
            _PREDICTOR_CACHE[key] = pretrained_mlip.get_predict_unit(
                model_name, device=device, inference_settings=inference_settings)
        except Exception as e:
            if type(e).__name__ == "GatedRepoError" or getattr(
                    getattr(e, "response", None), "status_code", None) in (401, 403):
                raise uma_hf.UmaSetupError(uma_hf.explain_hf_error(e)) from e
            if isinstance(e, (ValueError, TypeError)):
                # fairchem-coreの版による呼び出し方の違い(引数の名前・値の変更等)や、モデル名の誤りは、
                # 入力ファイルの誤りではないため、準備の問題として知らせる
                try:
                    from importlib import metadata
                    version = metadata.version("fairchem-core")
                except Exception:
                    version = "不明"
                raise uma_hf.UmaSetupError(
                    f"UMAモデル {model_name} を読み込めませんでした。モデル名、または、インストールされている"
                    f"fairchem-coreの版({version})が、このアプリの想定(推論モード {inference_settings})と"
                    "合っていない可能性があります。「3. 依存ライブラリのインストール」のセルを実行し直してください。\n"
                    f"(内部エラー: {type(e).__name__}: {e})") from e
            raise
    return _PREDICTOR_CACHE[key]


def clear_predictor_cache():
    """読み込み済みモデルを解放する(GPUメモリを空けたいとき用)。"""
    _PREDICTOR_CACHE.clear()


def make_calculator(predictor, task_name="omol"):
    """ASEのCalculatorとして使えるFAIRChemCalculatorを作る。"""
    from fairchem.core import FAIRChemCalculator
    return FAIRChemCalculator(predictor, task_name=task_name)


def build_atoms(structure, charge, multiplicity):
    """common_backend.io_reader.Structure から、電荷・スピン多重度付きのASE Atomsを作る。

    Atoms本体は common_backend.ase_bridge.structure_to_atoms で作り、ここでは、UMA(omolタスク)に
    渡す電荷を atoms.info["charge"]、スピン多重度を atoms.info["spin"] に設定する
    (fairchemのREADME・ColabReactionと同じ方式。このキー名はUMA固有の約束)。
    """
    atoms = ase_bridge.structure_to_atoms(structure)
    atoms.info["charge"] = int(charge)
    atoms.info["spin"] = int(multiplicity)
    return atoms
