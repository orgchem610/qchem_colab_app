"""
builder_backend.session
-----------------------
ビルダーの編集中の状態(現在の分子と、戻る・進むの履歴)。

画面から届く操作は、{"op": 操作名, ...} の辞書で表し、apply() に渡す。
"autoHydrogen" が真の操作では、関係する原子の水素原子を自動で追加・削除する。
"""

from dataclasses import dataclass, replace
from typing import Callable

from qchem_colab_app.builder_backend import cleanup, editing, hydrogens, measure, molecule, rings


def _adjust(*keys, added=False, reposition=False):
    """水素原子を合わせる規則を作る。keys の項目が指す原子(added なら追加した原子も)を対象にする。

    reposition が True のときは、対象の原子の水素原子を置き直す。構造が変わらない操作では何もしない。
    """
    def rule(request, before, after):
        if after == before:
            return after
        targets = [request[key] for key in keys] + ([len(before.symbols)] if added else [])
        return hydrogens.adjust(after, targets, reposition=tuple(targets) if reposition else ())
    return rule


def _adjust_replaced(request, before, after):
    """元素の入替え。同じ元素を指定した場合も、水素原子の数を合わせる。"""
    reposition = () if after == before else (request["index"],)
    return hydrogens.adjust(after, [request["index"]], reposition=reposition)


def _delete_with_hydrogens(request, before, after):
    """削除。削除する原子に付いた水素原子の扱いがあるため、操作前の分子から作り直す。"""
    return hydrogens.delete(before, request["atoms"], request["bonds"])


@dataclass(frozen=True)
class _Operation:
    """画面から届く操作1種類の定義。操作を追加するときは、_OPERATIONS に1件足す。"""

    function: Callable             # 編集の関数(分子, 項目の値...)
    keys: tuple                    # 辞書から取り出して渡す項目
    hydrogens: Callable = None     # 水素原子の自動追加・削除の規則(request, before, after)
    takes_auto: bool = False       # 水素原子の自動調整の有無を、function の auto に渡すか


_OPERATIONS = {
    "add_atom": _Operation(editing.add_atom, ("element", "position"), _adjust(added=True)),
    "replace_element": _Operation(editing.replace_element, ("index", "element"), _adjust_replaced),
    "add_bonded_atom": _Operation(editing.add_bonded_atom, ("anchor", "element", "direction"),
                                  _adjust("anchor", added=True)),
    "add_atom_bonded_at": _Operation(editing.add_atom_bonded_at, ("anchor", "element", "position"),
                                     _adjust("anchor", added=True)),
    "add_bond": _Operation(editing.add_bond, ("first", "second"), _adjust("first", "second")),
    "set_bond": _Operation(editing.set_bond, ("first", "second", "order"), _adjust("first", "second")),
    "change_charge": _Operation(editing.change_charge, ("index", "delta"), _adjust("index", reposition=True)),
    "delete": _Operation(editing.delete, ("atoms", "bonds"), _delete_with_hydrogens),
    "translate": _Operation(editing.translate, ("atoms", "vector")),
    "swap_labels": _Operation(editing.swap_labels, ("first", "second")),
    "relabel": _Operation(editing.relabel, ("labels",)),
    "add_ring": _Operation(rings.add_ring, ("ring", "position", "axes")),
    "attach_ring": _Operation(rings.attach_ring, ("ring", "atom")),
    "fuse_ring": _Operation(rings.fuse_ring, ("ring", "bonds"), takes_auto=True),
    "set_geometry": _Operation(measure.set_value, ("group", "others", "value")),
    "cleanup": _Operation(cleanup.clean, ()),
}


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
            operation = _OPERATIONS[name]
            missing = [key for key in operation.keys if key not in request]
            if missing:
                raise ValueError(f"操作の指定が不足しています: {', '.join(missing)}")
            auto = bool(request.get("autoHydrogen"))
            options = {"auto": auto} if operation.takes_auto else {}
            result = operation.function(self.molecule, *[request[key] for key in operation.keys], **options)
            if auto and operation.hydrogens:
                result = operation.hydrogens(request, self.molecule, result)
            if stroke is not None and stroke == previous_stroke:
                self.molecule = result   # 同じスライダー操作は、「戻る」の1段階にまとめる
            else:
                self._commit(result)
            self._stroke = stroke
        else:
            raise ValueError(f"対応していない操作です: {name}")
