"""
common_backend.runtime
----------------------
計算を実行する環境(GPUの有無・Colabのランタイムの版)の判定。画面にも計算エンジンにも依存しない。

    - nvidia_gpu_detected()  : NVIDIAのGPUが割り当てられているか(`nvidia-smi`が成功するか)
    - torch_cuda_available() : PyTorchがCUDA(GPU)を使えるか

2つは、答える問いが違う。GPUランタイムでも、CPU版のtorchが入っていれば、前者は True、後者は False になる。
    - PySCF版は、GPU4PySCFを読み込む前に、GPUを試すかどうかを決めるため、torchが入っていなくても
      動く nvidia_gpu_detected() を使う(pyscf_backend/pipeline.py)。
    - UMA版は、推論がtorchで動くため、torchがCUDAを使えるかを見る torch_cuda_available() を使う
      (uma_backend/uma_pipeline.py)。
    - environment_report()   : 現在の版を、動作を確認した版の記録(config/colab_runtime.yaml)と比べた文章
    - choose_requirements_file() : 現在の版が記録と同じ場合だけ、lockファイルを選ぶ
torchは、関数の中でimportする。入っていない環境でも、このモジュール自体は読み込める。
"""

import importlib.metadata
import os
import platform
import subprocess

from qchem_colab_app.common_backend.config_loader import load_yaml

# 表示と比較の順番(キー, 表示名)
_ENVIRONMENT_LABELS = (("ubuntu", "Ubuntu"), ("python", "Python"), ("numpy", "numpy"), ("torch", "torch"))


def nvidia_gpu_detected():
    """GPUランタイム(NVIDIA GPU)が割り当てられているかを、nvidia-smi の成否で判定する。

    CPUのみのランタイムでは、nvidia-smi コマンド自体が存在せず FileNotFoundError になるため、
    その場合は False を返す。コマンドが失敗・タイムアウトした場合も False。
    """
    try:
        return subprocess.run(["nvidia-smi"], capture_output=True, timeout=15).returncode == 0
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
        return False


def torch_cuda_available():
    """PyTorchがCUDA(GPU)を使えるか。torchが入っていなければ False。"""
    try:
        import torch
    except ImportError:
        return False
    return bool(torch.cuda.is_available())


def _ubuntu_version(os_release_path):
    """os-releaseの VERSION_ID(例: "22.04")。Ubuntu以外・読めない場合は None。"""
    try:
        with open(os_release_path, encoding="utf-8") as f:
            values = dict(line.strip().split("=", 1) for line in f if "=" in line)
    except OSError:
        return None
    if values.get("ID", "").strip('"') != "ubuntu":
        return None
    return values.get("VERSION_ID", "").strip('"') or None


def _package_version(name):
    """インストール済みの版(+cu128などは除く)。入っていなければ None。importはしない。"""
    try:
        return importlib.metadata.version(name).split("+")[0]
    except importlib.metadata.PackageNotFoundError:
        return None


def current_environment(os_release_path="/etc/os-release"):
    """現在の実行環境の版(ubuntu・python・numpy・torch)を辞書で返す。"""
    return {
        "ubuntu": _ubuntu_version(os_release_path),
        "python": platform.python_version(),
        "numpy": _package_version("numpy"),
        "torch": _package_version("torch"),
    }


def _environment_differences(expected, current):
    """記録と違う項目の (キー, 表示名) の一覧。"""
    return [(key, label) for key, label in _ENVIRONMENT_LABELS
            if key in expected and current.get(key) != expected[key]]


def choose_requirements_file(lock_path, plain_path, current=None):
    """インストールに使うファイルと、選んだ理由を返す。

    lockファイルは、記録(config/colab_runtime.yaml)の環境で作ったもののため、現在の環境が記録と同じ場合だけ使う。
    """
    if not os.path.exists(lock_path):
        return plain_path, "lockファイルがないため、requirementsの指定でインストールします。"
    if current is None:
        current = current_environment()
    differences = _environment_differences(load_yaml("colab_runtime.yaml")["expected_environment"], current)
    if differences:
        names = "・".join(label for _, label in differences)
        return plain_path, f"確認済みの環境と {names} の版が違うため、lockファイルを使わず、requirementsの指定でインストールします。"
    return lock_path, "確認済みの環境と同じため、lockファイルでインストールします。"


def environment_report(current=None):
    """現在の環境と、動作を確認した環境の記録を比べた、画面表示用の文章を返す。"""
    record = load_yaml("colab_runtime.yaml")
    runtime, expected = record["runtime"], record["expected_environment"]
    if current is None:
        current = current_environment()
    missing = "(なし)"
    lines = [f"{label:<6} : {current.get(key) or missing}" for key, label in _ENVIRONMENT_LABELS]
    differences = [
        f"  - {label}: 確認済み {expected[key]} / 現在 {current.get(key) or missing}"
        for key, label in _environment_differences(expected, current)
    ]
    verified = f"ランタイム {runtime['label']}、{runtime['verified_on']}確認"
    if not differences:
        lines.append(f"\n✓ 動作を確認した環境と同じです({verified})。")
    else:
        lines.append(f"\n⚠ ランタイムが更新された可能性があります。確認済みの環境({verified})との違い:")
        lines += differences
        lines.append("このまま実行を続けられます。エラーが出た場合は、この表示を添えて開発者へご連絡ください。")
        lines.append("(依存ライブラリのインストール後にこのセルを再実行した場合は、torchなどの版の違いが表示されることがあります。)")
    return "\n".join(lines)
