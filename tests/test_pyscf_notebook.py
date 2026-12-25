"""
tests/test_pyscf_notebook.py
----------------------------
ColabApp.ipynb の「2-b」(GPU4PySCFの導入)・「2-c」(lockファイルの記録)セルの単体テスト。
pip・nvidia-smi・GPUの動作確認のコマンドと、導入済みパッケージの一覧を差し替えて、セルのコードを実行する。
実際のGPUでの動作は、Colab実機で確認する。
"""

import contextlib
import importlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from importlib import metadata
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from qchem_colab_app.common_backend import config_loader  # noqa: E402

NOTEBOOK = os.path.join(os.path.dirname(__file__), "..", "ColabApp.ipynb")


def _cell_source(title):
    with open(NOTEBOOK, encoding="utf-8") as f:
        cells = json.load(f)["cells"]
    return next("".join(c["source"]) for c in cells if "".join(c["source"]).startswith(f"#@title {title}"))


class TestGpu4PyscfCell(unittest.TestCase):
    def run_cell(self, cupy_packages, gpu_check_returncode=0, files=None, environment=None):
        commands = []

        def run(args, **kwargs):
            commands.append(list(args))
            returncode = gpu_check_returncode if "-c" in args else 0
            return SimpleNamespace(returncode=returncode, stdout="", stderr="")

        dists = [SimpleNamespace(metadata={"Name": name}) for name in cupy_packages]
        with mock.patch.object(subprocess, "run", run), \
                mock.patch.object(metadata, "distributions", lambda: dists), \
                contextlib.redirect_stdout(io.StringIO()):
            with tempfile.TemporaryDirectory() as project:
                for name, text in (files or {}).items():
                    with open(os.path.join(project, name), "w", encoding="utf-8") as f:
                        f.write(text)
                namespace = {"PROJECT_DIR": project, "ENVIRONMENT_BEFORE_INSTALL": environment}
                exec(compile(_cell_source("2-b."), "2-b", "exec"), namespace)
        return commands

    def test_conflicting_cupy_packages_are_all_removed_before_reinstalling_one(self):
        commands = self.run_cell(["cupy-cuda12x", "cupy-cuda13x"])
        uninstall = ["pip", "uninstall", "-y", "-q", "cupy-cuda12x", "cupy-cuda13x"]
        install = ["pip", "install", "-q", "cupy-cuda12x[ctk]"]
        self.assertLess(commands.index(uninstall), commands.index(install))

    def test_a_single_cupy_cuda12x_is_left_as_it_is(self):
        commands = self.run_cell(["cupy-cuda12x"])
        self.assertFalse([c for c in commands if "uninstall" in c])
        self.assertNotIn(["pip", "install", "-q", "cupy-cuda12x[ctk]"], commands)

    def test_gpu4pyscf_is_removed_when_the_gpu_check_fails(self):
        commands = self.run_cell(["cupy-cuda12x"], gpu_check_returncode=1)
        self.assertIn(["pip", "uninstall", "-y", "-q", "gpu4pyscf-cuda12x", "gpu4pyscf-libxc-cuda12x"], commands)

    FILES = {"requirements-gpu.txt": "# c\ngpu4pyscf-cuda12x\ncupy-cuda12x[ctk]\n",
             "requirements-gpu-lock.txt": "cupy-cuda12x==14.3.0\ngpu4pyscf-cuda12x==1.9.4\n"}

    def _verified_environment(self):
        return config_loader.load_yaml("colab_runtime.yaml")["expected_environment"]

    def test_the_verified_versions_are_installed_in_the_verified_environment(self):
        commands = self.run_cell(["cupy-cuda12x", "cupy-cuda13x"], files=self.FILES,
                                 environment=self._verified_environment())
        self.assertIn(["pip", "install", "-q", "cupy-cuda12x[ctk]==14.3.0", "gpu4pyscf-cuda12x==1.9.4"], commands)
        self.assertIn(["pip", "install", "-q", "cupy-cuda12x[ctk]==14.3.0"], commands)

    def test_versions_are_not_fixed_in_another_environment(self):
        other = {**self._verified_environment(), "torch": "0.0"}
        commands = self.run_cell(["cupy-cuda12x"], files=self.FILES, environment=other)
        self.assertIn(["pip", "install", "-q", "gpu4pyscf-cuda12x", "cupy-cuda12x[ctk]"], commands)


class TestLockFileCell(unittest.TestCase):
    def run_cell(self, freeze):
        def run(args, **kwargs):
            return SimpleNamespace(returncode=0, stdout=freeze, stderr="")

        with tempfile.TemporaryDirectory() as project:
            with open(os.path.join(project, "requirements.txt"), "w", encoding="utf-8") as f:
                f.write("pyscf>=2.8,<3\n")
            with mock.patch.object(subprocess, "run", run), \
                    mock.patch.object(importlib, "import_module", lambda name: SimpleNamespace(__version__="x")), \
                    contextlib.redirect_stdout(io.StringIO()):
                exec(compile(_cell_source("2-c."), "2-c", "exec"), {"PROJECT_DIR": project, "os": os})
            written = {}
            for name in os.listdir(project):
                if name.endswith("lock.txt"):
                    with open(os.path.join(project, name), encoding="utf-8") as f:
                        written[name] = f.read().split()
        return written

    def test_gpu_packages_are_recorded_in_their_own_lock_file(self):
        written = self.run_cell("cupy-cuda12x==14.3.0\ngpu4pyscf-cuda12x==1.9.4\nnumpy==2\npyscf==2.15.1\n")
        self.assertEqual(written, {"requirements-lock.txt": ["pyscf==2.15.1"],
                                   "requirements-gpu-lock.txt": ["cupy-cuda12x==14.3.0", "gpu4pyscf-cuda12x==1.9.4"]})

    def test_no_gpu_lock_file_is_written_without_gpu4pyscf(self):
        self.assertEqual(self.run_cell("pyscf==2.15.1\n"), {"requirements-lock.txt": ["pyscf==2.15.1"]})


if __name__ == "__main__":
    unittest.main()
