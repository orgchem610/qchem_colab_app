"""
builder_backend.molecule
------------------------
ビルダーが編集する分子のデータと、結合の判定。

構造ファイル(.xyz等)には結合の情報がないため、読み込むときに、原子間距離と共有結合半径から
結合を判定する。編集を始めた後は、結合の一覧を分子のデータとして持ち、距離からは再判定しない
(離れた位置に追加した原子との結合など、利用者が指定した結合を保つため)。
"""

import math
from dataclasses import dataclass

from qchem_colab_app.common_backend import elements


@dataclass(frozen=True)
class Molecule:
    """分子(変更できないデータ。編集すると、新しい Molecule を作る)。

    symbols: 元素記号のタプル / coords: (x, y, z)[Å]のタプル
    bonds: (原子番号i, 原子番号j, 結合次数) のタプル(i < j。番号は0始まり)
    """
    symbols: tuple = ()
    coords: tuple = ()
    bonds: tuple = ()
    charge: int = 0
    multiplicity: int = 1


def bond_length(symbol_a, symbol_b):
    """2つの元素の共有結合半径の和[Å]。"""
    return elements.COVALENT_RADII[symbol_a] + elements.COVALENT_RADII[symbol_b]


def perceive_bonds(symbols, coords, tolerance):
    """原子間距離が「共有結合半径の和 + tolerance[Å]」以下の原子対を、単結合とする。"""
    return tuple(
        (i, j, 1)
        for i in range(len(symbols))
        for j in range(i + 1, len(symbols))
        if math.dist(coords[i], coords[j]) <= bond_length(symbols[i], symbols[j]) + tolerance
    )


def from_atoms(symbols, coords, charge=0, multiplicity=1, tolerance=0.4):
    """元素記号と座標から、結合を判定して Molecule を作る。"""
    coords = tuple(tuple(float(v) for v in position) for position in coords)
    return Molecule(tuple(symbols), coords, perceive_bonds(symbols, coords, tolerance),
                    int(charge), int(multiplicity))


def matching_multiplicity(symbols, charge, multiplicity):
    """電子数と矛盾しないスピン多重度を返す。

    指定の値が矛盾しなければ、そのまま返す。矛盾する場合は、電子数が偶数なら1、奇数なら2を返す。
    """
    electrons = sum(elements.ATOMIC_NUMBERS[s] for s in symbols) - charge
    unpaired = multiplicity - 1
    if 0 <= unpaired <= electrons and (electrons - unpaired) % 2 == 0:
        return multiplicity
    return 1 if electrons % 2 == 0 else 2
