"""
builder_backend.cleanup
-----------------------
結合方向の整理。原子と結合次数を変えずに、結合長・結合角・平面性・原子の重なりを整える。

原子間距離の拘束(1-2: 結合長、1-3: 結合角、1-4: 二重結合・芳香環の平面性とねじれ形)、sp2中心の平面性、
近すぎる原子の反発だけを使う簡易な力場で、座標を最小化する。画面上の形を整えるためのもので、
分子力学や量子化学計算の構造最適化の代わりではない。
"""

import math
from dataclasses import replace

import networkx as nx
import numpy as np
from scipy.optimize import minimize

from qchem_colab_app.builder_backend import hydrogens
from qchem_colab_app.builder_backend.molecule import bond_length
from qchem_colab_app.common_backend import elements

_ORDER_FACTOR = {1: 1.0, 2: 0.87, 3: 0.785}   # 単結合に対する結合長の比
_AROMATIC_FACTOR = 0.915                      # C-Cで1.39 Å
_TETRAHEDRAL = 109.47


def _aromatic_rings(mol, graph, rings):
    doubles = {i for i, j, o in mol.bonds if o == 2} | {j for i, j, o in mol.bonds if o == 2}
    found = []
    for ring in rings:
        inside = sum(1 for i, j, o in mol.bonds if o == 2 and i in ring and j in ring)
        donors = [a for a in ring if a not in doubles and mol.symbols[a] in ("N", "O", "S", "C")
                  and (mol.symbols[a] != "C" or mol.formal_charges[a] < 0)]
        if (len(ring) == 6 and all(a in doubles for a in ring)) or (len(ring) == 5 and inside == 2 and donors):
            found.append(ring)
    return found


def _ideal_angle(mol, graph, atom, aromatic_atoms):
    """原子を中心とする結合角の目安[°]。配位数が5以上の原子などは None。"""
    degree = graph.degree[atom]
    if degree < 2 or degree > 4:
        return None
    orders = [graph[atom][n]["order"] for n in graph[atom]]
    if 3 in orders or orders.count(2) == 2:
        if degree == 2:
            return 180.0
    if degree == 4:
        return _TETRAHEDRAL
    if 2 in orders or atom in aromatic_atoms:
        return 120.0
    symbol, charge = mol.symbols[atom], mol.formal_charges[atom]
    lone = max(0, (hydrogens._outer_electrons(symbol) - charge - sum(orders)) // 2)
    steric = degree + lone
    if symbol == "N" and steric == 4 and any(
            o == 2 for n in graph[atom] for o in (graph[n][m]["order"] for m in graph[n])):
        return 120.0   # アミドなど、共役するNは平面に近い
    return {2: 180.0, 3: 120.0}.get(steric, _TETRAHEDRAL)


def _third_side(a, b, degrees):
    return math.sqrt(a * a + b * b - 2 * a * b * math.cos(math.radians(degrees)))


def _end_distance(a, b, c, first, second, dihedral):
    """結合長 a-b-c、結合角 first・second、二面角 dihedral の4原子の、両端の距離。"""
    t1, t2, phi = (math.radians(v) for v in (first, second, dihedral))
    head = (a * math.cos(t1), a * math.sin(t1), 0.0)
    tail = (b - c * math.cos(t2), c * math.sin(t2) * math.cos(phi), c * math.sin(t2) * math.sin(phi))
    return math.dist(head, tail)


def _current_dihedral(x, i, j, k, m):
    b1, b2, b3 = x[j] - x[i], x[k] - x[j], x[m] - x[k]
    n1, n2 = np.cross(b1, b2), np.cross(b2, b3)
    return math.degrees(math.atan2(float(np.dot(np.cross(n1, n2), b2 / (np.linalg.norm(b2) or 1.0))),
                                   float(np.dot(n1, n2))))


def _terms(mol, x):
    """(距離の拘束, 反発, 平面性の拘束) を作る。"""
    graph = nx.Graph()
    graph.add_nodes_from(range(len(mol.symbols)))
    graph.add_edges_from((i, j, {"order": o}) for i, j, o in mol.bonds)
    rings = [set(r) for r in nx.minimum_cycle_basis(graph) if len(r) <= 6]
    aromatic = _aromatic_rings(mol, graph, rings)
    aromatic_atoms = set().union(*aromatic)

    length = {}
    for i, j, order in mol.bonds:
        in_aromatic = any(i in r and j in r for r in aromatic)
        factor = _AROMATIC_FACTOR if in_aromatic else _ORDER_FACTOR[order]
        length[(i, j)] = length[(j, i)] = bond_length(mol.symbols[i], mol.symbols[j]) * factor
    restraints = {(i, j): (length[(i, j)], 300.0) for i, j, _ in mol.bonds}
    angle = [_ideal_angle(mol, graph, a, aromatic_atoms) for a in graph]

    def set_pair(i, j, distance, weight):
        key = (min(i, j), max(i, j))
        if i != j and not graph.has_edge(i, j) and key not in restraints:
            restraints[key] = (distance, weight)

    planes = []
    for center in graph:
        near = sorted(graph[center])
        for n, i in enumerate(near):
            for j in near[n + 1:]:
                theta = angle[center]
                if theta is None or graph.has_edge(i, j):
                    continue
                shared = [r for r in rings if center in r and (i in r and j in r)]
                if shared:
                    ring = min(shared, key=len)
                    flat = ring in aromatic
                    theta = {4: 88.0, 5: 108.0 if flat else 105.0, 6: 120.0 if flat else theta}.get(len(ring), theta)
                elif theta == 120.0:
                    mine = [r for r in rings if center in r]
                    if len(mine) == 1:   # 環の外側の角は、残りを2等分する
                        theta = (360 - (180 - 360 / len(mine[0]))) / 2
                set_pair(i, j, _third_side(length[(center, i)], length[(center, j)], theta), 80.0)
        if len(near) == 3 and angle[center] == 120.0:
            planes.append((center, *near))

    for j, k, order in mol.bonds:
        flat_ring = [r for r in aromatic if j in r and k in r]
        single = order == 1 and not flat_ring
        if order == 3 or angle[j] is None or angle[k] is None or 180.0 in (angle[j], angle[k]):
            continue
        if single and (any(j in r and k in r for r in rings)
                       or not angle[j] == angle[k] == _TETRAHEDRAL):
            continue
        for i in graph[j]:
            for m in graph[k]:
                if i in (k, m) or m == j:
                    continue
                now = _current_dihedral(x, i, j, k, m)
                if single:                        # ねじれ形
                    target, weight = min((60.0, 180.0, -60.0),
                                         key=lambda t: abs((now - t + 180) % 360 - 180)), 2.0
                else:                             # 二重結合・芳香環は平面
                    if flat_ring:   # 環の中どうし・外どうしはシス、環の中と外はトランス
                        target = 0.0 if (i in flat_ring[0]) == (m in flat_ring[0]) else 180.0
                    else:
                        target = 0.0 if abs(now) < 90 else 180.0
                    weight = 30.0
                    planes.append((j, i, k, m))   # 4原子が同じ平面に乗るようにする
                set_pair(i, m, _end_distance(length[(i, j)], length[(j, k)], length[(k, m)],
                                             angle[j], angle[k], target), weight)

    contacts = []
    radius = [elements.COVALENT_RADII[s] for s in mol.symbols]
    near3 = dict(nx.all_pairs_shortest_path_length(graph, cutoff=3))
    for i in graph:
        for j in range(i + 1, len(mol.symbols)):
            steps = near3[i].get(j)
            if (i, j) not in restraints and (steps is None or steps == 3):
                contacts.append((i, j, radius[i] + radius[j] + (0.6 if steps == 3 else 1.2)))
    return restraints, contacts, planes


def clean(mol):
    """原子・結合次数はそのままで、座標を整えた分子を返す。"""
    if len(mol.symbols) < 2:
        return mol
    original = np.array(mol.coords)
    # 一直線・平面などの対称な形から抜け出せるように、わずかにずらして始める(結果は毎回同じ)
    start = original + np.random.default_rng(0).normal(0.0, 0.05, original.shape)
    restraints, contacts, planes = _terms(mol, start)
    pairs = np.array(list(restraints), dtype=int).reshape(-1, 2)
    target = np.array([v[0] for v in restraints.values()])
    weight = np.array([v[1] for v in restraints.values()])
    close = np.array([(i, j) for i, j, _ in contacts], dtype=int).reshape(-1, 2)
    limit = np.array([r for _, _, r in contacts])
    plane = np.array(planes, dtype=int).reshape(-1, 4)

    def energy(flat):
        x = flat.reshape(-1, 3)
        gradient = np.zeros_like(x)
        total = 0.0
        for index, goal, k, only_close in ((pairs, target, weight, False), (close, limit, 10.0, True)):
            delta = x[index[:, 0]] - x[index[:, 1]]
            distance = np.maximum(np.linalg.norm(delta, axis=1), 1e-6)
            error = distance - goal
            if only_close:
                error = np.minimum(error, 0.0)
            total += float(np.sum(k * error ** 2))
            force = (2 * k * error / distance)[:, None] * delta
            np.add.at(gradient, index[:, 0], force)
            np.add.at(gradient, index[:, 1], -force)
        c = x[plane[:, 0]]
        u, v, w = (x[plane[:, n]] - c for n in (1, 2, 3))
        # 中心原子が、3個の結合先の作る面からはみ出る量(体積)
        a, b = v - u, w - u
        normal = np.cross(a, b)
        volume = np.sum(-u * normal, axis=1)
        total += float(np.sum(5.0 * volume ** 2))
        dv = 10.0 * volume[:, None]
        d_v = np.cross(b, -u)
        d_w = np.cross(-u, a)
        d_u = -normal - d_v - d_w
        for column, derivative in ((1, d_u), (2, d_v), (3, d_w)):
            np.add.at(gradient, plane[:, column], dv * derivative)
            np.add.at(gradient, plane[:, 0], -dv * derivative)
        return total, gradient.ravel()

    found = minimize(energy, start.ravel(), jac=True, method="L-BFGS-B",
                     options={"maxiter": 5000, "ftol": 1e-12, "gtol": 1e-7}).x.reshape(-1, 3)
    # 見た目の向きが大きく変わらないように、元の座標に重ねる
    a, b = found - found.mean(axis=0), original - original.mean(axis=0)
    u, _, vt = np.linalg.svd(a.T @ b)
    u[:, -1] *= np.sign(np.linalg.det(u @ vt))
    aligned = a @ (u @ vt) + original.mean(axis=0)
    return replace(mol, coords=tuple(tuple(float(n) for n in row) for row in aligned))
