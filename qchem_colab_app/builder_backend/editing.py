"""
builder_backend.editing
-----------------------
分子の編集操作。どの関数も、引数の Molecule を変更せず、新しい Molecule を返す。
指定に誤りがあれば、利用者にそのまま表示できる日本語メッセージの ValueError を送出する。
"""

import math
from dataclasses import replace

from qchem_colab_app.builder_backend.molecule import bond_length
from qchem_colab_app.common_backend import elements


def _element(symbol):
    if symbol not in elements.COVALENT_RADII:
        raise ValueError(f"対応していない元素記号です: {symbol}")
    return symbol


def checked_atom_index(mol, index):
    if not isinstance(index, int) or not 0 <= index < len(mol.symbols):
        raise ValueError(f"原子の番号が範囲外です: {index}")
    return index


def checked_vector(values):
    vector = tuple(float(v) for v in values)
    if len(vector) != 3 or not all(math.isfinite(v) for v in vector):
        raise ValueError("座標は、3個の有限の数値で指定してください。")
    return vector


def add_atom(mol, element, position):
    """原子を1個追加する(結合は作らない)。"""
    return replace(mol, symbols=mol.symbols + (_element(element),),
                   coords=mol.coords + (checked_vector(position),))


def replace_element(mol, index, element):
    """原子の元素を入れ替える。元素が変わる原子の形式電荷は、0にする。

    結合は変えない。結合が1本だけの原子は、結合の向きを保ったまま、新しい元素の組の結合長に合わせる
    (水素を炭素に置き換えたとき等に、結合が短いまま残らないようにする)。それ以外の座標は変えない。
    """
    symbols = list(mol.symbols)
    symbols[checked_atom_index(mol, index)] = _element(element)
    if symbols[index] == mol.symbols[index]:
        return mol
    formal = list(mol.formal_charges)
    charge, formal[index] = mol.charge - formal[index], 0
    coords = list(mol.coords)
    partners = [j if i == index else i for i, j, _ in mol.bonds if index in (i, j)]
    if len(partners) == 1:
        origin = coords[partners[0]]
        vector = [c - o for c, o in zip(coords[index], origin)]
        norm = math.hypot(*vector)
        if norm > 1e-6:
            length = bond_length(symbols[partners[0]], element)
            coords[index] = tuple(o + v / norm * length for o, v in zip(origin, vector))
    return replace(mol, symbols=tuple(symbols), coords=tuple(coords), charge=charge,
                   formal_charges=tuple(formal))


def set_bond(mol, first, second, order):
    """2原子の間の結合を、指定の次数にする(結合がなければ追加する)。"""
    i, j = sorted((checked_atom_index(mol, first), checked_atom_index(mol, second)))
    if order not in (1, 2, 3):
        raise ValueError(f"結合次数は1・2・3で指定してください: {order}")
    if i == j or (i, j, order) in mol.bonds:
        return mol
    bonds = tuple(bond for bond in mol.bonds if bond[:2] != (i, j))
    return replace(mol, bonds=bonds + ((i, j, order),))


def change_charge(mol, index, delta):
    """原子の形式電荷と、分子全体の電荷を、delta(+1か-1)だけ変える。"""
    checked_atom_index(mol, index)
    if delta not in (1, -1):
        raise ValueError(f"電荷の増減は+1か-1で指定してください: {delta}")
    formal = list(mol.formal_charges)
    formal[index] += delta
    if formal[index] > elements.ATOMIC_NUMBERS[mol.symbols[index]] or formal[index] < -4:
        raise ValueError("これ以上は、電荷を変えられません。")
    return replace(mol, charge=mol.charge + delta, formal_charges=tuple(formal))


def add_bond(mol, first, second):
    """2原子の間に単結合を追加する。すでに結合があれば、何も変えない。"""
    i, j = sorted((checked_atom_index(mol, first), checked_atom_index(mol, second)))
    if i == j or any(bond[:2] == (i, j) for bond in mol.bonds):
        return mol
    return replace(mol, bonds=mol.bonds + ((i, j, 1),))


def add_atom_bonded_at(mol, anchor, element, position):
    """指定の位置に原子を追加し、anchor の原子と結合させる。"""
    checked_atom_index(mol, anchor)
    added = add_atom(mol, element, position)
    return add_bond(added, anchor, len(mol.symbols))


def add_bonded_atom(mol, anchor, element, direction):
    """anchor の原子から direction の向きに、共有結合半径の和だけ離して原子を追加し、結合させる。"""
    origin = mol.coords[checked_atom_index(mol, anchor)]
    vector = checked_vector(direction)
    norm = math.hypot(*vector)
    if norm < 1e-6:
        raise ValueError("結合を伸ばす向きを決められません。")
    length = bond_length(mol.symbols[anchor], _element(element))
    position = [o + v / norm * length for o, v in zip(origin, vector)]
    return add_atom_bonded_at(mol, anchor, element, position)


def delete(mol, atoms=(), bonds=()):
    """原子と結合を削除する。削除する原子が持っていた結合も削除する。

    atoms は原子の番号、bonds は(原子番号, 原子番号)の組。
    """
    removed_atoms = {checked_atom_index(mol, i) for i in atoms}
    removed_bonds = {tuple(sorted((checked_atom_index(mol, i), checked_atom_index(mol, j)))) for i, j in bonds}
    kept = [i for i in range(len(mol.symbols)) if i not in removed_atoms]
    new_index = {old: new for new, old in enumerate(kept)}
    return replace(
        mol,
        symbols=tuple(mol.symbols[i] for i in kept),
        charge=mol.charge - sum(mol.formal_charges[i] for i in removed_atoms),
        formal_charges=tuple(mol.formal_charges[i] for i in kept),
        coords=tuple(mol.coords[i] for i in kept),
        bonds=tuple((new_index[i], new_index[j], order) for i, j, order in mol.bonds
                    if (i, j) not in removed_bonds and i in new_index and j in new_index),
    )


def swap_labels(mol, first, second):
    """2原子の番号(入力ファイルでの順番)を入れ替える。原子の位置と結合は変えない。"""
    i, j = checked_atom_index(mol, first), checked_atom_index(mol, second)
    order = list(range(len(mol.symbols)))
    order[i], order[j] = j, i
    return replace(
        mol,
        symbols=tuple(mol.symbols[k] for k in order),
        coords=tuple(mol.coords[k] for k in order),
        formal_charges=tuple(mol.formal_charges[k] for k in order),
        bonds=tuple(sorted((*sorted((order[a], order[b])), n) for a, b, n in mol.bonds)),
    )


def relabel(mol, labels):
    """全原子のラベル(入力ファイルでの順番。1始まり)を、一括で付け替える。

    labels[i] は、現在の i 番目(0始まり)の原子の、新しいラベル。1〜原子数の重複しない整数でなければならない。
    """
    count = len(mol.symbols)
    if (not isinstance(labels, (list, tuple)) or len(labels) != count
            or any(not isinstance(v, int) or isinstance(v, bool) for v in labels)
            or sorted(labels) != list(range(1, count + 1))):
        raise ValueError("ラベルは、1以上原子数以下の重複しない整数で指定してください。")
    new = [v - 1 for v in labels]          # 現在の番号 -> 新しい番号
    old = [0] * count                       # 新しい番号 -> 現在の番号
    for index, target in enumerate(new):
        old[target] = index
    return replace(
        mol,
        symbols=tuple(mol.symbols[k] for k in old),
        coords=tuple(mol.coords[k] for k in old),
        formal_charges=tuple(mol.formal_charges[k] for k in old),
        bonds=tuple(sorted((*sorted((new[a], new[b])), n) for a, b, n in mol.bonds)),
    )


def translate(mol, atoms, vector):
    """指定した原子を平行移動する。"""
    moved = {checked_atom_index(mol, i) for i in atoms}
    shift = checked_vector(vector)
    return replace(mol, coords=tuple(
        tuple(c + s for c, s in zip(position, shift)) if i in moved else position
        for i, position in enumerate(mol.coords)))
