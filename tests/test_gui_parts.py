"""
tests/test_gui_parts.py
-----------------------
qchem_colab_app/gui/parts.py(PySCF版 gui/pyscf_calc.py とUMA版 gui/uma_calc.py で共通の画面部品)の単体テスト。
電荷の入力部品(ChargeInput)も、ここで確認する。

ipywidgets・Google Colab・py3Dmolの代わりに、tests/fake_gui_env.py の簡易な代用品を使う。
ウィジェットの値の更新・observeの呼び出し・Outputへの表示・Colabのコールバックの登録といった
「部品どうしのつなぎ方」を確認するもので、実際の見た目やJavaScriptの動作の確認(Colab実機)の代わりにはならない。
"""

import base64
import contextlib
import io
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(__file__))

from fake_gui_env import fake_gui_env  # noqa: E402
from qchem_colab_app.common_backend import io_reader, optimization, vibration  # noqa: E402

XYZ = b"3\nwater\nO 0.0 0.0 0.0\nH 0.96 0.0 0.0\nH -0.24 0.93 0.0\n"


def _payload(name, content=XYZ):
    return {"name": name, "content_b64": base64.b64encode(content).decode("ascii")}


def _result(n_energies=6, n_coords=7):
    """EnergyStructureViewer に渡す、共通の親クラスの結果(gui は、計算エンジンのパッケージを使わない)。"""
    result = optimization.OptimizationResult()
    result.symbols = ["O", "H", "H"]
    result.energies = [-76.0 - 0.02 * (1 - 0.7 ** i) for i in range(n_energies)]
    result.coords_history = [[[0.0, 0.0, 0.1 * i]] * 3 for i in range(n_coords)]
    return result


def _freq(frequencies_cm1, normal_modes=None):
    """VibrationViewer に渡す、共通の振動数解析の結果。"""
    freq = vibration.FrequencyResult()
    freq.frequencies_cm1 = frequencies_cm1
    freq.normal_modes = normal_modes
    return freq


def _capture(fn, *args, **kwargs):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fn(*args, **kwargs)
    return buf.getvalue()


class _Base(unittest.TestCase):
    colab = True

    def setUp(self):
        self._ctx = fake_gui_env(colab=self.colab)
        self.env = self._ctx.__enter__()
        self.gp = self.env.import_module("qchem_colab_app.gui.parts")
        self.shown = []
        self.render_kwargs = []

        class _View:
            def show(inner):
                self.shown.append(1)

        self._patches = [
            mock.patch.object(self.gp.plot_common, "render_single_structure",
                              lambda symbols, coords, **kwargs: (self.render_kwargs.append(kwargs), _View())[1]),
            mock.patch.object(self.gp.plot_common, "render_vibration",
                              lambda *a, **k: (_View(), "振動数 1600.0 cm⁻¹")),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self):
        for p in self._patches:
            p.stop()
        self._ctx.__exit__(None, None, None)


class _QuietPreview(_Base):
    """構造の自動表示(print)の出力を捕まえて、テストの出力を汚さない。"""

    def setUp(self):
        super().setUp()
        self.preview_text = io.StringIO()
        redirect = contextlib.redirect_stdout(self.preview_text)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)


class TestStructureFileInputInColab(_QuietPreview):
    def setUp(self):
        super().setUp()
        self.inp = self.gp.StructureFileInput(callback_prefix="test_drop")
        self.drop = next(fn for name, fn in self.env.callbacks.items() if name.startswith("test_drop"))

    def test_drop_zone_is_shown_and_connected_to_the_registered_callback(self):
        callback_name = next(iter(self.env.callbacks))
        drop_zone = self.inp.widgets[0]
        self.assertIn(callback_name, drop_zone.outputs[0].data)
        self.assertIn("ドラッグ＆ドロップ", drop_zone.outputs[0].data)

    def test_read_before_any_file_raises_a_helpful_error(self):
        with self.assertRaises(io_reader.StructureError):
            self.inp.read()

    def test_dropped_file_is_returned_by_read(self):
        result = self.drop(_payload("water.xyz"))
        self.assertEqual(result.data, {"ok": True})
        self.assertEqual(self.inp.read(), (XYZ, "water.xyz"))
        self.assertIn("water.xyz", self.inp.widgets[1].value)

    def test_invalid_drop_is_reported_and_discards_the_previous_file(self):
        self.drop(_payload("water.xyz"))
        self.drop(_payload("notes.txt"))
        self.assertIn("対応形式", self.inp.widgets[1].value)
        with self.assertRaises(io_reader.StructureError):
            self.inp.read()

    def test_no_file_select_button_is_shown_in_colab(self):
        # ドロップ領域をクリックしてもファイルを選べるため、その下のファイル選択ボタンは置かない
        self.assertNotIn(self.inp.upload, self.inp.widgets)
        self.assertEqual([type(w).__name__ for w in self.inp.widgets if type(w).__name__ == "FileUpload"], [])

    def test_hint_tells_to_click_the_drop_zone_and_does_not_mention_a_button(self):
        hint = self.inp.widgets[2].value
        self.assertIn("枠をクリック", hint)
        self.assertNotIn("下のボタン", hint)

    def test_the_last_dropped_file_wins(self):
        self.drop(_payload("dropped.xyz", b"a"))
        self.assertEqual(self.inp.read(), (b"a", "dropped.xyz"))
        self.drop(_payload("dropped_again.xyz"))
        self.assertEqual(self.inp.read(), (XYZ, "dropped_again.xyz"))  # もう一度ドロップした


class TestStructureFilePreview(_QuietPreview):
    """ファイルを受け取ったときに、構造が自動で表示されること。"""

    def setUp(self):
        super().setUp()
        self.inp = self.gp.StructureFileInput(callback_prefix="test_preview")
        self.drop = next(fn for name, fn in self.env.callbacks.items() if name.startswith("test_preview"))

    def test_preview_area_is_the_last_widget(self):
        self.assertIs(self.inp.widgets[-1], self.inp.preview_output)

    def test_dropped_file_is_shown_with_a_summary(self):
        self.drop(_payload("water.xyz"))
        self.assertEqual(len(self.shown), 1)
        self.assertIn("water.xyz", self.preview_text.getvalue())
        self.assertIn("原子数: 3", self.preview_text.getvalue())
        self.assertIn("組成: H, O", self.preview_text.getvalue())

    def test_the_callback_still_reports_success(self):
        self.assertEqual(self.drop(_payload("water.xyz")).data, {"ok": True})

    def test_the_newest_file_is_the_one_shown(self):
        self.drop(_payload("first.xyz"))
        self.drop(_payload("second.xyz"))
        self.assertEqual(len(self.shown), 2)
        self.assertIn("second.xyz", self.preview_text.getvalue().splitlines()[-1])

    def test_unreadable_content_is_explained_without_raising(self):
        result = self.drop(_payload("broken.xyz", b"abc"))
        self.assertEqual(result.data, {"ok": True})
        self.assertIn("構造を表示できませんでした", self.preview_text.getvalue())
        self.assertEqual(len(self.shown), 0)
        self.assertEqual(self.inp.read(), (b"abc", "broken.xyz"))     # ファイル自体は受け取っている

    def test_rejected_drop_does_not_show_a_structure(self):
        self.drop(_payload("notes.txt"))
        self.assertEqual(len(self.shown), 0)

    def test_failure_of_the_display_does_not_prevent_receiving_the_file(self):
        with mock.patch.object(self.gp.plot_common, "render_single_structure",
                               side_effect=RuntimeError("描画の失敗")):
            result = self.drop(_payload("water.xyz"))
        self.assertEqual(result.data, {"ok": True})
        self.assertIn("内部エラー", self.preview_text.getvalue())
        self.assertEqual(self.inp.read(), (XYZ, "water.xyz"))


class TestStructureFileInputOptions(_Base):
    """構造ビルダーと組み合わせるための指定(show_preview・on_received・set_file)。"""

    def test_on_received_gets_user_files_and_the_preview_can_be_turned_off(self):
        received = []
        part = self.gp.StructureFileInput(
            show_preview=False, on_received=lambda content, name: received.append((content, name)))
        part._on_file_dropped(_payload("water.xyz"))
        self.assertEqual(received, [(XYZ, "water.xyz")])
        self.assertEqual(part.preview_output.outputs, [])

    def test_set_file_replaces_the_input_without_calling_on_received(self):
        received = []
        part = self.gp.StructureFileInput(on_received=lambda *args: received.append(args))
        _capture(part.set_file, XYZ, "built.xyz")
        self.assertEqual(part.read(), (XYZ, "built.xyz"))
        self.assertEqual(received, [])
        self.assertIn("built.xyz", part._status.value)

    def test_structure_renderer_gets_the_given_bonds_and_forgets_them_for_a_new_file(self):
        calls = []

        class _View:
            def show(self):
                pass

        def renderer(structure, bonds):
            calls.append((list(structure.symbols), bonds))
            return _View()

        part = self.gp.StructureFileInput(structure_renderer=renderer)
        _capture(part.set_file, XYZ, "built.xyz", ((0, 1, 2),))
        _capture(part._on_file_dropped, _payload("water.xyz"))
        self.assertEqual(calls, [(["O", "H", "H"], ((0, 1, 2),)), (["O", "H", "H"], None)])


class TestStructureFileInputOutsideColab(_QuietPreview):
    colab = False

    def test_no_drop_zone_and_no_callback_outside_colab(self):
        inp = self.gp.StructureFileInput()
        self.assertEqual(self.env.callbacks, {})
        self.assertEqual(len(inp.widgets), 3)              # ファイル選択ボタン・説明・受け取った構造の表示欄
        self.assertIn("ボタンをクリック", inp.widgets[1].value)

    def test_upload_button_still_works(self):
        inp = self.gp.StructureFileInput()
        inp.upload.value = ({"name": "a.xyz", "content": XYZ, "type": "", "size": len(XYZ)},)
        self.assertEqual(inp.read(), (XYZ, "a.xyz"))

    def test_the_upload_button_is_the_first_widget_outside_colab(self):
        inp = self.gp.StructureFileInput()
        self.assertIs(inp.widgets[0], inp.upload)

    def test_file_selected_with_the_button_is_shown_too(self):
        inp = self.gp.StructureFileInput()
        inp.upload.value = ({"name": "button.xyz", "content": XYZ, "type": "", "size": len(XYZ)},)
        self.assertEqual(len(self.shown), 1)
        self.assertIn("button.xyz", self.preview_text.getvalue())

    def test_emptying_the_upload_does_not_show_anything_new(self):
        inp = self.gp.StructureFileInput()
        inp.upload.value = ({"name": "a.xyz", "content": XYZ, "type": "", "size": len(XYZ)},)
        inp.upload.value = ()
        self.assertEqual(len(self.shown), 1)


class TestEnergyStructureViewer(_Base):
    def setUp(self):
        super().setUp()
        self.viewer = self.gp.EnergyStructureViewer(callback_prefix="test_plot")
        self.click = next(fn for name, fn in self.env.callbacks.items() if name.startswith("test_plot"))

    def _plot_html(self):
        return self.viewer.energy_output.outputs[0].data

    def test_show_uses_only_points_that_have_both_energy_and_coordinates(self):
        out = _capture(self.viewer.show, _result(n_energies=6, n_coords=7))
        self.assertEqual(self._plot_html().count('class="qc-hit"'), 6)
        self.assertEqual((self.viewer.slider.max, self.viewer.slider.value), (5, 5))
        self.assertFalse(self.viewer.slider.disabled)
        self.assertIn("ステップ 5: 相対エネルギー +0.00 kcal/mol", out)
        self.assertEqual(len(self.shown), 1)               # 構造の描画は1回だけ

    def test_plot_is_connected_to_the_click_callback(self):
        _capture(self.viewer.show, _result())
        callback_name = next(n for n in self.env.callbacks if n.startswith("test_plot"))
        self.assertIn(callback_name, self._plot_html())

    def test_click_moves_the_slider_and_shows_that_structure_without_redrawing_the_plot(self):
        _capture(self.viewer.show, _result())
        before = self.viewer.energy_output.outputs[0]
        out = _capture(self.click, 2)
        self.assertEqual(self.viewer.slider.value, 2)
        self.assertIn("ステップ 2", out)
        self.assertIs(self.viewer.energy_output.outputs[0], before)   # 赤い菱形はJavaScript側が動かす

    def test_clicking_the_shown_point_again_shows_the_structure_again(self):
        _capture(self.viewer.show, _result())
        _capture(self.click, 2)
        count = len(self.shown)
        _capture(self.click, 2)
        self.assertEqual(len(self.shown), count + 1)

    def test_click_index_is_clamped(self):
        _capture(self.viewer.show, _result())
        _capture(self.click, 999)
        self.assertEqual(self.viewer.slider.value, 5)
        _capture(self.click, -4)
        self.assertEqual(self.viewer.slider.value, 0)

    def test_click_before_show_is_ignored(self):
        self.assertEqual(self.click(1).data, {"ok": False})

    def test_moving_the_slider_redraws_the_plot_with_the_new_marker(self):
        _capture(self.viewer.show, _result())
        before = self._plot_html()
        _capture(setattr, self.viewer.slider, "value", 3)
        after = self._plot_html()
        pattern = r'-sel" transform="([^"]+)"'
        self.assertNotEqual(re.search(pattern, before).group(1), re.search(pattern, after).group(1))

    def test_failure_to_draw_the_structure_is_reported_next_to_the_plot(self):
        _capture(self.viewer.show, _result())
        with mock.patch.object(self.gp.plot_common, "render_single_structure",
                               side_effect=RuntimeError("テスト用の例外")):
            _capture(self.click, 1)
        self.assertIn("構造の表示に失敗", self.viewer.plot_status.value)
        self.assertIn("テスト用の例外", self.viewer.plot_status.value)

    def test_custom_step_label_is_used(self):
        viewer = self.gp.EnergyStructureViewer(
            callback_prefix="test_plot2",
            step_label=lambda i, e, r: f"独自の見出し {i} / 点数 {len(r.energies)}")
        out = _capture(viewer.show, _result())
        self.assertIn("独自の見出し 5 / 点数 6", out)

    def test_rerun_with_fewer_steps_resets_the_slider(self):
        _capture(self.viewer.show, _result(6, 6))
        _capture(self.viewer.show, _result(3, 3))
        self.assertEqual((self.viewer.slider.max, self.viewer.slider.value), (2, 2))
        self.assertEqual(self._plot_html().count('class="qc-hit"'), 3)

    def test_empty_history_shows_a_message_and_disables_the_slider(self):
        out = _capture(self.viewer.show, _result(0, 0))
        self.assertTrue(self.viewer.slider.disabled)
        self.assertEqual(len(self.viewer.energy_output.outputs), 0)
        self.assertIn("履歴が記録されていない", out)


class TestAtomMeasurement(_Base):
    """構造表示の原子を選択すると、結合距離・結合角・二面角が、構造表示の直下に出る(Colabのみ)。"""

    def setUp(self):
        super().setUp()
        self.viewer = self.gp.EnergyStructureViewer(callback_prefix="test_sel")
        self.select = next(fn for name, fn in self.env.callbacks.items() if name.startswith("test_sel_atoms_"))
        result = _result(3, 3)
        # 4原子(O-H結合の長さ・角・二面角を、手計算で決められる形)
        result.symbols = ["H", "S", "S", "H"]
        square = [[1.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 1.0]]
        result.coords_history = [square] * 3
        self.result = result
        _capture(self.viewer.show, result)

    def _text(self):
        return self.viewer.measurement_output.value

    def test_the_selection_callback_is_registered_apart_from_the_plot_click_callback(self):
        names = [n for n in self.env.callbacks if n.startswith("test_sel")]
        self.assertEqual(len(names), 2)
        self.assertEqual(len([n for n in names if n.startswith("test_sel_atoms_")]), 1)

    def test_the_structure_is_drawn_with_the_selection_callback(self):
        name = next(n for n in self.env.callbacks if n.startswith("test_sel_atoms_"))
        self.assertEqual(self.render_kwargs[-1], {"atom_callback_name": name})

    def test_nothing_is_shown_before_a_selection(self):
        self.assertEqual(self._text(), "")

    def test_two_atoms_show_the_bond_distance_in_angstrom(self):
        self.assertEqual(self.select([0, 1]).data, {"ok": True})
        self.assertIn("H-S: 結合距離 1.000 Å", self._text())

    def test_three_atoms_show_the_bond_angle_at_the_second_atom(self):
        self.select([0, 1, 2])
        self.assertIn("H-S-S: 結合角 90.00°", self._text())

    def test_four_atoms_show_the_signed_dihedral_angle(self):
        self.select([0, 1, 2, 3])
        self.assertIn("H-S-S-H: 二面角 +90.00°", self._text())
        self.select([3, 2, 1, 0])
        self.assertIn("H-S-S-H: 二面角 +90.00°", self._text())      # 逆順でも、二面角の値は同じ

    def test_the_dihedral_sign_follows_the_selection_order(self):
        self.viewer._shown_coords = [[1.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, -1.0, 1.0]]
        self.select([0, 1, 2, 3])
        self.assertIn("H-S-S-H: 二面角 -90.00°", self._text())

    def test_no_value_is_shown_for_zero_one_or_five_or_more_atoms(self):
        self.viewer._shown_coords = [[float(i), 0.0, 0.0] for i in range(5)]
        self.select([0, 1])
        for indices in ([], [2], [0, 1, 2, 3, 4]):
            self.select(indices)
            self.assertEqual(self._text(), "", indices)

    def test_clearing_the_selection_removes_the_value(self):
        self.select([0, 1])
        self.select([])
        self.assertEqual(self._text(), "")

    def test_atoms_at_the_same_position_are_explained(self):
        self.viewer._shown_coords = [[0.0, 0.0, 0.0]] * 4
        self.select([0, 1, 2])
        self.assertIn("結合角を求められません", self._text())

    def test_invalid_indices_are_reported_without_raising(self):
        self.assertEqual(self.select([0, 99]).data, {"ok": True})
        self.assertIn("範囲外", self._text())
        self.select([1, 1])
        self.assertIn("重複", self._text())

    def test_the_element_symbols_follow_the_selection_order(self):
        self.select([1, 0])
        self.assertIn("S-H: 結合距離", self._text())
        self.select([2, 1, 0])
        self.assertIn("S-S-H: 結合角", self._text())
        self.select([1, 3, 0, 2])
        self.assertIn("S-H-H-S: 二面角", self._text())

    def test_the_value_is_not_a_table_and_has_only_one_line(self):
        self.select([0, 1, 2])
        self.assertNotIn("<table", self._text())

    def test_the_measurement_is_placed_right_below_the_structure_view(self):
        children = self.viewer.widget.children
        self.assertIs(children[children.index(self.viewer.step_view_output) + 1], self.viewer.measurement_output)

    def test_changing_the_shown_structure_clears_the_value(self):
        self.select([0, 1])
        _capture(setattr, self.viewer.slider, "value", 1)
        self.assertEqual(self._text(), "")

    def test_clicking_a_plot_point_clears_the_value(self):
        self.select([0, 1])
        click = next(fn for name, fn in self.env.callbacks.items()
                     if name.startswith("test_sel") and not name.startswith("test_sel_atoms_"))
        _capture(click, 1)
        self.assertEqual(self._text(), "")

    def test_showing_a_new_result_clears_the_value(self):
        self.select([0, 1])
        _capture(self.viewer.show, self.result)
        self.assertEqual(self._text(), "")

    def test_selection_before_show_or_after_reset_is_ignored(self):
        self.select([0, 1])
        self.viewer.reset()
        self.assertEqual(self._text(), "")
        self.assertEqual(self.select([0, 1]).data, {"ok": False})
        self.assertEqual(self._text(), "")

    def test_a_malformed_selection_is_ignored(self):
        self.assertEqual(self.select("0,1").data, {"ok": False})
        self.assertEqual(self._text(), "")

    def test_the_value_uses_the_structure_that_is_shown(self):
        self.result.coords_history = [[[0, 0, 0], [2.0, 0, 0], [0, 3, 0], [0, 0, 4]]] * 3
        _capture(self.viewer.show, self.result)
        self.select([0, 1])
        self.assertIn("H-S: 結合距離 2.000 Å", self._text())


class TestAtomMeasurementOutsideColab(_Base):
    colab = False

    def test_atoms_are_not_selectable_outside_colab(self):
        viewer = self.gp.EnergyStructureViewer(callback_prefix="test_atoms_local")
        self.assertEqual(self.env.callbacks, {})
        _capture(viewer.show, _result())
        self.assertEqual(self.render_kwargs[-1], {})
        self.assertEqual(viewer.measurement_output.value, "")


class TestEnergyStructureViewerReset(_Base):
    def setUp(self):
        super().setUp()
        self.viewer = self.gp.EnergyStructureViewer(callback_prefix="test_reset")

    def test_reset_clears_the_plot_the_structure_and_the_slider(self):
        _capture(self.viewer.show, _result())
        self.assertEqual(len(self.viewer.energy_output.outputs), 1)
        self.viewer.reset()
        self.assertEqual(self.viewer.energy_output.outputs, [])
        self.assertEqual((self.viewer.slider.max, self.viewer.slider.value), (0, 0))
        self.assertTrue(self.viewer.slider.disabled)
        self.assertEqual(self.viewer.plot_status.value, "")

    def test_reset_forgets_the_previous_result(self):
        _capture(self.viewer.show, _result())
        self.viewer.reset()
        click = next(fn for name, fn in self.env.callbacks.items() if name.startswith("test_reset"))
        self.assertEqual(click(1).data, {"ok": False})                # 前回の結果の点は、もう選べない

    def test_moving_the_slider_after_reset_does_not_fail(self):
        _capture(self.viewer.show, _result())
        self.viewer.reset()
        self.viewer.slider.value = 0

    def test_a_new_result_can_be_shown_after_reset(self):
        _capture(self.viewer.show, _result(6, 6))
        self.viewer.reset()
        _capture(self.viewer.show, _result(3, 3))
        self.assertEqual((self.viewer.slider.max, self.viewer.slider.value), (2, 2))
        self.assertEqual(self.viewer.energy_output.outputs[0].data.count('class="qc-hit"'), 3)


class TestVibrationViewer(_Base):
    def setUp(self):
        super().setUp()
        self.viewer = self.gp.VibrationViewer()

    def test_controls_are_disabled_when_no_frequency_calculation_was_done(self):
        self.viewer.setup(None, ["O", "H", "H"], [[0, 0, 0]] * 3)
        self.assertTrue(self.viewer.button.disabled)
        self.assertTrue(self.viewer.mode_dropdown.disabled)

    def test_controls_are_disabled_when_there_are_no_modes(self):
        freq = _freq([])
        self.viewer.setup(freq, ["H"], [[0, 0, 0]])
        self.assertTrue(self.viewer.button.disabled)

    def test_modes_are_listed_with_imaginary_ones_marked(self):
        freq = _freq([-35.0, 1600.5, 3700.2], [0, 1, 2])
        self.viewer.setup(freq, ["O", "H", "H"], [[0, 0, 0]] * 3)
        labels = [label for label, _ in self.viewer.mode_dropdown.options]
        self.assertEqual(len(labels), 3)
        self.assertIn("虚振動", labels[0])
        self.assertNotIn("虚振動", labels[1])
        self.assertFalse(self.viewer.button.disabled)

    def test_button_shows_the_animation_and_its_label(self):
        freq = _freq([1600.5], [0])
        self.viewer.setup(freq, ["O", "H", "H"], [[0, 0, 0]] * 3)
        out = _capture(self.viewer.button.click)
        self.assertIn("1600.0", out)
        self.assertEqual(len(self.shown), 1)


class TestVibrationViewerReset(_Base):
    def setUp(self):
        super().setUp()
        self.viewer = self.gp.VibrationViewer()
        self.freq = _freq([1600.5], [0])
        self.viewer.setup(self.freq, ["O", "H", "H"], [[0, 0, 0]] * 3)
        self.viewer.output.outputs.append("前回のアニメーション")

    def test_reset_disables_the_controls_and_clears_the_animation(self):
        self.viewer.reset()
        self.assertEqual(self.viewer.mode_dropdown.options, [])
        self.assertTrue(self.viewer.mode_dropdown.disabled)
        self.assertTrue(self.viewer.button.disabled)
        self.assertEqual(self.viewer.output.outputs, [])

    def test_a_run_without_frequency_analysis_clears_the_previous_animation(self):
        self.viewer.setup(None, ["O", "H", "H"], [[0, 0, 0]] * 3)
        self.assertEqual(self.viewer.output.outputs, [])
        self.assertTrue(self.viewer.button.disabled)

    def test_a_new_frequency_result_clears_the_previous_animation(self):
        self.viewer.setup(self.freq, ["O", "H", "H"], [[0, 0, 0]] * 3)
        self.assertEqual(self.viewer.output.outputs, [])
        self.assertFalse(self.viewer.button.disabled)


class TestDownloadPanelInColab(_Base):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.mkdtemp()
        self.items = []
        for suffix, short in ((".xyz", "最終構造"), ("_traj.xyz", "トラジェクトリ"), ("_log.txt", "計算ログ")):
            path = os.path.join(self.tmp, f"src{suffix}")
            with open(path, "w") as f:
                f.write("x")
            self.items.append((f"説明{short}", path, suffix, short))
        self.panel = self.gp.DownloadPanel(tmp_prefix="test_dl_")

    def _shown_rows(self):
        return self.panel._output.outputs[0].children

    def _name_input(self):
        return self._shown_rows()[0]

    def test_default_stem_is_put_in_the_name_input_and_placeholder_stays_result(self):
        self.panel.show(self.items, default_stem="water_result")
        self.assertEqual((self._name_input().value, self._name_input().placeholder), ("water_result", "result"))

    def test_empty_default_stem_keeps_the_input_empty(self):
        self.panel.show(self.items)
        self.assertEqual(self._name_input().value, "")

    def _buttons(self):
        return [row.children[1] for row in self._shown_rows()[1:]]

    def test_buttons_download_files_named_after_the_input_and_their_suffix(self):
        self.panel.show(self.items, default_stem="water_result")
        for button in self._buttons():
            button.click()
        self.assertEqual(self.env.downloaded, ["water_result.xyz", "water_result_traj.xyz", "water_result_log.txt"])

    def test_empty_name_falls_back_to_result_and_forbidden_characters_are_removed(self):
        self.panel.show(self.items, default_stem="water_result")
        self._name_input().value = ""
        self._buttons()[0].click()
        self._name_input().value = "my?name"
        self._buttons()[0].click()
        self.assertEqual(self.env.downloaded, ["result.xyz", "myname.xyz"])

    def test_reset_removes_the_buttons_of_the_previous_calculation(self):
        self.panel.show(self.items, default_stem="water_result")
        self.assertEqual(len(self.panel._output.outputs), 1)
        self.panel.reset()
        self.assertEqual(self.panel._output.outputs, [])
        self.panel.show(self.items, default_stem="b")
        self.assertEqual(len(self.panel._output.outputs), 1)

    def test_showing_again_replaces_the_previous_buttons(self):
        self.panel.show(self.items, default_stem="a")
        self.panel.show(self.items, default_stem="b")
        self.assertEqual(len(self.panel._output.outputs), 1)
        self.assertEqual(self._name_input().value, "b")


class TestDownloadPanelOutsideColab(_Base):
    colab = False

    def test_paths_are_printed_instead_of_buttons(self):
        panel = self.gp.DownloadPanel()
        out = _capture(panel.show, [("説明", "/tmp/a.xyz", ".xyz", "最終構造"),
                                    ("説明", "/tmp/b.molden", ".molden", "molden")])
        self.assertIn("・最終構造: /tmp/a.xyz", out)
        self.assertIn("・molden: /tmp/b.molden", out)
        self.assertEqual(self.env.downloaded, [])


class TestChargeInput(_Base):
    def setUp(self):
        super().setUp()
        self.charge = self.gp.ChargeInput(value=0)

    def _type(self, text):
        self.charge.text.value = text

    def test_initial_value_is_shown_with_a_plus_sign_only_when_positive(self):
        self.assertEqual(self.gp.ChargeInput(value=0).text.value, "0")
        self.assertEqual(self.gp.ChargeInput(value=1).text.value, "+1")
        self.assertEqual(self.gp.ChargeInput(value=-2).text.value, "-2")
        self.assertEqual(self.gp.ChargeInput(value=1).value, 1)

    def test_typed_number_is_normalized_to_the_plus_sign_form(self):
        self._type("1")
        self.assertEqual((self.charge.value, self.charge.text.value), (1, "+1"))
        self.assertEqual(self.charge.message.value, "")

    def test_full_width_and_minus_forms_are_accepted(self):
        self._type("－２")
        self.assertEqual((self.charge.value, self.charge.text.value), (-2, "-2"))
        self._type("＋３")
        self.assertEqual((self.charge.value, self.charge.text.value), (3, "+3"))

    def test_invalid_input_returns_to_the_previous_value_and_shows_a_message(self):
        self._type("2")
        self._type("abc")
        self.assertEqual((self.charge.value, self.charge.text.value), (2, "+2"))
        self.assertIn("整数", self.charge.message.value)

    def test_a_valid_input_clears_the_error_message(self):
        self._type("abc")
        self._type("-1")
        self.assertEqual(self.charge.message.value, "")

    def test_plus_and_minus_buttons_step_the_charge(self):
        self.charge.plus_button.click()
        self.charge.plus_button.click()
        self.assertEqual((self.charge.value, self.charge.text.value), (2, "+2"))
        for _ in range(4):
            self.charge.minus_button.click()
        self.assertEqual((self.charge.value, self.charge.text.value), (-2, "-2"))

    def test_set_value_updates_the_field(self):
        charge = self.gp.ChargeInput()
        charge.set_value(2)
        self.assertEqual((charge.value, charge.text.value), (2, "+2"))

    def test_buttons_clear_the_error_message(self):
        self._type("abc")
        self.charge.plus_button.click()
        self.assertEqual(self.charge.message.value, "")

    def test_controls_hold_the_text_and_both_buttons(self):
        self.assertEqual(self.charge.controls.children,
                         [self.charge.text, self.charge.minus_button, self.charge.plus_button])


class TestMultiplicityInput(_Base):
    def test_initial_value_is_returned_as_an_integer(self):
        self.assertEqual(self.gp.MultiplicityInput(value=3).value, 3)
        self.assertEqual(self.gp.MultiplicityInput().value, 1)

    def test_value_follows_the_input_widget(self):
        mult = self.gp.MultiplicityInput(value=1)
        mult.widget.value = 2
        self.assertEqual(mult.value, 2)

    def test_default_label_is_spin_multiplicity(self):
        self.assertEqual(self.gp.MultiplicityInput().widget.description, "スピン多重度")


class TestDropdownFromList(_Base):
    def test_labels_and_keys_become_options(self):
        dd = self.gp.dropdown_from_list([{"label": "HF", "key": "hf"}, {"label": "B3LYP", "key": "b3lyp"}], "計算手法")
        self.assertEqual(dd.options, [("HF", "hf"), ("B3LYP", "b3lyp")])
        self.assertEqual(dd.value, "hf")


if __name__ == "__main__":
    unittest.main()
