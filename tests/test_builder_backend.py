"""
tests/test_builder_backend.py
-----------------------------
qchem_colab_app/builder_backend/(分子の編集と、戻る・進むの履歴)の単体テスト。
"""

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from qchem_colab_app.builder_backend import editing, molecule, session  # noqa: E402

WATER = (["O", "H", "H"], [[0, 0, 0], [0.96, 0, 0], [-0.24, 0.93, 0]])


def _water():
    return molecule.from_atoms(*WATER)


class TestMolecule(unittest.TestCase):
    def test_bonds_are_perceived_from_distances(self):
        self.assertEqual(_water().bonds, ((0, 1, 1), (0, 2, 1)))

    def test_multiplicity_follows_the_number_of_electrons(self):
        self.assertEqual(molecule.matching_multiplicity(["O", "O"], 0, 3), 3)   # 矛盾しない指定は保つ
        self.assertEqual(molecule.matching_multiplicity(["O", "H"], 0, 1), 2)
        self.assertEqual(molecule.matching_multiplicity(["O", "H", "H"], 0, 2), 1)
        self.assertEqual(molecule.matching_multiplicity([], 0, 1), 1)


class TestEditing(unittest.TestCase):
    def test_bonded_atom_is_placed_at_the_sum_of_covalent_radii(self):
        mol = editing.add_bonded_atom(_water(), 0, "C", [0, 0, 5])
        self.assertAlmostEqual(math.dist(mol.coords[0], mol.coords[3]), 0.66 + 0.76)
        self.assertIn((0, 3, 1), mol.bonds)

    def test_atom_bonded_at_keeps_the_given_position(self):
        mol = editing.add_atom_bonded_at(_water(), 1, "C", [5, 0, 0])
        self.assertEqual(mol.coords[3], (5.0, 0.0, 0.0))
        self.assertIn((1, 3, 1), mol.bonds)

    def test_replace_keeps_coordinates_and_bonds(self):
        mol = editing.replace_element(_water(), 0, "S")
        self.assertEqual(mol.symbols, ("S", "H", "H"))
        self.assertEqual((mol.coords, mol.bonds), (_water().coords, _water().bonds))

    def test_add_bond_does_not_duplicate(self):
        mol = editing.add_bond(_water(), 2, 1)
        self.assertEqual(mol.bonds[-1], (1, 2, 1))
        self.assertEqual(editing.add_bond(mol, 1, 2), mol)

    def test_deleting_an_atom_removes_its_bonds_and_renumbers(self):
        mol = editing.delete(_water(), atoms=[1])
        self.assertEqual((mol.symbols, mol.bonds), (("O", "H"), ((0, 1, 1),)))

    def test_deleting_a_bond_keeps_the_atoms(self):
        mol = editing.delete(_water(), bonds=[[1, 0]])
        self.assertEqual((len(mol.symbols), mol.bonds), (3, ((0, 2, 1),)))

    def test_translate_moves_only_the_given_atoms(self):
        mol = editing.translate(_water(), [1, 2], [0, 0, 1])
        self.assertEqual(mol.coords[0], (0.0, 0.0, 0.0))
        self.assertEqual(mol.coords[1], (0.96, 0.0, 1.0))

    def test_wrong_arguments_are_errors(self):
        for call in (lambda: editing.add_atom(_water(), "Xx", [0, 0, 0]),
                     lambda: editing.add_atom(_water(), "C", [0, float("nan"), 0]),
                     lambda: editing.replace_element(_water(), 3, "C"),
                     lambda: editing.add_bonded_atom(_water(), 0, "C", [0, 0, 0])):
            with self.assertRaises(ValueError):
                call()


class TestSession(unittest.TestCase):
    def test_undo_and_redo_step_through_the_history(self):
        s = session.BuilderSession()
        s.apply({"op": "add_atom", "element": "C", "position": [0, 0, 0]})
        s.apply({"op": "replace_element", "index": 0, "element": "N"})
        s.apply({"op": "undo"})
        self.assertEqual(s.molecule.symbols, ("C",))
        s.apply({"op": "undo"})
        self.assertEqual((s.molecule.symbols, s.can_undo, s.can_redo), ((), False, True))
        s.apply({"op": "redo"})
        s.apply({"op": "redo"})
        self.assertEqual(s.molecule.symbols, ("N",))

    def test_a_new_edit_discards_the_redo_history(self):
        s = session.BuilderSession()
        s.load(*WATER)
        s.undo()
        s.apply({"op": "add_atom", "element": "C", "position": [0, 0, 0]})
        self.assertFalse(s.can_redo)

    def test_history_is_limited(self):
        s = session.BuilderSession(history_limit=2)
        for x in range(5):
            s.apply({"op": "add_atom", "element": "H", "position": [x, 0, 0]})
        s.undo(), s.undo(), s.undo()
        self.assertEqual(len(s.molecule.symbols), 3)

    def test_bad_requests_do_not_change_the_state(self):
        s = session.BuilderSession()
        s.load(*WATER)
        before = s.molecule
        for request in (None, {"op": "explode"}, {"op": "delete"},
                        {"op": "delete", "atoms": [9], "bonds": []}):
            with self.assertRaises(ValueError):
                s.apply(request)
        self.assertEqual(s.molecule, before)


if __name__ == "__main__":
    unittest.main()
