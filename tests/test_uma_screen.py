"""
tests/test_uma_screen.py
------------------------
gui.uma_screen(UMA版の画面)の単体テスト。
実物の ipywidgets で画面を組み立て、完了時の表示(構造最適化の収束の有無)、エラーの表示、
構造ビルダーからの構造の受け取りを確認する。計算の流れ(uma_pipeline.run_calculation)は
差し替えるため、UMAのモデルは使わない。必要なライブラリが入っていない環境では、スキップする。
"""

import os
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import screen_harness as harness  # noqa: E402

SKIP = "ipywidgets・py3Dmol・IPythonのいずれかがないためスキップ"


class _Base(harness.ScreenTestCase):
    def open_app(self):
        from qchem_colab_app.gui import uma_screen
        self.screen = uma_screen
        self.open_screen(uma_screen)

    def fake_result(self, converged):
        from qchem_colab_app.uma_backend import uma_optimize

        paths = [os.path.join(self.out_dir, name) for name in ("final.xyz", "traj.xyz", "log.txt")]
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
        return SimpleNamespace(
            opt_result=opt_result, freq_result=None, final_symbols=opt_result.symbols, final_coords=coords,
            final_xyz_path=paths[0], traj_xyz_path=paths[1], log_path=paths[2])

    def run_with(self, **behavior):
        with mock.patch.object(self.screen.uma_pipeline, "run_calculation", **behavior) as run:
            output = self.click()
        return output, run


@unittest.skipUnless(harness.HAS_GUI, SKIP)
class TestCompletionMessage(_Base):
    def run_water(self, converged):
        self.open_app()
        self.upload()
        return self.run_with(return_value=self.fake_result(converged))[0]

    def test_converged_calculation_is_reported_as_completed(self):
        output = self.run_water(converged=True)
        self.assertIn("計算が完了しました", output)
        self.assertNotIn("構造最適化が収束していません", output)

    def test_unconverged_calculation_is_not_reported_as_completed(self):
        output = self.run_water(converged=False)
        self.assertIn("計算は終了しましたが、構造最適化が収束していません", output)
        self.assertNotIn("計算が完了しました", output)


@unittest.skipUnless(harness.HAS_GUI, SKIP)
class TestErrorsAndInput(_Base):
    def test_running_without_a_file_is_an_input_error(self):
        self.open_app()
        self.assertIn("入力内容にエラーがあります", self.click())

    def test_each_kind_of_failure_has_its_own_heading(self):
        self.open_app()
        self.upload()
        for error, heading in ((ValueError("v"), "入力内容にエラーがあります"),
                               (self.screen.uma_hf.UmaSetupError("u"), "UMAを使うための準備"),
                               (ImportError("i"), "必要なライブラリを読み込めませんでした"),
                               (RuntimeError("r"), "❌ 計算エラー"),
                               (KeyError("k"), "予期しないエラー")):
            with mock.patch.object(self.screen.traceback, "print_exc"):
                self.assertIn(heading, self.run_with(side_effect=error)[0])
            self.assertFalse(self.button(harness.RUN_BUTTON).disabled)

    def test_structure_charge_and_multiplicity_of_the_builder_are_used(self):
        self.open_app()
        self.apply_built(b"2\nOH\nO 0 0 0\nH 0.97 0 0\n", "built.xyz", -1, 1)
        _, run = self.run_with(side_effect=RuntimeError("x"))
        structure, settings, _ = run.call_args.args
        self.assertEqual((structure.symbols, settings.charge, settings.multiplicity), (["O", "H"], -1, 1))


if __name__ == "__main__":
    unittest.main()
