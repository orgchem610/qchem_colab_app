"""
qchem_colab_app.common_backend.geometry
---------------------------------------
座標から、結合距離・結合角・二面角を求める関数群。純粋なnumpyの計算で、画面にも計算エンジンにも依存しない。

引数の座標は、Å単位の(x, y, z)。戻り値の距離はÅ、角度は度(°)である。
画面(gui/builder_view.py の measure_selection_response)が、構造表示で選択された原子の並びから数値を求めるために使う。

選択した原子の並びと、求める量の対応(measure_selection):
    2原子 → 結合距離
    3原子 → 結合角(2番目の原子が頂点。1番目-2番目-3番目の角)
    4原子 → 二面角(1番目-2番目-3番目-4番目。符号つき。IUPACの規約)
    上記以外の個数 → 求めない(None)
"""

import math

import numpy as np

# これより短いベクトルは、方向を決められないため、角度を求めない(Å)
_MIN_LENGTH = 1e-8
# 3原子がほぼ一直線のとき、二面角の軸が決まらない。法線の大きさがこれ以下なら、求めない
_MIN_SIN = 1e-8

DISTANCE = "distance"
ANGLE = "angle"
DIHEDRAL = "dihedral"


def _vec(point):
    return np.asarray(point, dtype=float).reshape(3)


def bond_distance(p1, p2):
    """2点間の距離(Å)。"""
    return float(np.linalg.norm(_vec(p1) - _vec(p2)))


def bond_angle_deg(p1, p2, p3):
    """p2を頂点とする、p1-p2-p3の結合角(°。0〜180)。

    p1またはp3がp2と同じ位置にあるとき(方向を決められないとき)は、ValueErrorを送出する。
    """
    v1 = _vec(p1) - _vec(p2)
    v2 = _vec(p3) - _vec(p2)
    n1 = np.linalg.norm(v1)
    n2 = np.linalg.norm(v2)
    if n1 < _MIN_LENGTH or n2 < _MIN_LENGTH:
        raise ValueError("原子が同じ位置にあるため、結合角を求められません。")
    cos_value = float(np.dot(v1, v2) / (n1 * n2))
    return math.degrees(math.acos(max(-1.0, min(1.0, cos_value))))


def dihedral_deg(p1, p2, p3, p4):
    """p1-p2-p3-p4の二面角(°。-180〜+180)。

    符号はIUPACの規約で、p2→p3の方向に見て、手前のp1-p2の結合を、奥のp3-p4の結合に重ねるために、
    時計回りに回すときを正とする。p1-p2-p3またはp2-p3-p4が一直線上にあるときは、
    回転軸まわりの向きを決められないため、ValueErrorを送出する。
    """
    p1, p2, p3, p4 = _vec(p1), _vec(p2), _vec(p3), _vec(p4)
    b0 = p1 - p2
    b1 = p3 - p2
    b2 = p4 - p3
    axis_length = np.linalg.norm(b1)
    if axis_length < _MIN_LENGTH:
        raise ValueError("中央の2原子が同じ位置にあるため、二面角を求められません。")
    axis = b1 / axis_length
    v = b0 - np.dot(b0, axis) * axis   # b0の、軸に垂直な成分
    w = b2 - np.dot(b2, axis) * axis   # b2の、軸に垂直な成分
    if np.linalg.norm(v) < _MIN_SIN or np.linalg.norm(w) < _MIN_SIN:
        raise ValueError("3つの原子が一直線上にあるため、二面角を求められません。")
    x = float(np.dot(v, w))
    y = float(np.dot(np.cross(axis, v), w))
    return math.degrees(math.atan2(y, x))


def measure_selection(coords, indices):
    """選択された原子の番号の並び(選択した順)から、求める量とその値を返す。

    coords  : 全原子の座標(Å)
    indices : 選択された原子の番号(0始まり。選択した順)
    戻り値   : (種類, 値)。種類は DISTANCE・ANGLE・DIHEDRAL のどれか。2・3・4個以外の選択では None。
    原子の番号が範囲外、または重複しているときは、ValueError。
    求められないとき(原子が同じ位置・一直線上など)も、ValueError(利用者に表示できる日本語の説明つき)。
    """
    indices = [int(i) for i in indices]
    n_atoms = len(coords)
    if any(i < 0 or i >= n_atoms for i in indices):
        raise ValueError(f"原子の番号が範囲外です: {indices}")
    if len(set(indices)) != len(indices):
        raise ValueError(f"同じ原子が重複して選択されています: {indices}")
    points = [coords[i] for i in indices]
    if len(indices) == 2:
        return DISTANCE, bond_distance(*points)
    if len(indices) == 3:
        return ANGLE, bond_angle_deg(*points)
    if len(indices) == 4:
        return DIHEDRAL, dihedral_deg(*points)
    return None
