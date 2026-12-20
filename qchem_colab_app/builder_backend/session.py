"""
builder_backend.session
-----------------------
ビルダーの編集中の状態(現在の分子と、戻る・進むの履歴)。

画面から届く操作は、{"op": 操作名, ...} の辞書で表し、apply() に渡す。
"autoHydrogen" が真の操作では、関係する原子の水素原子を自動で追加・削除する。
"""

from dataclasses import replace

from qchem_colab_app.builder_backend import cleanup, editing, hydrogens, measure, molecule, rings

# 操作名 -> (編集の関数, 辞書から取り出して渡す項目)
_OPERATIONS = {
    "add_atom": (editing.add_atom, ("element", "position")),
    "replace_element": (editing.replace_element, ("index", "element")),
    "add_bonded_atom": (editing.add_bonded_atom, ("anchor", "element", "direction")),
    "add_atom_bonded_at": (editing.add_atom_bonded_at, ("anchor", "element", "position")),
    "add_bond": (editing.add_bond, ("first", "second")),
    "set_bond": (editing.set_bond, ("first", "second", "order")),
    "change_charge": (editing.change_charge, ("index", "delta")),
    "delete": (editing.delete, ("atoms", "bonds")),
    "translate": (editing.translate, ("atoms", "vector")),
    "swap_labels": (editing.swap_labels, ("first", "second")),
    "relabel": (editing.relabel, ("labels",)),
    "add_ring": (rings.add_ring, ("ring", "position", "axes")),
    "attach_ring": (rings.attach_ring, ("ring", "atom")),
    "fuse_ring": (rings.fuse_ring, ("ring", "bonds")),
    "set_geometry": (measure.set_value, ("group", "others", "value")),
    "cleanup": (cleanup.clean, ()),
}


def _with_hydrogens(name, request, before, after):
    """操作の結果に、水素原子の自動追加・削除を反映する。"""
    added = len(before.symbols)   # 追加した原子の番号
    if name == "delete":
        return hydrogens.delete(before, request["atoms"], request["bonds"])
    if name == "replace_element":   # 同じ元素を指定した場合も、水素原子の数を合わせる
        return hydrogens.adjust(after, [request["index"]],
                                reposition=() if after == before else (request["index"],))
    if after == before:
        return after
    if name == "add_atom":
        return hydrogens.adjust(after, [added])
    if name in ("add_bonded_atom", "add_atom_bonded_at"):
        return hydrogens.adjust(after, [request["anchor"], added])
    if name in ("add_bond", "set_bond"):
        return hydrogens.adjust(after, [request["first"], request["second"]])
    if name == "change_charge":
        return hydrogens.adjust(after, [request["index"]], reposition=(request["index"],))
    return after


class BuilderSession:
    """現在の分子(molecule)と、戻る・進むの履歴を持つ。"""

    def __init__(self, bond_tolerance=0.4, history_limit=100):
        self.molecule = molecule.Molecule()
        self._bond_tolerance = bond_tolerance
        self._history_limit = history_limit
        self._undo = []
        self._redo = []
        self._stroke = None   # 続けて動かしている調整(スライダー)の識別子

    @property
    def can_undo(self):
        return bool(self._undo)

    @property
    def can_redo(self):
        return bool(self._redo)

    def _commit(self, new_molecule):
        if new_molecule == self.molecule:
            return
        self._undo = (self._undo + [self.molecule])[-self._history_limit:]
        self._redo = []
        self.molecule = new_molecule

    def load(self, symbols, coords, charge=0, multiplicity=1):
        """読み込んだ構造に置き換える(「戻る」で、置き換える前に戻せる)。"""
        self._commit(molecule.from_atoms(symbols, coords, charge, multiplicity, self._bond_tolerance))

    def set_charge_and_multiplicity(self, charge, multiplicity):
        """現在の分子の電荷・スピン多重度を書き換える(構造の変更ではないため、履歴には残さない)。"""
        self.molecule = replace(self.molecule, charge=int(charge), multiplicity=int(multiplicity))

    def measure(self, request):
        """選んだ原子の結合長・結合角・二面角を返す((種類, 値))。選び方の誤りは ValueError。"""
        return measure.measure(self.molecule, request.get("group") or [], request.get("others") or [])

    def undo(self):
        if self._undo:
            self._redo.append(self.molecule)
            self.molecule = self._undo.pop()

    def redo(self):
        if self._redo:
            self._undo.append(self.molecule)
            self.molecule = self._redo.pop()

    def apply(self, request):
        """画面から届いた操作を反映する。指定に誤りがあれば ValueError を送出し、状態は変えない。"""
        name = request.get("op") if isinstance(request, dict) else None
        stroke = request.get("stroke") if name == "set_geometry" else None
        previous_stroke, self._stroke = self._stroke, None
        if name == "undo":
            self.undo()
        elif name == "redo":
            self.redo()
        elif name in _OPERATIONS:
            function, keys = _OPERATIONS[name]
            missing = [key for key in keys if key not in request]
            if missing:
                raise ValueError(f"操作の指定が不足しています: {', '.join(missing)}")
            options = {"auto": bool(request.get("autoHydrogen"))} if name == "fuse_ring" else {}
            result = function(self.molecule, *[request[key] for key in keys], **options)
            if request.get("autoHydrogen"):
                result = _with_hydrogens(name, request, self.molecule, result)
            if stroke is not None and stroke == previous_stroke:
                self.molecule = result   # 同じスライダー操作は、「戻る」の1段階にまとめる
            else:
                self._commit(result)
            self._stroke = stroke
        else:
            raise ValueError(f"対応していない操作です: {name}")
