"""
tests/test_pyscf_notebook.py
----------------------------
ColabApp.ipynb の「2-b」セル(GPU4PySCFの導入)の単体テスト。
pip・nvidia-smi・GPUの動作確認のコマンドと、導入済みパッケージの一覧を差し替えて、セルのコードを実行する。
実際のGPUでの動作は、Colab実機で確認する。
"""

import contextlib
import io
import json
import os
import subprocess
import unittest
from importlib import metadata
from types import SimpleNamespace
from unittest import mock

NOTEBOOK = os.path.join(os.path.dirname(__file__), "..", "ColabApp.ipynb")


def _cell_source(title):
    with open(NOTEBOOK, encoding="utf-8") as f:
        cells = json.load(f)["cells"]
    return next("".join(c["source"]) for c in cells if "".join(c["source"]).startswith(f"#@title {title}"))


class TestGpu4PyscfCell(unittest.TestCase):
    def run_cell(self, cupy_packages, gpu_check_returncode=0):
        commands = []

        def run(args, **kwargs):
            commands.append(list(args))
            returncode = gpu_check_returncode if "-c" in args else 0
            return SimpleNamespace(returncode=returncode, stdout="", stderr="")

        dists = [SimpleNamespace(metadata={"Name": name}) for name in cupy_packages]
        with mock.patch.object(subprocess, "run", run), \
                mock.patch.object(metadata, "distributions", lambda: dists), \
                contextlib.redirect_stdout(io.StringIO()):
            exec(compile(_cell_source("2-b."), "2-b", "exec"), {})
        return commands

    def test_conflicting_cupy_packages_are_all_removed_before_reinstalling_one(self):
        commands = self.run_cell(["cupy-cuda12x", "cupy-cuda13x"])
        uninstall = ["pip", "uninstall", "-y", "-q", "cupy-cuda12x", "cupy-cuda13x"]
        install = ["pip", "install", "-q", "cupy-cuda12x[ctk]"]
        self.assertLess(commands.index(uninstall), commands.index(install))

    def test_a_single_cupy_cuda12x_is_left_as_it_is(self):
        commands = self.run_cell(["cupy-cuda12x"])
        self.assertFalse([c for c in commands if "uninstall" in c or "cupy-cuda12x[ctk]" in c])

    def test_gpu4pyscf_is_removed_when_the_gpu_check_fails(self):
        commands = self.run_cell(["cupy-cuda12x"], gpu_check_returncode=1)
        self.assertIn(["pip", "uninstall", "-y", "-q", "gpu4pyscf-cuda12x", "gpu4pyscf-libxc-cuda12x"], commands)


if __name__ == "__main__":
    unittest.main()
