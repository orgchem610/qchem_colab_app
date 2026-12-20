"""
builder_backend.hydrogens
-------------------------
水素原子の自動追加・削除。

指定された原子について、結合している水素原子の数を、原子価(形式電荷を考慮)に合わせる。
数が変わる原子は、その原子の水素原子を、混成(直線・平面三角形・四面体)に合わせて置き直す。
原子価を定めていない元素(遷移金属)は、何も変えない。
"""

import math
from dataclasses import replace

from qchem_colab_app.builder_backend import editing, valence
from qchem_colab_app.builder_backend.molecule import bond_length
from qchem_colab_app.common_backend import elements

_TETRAHEDRAL = math.degrees(math.acos(-1 / 3))   # 109.47°
_NOBLE_GAS_NUMBERS = (54, 36, 18, 10, 2, 0)


def _add(a, b, scale=1.0):
    return tuple(x + y * scale for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(vector):
    """単位ベクトルにする。長さがほぼ0なら None。"""
    norm = math.hypot(*vector)
    return tuple(v / norm for v in vector) if norm > 1e-3 else None


def _perpendicular(axis, hint=None):
    """axis(単位ベクトル)に垂直な単位ベクトル。hint があれば、その向きの成分を使う。"""
    for candidate in (hint, (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)):
        if candidate is not None:
            rest = _unit(_add(candidate, axis, -sum(a * c for a, c in zip(axis, candidate))))
            if rest:
                return rest
    return (1.0, 0.0, 0.0)


def _outer_electrons(symbol):
    """典型元素の最外殻電子の数。"""
    number = elements.ATOMIC_NUMBERS[symbol]
    base = next(n for n in _NOBLE_GAS_NUMBERS if number > n)
    count = number - base
    return count - 10 if number > 18 and count > 12 else count


def _directions(existing, count, steric, reference):
    """水素原子を置く向き(単位ベクトル)を count 個返す。

    existing は、水素以外の結合先への単位ベクトル。steric は、結合先と非共有電子対の数の和。
    reference は、結合先が1個のときに、ねじれ形・同一平面の向きを決めるための、隣の原子の結合の向き。
    """
    if not existing:
        if steric >= 4:
            found = [_unit(v) for v in ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1))]
        elif steric == 3:
            found = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0) for a in (90, 210, 330)]
        else:
            found = [(1.0, 0.0, 0.0), (-1.0, 0.0, 0.0)]
    elif len(existing) == 1:
        axis = existing[0]
        if steric <= 2:
            found = [_add((0, 0, 0), axis, -1)]
        else:
            angle = math.radians(120 if steric == 3 else _TETRAHEDRAL)
            side = _perpendicular(axis, reference)
            other = _cross(axis, side)
            found = []
            for spin in ((180, 0) if steric == 3 else (180, 60, -60)):
                radial = _add(_add((0, 0, 0), side, math.cos(math.radians(spin))),
                              other, math.sin(math.radians(spin)))
                found.append(_add(_add((0, 0, 0), axis, math.cos(angle)), radial, math.sin(angle)))
    elif len(existing) == 2:
        first, second = existing
        away = _unit(_add((0, 0, 0), _add(first, second), -1)) or _perpendicular(first)
        normal = _unit(_cross(first, second)) or _unit(_cross(away, first))
        if steric >= 4:
            half = math.radians(_TETRAHEDRAL / 2)
            base = _add((0, 0, 0), away, math.cos(half))
            found = [_add(base, normal, math.sin(half)), _add(base, normal, -math.sin(half))]
        else:
            found = [away, normal, _add((0, 0, 0), normal, -1)]
    else:
        total = (0.0, 0.0, 0.0)
        for vector in existing:
            total = _add(total, vector)
        away = (_unit(_add((0, 0, 0), total, -1))
                or _unit(_cross(existing[0], existing[1])) or _perpendicular(existing[0]))
        found = [away, _add((0, 0, 0), away, -1)]
    while len(found) < count:   # 超原子価の原子など
        found.append(_perpendicular(found[-1], (0.3, 0.5, 0.8)))
    return found[:count]


def adjust(mol, atoms, reposition=()):
    """atoms の各原子の水素原子の数を原子価に合わせた、新しい分子を返す。

    reposition に含む原子は、数が変わらなくても水素原子を置き直す(元素や電荷を変えた原子)。
    """
    symbols, coords = list(mol.symbols), list(mol.coords)
    order = {(i, j): o for i, j, o in mol.bonds}
    links = [set() for _ in symbols]
    for i, j in order:
        links[i].add(j)
        links[j].add(i)
    removed = set()

    for i in dict.fromkeys(atoms):
        if i in removed:
            continue
        bonded = sorted(links[i] - removed)
        hydrogens = [j for j in bonded if symbols[j] == "H" and len(links[j]) == 1]
        others = [j for j in bonded if j not in hydrogens]
        bond_sum = sum(order[tuple(sorted((i, j)))] for j in others)
        charge = mol.formal_charges[i] if i < len(mol.formal_charges) else 0
        target = valence.target_valence(symbols[i], charge, bond_sum)
        if target is None:
            continue
        wanted = max(0, target - bond_sum)
        if wanted == len(hydrogens) and i not in reposition:
            continue
        # 余る水素原子は、今の操作で作った原子を残し、番号の大きいものから削除する
        surplus = sorted(hydrogens, key=lambda j: (j in atoms, -j))[:max(0, len(hydrogens) - wanted)]
        removed.update(surplus)
        hydrogens = [j for j in hydrogens if j not in removed]
        if not wanted:
            continue

        existing = [v for v in (_unit(_add(coords[j], coords[i], -1)) for j in others) if v]
        reference = None
        if len(others) == 1:
            beyond = [k for k in sorted(links[others[0]] - removed) if k != i]
            if beyond:
                reference = _add(coords[beyond[0]], coords[others[0]], -1)
        total = bond_sum + wanted
        lone_pairs = max(0, (_outer_electrons(symbols[i]) - charge - total) // 2)
        steric = len(others) + wanted + lone_pairs
        # もとの水素原子の向きを、できるだけ保つ
        old = [v for v in (_unit(_add(coords[j], coords[i], -1)) for j in hydrogens) if v]
        if not existing and old:
            second = _add((0, 0, 0), old[1], -1) if len(old) > 1 else None
            directions = [old[0]] + _directions([old[0]], wanted - 1, steric, second)
        else:
            if reference is None and old:
                reference = _add((0, 0, 0), old[0], -1)
            directions = _directions(existing, wanted, steric, reference)
        for k, direction in enumerate(directions):
            position = _add(coords[i], direction, bond_length(symbols[i], "H"))
            if k < len(hydrogens):
                coords[hydrogens[k]] = position
            else:
                new = len(symbols)
                symbols.append("H")
                coords.append(position)
                links.append({i})
                links[i].add(new)
                order[tuple(sorted((i, new)))] = 1

    changed = replace(mol, symbols=tuple(symbols), coords=tuple(coords),
                      bonds=tuple((i, j, o) for (i, j), o in order.items()))
    return editing.delete(changed, atoms=sorted(removed)) if removed else changed


def delete(mol, atoms=(), bonds=()):
    """原子と結合を削除し、水素原子を調整する。

    削除する原子だけに結合していた水素原子も削除する。水素以外の原子との結合を失った原子には、
    水素原子を追加する(水素原子を指定して削除した場合は、追加しない)。
    """
    selected = set(atoms)
    cut = {tuple(sorted(pair)) for pair in bonds}
    links = [set() for _ in mol.symbols]
    for i, j, _ in mol.bonds:
        links[i].add(j)
        links[j].add(i)
    orphans = {h for h, symbol in enumerate(mol.symbols)
               if symbol == "H" and links[h] and links[h] <= selected
               and all(mol.symbols[k] != "H" for k in links[h])}
    removed = selected | orphans

    affected = set()
    for i, j, _ in mol.bonds:
        heavy_pair = mol.symbols[i] != "H" and mol.symbols[j] != "H"
        if (i, j) in cut and heavy_pair:
            affected |= {i, j}
        for gone, kept in ((i, j), (j, i)):
            if gone in removed and mol.symbols[gone] != "H":
                affected.add(kept)

    result = editing.delete(mol, atoms=removed, bonds=bonds)
    new_index = {old: new for new, old in enumerate(
        k for k in range(len(mol.symbols)) if k not in removed)}
    return adjust(result, sorted(new_index[i] for i in affected - removed))
