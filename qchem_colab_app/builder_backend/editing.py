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


def _index(mol, index):
    if not isinstance(index, int) or not 0 <= index < len(mol.symbols):
        raise ValueError(f"原子の番号が範囲外です: {index}")
    return index


def _vector(values):
    vector = tuple(float(v) for v in values)
    if len(vector) != 3 or not all(math.isfinite(v) for v in vector):
        raise ValueError("座標は、3個の有限の数値で指定してください。")
    return vector


def add_atom(mol, element, position):
    """原子を1個追加する(結合は作らない)。"""
    return replace(mol, symbols=mol.symbols + (_element(element),),
                   coords=mol.coords + (_vector(position),))


def replace_element(mol, index, element):
    """原子の元素を入れ替える。座標と結合は変えない。"""
    symbols = list(mol.symbols)
    symbols[_index(mol, index)] = _element(element)
    return replace(mol, symbols=tuple(symbols))


def add_bond(mol, first, second):
    """2原子の間に単結合を追加する。すでに結合があれば、何も変えない。"""
    i, j = sorted((_index(mol, first), _index(mol, second)))
    if i == j or any(bond[:2] == (i, j) for bond in mol.bonds):
        return mol
    return replace(mol, bonds=mol.bonds + ((i, j, 1),))


def add_atom_bonded_at(mol, anchor, element, position):
    """指定の位置に原子を追加し、anchor の原子と結合させる。"""
    _index(mol, anchor)
    added = add_atom(mol, element, position)
    return add_bond(added, anchor, len(mol.symbols))


def add_bonded_atom(mol, anchor, element, direction):
    """anchor の原子から direction の向きに、共有結合半径の和だけ離して原子を追加し、結合させる。"""
    origin = mol.coords[_index(mol, anchor)]
    vector = _vector(direction)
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
    removed_atoms = {_index(mol, i) for i in atoms}
    removed_bonds = {tuple(sorted((_index(mol, i), _index(mol, j)))) for i, j in bonds}
    kept = [i for i in range(len(mol.symbols)) if i not in removed_atoms]
    new_index = {old: new for new, old in enumerate(kept)}
    return replace(
        mol,
        symbols=tuple(mol.symbols[i] for i in kept),
        coords=tuple(mol.coords[i] for i in kept),
        bonds=tuple((new_index[i], new_index[j], order) for i, j, order in mol.bonds
                    if (i, j) not in removed_bonds and i in new_index and j in new_index),
    )


def translate(mol, atoms, vector):
    """指定した原子を平行移動する。"""
    moved = {_index(mol, i) for i in atoms}
    shift = _vector(vector)
    return replace(mol, coords=tuple(
        tuple(c + s for c, s in zip(position, shift)) if i in moved else position
        for i, position in enumerate(mol.coords)))
