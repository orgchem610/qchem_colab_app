"""
tests/test_builder_geometry.py
------------------------------
構造ビルダーの第3段階(builder_backend/rings.py・measure.py・cleanup.py と、ラベルの入れ替え)の単体テスト。
"""

import itertools
import math
import os
import sys
import unittest
from collections import Counter

import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from qchem_colab_app.builder_backend import cleanup, editing, measure, session  # noqa: E402

AXES = [[1, 0, 0], [0, 1, 0]]


def _formula(mol):
    count = Counter(mol.symbols)
    return "".join(f"{s}{count[s]}" for s in sorted(count))


def _apply(s, **request):
    request.setdefault("autoHydrogen", True)
    s.apply(request)
    return s.molecule


def _ring(name):
    s = session.BuilderSession()
    _apply(s, op="add_ring", ring=name, position=[0, 0, 0], axes=AXES)
    return s


def _cc(mol, order=None):
    return [[i, j] for i, j, o in mol.bonds
            if mol.symbols[i] == mol.symbols[j] == "C" and order in (None, o)]


def _fuse_anywhere(s):
    """縮環できる最初の結合に、ベンゼン環を追加する(橋頭位に接する結合は断られるため、順に試す)。"""
    for bond in _cc(s.molecule):
        try:
            return _apply(s, op="fuse_ring", ring="benzene", bonds=[bond])
        except ValueError:
            continue
    raise AssertionError("縮環できる結合がありません。")


def _neighbors(mol, index):
    return sorted(j if i == index else i for i, j, _ in mol.bonds if index in (i, j))


def _planar_deviation(mol, atoms):
    points = np.array([mol.coords[i] for i in atoms])
    return float(np.abs((points - points.mean(axis=0)) @ np.linalg.svd(points - points.mean(axis=0))[2][-1]).max())


def _min_distance(mol):
    return min(math.dist(a, b) for i, a in enumerate(mol.coords) for b in mol.coords[i + 1:])


class TestRings(unittest.TestCase):
    def test_each_ring_is_added_as_a_complete_molecule(self):
        for name, formula in (("benzene", "C6H6"), ("cyclopropane", "C3H6"), ("cyclobutane", "C4H8"),
                              ("cyclopentane", "C5H10"), ("chair", "C6H12"), ("boat", "C6H12")):
            mol = _ring(name).molecule
            self.assertEqual(_formula(mol), formula, name)
            self.assertGreater(_min_distance(mol), 1.0, name)

    def test_benzene_is_planar_with_three_double_bonds_and_faces_the_screen(self):
        mol = _ring("benzene").molecule
        self.assertEqual(sum(o == 2 for *_, o in mol.bonds), 3)
        self.assertLess(_planar_deviation(mol, range(len(mol.symbols))), 1e-6)
        self.assertTrue(all(abs(z) < 1e-6 for _, _, z in mol.coords))

    def test_chair_and_boat_have_the_ideal_torsions(self):
        for name, expected in (("chair", {60}), ("boat", {0, 60})):
            mol = _ring(name).molecule
            ring = _cc(mol)
            order = [0]
            while len(order) < 6:
                order.append(next(n for n in _neighbors(mol, order[-1]) if mol.symbols[n] == "C" and n not in order))
            found = {round(abs(measure._dihedral(*[np.array(mol.coords[order[(k + d) % 6]]) for d in range(4)])))
                     for k in range(6)}
            self.assertEqual(found, expected, name)
            self.assertEqual(len(ring), 6)

    def test_replacing_a_hydrogen_attaches_the_ring(self):
        s = session.BuilderSession()
        _apply(s, op="add_atom", element="C", position=[0, 0, 0])
        self.assertEqual(_formula(_apply(s, op="attach_ring", ring="benzene", atom=1)), "C7H8")
        self.assertGreater(_min_distance(s.molecule), 1.0)
        with self.assertRaises(ValueError):   # 水素以外の原子には追加しない
            _apply(s, op="attach_ring", ring="benzene", atom=0)

    def test_fusing_on_a_bond_gives_planar_naphthalene_for_single_and_double_bonds(self):
        for order in (1, 2):
            s = _ring("benzene")
            mol = _apply(s, op="fuse_ring", ring="benzene", bonds=_cc(s.molecule, order)[:1])
            self.assertEqual((_formula(mol), sum(o == 2 for *_, o in mol.bonds)), ("C10H8", 5))
            carbons = [i for i, e in enumerate(mol.symbols) if e == "C"]
            self.assertLess(_planar_deviation(mol, carbons), 1e-6)

    def test_fusion_that_needs_extra_atoms_or_exceeds_the_valence_is_refused(self):
        s = _ring("benzene")
        naphthalene = _apply(s, op="fuse_ring", ring="benzene", bonds=_cc(s.molecule)[:1])
        results = Counter()
        for bond in _cc(naphthalene):
            t = session.BuilderSession()
            t.molecule = naphthalene
            try:
                results[_formula(_apply(t, op="fuse_ring", ring="benzene", bonds=[bond]))] += 1
            except ValueError:
                results["refused"] += 1
        # 外周の6本は縮環でき、橋頭位に接する4本と、中央の1本は、原子価を超えるため断る
        self.assertEqual(results, Counter({"C14H10": 6, "refused": 5}))

    def test_fusing_on_several_bonds_builds_pyrene_like_rings(self):
        s = _ring("benzene")
        _fuse_anywhere(s)
        phenanthrene_like = _fuse_anywhere(s)
        built = []
        for trio in itertools.combinations(_cc(phenanthrene_like), 3):
            t = session.BuilderSession()
            t.molecule = phenanthrene_like
            try:
                built.append(_formula(_apply(t, op="fuse_ring", ring="benzene", bonds=[list(b) for b in trio])))
            except ValueError:
                pass
        self.assertIn("C16H10", built)

    def test_unconnected_or_branched_bonds_are_refused(self):
        s = _ring("benzene")
        two = [b for b in _cc(s.molecule)][::3][:2]   # 離れた2本
        with self.assertRaises(ValueError):
            _apply(s, op="fuse_ring", ring="benzene", bonds=two)
        with self.assertRaises(ValueError):
            _apply(s, op="fuse_ring", ring="benzene", bonds=[[0, 1], [7, 8]] if len(s.molecule.symbols) > 8 else [[0, 9]])


class TestMeasure(unittest.TestCase):
    def _butane(self):
        s = session.BuilderSession()
        _apply(s, op="add_atom", element="C", position=[0, 0, 0])
        for direction in ([1, 0.3, 0], [0.5, -1, 0.2], [1, 0.2, 0.3]):
            last = [i for i, e in enumerate(s.molecule.symbols) if e == "C"][-1]
            _apply(s, op="add_bonded_atom", anchor=last, element="C", direction=direction)
        return s.molecule

    def test_values_can_be_set_and_read_back(self):
        mol = self._butane()
        c = [i for i, e in enumerate(mol.symbols) if e == "C"]
        for others, targets in (([c[1]], (1.8, 2.4)), ([c[1], c[2]], (95.0, 130.0)),
                                ([c[1], c[2], c[3]], (60.0, -60.0, 180.0))):
            for target in targets:
                new = measure.set_value(mol, [c[0]], others, target)
                self.assertAlmostEqual(measure.measure(new, [c[0]], others)[1], target, places=6)

    def test_dihedral_rotation_keeps_all_internal_coordinates(self):
        mol = self._butane()
        c = [i for i, e in enumerate(mol.symbols) if e == "C"]
        new = measure.set_value(mol, [c[0]], c[1:], 90.0)
        for i, j, _ in mol.bonds:
            self.assertAlmostEqual(math.dist(mol.coords[i], mol.coords[j]), math.dist(new.coords[i], new.coords[j]))
        # C1とそのHだけでなく、C2のHも一緒に回るため、C2まわりの結合角も保たれる
        hydrogens_on_c2 = [j for j in _neighbors(mol, c[1]) if mol.symbols[j] == "H"]
        for h in hydrogens_on_c2:
            before = measure._angle(np.array(mol.coords[h]) - mol.coords[c[1]], np.array(mol.coords[c[0]]) - mol.coords[c[1]])
            after = measure._angle(np.array(new.coords[h]) - new.coords[c[1]], np.array(new.coords[c[0]]) - new.coords[c[1]])
            self.assertAlmostEqual(before, after, places=6)

    def test_the_selection_rules(self):
        mol = self._butane()
        c = [i for i, e in enumerate(mol.symbols) if e == "C"]
        group = [c[0]] + [j for j in _neighbors(mol, c[0]) if mol.symbols[j] == "H"]
        self.assertEqual(measure.resolve(mol, group, [c[1]]), c[0])              # 結合が1本
        with self.assertRaises(ValueError):                                       # 結合のないグループ
            measure.resolve(mol, group, [c[2]])
        self.assertEqual(measure.resolve(mol, [c[0]], [c[1], c[3]]), c[0])       # 3番目は、結合していなくてよい
        self.assertEqual(measure.resolve(mol, [c[0]], [c[1], c[2], c[3]]), c[0])
        self.assertEqual(measure.resolve(mol, [c[0]], [c[2]]), c[0])              # 原子1個なら、結合がなくてもよい
        with self.assertRaises(ValueError):
            measure.resolve(mol, [c[0]], [c[0]])

    def test_the_third_and_fourth_atoms_need_not_be_bonded(self):
        mol = self._butane()
        c = [i for i, e in enumerate(mol.symbols) if e == "C"]
        hydrogen = [j for j in _neighbors(mol, c[3]) if mol.symbols[j] == "H"][0]
        for others, targets in (([c[1], c[3]], (70.0, 150.0)), ([c[1], c[2], hydrogen], (30.0, -100.0))):
            for target in targets:
                new = measure.set_value(mol, [c[0]], others, target)
                self.assertAlmostEqual(measure.measure(new, [c[0]], others)[1], target, places=6)

    def test_overlapping_atoms_are_refused_for_an_angle(self):
        s = session.BuilderSession()
        s.load(["O", "O", "O"], [[0, 0, 0], [0, 0, 0], [2, 0, 0]])
        with self.assertRaises(ValueError):
            measure.measure(s.molecule, [0], [1, 2])

    def test_separate_molecules_use_the_nearest_atom_and_move_the_whole_molecule(self):
        s = session.BuilderSession()
        _apply(s, op="add_atom", element="O", position=[0, 0, 0])
        _apply(s, op="add_atom", element="O", position=[4, 0, 0])
        mol = s.molecule
        oxygens = [i for i, e in enumerate(mol.symbols) if e == "O"]
        water = [oxygens[0]] + _neighbors(mol, oxygens[0])
        self.assertEqual(mol.symbols[measure.resolve(mol, water, [oxygens[1]])], "H")
        new = measure.set_value(mol, water, [oxygens[1]], 2.8)
        self.assertAlmostEqual(measure.measure(new, water, [oxygens[1]])[1], 2.8, places=6)
        for h in _neighbors(mol, oxygens[0]):   # 分子の内部は変わらない
            self.assertAlmostEqual(math.dist(new.coords[oxygens[0]], new.coords[h]), 0.97)

    def test_stroke_merges_into_one_undo_step(self):
        s = session.BuilderSession()
        s.load(["O", "O"], [[0, 0, 0], [2, 0, 0]])
        before = len(s._undo)
        for value in (2.1, 2.2, 2.3):
            s.apply({"op": "set_geometry", "group": [1], "others": [0], "value": value, "stroke": "a"})
        self.assertEqual(len(s._undo) - before, 1)
        s.apply({"op": "set_geometry", "group": [1], "others": [0], "value": 2.4, "stroke": "b"})
        self.assertEqual(len(s._undo) - before, 2)


class TestCleanup(unittest.TestCase):
    def _lengths(self, mol):
        return [math.dist(mol.coords[i], mol.coords[j]) for i, j, _ in mol.bonds
                if mol.symbols[i] != "H" and mol.symbols[j] != "H"]

    def test_a_drawn_hexagon_becomes_a_chair_and_a_long_bond_is_shortened(self):
        s = session.BuilderSession()
        hexagon = [(2.2 * math.cos(math.radians(60 * k)), 2.2 * math.sin(math.radians(60 * k)), 0) for k in range(6)]
        _apply(s, op="add_atom", element="C", position=list(hexagon[0]))
        for point in hexagon[1:]:
            carbons = [i for i, e in enumerate(s.molecule.symbols) if e == "C"]
            _apply(s, op="add_atom_bonded_at", anchor=carbons[-1], element="C", position=list(point))
        carbons = [i for i, e in enumerate(s.molecule.symbols) if e == "C"]
        mol = cleanup.clean(_apply(s, op="add_bond", first=carbons[5], second=carbons[0]))
        self.assertTrue(all(abs(length - 1.52) < 0.03 for length in self._lengths(mol)))
        self.assertEqual(_formula(mol), "C6H12")
        self.assertGreater(_planar_deviation(mol, carbons), 0.2)   # 平面ではなくなる

    def test_aromatic_and_double_bonds_become_planar_with_the_right_lengths(self):
        mol = cleanup.clean(_ring("benzene").molecule)
        self.assertTrue(all(abs(length - 1.39) < 0.02 for length in self._lengths(mol)))
        self.assertLess(_planar_deviation(mol, range(len(mol.symbols))), 0.01)
        s = _ring("benzene")
        for _ in range(3):
            _fuse_anywhere(s)
        fused = cleanup.clean(s.molecule)
        self.assertTrue(all(abs(length - 1.39) < 0.02 for length in self._lengths(fused)))
        self.assertLess(_planar_deviation(fused, [i for i, e in enumerate(fused.symbols) if e == "C"]), 0.01)

    def test_ring_conformations_and_the_structure_itself_are_kept(self):
        for name in ("chair", "boat"):
            mol = _ring(name).molecule
            cleaned = cleanup.clean(mol)
            self.assertEqual((cleaned.symbols, cleaned.bonds), (mol.symbols, mol.bonds))
            for a, b in zip(mol.coords, cleaned.coords):
                self.assertLess(math.dist(a, b), 0.3, name)

    def test_the_result_does_not_depend_on_the_run(self):
        mol = _ring("chair").molecule
        self.assertEqual(cleanup.clean(mol).coords, cleanup.clean(mol).coords)


class TestSwapLabels(unittest.TestCase):
    def test_swap_exchanges_the_order_but_not_the_structure(self):
        s = session.BuilderSession()
        s.load(["O", "H", "H"], [[0, 0, 0], [0.96, 0, 0], [-0.24, 0.93, 0]])
        s.apply({"op": "change_charge", "index": 1, "delta": 1})
        mol = _apply(s, op="swap_labels", first=0, second=1)
        # 原子の位置・元素・形式電荷は、番号とともに入れ替わる
        self.assertEqual((mol.symbols, mol.coords[0], mol.coords[1], mol.formal_charges),
                         (("H", "O", "H"), (0.96, 0.0, 0.0), (0.0, 0.0, 0.0), (1, 0, 0)))
        self.assertEqual(sorted(mol.bonds), [(0, 1, 1), (1, 2, 1)])
        self.assertEqual(mol.charge, 1)
        s.undo()
        self.assertEqual(s.molecule.symbols, ("O", "H", "H"))


class TestRelabel(unittest.TestCase):
    def _water(self):
        s = session.BuilderSession()
        s.load(["O", "H", "H"], [[0, 0, 0], [0.96, 0, 0], [-0.24, 0.93, 0]])
        return s

    def test_labels_are_reassigned_for_all_atoms_at_once(self):
        s = self._water()
        mol = _apply(s, op="relabel", labels=[3, 1, 2])      # 現在のO→3番、H→1番、H→2番
        self.assertEqual(mol.symbols, ("H", "H", "O"))
        self.assertEqual(mol.coords[2], (0.0, 0.0, 0.0))
        self.assertEqual(mol.coords[0], (0.96, 0.0, 0.0))
        self.assertEqual(sorted(mol.bonds), [(0, 2, 1), (1, 2, 1)])
        s.undo()
        self.assertEqual(s.molecule.symbols, ("O", "H", "H"))

    def test_identity_does_nothing_and_swap_is_a_special_case(self):
        s = self._water()
        before = s.molecule
        self.assertEqual(editing.relabel(before, [1, 2, 3]), before)
        self.assertEqual(editing.relabel(before, [2, 1, 3]), editing.swap_labels(before, 0, 1))

    def test_invalid_labels_are_refused(self):
        mol = self._water().molecule
        for bad in ([1, 1, 2], [0, 1, 2], [1, 2, 4], [1, 2], [1.0, 2, 3], [True, 2, 3], "123", None):
            with self.assertRaises(ValueError, msg=repr(bad)):
                editing.relabel(mol, bad)


class TestBuilderDescriptions(unittest.TestCase):
    """config/builder.yaml の descriptions が、すべてのボタン・モードを網羅していること。"""

    # builder_editor.js の MODE_NAMES と同じ(ボタン -> モード)
    MODES = {"select": ("normal", "rect", "lasso"), "bond": ("single", "double", "triple", "delete"),
             "group": ("benzene", "cyclopropane", "cyclobutane", "cyclopentane", "chair", "boat"),
             "erase": ("normal", "rect", "lasso"), "charge": ("plus", "minus"),
             "measure": ("normal", "lasso"), "swap": ("exchange", "batch")}

    def test_every_button_and_mode_has_a_name_and_a_description(self):
        from qchem_colab_app.common_backend import config_loader
        found = config_loader.load_yaml("builder.yaml")["descriptions"]
        self.assertEqual(set(found), {"element", *self.MODES})
        self.assertEqual(len(found["element"]), 2)
        for tool, modes in self.MODES.items():
            self.assertEqual(set(found[tool]), set(modes), tool)
            for mode in modes:
                self.assertTrue(all(isinstance(t, str) and t for t in found[tool][mode]) and len(found[tool][mode]) == 2)

    def test_the_modes_match_the_script(self):
        import re
        from qchem_colab_app.gui import builder_view
        text = open(builder_view._SCRIPT_PATH, encoding="utf-8").read()
        block = text[text.index("var MODE_NAMES"):text.index("function make(")]
        for tool, modes in self.MODES.items():
            line = re.search(tool + r": \{(.*?)\}", block, re.S).group(1)
            self.assertEqual(re.findall(r"(\w+): '", line), list(modes), tool)
            self.assertNotIn("モード", line)


class TestMeasureInRing(unittest.TestCase):
    def test_angle_of_ring_atoms_moves_only_the_atom_and_its_substituent(self):
        mol = _ring("benzene").molecule
        neighbors = {i: [b if a == i else a for a, b, _ in mol.bonds if i in (a, b)] for i in range(len(mol.symbols))}
        first = mol.symbols.index("C")
        second = next(n for n in neighbors[first] if mol.symbols[n] == "C")
        third = next(n for n in neighbors[second] if mol.symbols[n] == "C" and n != first)
        hydrogen = next(n for n in neighbors[first] if mol.symbols[n] == "H")
        new = measure.set_value(mol, [first], [second, third], 115.0)
        self.assertAlmostEqual(measure.measure(new, [first], [second, third])[1], 115.0, places=6)
        moved = {i for i in range(len(mol.symbols)) if math.dist(mol.coords[i], new.coords[i]) > 1e-8}
        self.assertEqual(moved, {first, hydrogen})


if __name__ == "__main__":
    unittest.main()
