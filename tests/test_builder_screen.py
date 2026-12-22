"""
tests/test_builder_screen.py
----------------------------
構造ビルダーの画面(gui/builder_screen.py)と、表示部分(gui/builder_view.py・builder_editor.js)のテスト。
原子の選択(クリック)から数値の表示までの流れは、nodeと、ブラウザの代用品(DOM・3Dmol.js・Colabのコールバック)で確認する。
実際のブラウザ・3Dmol.jsでの操作(当たり判定・ドラッグ)は確認できないため、Colabでの実機確認が別に必要。
"""

import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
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
        self.assertEqual((filename, charge, multiplicity), ("water.xyz", 2, 1))   # 名前の既定は、読み込んだファイル名

    def test_the_file_name_field_has_only_a_placeholder(self):
        self.assertEqual((self.panel.name_input.value, self.panel.name_input.placeholder), ("", "input"))

    def test_a_dropped_file_sets_the_default_download_name_without_the_extension(self):
        self._drop("water.xyz", XYZ)
        self.assertEqual((self.panel.name_input.value, self.panel.name_input.placeholder), ("water", "input"))
        self._drop("Cation.v2.inp", CATION_INP)
        self.assertEqual(self.panel.name_input.value, "Cation.v2")
        self._drop("cation.inp", CATION_INP)
        self.panel.download_button.click()
        self.assertEqual(self.env.downloaded, ["cation.xyz"])

    def test_the_download_name_can_be_changed_and_an_unreadable_file_keeps_it(self):
        self._drop("water.xyz", XYZ)
        self.panel.name_input.value = "mine"
        self._drop("broken.xyz", b"not a structure")
        self.assertEqual(self.panel.name_input.value, "mine")
        self.panel.download_button.click()
        self.assertEqual(self.env.downloaded, ["mine.xyz"])

    def test_without_an_uploaded_file_the_name_is_the_placeholder(self):
        self.assertEqual(self.panel.name_input.value, "")
        self.panel.apply_button.click()
        self.assertEqual(self.applied, [])

    def test_measure_selection_returns_the_value_for_two_three_and_four_atoms(self):
        self._drop("water.xyz", XYZ)
        before = self.panel._session.molecule.coords
        two = self._request({"op": "measure_selection", "indices": [1, 0]})
        self.assertEqual((two["measure"]["kind"], round(two["measure"]["value"], 3), two["error"]), ("distance", 0.96, ""))
        three = self._request({"op": "measure_selection", "indices": [1, 0, 2]})
        self.assertEqual(three["measure"]["kind"], "angle")
        self.assertAlmostEqual(three["measure"]["value"], 104.5, delta=1.0)
        self.assertEqual(self.panel._session.molecule.coords, before)   # 構造は変わらない
        self.assertFalse(self.panel._session.can_redo)

    def test_measure_selection_reports_what_cannot_be_measured(self):
        self._drop("water.xyz", XYZ)
        for indices in ([0], [0, 1, 2, 0], [0, 9], "01", None):
            state = self._request({"op": "measure_selection", "indices": indices})
            self.assertIsNone(state["measure"], indices)
        self.assertTrue(self._request({"op": "measure_selection", "indices": [0, 9]})["error"])
        self.assertEqual(self._request({"op": "measure_selection", "indices": [0]})["error"], "")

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
    """「①」「③」の構造表示(ビルダーと同じ見た目。原子ごとの電荷は表示しない。原子の選択で数値を表示する)。"""

    WATER = (["O", "H", "H"], [[0, 0, 0], [0.96, 0, 0], [-0.24, 0.93, 0]])
    PEROXIDE = (["H", "O", "O", "H"], [[1.0, 0, 0], [0, 0, 0], [0, 0, 1.0], [0, 1.0, 1.0]])

    def setUp(self):
        self._ctx = fake_gui_env(colab=True)
        self.env = self._ctx.__enter__()
        self.addCleanup(self._ctx.__exit__, None, None, None)
        self.screen = self.env.import_module("qchem_colab_app.gui.builder_screen")
        self.views = []

        def _view(state, *args, **kwargs):
            self.views.append((state, kwargs))
            return mock.Mock()

        patch = mock.patch.object(self.screen.builder_view, "render_structure_view", _view)
        patch.start()
        self.addCleanup(patch.stop)
        self.preview = self.screen.StructurePreview(callback_prefix="test_preview")
        self.callback = next(fn for name, fn in self.env.callbacks.items() if name.startswith("test_preview_"))

    def _measure(self, indices):
        return self.callback({"op": "measure_selection", "indices": indices}).data

    def test_bonds_are_always_estimated_from_the_distances_and_the_callback_is_passed(self):
        self.preview.render(*self.WATER)
        state, kwargs = self.views[-1]
        self.assertEqual(state["bonds"], [[0, 1, 1], [0, 2, 1]])
        name = next(n for n in self.env.callbacks if n.startswith("test_preview_"))
        self.assertEqual(kwargs, {"callback_name": name})

    def test_a_structure_object_can_be_rendered_too(self):
        from qchem_colab_app.common_backend import io_reader
        self.preview.render_structure(io_reader.Structure(*self.WATER))
        self.assertEqual([a["elem"] for a in self.views[-1][0]["atoms"]], ["O", "H", "H"])

    def test_two_three_and_four_atoms_give_a_distance_an_angle_and_a_dihedral(self):
        self.preview.render(*self.PEROXIDE)
        self.assertEqual(self._measure([0, 1]), {"measure": {"kind": "distance", "value": 1.0}, "error": ""})
        angle = self._measure([0, 1, 2])
        self.assertEqual(angle["measure"]["kind"], "angle")
        self.assertAlmostEqual(angle["measure"]["value"], 90.0)
        self.assertAlmostEqual(self._measure([0, 1, 2, 3])["measure"]["value"], 90.0)
        self.assertAlmostEqual(self._measure([3, 2, 1, 0])["measure"]["value"], 90.0)

    def test_the_dihedral_sign_follows_the_selection_order(self):
        symbols, coords = self.PEROXIDE
        self.preview.render(symbols, [coords[0], coords[1], coords[2], [0, -1.0, 1.0]])
        self.assertAlmostEqual(self._measure([0, 1, 2, 3])["measure"]["value"], -90.0)

    def test_nothing_is_returned_for_other_numbers_of_atoms(self):
        self.preview.render(*self.PEROXIDE)
        for indices in ([], [2], [0, 1, 2, 3, 3]):
            self.assertIsNone(self._measure(indices)["measure"], indices)

    def test_values_that_cannot_be_measured_come_with_a_reason(self):
        self.preview.render(["H", "H", "H", "H"], [[0, 0, 0], [2, 0, 0], [4, 0, 0], [6, 0, 0]])
        self.assertIn("一直線", self._measure([0, 1, 2, 3])["error"])
        self.assertIn("範囲外", self._measure([0, 9])["error"])
        self.assertIn("重複", self._measure([1, 1])["error"])

    def test_the_value_uses_the_structure_rendered_last(self):
        self.preview.render(*self.WATER)
        self.preview.render(["H", "H"], [[0, 0, 0], [2.5, 0, 0]])
        self.assertEqual(self._measure([0, 1])["measure"]["value"], 2.5)

    def test_requests_before_the_first_view_or_of_another_kind_are_ignored(self):
        empty = {"measure": None, "error": ""}
        self.assertEqual(self._measure([0, 1]), empty)
        self.preview.render(*self.WATER)
        self.assertEqual(self.callback({"op": "other", "indices": [0, 1]}).data, empty)
        self.assertEqual(self.callback("text").data, empty)


class TestStructurePreviewOutsideColab(unittest.TestCase):
    def test_no_callback_is_registered_and_the_view_is_made_without_it(self):
        with fake_gui_env(colab=False) as env:
            screen = env.import_module("qchem_colab_app.gui.builder_screen")
            calls = []
            with mock.patch.object(screen.builder_view, "render_structure_view",
                                   lambda state, **kwargs: calls.append(kwargs)):
                screen.StructurePreview().render(["H", "H"], [[0, 0, 0], [0.74, 0, 0]])
            self.assertEqual((env.callbacks, calls), ({}, [{"callback_name": None}]))


@unittest.skipUnless(rm.HAS_PY3DMOL, "py3Dmolがインストールされていない")
class TestStructureViewConfig(unittest.TestCase):
    def _config(self, **kwargs):
        from qchem_colab_app.gui import builder_view
        mol = molecule.from_atoms(["O", "H", "H"], [[0, 0, 0], [0.96, 0, 0], [-0.24, 0.93, 0]])
        js = builder_view.render_structure_view(builder_view.build_state(mol), **kwargs).startjs
        return json.loads(js.rsplit("qchemBuilder(viewer_UNIQUEID, ", 1)[1].rsplit(");", 1)[0])

    def test_the_view_is_read_only_and_has_no_atomic_charges(self):
        config = self._config()
        self.assertEqual((config["readOnly"], config["state"]["bonds"]), (True, [[0, 1, 1], [0, 2, 1]]))
        self.assertTrue(all(atom["q"] == 0 for atom in config["state"]["atoms"]))
        self.assertNotIn("callback", config)

    def test_the_callback_name_is_passed_and_checked(self):
        self.assertEqual(self._config(callback_name="qchem_preview_x")["callback"], "qchem_preview_x")
        with self.assertRaises(ValueError):
            self._config(callback_name="bad name")


class TestMeasureSelectionResponse(unittest.TestCase):
    def test_the_response_is_made_of_plain_values(self):
        from qchem_colab_app.gui import builder_view
        coords = [[0, 0, 0], [1, 0, 0], [1, 1, 0], [1, 1, 1]]
        for indices, kind in (([0, 1], "distance"), ([0, 1, 2], "angle"), ([0, 1, 2, 3], "dihedral")):
            response = builder_view.measure_selection_response(coords, indices)
            self.assertEqual((response["measure"]["kind"], response["error"]), (kind, ""))
        self.assertEqual(builder_view.measure_selection_response(coords, [0]), {"measure": None, "error": ""})
        self.assertTrue(builder_view.measure_selection_response(coords, "01")["error"])


_NODE_RUNNER = r"""
// builder_editor.js を、ブラウザ(DOM・3Dmol.js・Colabのコールバック)の代用品で動かす
const fs = require('fs');
class Node {
  constructor(tag) { this.tagName = (tag || '').toUpperCase(); this.children = []; this.parentNode = null;
    this.style = {}; this.listeners = {}; this.textContent = ''; this.innerHTML = ''; this.attrs = {};
    this.clientWidth = 500; this.clientHeight = 400; }
  appendChild(n) { if (n.parentNode) { n.parentNode.children = n.parentNode.children.filter(c => c !== n); }
    n.parentNode = this; this.children.push(n); return n; }
  insertBefore(n, ref) { if (n.parentNode) { n.parentNode.children = n.parentNode.children.filter(c => c !== n); }
    n.parentNode = this; const i = ref ? this.children.indexOf(ref) : -1;
    if (i < 0) { this.children.push(n); } else { this.children.splice(i, 0, n); } return n; }
  get nextSibling() { if (!this.parentNode) { return null; } const c = this.parentNode.children;
    return c[c.indexOf(this) + 1] || null; }
  removeChild(n) { this.children = this.children.filter(c => c !== n); }
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); }
  setAttribute(k, v) { this.attrs[k] = v; }
  focus() {} setPointerCapture() {}
  getBoundingClientRect() { return {left: 0, top: 0}; }
  getContext() { return new Proxy({}, {get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; }}); }
  fire(t, e) { (this.listeners[t] || []).forEach(f => f(Object.assign({preventDefault() {}, pointerId: 1, button: 0}, e))); }
}
const input = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const root = new Node('div'), host = new Node('div');
root.appendChild(host);
global.document = {createElement: t => new Node(t), createTextNode: t => ({text: t})};
global.window = {devicePixelRatio: 1, pageXOffset: 0, pageYOffset: 0, requestAnimationFrame: f => f(),
                 clearTimeout() {}, setTimeout() { return 0; }};
const requests = [];
// Pythonの代わり: 原子の番号の個数で、種類と値を返す(最初の番号が 3 なら、エラーを返す)
function reply(request) {
  const n = request.indices.length;
  if (request.indices[0] === 3) { return {measure: null, error: '求められません'}; }
  return {measure: {kind: ['distance', 'angle', 'dihedral'][n - 2], value: [0.96, 104.5, -90][n - 2]}, error: ''};
}
global.google = {colab: {kernel: {invokeFunction: (name, args) => {
  requests.push([name, args[0].indices]);
  return Promise.resolve({data: {'application/json': reply(args[0])}});
}}}};
window.google = global.google;
const canvas = {parentNode: host, getBoundingClientRect() { return {left: 0, top: 0}; }};
// 原子 i は、画面上の (100 + 80 i, 200) に並ぶ視点
const viewer = {getCanvas: () => canvas, removeAllModels() {}, addModel() { return {addAtoms() {}}; },
  removeAllShapes() {}, setStyle() {}, render() {}, addCylinder() {}, zoomTo() {}, translate() {}, zoom() {}, setView() {},
  getView: () => [0, 0, 0, 0, 0, 0, 0, 1], modelToScreen: p => ({x: 100 + 80 * p.x, y: 200 - 80 * p.y})};
// eval ではなく vm で読み込むと、Node のカバレッジ計測(NODE_V8_COVERAGE)にファイル名が記録される
require('vm').runInThisContext(fs.readFileSync(process.argv[2], 'utf8') + '\nglobalThis.qchemBuilder = qchemBuilder;',
  {filename: process.argv[2]});
const state = {atoms: input.symbols.map((elem, i) => ({elem: elem, x: i, y: 0, z: 0, q: 0, r: 0.4})),
               bonds: [], canUndo: false, canRedo: false, error: '', measure: null};
qchemBuilder(viewer, {readOnly: input.readOnly, callback: input.callback, state: state, elements: ['H', 'C'],
  defaultElement: 'C', autoHydrogen: false, descriptions: {}, baseStyle: {},
  selectedStyle: {stick: {color: 'orange'}, sphere: {scale: 0.45, color: 'orange'}}});
const find = (node, cls) => node.children.find(c => c.className === cls);
const overlay = find(host, 'qchem-builder-overlay'), info = find(root, 'qchem-builder-info');
if (!input.readOnly) {
  find(root, 'qchem-builder-toolbar').children.find(b => b.attrs['data-name'] === 'select').fire('click', {});
}
const wait = () => new Promise(r => setTimeout(r, 5));
(async () => {
  const log = [];
  for (const step of input.steps) {
    const x = step.atom === null ? 300 : 100 + 80 * step.atom, y = step.atom === null ? 50 : 200;
    overlay.fire('pointerdown', Object.assign({clientX: x, clientY: y}, step.keys));
    overlay.fire('pointerup', Object.assign({clientX: x, clientY: y}, step.keys));
    await wait();
    log.push([info.textContent, info.style.color]);
  }
  console.log(JSON.stringify({log: log, requests: requests}));
})();
"""

_SYMBOLS = ["H", "O", "H", "C", "N", "S"]
_SHIFT, _CTRL, _META, _NONE = {"shiftKey": True}, {"ctrlKey": True}, {"metaKey": True}, {}


@unittest.skipUnless(shutil.which("node"), "node(JavaScriptの実行環境)がない")
class TestSelectionInTheBrowserScript(unittest.TestCase):
    """builder_editor.js の、原子の選択から数値の表示までの流れ(ブラウザの代用品で確認する)。"""

    def _run(self, read_only, steps):
        data = {"symbols": _SYMBOLS, "readOnly": read_only, "callback": "cb_test",
                "steps": [{"atom": atom, "keys": keys} for atom, keys in steps]}
        with tempfile.TemporaryDirectory() as tmp:
            runner, config = os.path.join(tmp, "run.js"), os.path.join(tmp, "input.json")
            with open(runner, "w", encoding="utf-8") as f:
                f.write(_NODE_RUNNER)
            with open(config, "w", encoding="utf-8") as f:
                json.dump(data, f)
            from qchem_colab_app.gui import builder_view
            out = subprocess.run(["node", runner, builder_view._SCRIPT_PATH, config],
                                 capture_output=True, text=True, timeout=30, check=True)
        result = json.loads(out.stdout)
        return [text for text, _ in result["log"]], result["requests"], [color for _, color in result["log"]]

    def test_read_only_shows_the_element_and_the_label_for_one_atom_and_the_values_for_two_to_four(self):
        texts, requests, _ = self._run(True, [(0, _NONE), (1, _SHIFT), (2, _CTRL), (4, _META)])
        self.assertEqual(texts, ["元素: H\u3000ラベル: 1", "H(1)-O(2): 結合長 0.960 Å",
                                 "H(1)-O(2)-H(3): 結合角 104.50°", "H(1)-O(2)-H(3)-N(5): 二面角 -90.00°"])
        self.assertEqual([r[1] for r in requests], [[0, 1], [0, 1, 2], [0, 1, 2, 4]])
        self.assertTrue(all(r[0] == "cb_test" for r in requests))

    def test_read_only_without_a_modifier_key_selects_only_that_atom(self):
        texts, requests, _ = self._run(True, [(0, _NONE), (1, _SHIFT), (2, _NONE)])
        self.assertEqual(texts[-1], "元素: H\u3000ラベル: 3")
        self.assertEqual(len(requests), 1)

    def test_read_only_removes_a_selected_atom_with_a_modifier_key_and_clears_on_an_empty_place(self):
        texts, requests, _ = self._run(True, [(0, _NONE), (1, _SHIFT), (2, _SHIFT), (1, _SHIFT), (None, _NONE)])
        self.assertEqual(texts[3], "H(1)-H(3): 結合長 0.960 Å")
        self.assertEqual([r[1] for r in requests][-1], [0, 2])
        self.assertEqual(texts[4], "")

    def test_five_or_more_atoms_show_nothing_and_ask_nothing(self):
        texts, requests, _ = self._run(True, [(0, _NONE), (1, _SHIFT), (2, _SHIFT), (4, _SHIFT), (5, _SHIFT)])
        self.assertEqual(texts[-1], "")
        self.assertEqual(len(requests), 3)

    def test_an_error_is_shown_in_red(self):
        texts, _, colors = self._run(True, [(3, _NONE), (4, _SHIFT)])
        self.assertEqual((texts[-1], colors[-1]), ("求められません", "#b42318"))
        self.assertEqual(colors[0], "#222")

    def test_the_builder_select_tool_shows_the_values_too(self):
        texts, requests, _ = self._run(False, [(0, _NONE), (1, _SHIFT), (2, _SHIFT)])
        self.assertEqual(texts, ["元素: H\u3000ラベル: 1", "H(1)-O(2): 結合長 0.960 Å",
                                 "H(1)-O(2)-H(3): 結合角 104.50°"])
        self.assertEqual([r[1] for r in requests], [[0, 1], [0, 1, 2]])

    def test_the_builder_select_tool_without_shift_starts_a_new_selection(self):
        texts, requests, _ = self._run(False, [(0, _NONE), (1, _SHIFT), (2, _NONE)])
        self.assertEqual(texts[-1], "元素: H\u3000ラベル: 3")
        self.assertEqual(len(requests), 1)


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
