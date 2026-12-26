"""
tests/test_pyscf_screen.py
--------------------------
gui.pyscf_screen(PySCF版の画面)の単体テスト。
実物の ipywidgets で画面を組み立て、完了時の表示(構造最適化の収束の有無)、エネルギー一点計算の画面の切り替えと結果、
分子軌道・原子電荷の表示、
エラーの表示、前回の結果の消去、構造ビルダーからの構造の受け取りを確認する。
計算は、エラーの表示の確認を除いて実物の PySCF・geomeTRIC で行う。
必要なライブラリが入っていない環境では、スキップする。
"""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import real_molecules as rm  # noqa: E402
import screen_harness as harness  # noqa: E402

READY = harness.HAS_GUI and rm.HAS_PYSCF and rm.HAS_GEOMETRIC
SKIP = "ipywidgets・py3Dmol・PySCF・geomeTRICのいずれかがないためスキップ"


class _Base(harness.ScreenTestCase):
    def open_app(self, max_cycle=100):
        from qchem_colab_app.common_backend import config_loader
        from qchem_colab_app.gui import pyscf_screen

        real_load_yaml = config_loader.load_yaml

        def load_yaml(name):
            data = real_load_yaml(name)
            if name == "defaults.yaml":
                data = {**data, "geometry_optimization": {**data["geometry_optimization"], "max_cycle": max_cycle}}
            return data

        patcher = mock.patch.object(config_loader, "load_yaml", load_yaml)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.screen = pyscf_screen
        self.open_screen(pyscf_screen)


@unittest.skipUnless(READY, SKIP)
class TestCompletionMessage(_Base):
    def run_water(self, max_cycle):
        self.open_app(max_cycle)
        self.upload()
        return self.click()

    def test_converged_calculation_is_reported_as_completed(self):
        output = self.run_water(max_cycle=100)
        self.assertIn("計算が完了しました", output)
        self.assertNotIn("構造最適化が収束していません", output)

    def test_unconverged_calculation_is_not_reported_as_completed(self):
        output = self.run_water(max_cycle=1)
        self.assertIn("計算は終了しましたが、構造最適化が収束していません", output)
        self.assertNotIn("計算が完了しました", output)


@unittest.skipUnless(READY, SKIP)
class TestResultViews(_Base):
    def test_orbitals_and_charges_are_shown_and_cleared_by_the_next_run(self):
        self.open_app()
        self.upload()
        self.assertTrue(self.button("分子軌道を表示").disabled)
        self.click()
        self.assertFalse(self.button("分子軌道を表示").disabled)
        with mock.patch.object(self.screen.visualizer_pyscf, "render_orbital") as orbital:
            self.click("分子軌道を表示")
        orbital.return_value.show.assert_called_once_with()

        import ipywidgets as widgets
        labels = next(c for c in self.widgets_of(widgets.Checkbox) if "電荷の数値ラベル" in c.description)
        with mock.patch.object(self.screen.plot_common, "render_charges") as charges:
            self.click("原子電荷を表示")
            labels.value = False
        self.assertEqual([c.kwargs["show_labels"] for c in charges.call_args_list], [True, False])

        with mock.patch.object(self.screen.pipeline, "run_calculation", side_effect=RuntimeError("x")):
            self.click()
        self.assertTrue(self.button("分子軌道を表示").disabled)
        self.assertTrue(self.button("原子電荷を表示").disabled)


@unittest.skipUnless(READY, SKIP)
class TestSinglePoint(_Base):
    def select_purpose(self, key):
        import ipywidgets as widgets
        next(n for n in self.widgets_of(widgets.Dropdown) if n.description == "計算目的").value = key

    def frequency_checkbox(self):
        import ipywidgets as widgets
        return next(n for n in self.widgets_of(widgets.Checkbox) if n.description == "振動数計算も実行する")

    def visible_html(self, widget=None):
        """非表示(display: none)の欄を除いて、画面に出ているHTMLの中身をつなげて返す。"""
        import ipywidgets as widgets
        widget = widget or self.nodes[0]
        if widget.layout.display == "none":
            return ""
        text = widget.value if isinstance(widget, widgets.HTML) else ""
        return text + "".join(self.visible_html(c) for c in getattr(widget, "children", ()))

    @staticmethod
    def download_names(output):
        """Colab以外では、ダウンロード欄は「・名前: パス」を出力する。その名前の一覧を返す。"""
        return [line[1:line.index(":")] for line in output.splitlines() if line.startswith("・")]

    def test_frequency_checkbox_is_disabled_and_restored(self):
        self.open_app()
        checkbox = self.frequency_checkbox()
        self.assertTrue(checkbox.value)
        self.select_purpose("single_point")
        self.assertTrue(checkbox.disabled)
        self.assertFalse(checkbox.value)
        self.select_purpose("geometry_optimization")
        self.assertFalse(checkbox.disabled)
        self.assertTrue(checkbox.value)

    def test_energy_is_shown_with_orbitals_and_downloads(self):
        self.open_app()
        self.upload()
        self.select_purpose("single_point")
        output = self.click()
        self.assertIn("計算が完了しました", output)
        self.assertIn("全エネルギー: -75.", output)
        self.assertIn("<b>全エネルギー</b>", self.visible_html())
        self.assertNotIn("<b>エネルギー収束</b>", self.visible_html())
        self.assertFalse(self.button("分子軌道を表示").disabled)
        self.assertEqual(self.download_names(output), ["構造", "molden"])

    def test_optimization_after_a_single_point_shows_its_own_views(self):
        self.open_app()
        self.upload()
        self.select_purpose("single_point")
        self.click()
        self.select_purpose("geometry_optimization")
        output = self.click()
        self.assertIn("<b>エネルギー収束</b>", self.visible_html())
        self.assertNotIn("<b>全エネルギー</b>", self.visible_html())
        self.assertEqual(self.download_names(output), ["最終構造", "トラジェクトリ", "molden"])


@unittest.skipUnless(READY, SKIP)
class TestErrorsAndInput(_Base):
    def test_running_without_a_file_is_an_input_error(self):
        self.open_app()
        self.assertIn("入力内容にエラーがあります", self.click())
        self.assertFalse(self.button(harness.RUN_BUTTON).disabled)

    def test_each_kind_of_failure_has_its_own_heading(self):
        self.open_app()
        self.upload()
        for error, heading in ((ValueError("v"), "入力内容にエラーがあります"),
                               (self.screen.engine.SCFConvergenceError("s"), "SCF計算エラー"),
                               (RuntimeError("r"), "❌ 計算エラー"),
                               (KeyError("k"), "予期しないエラー")):
            with mock.patch.object(self.screen.pipeline, "run_calculation", side_effect=error), \
                    mock.patch.object(self.screen.traceback, "print_exc"):
                self.assertIn(heading, self.click())
            self.assertFalse(self.button(harness.RUN_BUTTON).disabled)

    def test_structure_charge_and_multiplicity_of_the_builder_are_used(self):
        self.open_app()
        self.apply_built(b"2\nOH\nO 0 0 0\nH 0.97 0 0\n", "built.xyz", -1, 1)
        with mock.patch.object(self.screen.pipeline, "run_calculation", side_effect=RuntimeError("x")) as run:
            self.click()
        structure, settings, _ = run.call_args.args
        self.assertEqual((structure.symbols, settings.charge, settings.multiplicity), (["O", "H"], -1, 1))


if __name__ == "__main__":
    unittest.main()
