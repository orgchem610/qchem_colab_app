"""
tests/test_builder_screen.py
----------------------------
構造ビルダーの画面(gui/builder_screen.py)と、表示部分(gui/builder_view.py・builder_editor.js)のテスト。
ブラウザ上の操作(クリック・ドラッグ)は確認できないため、Colabでの実機確認が別に必要。
"""

import base64
import os
import shutil
import subprocess
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(__file__))

import real_molecules as rm  # noqa: E402
from fake_gui_env import fake_gui_env  # noqa: E402
from qchem_colab_app.builder_backend import molecule  # noqa: E402

XYZ = b"3\nwater\nO 0.0 0.0 0.0\nH 0.96 0.0 0.0\nH -0.24 0.93 0.0\n"
CATION_INP = b" $CONTRL ICHARG=1 MULT=2 $END\n $DATA\nt\nC1\nO 8.0 0 0 0\nH 1.0 0.96 0 0\nH 1.0 -0.24 0.93 0\n $END\n"


class TestBuilderPanel(unittest.TestCase):
    def setUp(self):
        self._ctx = fake_gui_env(colab=True)
        self.env = self._ctx.__enter__()
        self.addCleanup(self._ctx.__exit__, None, None, None)
        screen = self.env.import_module("qchem_colab_app.gui.builder_screen")
        self.states = []

        def _render(state, *args, **kwargs):
            self.states.append(state)
            return mock.Mock()

        patch = mock.patch.object(screen.builder_view, "render_builder_view", _render)
        patch.start()
        self.addCleanup(patch.stop)
        self.applied = []
        self.panel = screen.BuilderPanel(on_apply=lambda *args: self.applied.append(args))
        self.panel.open_button.click()

    def _callback(self, prefix):
        return next(fn for name, fn in self.env.callbacks.items()
                    if name.rsplit("_", 1)[0] == prefix)

    def _drop(self, name, content):
        self._callback("qchem_builder_drop")(
            {"name": name, "content_b64": base64.b64encode(content).decode("ascii")})

    def _request(self, request):
        return self._callback("qchem_builder")(request).data

    def test_open_and_close(self):
        self.assertTrue(self.panel.body.children)
        self.panel.open_button.click()
        self.assertEqual(self.panel.body.children, [])

    def test_a_dropped_file_becomes_the_structure(self):
        self._drop("water.xyz", XYZ)
        self.assertEqual([a["elem"] for a in self.states[-1]["atoms"]], ["O", "H", "H"])
        self.assertEqual(self.states[-1]["bonds"], [[0, 1, 1], [0, 2, 1]])

    def test_charge_and_multiplicity_come_from_an_inp_file(self):
        self._drop("cation.inp", CATION_INP)
        self.assertEqual((self.panel.charge_input.value, self.panel.mult_input.value), (1, 2))

    def test_an_unreadable_file_shows_the_reason_and_keeps_the_structure(self):
        self._drop("water.xyz", XYZ)
        self._drop("broken.xyz", b"not a structure")
        self.assertIn("b42318", self.panel.message.value)
        self.assertEqual(len(self._request({"op": "redo"})["atoms"]), 3)

    def test_requests_update_the_structure_and_the_multiplicity(self):
        self._drop("water.xyz", XYZ)
        state = self._request({"op": "delete", "atoms": [2], "bonds": []})
        self.assertEqual((len(state["atoms"]), state["canUndo"], state["error"]), (2, True, ""))
        self.assertEqual(self.panel.mult_input.value, 2)     # OHは電子数が奇数
        self.assertEqual(len(self._request({"op": "undo"})["atoms"]), 3)
        self.assertEqual(self.panel.mult_input.value, 1)

    def test_charge_clicks_update_the_state_and_the_charge_field(self):
        self._drop("water.xyz", XYZ)
        state = self._request({"op": "change_charge", "index": 0, "delta": -1, "autoHydrogen": True})
        self.assertEqual(([a["q"] for a in state["atoms"]], len(state["atoms"])), ([-1, 0], 2))
        self.assertEqual(self.panel.charge_input.value, -1)

    def test_measure_returns_the_value_without_changing_the_structure(self):
        self._drop("water.xyz", XYZ)
        state = self._request({"op": "measure", "group": [1], "others": [0, 2]})
        self.assertEqual(state["measure"]["kind"], "angle")
        self.assertAlmostEqual(state["measure"]["value"], 104.5, delta=1.0)
        bad = self._request({"op": "measure", "group": [1], "others": [0, 1]})
        self.assertTrue(bad["error"])

    def test_set_geometry_returns_the_new_value(self):
        self._drop("water.xyz", XYZ)
        state = self._request({"op": "set_geometry", "group": [1], "others": [0], "value": 1.2})
        self.assertEqual((state["measure"]["kind"], round(state["measure"]["value"], 3)), ("length", 1.2))

    def test_relabel_reorders_the_atoms_and_rejects_invalid_labels(self):
        self._drop("water.xyz", XYZ)
        state = self._request({"op": "relabel", "labels": [3, 1, 2]})
        self.assertEqual([a["elem"] for a in state["atoms"]], ["H", "H", "O"])
        for bad in ([1, 1, 2], [1, 2, 4], [1, 2], ["1", "2", "3"]):
            self.assertTrue(self._request({"op": "relabel", "labels": bad})["error"])

    def test_an_invalid_request_returns_the_current_structure_with_a_message(self):
        self._drop("water.xyz", XYZ)
        state = self._request({"op": "replace_element", "index": 7, "element": "C"})
        self.assertEqual(len(state["atoms"]), 3)
        self.assertTrue(state["error"])

    def test_apply_passes_the_structure_and_the_conditions(self):
        self.panel.apply_button.click()
        self.assertEqual(self.applied, [])                   # 原子がなければ渡さない
        self._drop("water.xyz", XYZ)
        self.panel.charge_input.set_value(2)
        self.panel.apply_button.click()
        content, filename, charge, multiplicity = self.applied[0]
        self.assertTrue(content.startswith(b"3\n"))
        self.assertEqual((filename, charge, multiplicity), ("input.xyz", 2, 1))

    def test_the_file_name_field_has_only_a_placeholder(self):
        self.assertEqual((self.panel.name_input.value, self.panel.name_input.placeholder), ("", "input"))

    def test_download_in_both_formats(self):
        self._drop("water.xyz", XYZ)
        for extension in (".xyz", ".inp"):
            self.panel.extension_dropdown.value = extension
            self.panel.name_input.value = "  "               # 空欄は既定の名前
            self.panel.download_button.click()
        self.assertEqual(self.env.downloaded, ["input.xyz", "input.inp"])

    def test_inp_with_an_impossible_multiplicity_is_not_written(self):
        self._drop("water.xyz", XYZ)
        self.panel.extension_dropdown.value = ".inp"
        self.panel.mult_input.widget.value = 2
        self.panel.download_button.click()
        self.assertEqual(self.env.downloaded, [])
        self.assertIn("b42318", self.panel.message.value)


class TestConditionSync(unittest.TestCase):
    """.inp と構造ビルダーが指定した電荷・スピン多重度の、「①」の入力欄への反映(PySCF版・UMA版で共通)。"""

    def setUp(self):
        self._ctx = fake_gui_env(colab=True)
        env = self._ctx.__enter__()
        self.addCleanup(self._ctx.__exit__, None, None, None)
        parts = env.import_module("qchem_colab_app.gui.parts")
        screen = env.import_module("qchem_colab_app.gui.builder_screen")
        self.charge, self.mult = parts.ChargeInput(), parts.MultiplicityInput()
        self.sync = screen.ConditionSync(self.charge, self.mult, 0, 1)

    def _values(self):
        return self.charge.value, self.mult.value

    def test_an_inp_file_sets_the_conditions(self):
        self.sync.on_input_file(CATION_INP, "cation.inp")
        self.assertEqual(self._values(), (1, 2))

    def test_a_broken_inp_file_changes_nothing(self):
        self.sync.on_input_file(b" $DATA\nt\nCnv 2\n $END\n", "broken.inp")
        self.assertEqual(self._values(), (0, 1))

    def test_another_file_restores_the_defaults_only_if_the_values_are_untouched(self):
        self.sync.on_input_file(CATION_INP, "cation.inp")
        self.sync.on_input_file(XYZ, "water.xyz")
        self.assertEqual(self._values(), (0, 1))
        self.sync.on_input_file(CATION_INP, "cation.inp")
        self.charge.set_value(3)                      # 利用者が書き換えた値は、残す
        self.sync.on_input_file(XYZ, "water.xyz")
        self.assertEqual(self._values(), (3, 2))

    def test_values_from_the_builder_are_handled_the_same_way(self):
        self.sync.apply_built(-1, 3)
        self.assertEqual(self._values(), (-1, 3))
        self.sync.on_input_file(XYZ, "water.xyz")
        self.assertEqual(self._values(), (0, 1))


class TestStructurePreview(unittest.TestCase):
    """「①」の構造表示(ビルダーと同じ見た目。原子ごとの電荷は表示しない)。"""

    def setUp(self):
        from qchem_colab_app.common_backend import io_reader
        from qchem_colab_app.gui import builder_screen
        self.screen, self.structure = builder_screen, io_reader.Structure(
            ["O", "H", "H"], [[0, 0, 0], [0.96, 0, 0], [-0.24, 0.93, 0]])

    @unittest.skipUnless(rm.HAS_PY3DMOL, "py3Dmolがインストールされていない")
    def test_bonds_are_always_estimated_from_the_distances(self):
        import json
        js = self.screen.render_structure_preview(self.structure).startjs
        config = json.loads(js.rsplit("qchemBuilder(viewer_UNIQUEID, ", 1)[1].rsplit(");", 1)[0])
        self.assertEqual((config["readOnly"], config["state"]["bonds"]), (True, [[0, 1, 1], [0, 2, 1]]))
        self.assertTrue(all(atom["q"] == 0 for atom in config["state"]["atoms"]))


class TestBuilderView(unittest.TestCase):
    def _state(self):
        from qchem_colab_app.gui import builder_view
        mol = molecule.from_atoms(["H", "H"], [[0, 0, 0], [0.74, 0, 0]])
        return builder_view, builder_view.build_state(mol)

    def test_state_is_made_of_plain_values(self):
        _, state = self._state()
        self.assertEqual(state["bonds"], [[0, 1, 1]])
        self.assertEqual(state["atoms"][1]["x"], 0.74)

    @unittest.skipUnless(rm.HAS_PY3DMOL, "py3Dmolがインストールされていない")
    def test_view_contains_the_editor_script_and_its_settings(self):
        builder_view, state = self._state()
        js = builder_view.render_builder_view(state, "qchem_builder_x", ["H", "He"], "C").startjs
        self.assertIn("function qchemBuilder(viewer, config)", js)
        self.assertIn('"callback": "qchem_builder_x"', js)
        with self.assertRaises(ValueError):
            builder_view.render_builder_view(state, "bad name", ["H"], "C")

    @unittest.skipUnless(shutil.which("node"), "node(JavaScriptの実行環境)がない")
    def test_editor_script_has_no_syntax_error(self):
        builder_view, _ = self._state()
        result = subprocess.run(["node", "--check", builder_view._SCRIPT_PATH],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
