"""
tests/test_geometry.py
----------------------
common_backend.geometry(結合距離・結合角・二面角)の単体テスト。
解析的に値が決まる配置(直角・正三角形・平面・交差配置など)で確認し、ASEが入っている環境では、
実物のASE(Atoms.get_distance / get_angle / get_dihedral)と、ランダムな配置で照合する
(ASEが入っていない環境では、その部分だけスキップ)。
"""

import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import real_molecules as rm  # noqa: E402
from qchem_colab_app.common_backend import geometry  # noqa: E402

SKIP_NO_ASE = "ASEがインストールされていないためスキップ"

# p1-p2-p3-p4。p2=原点、p3=(0,0,1)。p1=(1,0,0)。p4の向きで二面角が決まる
_AXIS = [[1.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 1.0]]


def _dihedral_with_p4(offset):
    p3 = np.array(_AXIS[2])
    return geometry.dihedral_deg(*_AXIS, p3 + np.array(offset))


class TestBondDistance(unittest.TestCase):
    def test_distance_of_a_3_4_5_triangle(self):
        self.assertAlmostEqual(geometry.bond_distance([0, 0, 0], [3, 4, 0]), 5.0)

    def test_distance_is_symmetric_and_zero_for_the_same_point(self):
        self.assertAlmostEqual(geometry.bond_distance([1, 2, 3], [4, 6, 3]), geometry.bond_distance([4, 6, 3], [1, 2, 3]))
        self.assertEqual(geometry.bond_distance([1, 2, 3], [1, 2, 3]), 0.0)


class TestBondAngle(unittest.TestCase):
    def test_right_angle_at_the_second_atom(self):
        self.assertAlmostEqual(geometry.bond_angle_deg([1, 0, 0], [0, 0, 0], [0, 1, 0]), 90.0)

    def test_the_second_atom_is_the_vertex(self):
        # 同じ3点でも、頂点が違えば、角が違う(正三角形でない二等辺三角形)
        p = [[0, 0, 0], [1, 0, 0], [0.5, math.sqrt(3) / 2, 0]]
        self.assertAlmostEqual(geometry.bond_angle_deg(p[0], p[1], p[2]), 60.0)
        self.assertAlmostEqual(geometry.bond_angle_deg(p[1], p[0], p[2]), 60.0)

    def test_straight_and_folded_back(self):
        self.assertAlmostEqual(geometry.bond_angle_deg([1, 0, 0], [0, 0, 0], [-2, 0, 0]), 180.0)
        self.assertAlmostEqual(geometry.bond_angle_deg([1, 0, 0], [0, 0, 0], [3, 0, 0]), 0.0)

    def test_water(self):
        coords = [[0.0, 0.0, 0.1173], [0.0, 0.7572, -0.4692], [0.0, -0.7572, -0.4692]]
        self.assertAlmostEqual(geometry.bond_angle_deg(coords[1], coords[0], coords[2]), 104.5, delta=0.1)

    def test_an_atom_at_the_vertex_raises(self):
        with self.assertRaises(ValueError):
            geometry.bond_angle_deg([0, 0, 0], [0, 0, 0], [1, 0, 0])


class TestDihedral(unittest.TestCase):
    def test_cis_is_zero_and_trans_is_180(self):
        self.assertAlmostEqual(_dihedral_with_p4([1, 0, 0]), 0.0)
        self.assertAlmostEqual(abs(_dihedral_with_p4([-1, 0, 0])), 180.0)

    def test_the_sign_follows_the_iupac_convention(self):
        # p2→p3の方向に見て、手前の結合(p1-p2)を、奥の結合(p3-p4)に、時計回りに回すと正
        self.assertAlmostEqual(_dihedral_with_p4([0, 1, 0]), 90.0)
        self.assertAlmostEqual(_dihedral_with_p4([0, -1, 0]), -90.0)

    def test_reversing_the_order_keeps_the_value(self):
        p = [[1, 0, 0], [0, 0, 0], [0, 0, 1], [0.3, 0.8, 1.2]]
        self.assertAlmostEqual(geometry.dihedral_deg(*p), geometry.dihedral_deg(*p[::-1]))

    def test_the_value_is_in_the_range_minus_180_to_180(self):
        rng = np.random.default_rng(0)
        for _ in range(200):
            value = geometry.dihedral_deg(*rng.normal(size=(4, 3)))
            self.assertTrue(-180.0 <= value <= 180.0)

    def test_collinear_atoms_raise(self):
        with self.assertRaises(ValueError):
            geometry.dihedral_deg([0, 0, 0], [0, 0, 1], [0, 0, 2], [1, 0, 3])
        with self.assertRaises(ValueError):
            geometry.dihedral_deg([0, 0, 0], [1, 0, 0], [1, 0, 0], [1, 1, 0])


class TestMeasureSelection(unittest.TestCase):
    COORDS = [[1.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 1.0], [5.0, 5.0, 5.0]]

    def test_the_kind_depends_on_the_number_of_atoms(self):
        self.assertEqual(geometry.measure_selection(self.COORDS, [0, 1])[0], geometry.DISTANCE)
        self.assertEqual(geometry.measure_selection(self.COORDS, [0, 1, 2])[0], geometry.ANGLE)
        self.assertEqual(geometry.measure_selection(self.COORDS, [0, 1, 2, 3])[0], geometry.DIHEDRAL)

    def test_values(self):
        self.assertAlmostEqual(geometry.measure_selection(self.COORDS, [0, 1])[1], 1.0)
        self.assertAlmostEqual(geometry.measure_selection(self.COORDS, [0, 1, 2])[1], 90.0)
        self.assertAlmostEqual(geometry.measure_selection(self.COORDS, [0, 1, 2, 3])[1], 90.0)

    def test_the_order_of_the_selection_is_used(self):
        # 3原子: 2番目が頂点。[1, 0, 2]なら、原子0が頂点
        self.assertAlmostEqual(geometry.measure_selection(self.COORDS, [1, 0, 2])[1],
                               geometry.bond_angle_deg(self.COORDS[1], self.COORDS[0], self.COORDS[2]))

    def test_no_measurement_for_zero_one_or_five_or_more_atoms(self):
        for indices in ([], [0], [0, 1, 2, 3, 4]):
            self.assertIsNone(geometry.measure_selection(self.COORDS, indices))

    def test_invalid_indices_raise(self):
        for indices in ([0, 5], [-1, 0], [1, 1]):
            with self.assertRaises(ValueError):
                geometry.measure_selection(self.COORDS, indices)

    def test_numpy_coordinates_and_numpy_indices_are_accepted(self):
        coords = np.array(self.COORDS)
        self.assertAlmostEqual(geometry.measure_selection(coords, np.array([0, 1]))[1], 1.0)


@unittest.skipUnless(rm.HAS_ASE, SKIP_NO_ASE)
class TestAgainstAse(unittest.TestCase):
    def test_random_geometries_agree_with_ase(self):
        from ase import Atoms
        rng = np.random.default_rng(1)
        for _ in range(300):
            p = rng.normal(size=(4, 3)) * 2
            atoms = Atoms("C4", positions=p)
            self.assertAlmostEqual(geometry.bond_distance(p[0], p[1]), atoms.get_distance(0, 1), places=9)
            self.assertAlmostEqual(geometry.bond_angle_deg(p[0], p[1], p[2]), atoms.get_angle(0, 1, 2), places=6)
            difference = (geometry.dihedral_deg(*p) - atoms.get_dihedral(0, 1, 2, 3) + 180.0) % 360.0 - 180.0
            self.assertAlmostEqual(difference, 0.0, places=6)    # ASEは0〜360°で返すため、360°の差を除いて比較


if __name__ == "__main__":
    unittest.main()
