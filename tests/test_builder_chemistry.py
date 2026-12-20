"""
tests/test_builder_chemistry.py
-------------------------------
構造ビルダーの化学的な扱い(builder_backend/valence.py・hydrogens.py)の単体テスト。
原子価、読み込み時の結合次数・形式電荷の推定、水素原子の自動追加・削除を確認する。
"""

import math
import os
import sys
import unittest
from collections import Counter

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from qchem_colab_app.builder_backend import molecule, session, valence  # noqa: E402


def _ring(n, radius):
    return [(radius * math.cos(2 * math.pi * k / n), radius * math.sin(2 * math.pi * k / n), 0.0)
            for k in range(n)]


def _tetrahedron(length):
    return [tuple(length / 3 ** 0.5 * v for v in p)
            for p in ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1))]


def _formula(mol):
    count = Counter(mol.symbols)
    return "".join(f"{s}{count[s]}" for s in sorted(count))


def _angles(mol, center):
    near = [b if a == center else a for a, b, _ in mol.bonds if center in (a, b)]
    found = []
    for x, first in enumerate(near):
        for second in near[x + 1:]:
            u, v = ([p - c for p, c in zip(mol.coords[k], mol.coords[center])] for k in (first, second))
            cosine = sum(a * b for a, b in zip(u, v)) / math.hypot(*u) / math.hypot(*v)
            found.append(round(math.degrees(math.acos(max(-1.0, min(1.0, cosine))))))
    return found


def _new(element):
    """水素原子の自動追加をオンにして、原子を1個置いた状態。"""
    s = session.BuilderSession()
    _apply(s, op="add_atom", element=element, position=[0, 0, 0])
    return s


def _apply(s, **request):
    request.setdefault("autoHydrogen", True)
    s.apply(request)
    return s.molecule


def _carbons(mol):
    return [i for i, symbol in enumerate(mol.symbols) if symbol == "C"]


class TestValence(unittest.TestCase):
    def test_charged_atoms_follow_the_isoelectronic_element(self):
        for symbol, charge, expected in (("C", 1, 3), ("C", -1, 3), ("N", 1, 4), ("O", -1, 1),
                                         ("O", 1, 3), ("B", -1, 4), ("H", 1, 0), ("Na", 1, 0)):
            self.assertEqual(valence.target_valence(symbol, charge, 0), expected, (symbol, charge))

    def test_transition_metals_have_no_valence(self):
        self.assertIsNone(valence.target_valence("Fe", 0, 0))


class TestPerception(unittest.TestCase):
    def _perceive(self, symbols, coords, charge=0):
        mol = molecule.from_atoms(symbols, coords, charge)
        orders = sorted(order for _, _, order in mol.bonds if order > 1)
        charges = sorted((s, q) for s, q in zip(mol.symbols, mol.formal_charges) if q)
        return orders, charges

    def test_benzene_and_acetylene(self):
        ring = _ring(6, 1.39) + _ring(6, 2.47)
        self.assertEqual(self._perceive(["C"] * 6 + ["H"] * 6, ring), ([2, 2, 2], []))
        line = [(0, 0, 0), (1.20, 0, 0), (-1.06, 0, 0), (2.26, 0, 0)]
        self.assertEqual(self._perceive(["C", "C", "H", "H"], line), ([3], []))

    def test_nitrate_and_sulfate(self):
        nitrate = [(0, 0, 0)] + _ring(3, 1.25)
        self.assertEqual(self._perceive(["N", "O", "O", "O"], nitrate, -1),
                         ([2], [("N", 1), ("O", -1), ("O", -1)]))
        sulfate = [(0, 0, 0)] + _tetrahedron(1.49)
        self.assertEqual(self._perceive(["S", "O", "O", "O", "O"], sulfate, -2),
                         ([2, 2], [("O", -1), ("O", -1)]))

    def test_ammonium_and_single_bonds(self):
        coords = [(0, 0, 0)] + _tetrahedron(1.02)
        self.assertEqual(self._perceive(["N"] + ["H"] * 4, coords, 1), ([], [("N", 1)]))
        self.assertEqual(self._perceive(["C"] + ["H"] * 4, coords), ([], []))


class TestAutoHydrogen(unittest.TestCase):
    def test_a_new_atom_gets_hydrogens_up_to_its_valence(self):
        for element, formula in (("C", "C1H4"), ("N", "H3N1"), ("O", "H2O1"), ("H", "H2"),
                                 ("B", "B1H3"), ("He", "He1"), ("Fe", "Fe1")):
            self.assertEqual(_formula(_new(element).molecule), formula)

    def test_it_is_off_unless_requested(self):
        s = session.BuilderSession()
        s.apply({"op": "add_atom", "element": "C", "position": [0, 0, 0]})
        self.assertEqual(_formula(s.molecule), "C1")

    def test_bond_order_changes_the_number_and_geometry_of_hydrogens(self):
        s = _new("C")
        _apply(s, op="add_bonded_atom", anchor=0, element="C", direction=[1, 0, 0])
        for order, formula, angle in ((2, "C2H4", 120), (3, "C2H2", 180), (1, "C2H6", 109)):
            first, second = _carbons(s.molecule)
            mol = _apply(s, op="set_bond", first=first, second=second, order=order)
            self.assertEqual(_formula(mol), formula)
            for carbon in _carbons(mol):
                self.assertTrue(all(abs(a - angle) <= 1 for a in _angles(mol, carbon)), _angles(mol, carbon))

    def test_charge_changes_the_number_of_hydrogens(self):
        for element, delta, formula in (("C", 1, "C1H3"), ("C", -1, "C1H3"), ("N", 1, "H4N1"),
                                        ("O", -1, "H1O1")):
            mol = _apply(_new(element), op="change_charge", index=0, delta=delta)
            self.assertEqual((_formula(mol), mol.charge, mol.formal_charges[0]), (formula, delta, delta))

    def test_replacing_a_hydrogen_extends_the_bond_and_adds_hydrogens(self):
        mol = _apply(_new("C"), op="replace_element", index=1, element="C")
        first, second = _carbons(mol)
        self.assertEqual(_formula(mol), "C2H6")
        self.assertAlmostEqual(math.dist(mol.coords[first], mol.coords[second]), 1.52)

    def test_delete_fills_the_neighbor_and_removes_orphaned_hydrogens(self):
        s = _new("C")
        _apply(s, op="replace_element", index=1, element="C")
        mol = _apply(s, op="delete", atoms=[_carbons(s.molecule)[1]], bonds=[])
        self.assertEqual(_formula(mol), "C1H4")

    def test_a_deleted_hydrogen_is_not_added_again(self):
        self.assertEqual(_formula(_apply(_new("C"), op="delete", atoms=[1], bonds=[])), "C1H3")
        self.assertEqual(_formula(_apply(_new("H"), op="delete", atoms=[0], bonds=[])), "H1")

    def test_added_hydrogens_do_not_overlap_other_atoms_after_cutting_a_bond(self):
        s = _new("C")
        _apply(s, op="replace_element", index=1, element="C")
        first, second = _carbons(s.molecule)
        mol = _apply(s, op="delete", atoms=[], bonds=[[first, second]])
        self.assertEqual(_formula(mol), "C2H8")
        self.assertGreater(min(math.dist(a, b) for i, a in enumerate(mol.coords)
                               for b in mol.coords[i + 1:]), 0.3)

    def test_undo_removes_the_atom_and_its_hydrogens_together(self):
        s = _new("C")
        s.undo()
        self.assertEqual(s.molecule.symbols, ())


class TestBondAndChargeEditing(unittest.TestCase):
    def test_set_bond_adds_or_changes_a_bond(self):
        s = session.BuilderSession()
        s.load(["O", "O"], [[0, 0, 0], [3, 0, 0]])
        s.apply({"op": "set_bond", "first": 1, "second": 0, "order": 2})
        self.assertEqual(s.molecule.bonds, ((0, 1, 2),))
        with self.assertRaises(ValueError):
            s.apply({"op": "set_bond", "first": 0, "second": 1, "order": 4})

    def test_total_charge_follows_the_formal_charges(self):
        s = session.BuilderSession()
        s.load(["Na", "Cl"], [[0, 0, 0], [6, 0, 0]])
        s.apply({"op": "change_charge", "index": 0, "delta": 1})
        s.apply({"op": "change_charge", "index": 1, "delta": -1})
        self.assertEqual((s.molecule.charge, s.molecule.formal_charges), (0, (1, -1)))
        s.apply({"op": "delete", "atoms": [1], "bonds": []})
        self.assertEqual(s.molecule.charge, 1)
        s.apply({"op": "replace_element", "index": 0, "element": "K"})
        self.assertEqual((s.molecule.charge, s.molecule.formal_charges), (0, (0,)))

    def test_impossible_charge_is_an_error(self):
        s = session.BuilderSession()
        s.load(["H"], [[0, 0, 0]])
        s.apply({"op": "change_charge", "index": 0, "delta": 1})
        with self.assertRaises(ValueError):
            s.apply({"op": "change_charge", "index": 0, "delta": 1})


if __name__ == "__main__":
    unittest.main()
