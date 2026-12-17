"""
builder_backend.session
-----------------------
ビルダーの編集中の状態(現在の分子と、戻る・進むの履歴)。

画面から届く操作は、{"op": 操作名, ...} の辞書で表し、apply() に渡す。
"""

from dataclasses import replace

from qchem_colab_app.builder_backend import editing, molecule

# 操作名 -> (編集の関数, 辞書から取り出して渡す項目)
_OPERATIONS = {
    "add_atom": (editing.add_atom, ("element", "position")),
    "replace_element": (editing.replace_element, ("index", "element")),
    "add_bonded_atom": (editing.add_bonded_atom, ("anchor", "element", "direction")),
    "add_atom_bonded_at": (editing.add_atom_bonded_at, ("anchor", "element", "position")),
    "add_bond": (editing.add_bond, ("first", "second")),
    "delete": (editing.delete, ("atoms", "bonds")),
    "translate": (editing.translate, ("atoms", "vector")),
}


class BuilderSession:
    """現在の分子(molecule)と、戻る・進むの履歴を持つ。"""

    def __init__(self, bond_tolerance=0.4, history_limit=100):
        self.molecule = molecule.Molecule()
        self._bond_tolerance = bond_tolerance
        self._history_limit = history_limit
        self._undo = []
        self._redo = []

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
        if name == "undo":
            self.undo()
        elif name == "redo":
            self.redo()
        elif name in _OPERATIONS:
            function, keys = _OPERATIONS[name]
            missing = [key for key in keys if key not in request]
            if missing:
                raise ValueError(f"操作の指定が不足しています: {', '.join(missing)}")
            self._commit(function(self.molecule, *[request[key] for key in keys]))
        else:
            raise ValueError(f"対応していない操作です: {name}")
