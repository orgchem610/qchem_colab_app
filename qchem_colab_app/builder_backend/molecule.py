"""
builder_backend.molecule
------------------------
ビルダーが編集する分子のデータと、結合の判定。

構造ファイル(.xyz等)には結合の情報がないため、読み込むときに、原子間距離と共有結合半径から
結合を判定し、結合次数と形式電荷は builder_backend.valence で推定する。編集を始めた後は、結合の一覧を分子のデータとして持ち、距離からは再判定しない
(離れた位置に追加した原子との結合など、利用者が指定した結合を保つため)。
"""

import math
from dataclasses import dataclass

from qchem_colab_app.builder_backend import valence
from qchem_colab_app.common_backend import elements


@dataclass(frozen=True)
class Molecule:
    """分子(変更できないデータ。編集すると、新しい Molecule を作る)。

    symbols: 元素記号のタプル / coords: (x, y, z)[Å]のタプル
    bonds: (原子番号i, 原子番号j, 結合次数) のタプル(i < j。番号は0始まり)
    charge: 分子全体の電荷 / formal_charges: 原子ごとの形式電荷(足りない分は0とする)
    """
    symbols: tuple = ()
    coords: tuple = ()
    bonds: tuple = ()
    charge: int = 0
    multiplicity: int = 1
    formal_charges: tuple = ()

    def __post_init__(self):
        missing = len(self.symbols) - len(self.formal_charges)
        if missing:
            object.__setattr__(self, "formal_charges", tuple(self.formal_charges) + (0,) * missing)


def bond_length(symbol_a, symbol_b):
    """2つの元素の標準の結合長[Å](共有結合半径の和)。

    H2だけは、和(0.62 Å)が実際の結合長と大きく違うため、実験値を使う。
    """
    if symbol_a == symbol_b == "H":
        return 0.74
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
    """元素記号と座標から、結合・結合次数・形式電荷を判定して Molecule を作る。"""
    coords = tuple(tuple(float(v) for v in position) for position in coords)
    bonds, formal = valence.perceive_orders(
        symbols, coords, perceive_bonds(symbols, coords, tolerance), int(charge))
    return Molecule(tuple(symbols), coords, bonds, int(charge), int(multiplicity), formal)


def matching_multiplicity(symbols, charge, multiplicity):
    """電子数と矛盾しないスピン多重度を返す。

    指定の値が矛盾しなければ、そのまま返す。矛盾する場合は、電子数が偶数なら1、奇数なら2を返す。
    """
    electrons = sum(elements.ATOMIC_NUMBERS[s] for s in symbols) - charge
    unpaired = multiplicity - 1
    if 0 <= unpaired <= electrons and (electrons - unpaired) % 2 == 0:
        return multiplicity
    return 1 if electrons % 2 == 0 else 2
