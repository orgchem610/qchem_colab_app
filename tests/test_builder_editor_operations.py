"""
tests/test_builder_editor_operations.py
---------------------------------------
gui/builder_editor.js の、編集の操作(ツール・クリック・ドラッグ・キー・入力欄)の単体テスト。
ブラウザ(DOM・3Dmol.js・Colabのコールバック)の代用品を node で動かし、
操作に対して Python 側へ送る内容と、画面の表示を確認する。node がない環境ではスキップする。
構造の変更そのものは Python 側(builder_backend)で行うため、ここでは確認しない。
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

_RUNNER = r"""
const fs = require('fs');
const input = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
class Node {
  constructor(tag) { this.tagName = (tag || '').toUpperCase(); this.children = []; this.parentNode = null;
    this.style = {}; this.listeners = {}; this.attrs = {}; this.value = ''; this.innerHTML = ''; this._text = '';
    this.clientWidth = 500; this.clientHeight = 400; }
  get textContent() { return this._text; }
  set textContent(v) { this._text = String(v); this.children = []; }
  detach(n) { if (n.parentNode) { n.parentNode.children = n.parentNode.children.filter(c => c !== n); } n.parentNode = this; }
  appendChild(n) { this.detach(n); this.children.push(n); return n; }
  insertBefore(n, ref) { this.detach(n); const i = ref ? this.children.indexOf(ref) : -1;
    if (i < 0) { this.children.push(n); } else { this.children.splice(i, 0, n); } return n; }
  get nextSibling() { if (!this.parentNode) { return null; } const c = this.parentNode.children;
    return c[c.indexOf(this) + 1] || null; }
  removeChild(n) { this.children = this.children.filter(c => c !== n); n.parentNode = null; }
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); }
  setAttribute(k, v) { this.attrs[k] = v; }
  focus() { this.fire('focus', {}); } select() {} setPointerCapture() {}
  getBoundingClientRect() { return {left: 0, top: 0}; }
  getContext() { return new Proxy({}, {get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; }}); }
  fire(t, e) { (this.listeners[t] || []).forEach(f => f(Object.assign({preventDefault() {}, pointerId: 1, button: 0, target: this}, e))); }
}
const root = new Node('div'), host = new Node('div');
root.appendChild(host);
global.document = {createElement: t => new Node(t), createTextNode: t => new Node('#text')};
global.window = {devicePixelRatio: 1, pageXOffset: 0, pageYOffset: 0, requestAnimationFrame: f => f(),
                 clearTimeout() {}, setTimeout() { return 0; }};
const state = {atoms: input.symbols.map((elem, i) => ({elem: elem, x: i, y: 0, z: 0, q: 0, r: 0.4})),
               bonds: input.bonds, canUndo: true, canRedo: true, error: '', measure: null};
const requests = [], view = [];
global.google = {colab: {kernel: {invokeFunction: (name, args) => {
  requests.push(args[0]);
  if (input.failCall) { return Promise.reject('kernel is busy'); }
  const next = Object.assign({}, state, {measure: {kind: 'length', value: 1.0}});
  return Promise.resolve({data: {'application/json': next}});
}}}};
window.google = global.google;
const canvas = {parentNode: host, getBoundingClientRect() { return {left: 0, top: 0}; }};
// 原子 i は、画面上の (100 + 80 i, 200) に並ぶ
const viewer = {getCanvas: () => canvas, removeAllModels() {}, addModel() { return {addAtoms() {}}; },
  removeAllShapes() {}, setStyle() {}, render() {}, addCylinder() {}, zoomTo() {},
  translate: () => view.push('pan'), zoom: () => view.push('zoom'), setView: () => view.push('rotate'),
  getView: () => [0, 0, 0, 0, 0, 0, 0, 1], modelToScreen: p => ({x: 100 + 80 * p.x, y: 200 - 80 * p.y})};
require('vm').runInThisContext(fs.readFileSync(process.argv[2], 'utf8') + '\nglobalThis.qchemBuilder = qchemBuilder;',
  {filename: process.argv[2]});
qchemBuilder(viewer, {readOnly: false, callback: 'cb', state: state, elements: ['H', 'C', 'N', 'O'],
  defaultElement: 'C', autoHydrogen: true, descriptions: {}, baseStyle: {},
  selectedStyle: {stick: {color: 'orange'}}});
function all(node, out) { out.push(node); node.children.forEach(c => all(c, out)); return out; }
const named = name => {
  const found = all(root, []).filter(n => n.attrs['data-name'] === name);
  if (!found.length) { throw new Error('no element: ' + name); }
  return found[found.length - 1];
};
const byClass = cls => all(root, []).find(n => n.className === cls);
const wait = () => new Promise(r => setTimeout(r, 2));
(async () => {
  for (const step of input.steps) {
    const [kind, a, b, c] = step;
    if (kind === 'press') { named(a).fire('click', {}); }
    else if (kind === 'set') { const n = named(a); n.value = b; n.fire(c, {}); }
    else if (kind === 'key') { root.fire('keydown', {key: a, target: host}); }
    else if (kind === 'wheel') { byClass('qchem-builder-overlay').fire('wheel', {deltaY: a}); }
    else {   // ドラッグまたはクリック: ['drag', [x, y], [x, y], keys]
      const o = byClass('qchem-builder-overlay');
      o.fire('pointerdown', Object.assign({clientX: a[0], clientY: a[1]}, c));
      o.fire('pointermove', Object.assign({clientX: b[0], clientY: b[1]}, c));
      o.fire('pointerup', Object.assign({clientX: b[0], clientY: b[1]}, c));
    }
    await wait();
  }
  console.log(JSON.stringify({requests: requests, view: view, status: byClass('qchem-builder-status').textContent}));
})();
"""


def atom(i):
    return [100 + 80 * i, 200]


EMPTY = [400, 50]
BOND01 = [140, 200]


def click(point, **keys):
    return ["drag", point, point, keys]


def drag(start, end, **keys):
    return ["drag", start, end, keys]


def tool(name, mode=None):
    """ツールを選ぶ。mode を指定すると、もう一度押してモードの一覧を開き、選ぶ。"""
    steps = [["press", name]]
    if mode:
        steps += [["press", name], ["press", f"{name}-{mode}"]]
    return steps


@unittest.skipUnless(shutil.which("node"), "node(JavaScriptの実行環境)がない")
class _Base(unittest.TestCase):
    def run_steps(self, steps, fail_call=False):
        from qchem_colab_app.gui import builder_view

        data = {"symbols": ["C", "C", "H"], "bonds": [[0, 1, 1]], "steps": steps, "failCall": fail_call}
        with tempfile.TemporaryDirectory() as tmp:
            runner, config = os.path.join(tmp, "run.js"), os.path.join(tmp, "input.json")
            with open(runner, "w", encoding="utf-8") as f:
                f.write(_RUNNER)
            with open(config, "w", encoding="utf-8") as f:
                json.dump(data, f)
            out = subprocess.run(["node", runner, builder_view._SCRIPT_PATH, config],
                                 capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def sent(self, steps):
        return self.run_steps(steps)["requests"]

    def operations(self, steps):
        return [r["op"] for r in self.sent(steps)]


class TestElementTool(_Base):
    def test_clicks_add_an_atom_or_replace_the_element(self):
        added, replaced = self.sent([click(EMPTY), click(atom(0))])
        self.assertEqual((added["op"], added["element"], added["autoHydrogen"]), ("add_atom", "C", True))
        self.assertEqual((replaced["op"], replaced["index"]), ("replace_element", 0))

    def test_drags_add_bonded_atoms_and_bonds(self):
        operations = self.operations([drag(atom(0), EMPTY), drag(atom(0), atom(2)), drag(EMPTY, atom(1))])
        self.assertEqual(operations, ["add_bonded_atom", "add_bond", "add_atom_bonded_at"])

    def test_element_is_chosen_from_the_periodic_table_or_the_keyboard(self):
        table = self.sent([["press", "element"], ["press", "element-N"], click(EMPTY)])
        key = self.sent([["key", "o"], click(EMPTY)])
        self.assertEqual((table[0]["element"], key[0]["element"]), ("N", "O"))


class TestSelectAndEraseTools(_Base):
    def test_delete_key_removes_the_selected_atoms(self):
        request = self.sent(tool("select") + [click(atom(0)), click(atom(1), shiftKey=True), ["key", "Delete"]])[-1]
        self.assertEqual((request["op"], request["atoms"]), ("delete", [0, 1]))

    def test_rectangle_selects_atoms_and_a_drag_of_a_selected_atom_translates_them(self):
        steps = tool("select", "rect") + [drag([60, 160], [220, 240]), drag(atom(0), [100, 300])]
        request = self.sent(steps)[-1]
        self.assertEqual((request["op"], request["atoms"]), ("translate", [0, 1]))

    def test_lasso_selects_the_enclosed_atom(self):
        loop = ["drag", [60, 160], [60, 161], {}]
        steps = tool("select", "lasso") + [loop, click(atom(2)), ["key", "Backspace"]]
        self.assertEqual(self.sent(steps)[-1]["atoms"], [2])

    def test_eraser_removes_a_clicked_atom_or_bond_without_adjusting_hydrogens(self):
        atom_request, bond_request = self.sent(tool("erase") + [click(atom(2)), click(BOND01)])
        self.assertEqual((atom_request["atoms"], bond_request["bonds"]), ([2], [[0, 1]]))
        self.assertFalse(atom_request["autoHydrogen"])

    def test_rectangle_eraser_removes_the_enclosed_atoms(self):
        request = self.sent(tool("erase", "rect") + [drag([200, 150], [320, 250])])[-1]
        self.assertEqual((request["op"], request["atoms"]), ("delete", [2]))


class TestBondChargeAndGroupTools(_Base):
    def test_bond_order_is_set_by_a_click_or_a_drag(self):
        clicked, dragged = self.sent(tool("bond", "double") + [click(BOND01), drag(atom(0), atom(2))])
        self.assertEqual((clicked["op"], clicked["order"], dragged["second"]), ("set_bond", 2, 2))

    def test_bond_delete_mode_removes_the_clicked_bond(self):
        request = self.sent(tool("bond", "delete") + [click(BOND01)])[-1]
        self.assertEqual((request["op"], request["bonds"]), ("delete", [[0, 1]]))

    def test_charge_is_raised_and_lowered(self):
        up = self.sent(tool("charge") + [click(atom(0))])[-1]
        down = self.sent(tool("charge", "minus") + [click(atom(0))])[-1]
        self.assertEqual((up["op"], up["delta"], down["delta"]), ("change_charge", 1, -1))

    def test_rings_are_added_attached_and_fused(self):
        steps = tool("group") + [click(EMPTY), click(atom(2)), click(BOND01), drag([140, 150], [140, 250])]
        self.assertEqual(self.operations(steps), ["add_ring", "attach_ring", "fuse_ring", "fuse_ring"])


class TestMeasureSwapAndToolbar(_Base):
    def test_measured_value_can_be_changed_from_the_number_field_and_the_slider(self):
        steps = tool("measure") + [click(atom(0)), click(atom(1)),
                                   ["set", "number-length", "1.5", "change"],
                                   ["set", "range-length", "1.6", "input"]]
        requests = self.sent(steps)
        self.assertEqual([(r["op"], r.get("value")) for r in requests],
                         [("measure", None), ("measure", None), ("set_geometry", 1.5), ("set_geometry", 1.6)])

    def test_two_atoms_swap_their_labels(self):
        request = self.sent(tool("swap", "exchange") + [click(atom(0)), click(atom(1))])[-1]
        self.assertEqual((request["op"], request["first"], request["second"]), ("swap_labels", 0, 1))

    def test_table_sends_the_new_labels_only_when_they_are_valid(self):
        duplicated = tool("swap", "batch") + [["set", "new-label-1", "2", "input"], ["press", "update-labels"]]
        self.assertEqual(self.sent(duplicated), [])
        valid = duplicated + [["set", "new-label-2", "1", "input"], ["press", "update-labels"]]
        self.assertEqual(self.sent(valid)[-1]["labels"], [2, 1, 3])

    def test_toolbar_buttons_send_their_operations(self):
        self.assertEqual(self.operations([["press", "cleanup"], ["press", "undo"], ["press", "redo"]]),
                         ["cleanup", "undo", "redo"])

    def test_view_is_rotated_moved_and_zoomed_without_sending_anything(self):
        result = self.run_steps([drag(EMPTY, [450, 90], altKey=True), drag(EMPTY, [450, 90], button=2),
                                 drag(EMPTY, [450, 90], shiftKey=True), ["wheel", -100]])
        self.assertEqual(result["requests"], [])
        self.assertEqual(result["view"], ["rotate", "pan", "pan", "zoom"])

    def test_failure_of_the_kernel_is_shown(self):
        result = self.run_steps([["press", "undo"]], fail_call=True)
        self.assertIn("操作を反映できませんでした", result["status"])


if __name__ == "__main__":
    unittest.main()
