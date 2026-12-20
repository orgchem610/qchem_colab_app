"""
builder_backend.valence
-----------------------
原子価のデータと、読み込んだ構造の結合次数・形式電荷の推定。

- 電荷を持つ原子の原子価は、電子数が同じ中性の元素と同じとする(N+はC、O-はF、C+はBと同じ)。
- .xyz等には結合次数の情報がないため、原子間距離が単結合より短い原子対に、原子価の不足分を
  割り当てる(割り当て方は、最大重みマッチング)。画面の表示と水素原子の自動調整に使う推定であり、
  計算(座標・電荷・スピン多重度だけを使う)には影響しない。
"""

import math

import networkx as nx

from qchem_colab_app.common_backend import elements

# 中性の原子がとる原子価(小さい順)。遷移金属は定めない(水素原子の自動追加・削除の対象にしない)。
_VALENCES = {
    "H": (1,), "He": (0,), "Li": (1,), "Be": (2,), "B": (3,), "C": (4,), "N": (3,), "O": (2,),
    "F": (1,), "Ne": (0,), "Na": (1,), "Mg": (2,), "Al": (3,), "Si": (4,), "P": (3, 5),
    "S": (2, 4, 6), "Cl": (1, 3, 5, 7), "Ar": (0,), "K": (1,), "Ca": (2,), "Ga": (3,), "Ge": (4,),
    "As": (3, 5), "Se": (2, 4, 6), "Br": (1, 3, 5, 7), "Kr": (0,), "Rb": (1,), "Sr": (2,),
    "In": (3,), "Sn": (4,), "Sb": (3, 5), "Te": (2, 4, 6), "I": (1, 3, 5, 7), "Xe": (0, 2, 4, 6),
}
_SYMBOL_BY_NUMBER = {number: symbol for symbol, number in elements.ATOMIC_NUMBERS.items()}
_MULTIPLE_BOND_MARGIN = 0.07   # 共有結合半径の和より、この値[Å]以上短い原子対を、多重結合の候補にする
# 全体の電荷を原子に割り振るときの優先順(先頭ほど優先)
_ANION_ORDER = ("O", "S", "F", "Cl", "Br", "I", "N", "C")
_CATION_ORDER = ("Li", "Na", "K", "Rb", "Mg", "Ca", "Sr", "C")


def allowed_valences(symbol, charge=0):
    """元素と形式電荷から、とりうる原子価を返す。定めていない場合は空のタプル。"""
    if symbol not in _VALENCES:
        return ()
    if charge == 0:
        return _VALENCES[symbol]
    number = elements.ATOMIC_NUMBERS[symbol] - charge
    if number == 0:
        return (0,)
    return _VALENCES.get(_SYMBOL_BY_NUMBER.get(number), ())


def target_valence(symbol, charge, bond_sum):
    """結合次数の和が bond_sum の原子が、満たすべき原子価を返す。定めていない場合は None。"""
    valences = allowed_valences(symbol, charge)
    if not valences:
        return None
    return next((v for v in valences if v >= bond_sum), valences[-1])


def _neutral_target(symbol, degree, terminals):
    """結合している原子の数と、末端のO・Sの数から、中性の構造式で使う原子価を決める。"""
    valences = _VALENCES.get(symbol)
    if not valences:
        return degree
    if symbol == "N" and degree == 3 and terminals:     # ニトロ基・N-オキシドは N+ とする
        return 4
    if terminals and len(valences) > 1:                 # スルホン・リン酸など
        fitting = [v for v in valences if degree <= v <= degree + terminals]
        if fitting:
            return max(fitting)
    if (symbol == "P" and degree == 4) or (symbol == "S" and degree == 3):
        return degree                                   # ホスホニウム・スルホニウム
    return next((v for v in valences if v >= degree), degree)


def perceive_orders(symbols, coords, bonds, total_charge=0):
    """単結合だけの結合の一覧から、結合次数と各原子の形式電荷を推定する。

    戻り値は (結合次数を入れた結合のタプル, 形式電荷のタプル)。
    """
    count = len(symbols)
    neighbors = [[] for _ in range(count)]
    order, shortness = {}, {}
    for i, j, _ in bonds:
        neighbors[i].append(j)
        neighbors[j].append(i)
        order[(i, j)] = 1
        radii = elements.COVALENT_RADII[symbols[i]] + elements.COVALENT_RADII[symbols[j]]
        shortness[(i, j)] = radii - math.dist(coords[i], coords[j])

    def short(i, j):
        return shortness[tuple(sorted((i, j)))] >= _MULTIPLE_BOND_MARGIN

    terminals = [
        sum(1 for j in neighbors[i] if symbols[j] in ("O", "S") and len(neighbors[j]) == 1 and short(i, j))
        for i in range(count)]
    target = [_neutral_target(symbols[i], len(neighbors[i]), terminals[i]) for i in range(count)]
    missing = [target[i] - len(neighbors[i]) for i in range(count)]

    for _ in range(2):   # 1回目で二重結合、2回目で三重結合(と、隣り合う二重結合)を割り当てる
        graph = nx.Graph()
        for (i, j) in order:
            if missing[i] > 0 and missing[j] > 0 and short(i, j):
                weight = int(shortness[(i, j)] * 1000) + 1
                # N+に結合した末端のOは、ほかに割り当て先がない場合だけ二重結合にする
                if any(symbols[a] == "N" and terminals[a] and symbols[b] == "O" and len(neighbors[b]) == 1
                       for a, b in ((i, j), (j, i))):
                    weight = 1
                graph.add_edge(i, j, weight=weight)
        for i, j in nx.max_weight_matching(graph, maxcardinality=True):
            order[tuple(sorted((i, j)))] += 1
            missing[i] -= 1
            missing[j] -= 1

    bond_sum = [sum(order[tuple(sorted((i, j)))] for j in neighbors[i]) for i in range(count)]
    formal = [0] * count
    for i, symbol in enumerate(symbols):
        if (symbol == "N" and bond_sum[i] == 4) or (symbol == "O" and bond_sum[i] == 3):
            formal[i] = 1
        elif symbol == "B" and bond_sum[i] == 4:
            formal[i] = -1
        elif (symbol, bond_sum[i]) in (("P", 4), ("S", 3)) and not terminals[i]:
            formal[i] = 1
    for i, symbol in enumerate(symbols):
        if symbol == "O" and bond_sum[i] == 1 and formal[neighbors[i][0]] == 1:
            formal[i] = -1

    # 残った全体の電荷を、原子価が不足している原子に割り振る
    remaining = total_charge - sum(formal)
    priority = _ANION_ORDER if remaining < 0 else _CATION_ORDER
    for i in sorted(range(count), key=lambda i: priority.index(symbols[i])
                    if symbols[i] in priority else len(priority)):
        amount = min(abs(remaining), target[i] - bond_sum[i])
        if amount > 0 and formal[i] == 0:
            sign = 1 if remaining > 0 else -1
            formal[i] = sign * amount
            remaining -= sign * amount

    return tuple((i, j, order[(i, j)]) for i, j, _ in bonds), tuple(formal)
