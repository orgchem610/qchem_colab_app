"""
tests/test_uma_screen.py
------------------------
gui.uma_screen(UMA版の画面)の単体テスト。
実物の ipywidgets で画面を組み立て、水のxyzファイルを設定して実行ボタンを押し、
構造最適化の収束の有無による完了時の表示を確認する。計算の流れ(uma_pipeline.run_calculation)は
差し替えるため、UMAのモデルは使わない。必要なライブラリが入っていない環境では、スキップする。
"""

import contextlib
import datetime
import importlib.util
import io
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

HAS_GUI = all(importlib.util.find_spec(name) for name in ("ipywidgets", "py3Dmol", "IPython"))
WATER_XYZ = b"3\nwater\nO 0.0 0.0 0.0\nH 0.96 0.0 0.0\nH -0.24 0.93 0.0\n"


def _walk(widget):
    yield widget
    for child in getattr(widget, "children", ()):
        yield from _walk(child)


@unittest.skipUnless(HAS_GUI, "ipywidgets・py3Dmol・IPythonのいずれかがないためスキップ")
class TestCompletionMessage(unittest.TestCase):
    def run_screen(self, converged):
        import ipywidgets as widgets
        from qchem_colab_app.gui import uma_screen
        from qchem_colab_app.uma_backend import uma_optimize

        out_dir = tempfile.TemporaryDirectory()
        self.addCleanup(out_dir.cleanup)
        paths = [os.path.join(out_dir.name, name) for name in ("final.xyz", "traj.xyz", "log.txt")]
        for path in paths:
            with open(path, "w", encoding="utf-8") as f:
                f.write("x\n")

        opt_result = uma_optimize.OptimizationResult()
        opt_result.symbols = ["O", "H", "H"]
        coords = [[0.0, 0.0, 0.0], [0.96, 0.0, 0.0], [-0.24, 0.93, 0.0]]
        opt_result.coords_history = [coords, coords]
        opt_result.energies = [-76.0, -76.1]
        opt_result.fmax_history = [0.5, 0.005 if converged else 0.2]
        opt_result.converged = converged
        result = SimpleNamespace(
            opt_result=opt_result, freq_result=None, final_symbols=opt_result.symbols, final_coords=coords,
            final_xyz_path=paths[0], traj_xyz_path=paths[1], log_path=paths[2])

        buffer = io.StringIO()
        with mock.patch.object(uma_screen.uma_pipeline, "run_calculation", return_value=result), \
                mock.patch.object(tempfile, "tempdir", out_dir.name), \
                contextlib.redirect_stdout(buffer):
            nodes = list(_walk(uma_screen.build_app()))
            upload = [n for n in nodes if isinstance(n, widgets.FileUpload)][-1]
            upload.value = ({"name": "water.xyz", "type": "", "size": len(WATER_XYZ),
                             "content": memoryview(WATER_XYZ), "last_modified": datetime.datetime.now()},)
            next(n for n in nodes if isinstance(n, widgets.Button) and n.description == "計算を実行する").click()
        return buffer.getvalue()

    def test_converged_calculation_is_reported_as_completed(self):
        output = self.run_screen(converged=True)
        self.assertIn("計算が完了しました", output)
        self.assertNotIn("構造最適化が収束していません", output)

    def test_unconverged_calculation_is_not_reported_as_completed(self):
        output = self.run_screen(converged=False)
        self.assertIn("計算は終了しましたが、構造最適化が収束していません", output)
        self.assertNotIn("計算が完了しました", output)


if __name__ == "__main__":
    unittest.main()
