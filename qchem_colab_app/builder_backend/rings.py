"""
builder_backend.rings
---------------------
原子団(環)の追加。何もない場所への分子としての追加、水素原子との置き換え、結合を共有する縮環の3通り。
追加できない指定は、利用者にそのまま表示できる日本語メッセージの ValueError にする。
"""

import math
from dataclasses import replace

import networkx as nx
import numpy as np

from qchem_colab_app.builder_backend import editing, hydrogens, valence
from qchem_colab_app.builder_backend.molecule import Molecule, bond_length


def _polygon(size, length):
    radius = length / (2 * math.sin(math.pi / size))
    return np.array([[radius * math.cos(2 * math.pi * k / size),
                      radius * math.sin(2 * math.pi * k / size), 0.0] for k in range(size)])


def _rotation(axis, degrees):
    """axis まわりに degrees 回転する行列。"""
    x, y, z = axis / np.linalg.norm(axis)
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    cross = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return c * np.eye(3) + s * cross + (1 - c) * np.outer((x, y, z), (x, y, z))


def _rotation_between(source, target):
    """単位ベクトル source を target に重ねる回転行列。"""
    axis = np.cross(source, target)
    angle = math.degrees(math.atan2(np.linalg.norm(axis), float(source @ target)))
    if np.linalg.norm(axis) < 1e-8:
        axis = np.cross(source, [0.0, 0.0, 1.0] if abs(source[2]) < 0.9 else [0.0, 1.0, 0.0])
    return _rotation(axis, angle)


def _cyclobutane(length=1.55, pucker=0.13):
    radius = math.sqrt((length ** 2 - 4 * pucker ** 2) / 2)   # 折れ曲がった形(平面ではない)
    return np.array([[radius, 0, pucker], [0, radius, -pucker], [-radius, 0, pucker], [0, -radius, -pucker]])


def _cyclopentane(length=1.54, flap=25.0):
    ring = _polygon(5, length)   # 封筒形: 原子0だけを、原子1と4を結ぶ線のまわりに折り曲げる
    axis = ring[1] - ring[4]
    ring[0] = _rotation(axis, flap) @ (ring[0] - ring[1]) + ring[1]
    return ring


def _chair(length=1.53):
    radius = length * math.sqrt(8 / 9)
    return np.array([[radius * math.cos(math.pi * k / 3), radius * math.sin(math.pi * k / 3),
                      (-1) ** k * length / 6] for k in range(6)])


def _boat(length=1.53):
    side, height, tip = length * math.sqrt(2 / 3), length * math.sqrt(2) / 3, length * (1 / 2 + 1 / 3)
    half = length / 2
    return np.array([[-tip, 0, height], [-half, side, 0], [half, side, 0],
                     [tip, 0, height], [half, -side, 0], [-half, -side, 0]])


# 名前 -> (炭素原子の座標, 結合次数[k番目は原子kと原子k+1の結合])
RINGS = {
    "benzene": (_polygon(6, 1.39), (2, 1, 2, 1, 2, 1)),
    "cyclopropane": (_polygon(3, 1.51), (1, 1, 1)),
    "cyclobutane": (_cyclobutane(), (1, 1, 1, 1)),
    "cyclopentane": (_cyclopentane(), (1, 1, 1, 1, 1)),
    "chair": (_chair(), (1, 1, 1, 1, 1, 1)),
    "boat": (_boat(), (1, 1, 1, 1, 1, 1)),
}


def _template(name):
    if name not in RINGS:
        raise ValueError(f"対応していない原子団です: {name}")
    coords, orders = RINGS[name]
    return coords - coords.mean(axis=0), orders


def _as_tuples(array):
    return tuple(tuple(float(v) for v in row) for row in array)


def _merge(mol, fragment):
    """2つの分子を、1つの分子データにまとめる(fragment の原子は後ろに並ぶ)。"""
    offset = len(mol.symbols)
    return replace(
        mol, symbols=mol.symbols + fragment.symbols, coords=mol.coords + fragment.coords,
        bonds=mol.bonds + tuple((i + offset, j + offset, o) for i, j, o in fragment.bonds),
        formal_charges=mol.formal_charges + fragment.formal_charges)


def _complete_ring(name, rotation=None, center=(0.0, 0.0, 0.0)):
    """水素原子まで付いた環の分子を作る。"""
    coords, orders = _template(name)
    size = len(coords)
    if rotation is not None:
        coords = coords @ rotation.T
    carbons = Molecule(
        ("C",) * size, _as_tuples(coords + np.array(center)),
        tuple((min(k, (k + 1) % size), max(k, (k + 1) % size), orders[k]) for k in range(size)))
    return hydrogens.adjust(carbons, range(size))


def add_ring(mol, ring, position, axes):
    """何もない場所に、環の分子を追加する。axes(画面の右向き・上向き)に、環の面を合わせる。"""
    right = np.array(editing.checked_vector(axes[0]))
    up = np.array(editing.checked_vector(axes[1]))
    frame = np.column_stack([right, up, np.cross(right, up)])
    u, _, vt = np.linalg.svd(frame)
    return _merge(mol, _complete_ring(ring, u @ vt, editing.checked_vector(position)))


def _neighbors(mol, index):
    return [j if i == index else i for i, j, _ in mol.bonds if index in (i, j)]


def _clearance(points, others):
    if not len(points) or not len(others):
        return math.inf
    return float(np.min(np.linalg.norm(points[:, None, :] - others[None, :, :], axis=2)))


def attach_ring(mol, ring, atom):
    """水素原子 atom を、環に置き換える。"""
    editing.checked_atom_index(mol, atom)
    partners = _neighbors(mol, atom)
    if mol.symbols[atom] != "H" or len(partners) != 1:
        raise ValueError("原子団は、何もない場所・水素原子・結合に追加できます。")
    parent = partners[0]
    start = np.array(mol.coords[parent])
    direction = np.array(mol.coords[atom]) - start
    direction /= np.linalg.norm(direction) or 1.0

    fragment = _complete_ring(ring)
    size = len(RINGS[ring][0])
    coords = np.array(fragment.coords)
    outward = coords[0] - coords[:size].mean(axis=0)
    outward /= np.linalg.norm(outward)
    # 原子0の水素のうち、環の外側を向くもの(いす型ではエクアトリアル)を、結合に置き換える
    leaving = max((j for j in _neighbors(fragment, 0) if fragment.symbols[j] == "H"),
                  key=lambda j: float((coords[j] - coords[0]) @ outward))
    bond = coords[leaving] - coords[0]
    aligned = (coords - coords[0]) @ _rotation_between(bond / np.linalg.norm(bond), -direction).T
    origin = start + direction * bond_length(mol.symbols[parent], "C")

    others = np.array([p for k, p in enumerate(mol.coords) if k not in (atom, parent)])
    moving = [k for k in range(len(coords)) if k not in (0, leaving)]
    placed = max((aligned @ _rotation(direction, angle).T + origin for angle in range(0, 360, 15)),
                 key=lambda candidate: _clearance(candidate[moving], others))
    heavy = np.array([p for p, s in zip(mol.coords, mol.symbols) if s != "H"])
    if _clearance(placed[:size], heavy) < 0.8:
        raise ValueError("ほかの原子と重なるため、原子団を追加できません。")

    fragment = editing.delete(replace(fragment, coords=_as_tuples(placed)), atoms=[leaving])
    trimmed = editing.delete(mol, atoms=[atom])
    merged = _merge(trimmed, fragment)
    return editing.add_bond(merged, parent - (parent > atom), len(trimmed.symbols))


def _ordered_path(mol, bonds):
    """指定の結合が、1本につながった道(環ではない)であれば、原子を順に並べて返す。"""
    existing = {(i, j) for i, j, _ in mol.bonds}
    graph = nx.Graph()
    for first, second in bonds:
        pair = tuple(sorted((editing.checked_atom_index(mol, first), editing.checked_atom_index(mol, second))))
        if pair not in existing:
            raise ValueError("結合を指定してください。")
        graph.add_edge(*pair)
    ends = sorted(node for node, degree in graph.degree if degree == 1)
    if (not graph or len(ends) != 2 or not nx.is_connected(graph)
            or any(degree > 2 for _, degree in graph.degree)):
        raise ValueError("選んだ結合を、すべて共有する形では追加できません。")
    if any(mol.symbols[node] == "H" for node in graph):
        raise ValueError("水素原子との結合は、共有できません。")
    return nx.shortest_path(graph, ends[0], ends[1])


def _fit(source, target):
    """source の点群を target に最もよく重ねる回転行列と平行移動(鏡映は使わない)。"""
    a, b = source - source.mean(axis=0), target - target.mean(axis=0)
    u, _, vt = np.linalg.svd(a.T @ b)
    sign = np.sign(np.linalg.det(u @ vt))
    rotation = (u @ np.diag([1, 1, sign]) @ vt).T
    return rotation, target.mean(axis=0) - source.mean(axis=0) @ rotation.T


def _placements(template, shared):
    """環の原子の並びと座標の候補を作る。並びの先頭 len(shared) 個が、共有する原子に当たる。"""
    size, count = len(template), len(shared)
    for start in range(size):
        for step in (1, -1):
            order = [(start + step * m) % size for m in range(size)]
            if count > 2:
                rotation, shift = _fit(template[order[:count]], shared)
                yield order, template @ rotation.T + shift
                continue
            edge = template[order[1]] - template[order[0]]
            axis = shared[1] - shared[0]
            turn = _rotation_between(edge / np.linalg.norm(edge), axis / np.linalg.norm(axis))
            base = (template - template[order[0]]) @ turn.T
            for angle in range(0, 360, 5):   # 共有する結合のまわりの向き
                yield order, base @ _rotation(axis, angle).T + shared[0]


def fuse_ring(mol, ring, bonds, auto=False):
    """指定の結合(複数の場合は、つながった結合)を共有するように、環を追加する。

    共有する原子以外に、水素以外の原子の追加・削除が必要になる場合は、追加しない。
    auto が真なら、共有する原子の水素も、原子価に合わせて調整する。
    """
    template, orders = _template(ring)
    path = _ordered_path(mol, bonds)
    size, shared_count = len(template), len(path)
    impossible = ValueError("選んだ結合を共有する形では、原子団を追加できません。")
    if shared_count > size - 1:
        raise impossible
    shared = np.array([mol.coords[i] for i in path])
    edge = np.linalg.norm(template[1] - template[0])
    scale = float(np.mean(np.linalg.norm(np.diff(shared, axis=0), axis=1)) / edge)
    if not 0.8 <= scale <= 1.25:
        raise impossible

    heavy = np.array([p for k, p in enumerate(mol.coords) if mol.symbols[k] != "H" and k not in path])
    own = {j for i in path for j in _neighbors(mol, i) if mol.symbols[j] == "H"}
    rest = np.array([p for k, p in enumerate(mol.coords) if k not in path and k not in own])
    best = None
    for order, placed in _placements(template * scale, shared):
        rmsd = math.sqrt(float(np.mean(np.sum((placed[order[:shared_count]] - shared) ** 2, axis=1))))
        if rmsd > 0.35:
            continue
        new = placed[order[shared_count:]]
        # 重ならないこと、次に水素以外の原子から遠いことを優先する(芳香環の縮環は、同じ平面の反対側になる)
        spread = float(np.sum(np.linalg.norm(new[:, None, :] - heavy[None, :, :], axis=2))) if len(heavy) else 0.0
        score = (-round(rmsd, 1), round(_clearance(new, heavy), 1), spread, _clearance(new, rest))
        if best is None or score > best[0]:
            best = (score, new)
    if best is None or best[0][1] < 1.0:
        raise impossible

    for end in (path[0], path[-1]):   # 両端の原子は、結合が1本増える
        charge = mol.formal_charges[end]
        total = 1 + sum(o for i, j, o in mol.bonds
                        if end in (i, j) and mol.symbols[i] != "H" and mol.symbols[j] != "H")
        target = valence.target_valence(mol.symbols[end], charge, total)
        if target is not None and total > target:
            raise ValueError("原子価を超えるため、原子団を追加できません。")

    added = list(range(len(mol.symbols), len(mol.symbols) + size - shared_count))
    result = _merge(mol, Molecule(("C",) * len(added), _as_tuples(best[1])))
    chain = [path[-1], *added, path[0]]
    for first, second in zip(chain, chain[1:]):
        result = editing.add_bond(result, first, second)
    if 2 in orders:
        result = _alternate(result, chain)
    return hydrogens.adjust(result, (path + added) if auto else added)


def _alternate(mol, chain):
    """芳香環を縮環するときに、追加した結合へ二重結合を割り当てる(ケクレ構造)。"""
    def open_to_double(atom):
        mine = [(i, j, o) for i, j, o in mol.bonds if atom in (i, j)]
        heavy = sum(o for i, j, o in mine if mol.symbols[i] != "H" and mol.symbols[j] != "H")
        target = valence.target_valence(mol.symbols[atom], mol.formal_charges[atom], heavy + 1)
        return all(o == 1 for _, _, o in mine) and target is not None and heavy < target

    graph = nx.Graph((a, b) for a, b in zip(chain, chain[1:]) if open_to_double(a) and open_to_double(b))
    for first, second in nx.max_weight_matching(graph, maxcardinality=True):
        mol = editing.set_bond(mol, first, second, 2)
    return mol
