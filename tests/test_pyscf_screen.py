"""
tests/test_pyscf_screen.py
--------------------------
gui.pyscf_screen(PySCF版の画面)の単体テスト。
実物の ipywidgets で画面を組み立て、水のxyzファイルを設定して実行ボタンを押し、
構造最適化の収束の有無による完了時の表示を確認する(PySCF・geomeTRICの計算も実物)。
必要なライブラリが入っていない環境では、スキップする。
"""

import contextlib
import datetime
import importlib.util
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import real_molecules as rm  # noqa: E402

HAS_GUI = all(importlib.util.find_spec(name) for name in ("ipywidgets", "py3Dmol", "IPython"))
WATER_XYZ = b"3\nwater\nO 0.0 0.0 0.0\nH 1.4 0.0 0.0\nH 0.0 1.4 0.3\n"


def _walk(widget):
    yield widget
    for child in getattr(widget, "children", ()):
        yield from _walk(child)


@unittest.skipUnless(HAS_GUI and rm.HAS_PYSCF and rm.HAS_GEOMETRIC,
                     "ipywidgets・py3Dmol・PySCF・geomeTRICのいずれかがないためスキップ")
class TestCompletionMessage(unittest.TestCase):
    def run_screen(self, max_cycle):
        import ipywidgets as widgets
        from qchem_colab_app.common_backend import config_loader
        from qchem_colab_app.gui import pyscf_screen

        real_load_yaml = config_loader.load_yaml

        def load_yaml(name):
            data = real_load_yaml(name)
            if name == "defaults.yaml":
                data = {**data, "geometry_optimization": {**data["geometry_optimization"], "max_cycle": max_cycle}}
            return data

        out_dir = tempfile.TemporaryDirectory()
        self.addCleanup(out_dir.cleanup)
        buffer = io.StringIO()
        with mock.patch.object(config_loader, "load_yaml", load_yaml), \
                mock.patch.object(tempfile, "tempdir", out_dir.name), \
                contextlib.redirect_stdout(buffer):
            nodes = list(_walk(pyscf_screen.build_app()))
            upload = [n for n in nodes if isinstance(n, widgets.FileUpload)][-1]
            upload.value = ({"name": "water.xyz", "type": "", "size": len(WATER_XYZ),
                             "content": memoryview(WATER_XYZ), "last_modified": datetime.datetime.now()},)
            next(n for n in nodes if isinstance(n, widgets.Button) and n.description == "計算を実行する").click()
        return buffer.getvalue()

    def test_converged_calculation_is_reported_as_completed(self):
        output = self.run_screen(max_cycle=100)
        self.assertIn("計算が完了しました", output)
        self.assertNotIn("構造最適化が収束していません", output)

    def test_unconverged_calculation_is_not_reported_as_completed(self):
        output = self.run_screen(max_cycle=1)
        self.assertIn("計算は終了しましたが、構造最適化が収束していません", output)
        self.assertNotIn("計算が完了しました", output)


if __name__ == "__main__":
    unittest.main()
