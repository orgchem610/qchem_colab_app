"""
builder_backend.measure
-----------------------
結合長・結合角・二面角の測定と、数値を指定した調整。

選び方: 最初に選ぶのは原子のグループ(1個以上)、2番目からは原子を1個ずつ(others)。
- グループの基準の原子は、2番目の原子と直接結合している原子。グループが2個以上の原子の場合、その結合は
  ちょうど1本でなければならない。結合がない別の分子のグループは、2番目の原子に最も近い原子を基準にする。
- 3番目・4番目の原子は、結合していなくてもよい(結合角・二面角を、結合していない原子との間でも調整できる)。
調整では、グループの側を動かす(結合長は平行移動、結合角・二面角は回転)。
"""

import math
from dataclasses import replace

import numpy as np

from qchem_colab_app.builder_backend import editing

_KINDS = (None, "length", "angle", "dihedral")


def _adjacency(mol):
    found = [set() for _ in mol.symbols]
    for i, j, _ in mol.bonds:
        found[i].add(j)
        found[j].add(i)
    return found


def _reach(adjacency, starts, blocked=(), cut=()):
    """starts から結合をたどって到達できる原子。blocked の原子と cut の結合は通らない。"""
    seen, queue = set(starts), list(starts)
    while queue:
        here = queue.pop()
        for near in adjacency[here]:
            if near not in seen and near not in blocked and {here, near} != set(cut):
                seen.add(near)
                queue.append(near)
    return seen


def resolve(mol, group, others):
    """選び方を検査して、グループの基準の原子を返す(others が空なら None)。"""
    for index in (*group, *others):
        editing.checked_atom_index(mol, index)
    if not group or len(others) > 3 or len(set(others)) != len(others) or set(group) & set(others):
        raise ValueError("原子は、重複せずに4個(グループと原子3個)まで選べます。")
    if not others:
        return None
    adjacency = _adjacency(mol)
    second = others[0]
    direct = [g for g in group if second in adjacency[g]]
    if len(group) == 1:
        reference = group[0]
    elif len(direct) == 1:
        reference = direct[0]
    elif not direct and second not in _reach(adjacency, group):
        reference = min(group, key=lambda g: math.dist(mol.coords[g], mol.coords[second]))
    else:
        raise ValueError("2番目の原子は、グループと1本の結合でつながる原子を選んでください。")
    return reference


def _angle(a, b):
    return math.degrees(math.atan2(np.linalg.norm(np.cross(a, b)), float(np.dot(a, b))))


def _dihedral(p1, p2, p3, p4):
    b1, b2, b3 = p2 - p1, p3 - p2, p4 - p3
    n1, n2 = np.cross(b1, b2), np.cross(b2, b3)
    if np.linalg.norm(n1) < 1e-6 or np.linalg.norm(n2) < 1e-6:
        raise ValueError("3個の原子が一直線上にあるため、二面角が定まりません。")
    return math.degrees(math.atan2(float(np.dot(np.cross(n1, n2), b2 / np.linalg.norm(b2))),
                                   float(np.dot(n1, n2))))


def _value(coords, reference, others):
    points = [coords[reference]] + [coords[i] for i in others]
    if len(others) == 1:
        return float(np.linalg.norm(points[0] - points[1]))
    if len(others) == 2:
        arms = (points[0] - points[1], points[2] - points[1])
        if min(np.linalg.norm(arm) for arm in arms) < 1e-6:
            raise ValueError("原子の位置が重なっているため、結合角が定まりません。")
        return _angle(*arms)
    return _dihedral(*points)


def measure(mol, group, others):
    """(種類, 値) を返す。種類は "length"[Å]・"angle"・"dihedral"[°]。原子が足りなければ (None, None)。"""
    reference = resolve(mol, group, others)
    if reference is None:
        return None, None
    return _KINDS[len(others)], _value(np.array(mol.coords), reference, others)


def _moving(mol, group, reference, others):
    """調整で動かす原子。グループと、グループの側につながる原子(置換基など)。"""
    adjacency = _adjacency(mol)
    second = others[0]
    if len(others) < 3:
        side = _reach(adjacency, group, blocked={second})
        ring = side & set(others) or any(second in adjacency[a] for a in side - {reference})
    else:   # 二面角は、2番目と3番目の結合の、2番目の側をまとめて回す
        side = _reach(adjacency, [second], cut=(second, others[1]))
        side |= _reach(adjacency, group, blocked={second, others[1]})
        ring = others[1] in side or others[2] in side
        side -= {second}
    if not ring:
        return side | set(group)
    # 環になっている場合は、グループと、グループだけにつながる部分を動かす
    moving = set(group)
    for start in set().union(*(adjacency[g] for g in group)) - moving:
        branch = _reach(adjacency, [start], blocked=set(group))
        if not branch & set(others):
            moving |= branch
    return moving


def _rotate(coords, moving, origin, axis, degrees):
    x, y, z = axis / np.linalg.norm(axis)
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    cross = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    matrix = c * np.eye(3) + s * cross + (1 - c) * np.outer((x, y, z), (x, y, z))
    result = coords.copy()
    result[moving] = (coords[moving] - origin) @ matrix.T + origin
    return result


def set_value(mol, group, others, value):
    """結合長・結合角・二面角が value になるように、グループの側を動かした分子を返す。"""
    reference = resolve(mol, group, others)
    value = float(value)
    if reference is None or not math.isfinite(value):
        raise ValueError("原子を2個以上選び、数値を指定してください。")
    moving = sorted(_moving(mol, group, reference, others))
    coords = np.array(mol.coords)
    second = coords[others[0]]
    arm = coords[reference] - second
    current = _value(coords, reference, others)
    if len(others) == 1:
        if not 0.3 <= value <= 50:
            raise ValueError("結合長は、0.3〜50 Åで指定してください。")
        direction = arm / current if current > 1e-6 else np.array([1.0, 0.0, 0.0])
        coords[moving] += direction * (value - current)
    elif len(others) == 2:
        if not 0 <= value <= 180:
            raise ValueError("結合角は、0〜180°で指定してください。")
        axis = np.cross(coords[others[1]] - second, arm)
        if np.linalg.norm(axis) < 1e-6:   # 一直線の場合は、垂直な軸のまわりに回す
            axis = np.cross(arm, [0.0, 0.0, 1.0] if abs(arm[2]) < 0.9 * np.linalg.norm(arm) else [0.0, 1.0, 0.0])
        coords = _rotate(coords, moving, second, axis, value - current)
    else:
        axis = coords[others[1]] - second
        turned = _rotate(coords, moving, second, axis, value - current)
        if abs((_value(turned, reference, others) - value + 180) % 360 - 180) > 1e-3:
            turned = _rotate(coords, moving, second, axis, current - value)
        coords = turned
    return replace(mol, coords=tuple(tuple(float(v) for v in row) for row in coords))
