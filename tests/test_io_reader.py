"""
tests/test_io_reader.py
------------------------
common_backend.io_reader の単体テスト。

このテストファイルは pyscf / ase をインポートしないため、
PySCFがインストールされていない環境(このリポジトリの開発サンドボックス等)
でも実行できる。実際にColab上でPySCFを使う部分(engine.py / optimize.py /
freq.py)のテストは、Colab上で手動確認する必要がある(README.md参照)。

実行方法:
    python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
import unittest
import importlib.util
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from qchem_colab_app.common_backend import io_reader  # noqa: E402


def _write_tmp_xyz(content: str) -> str:
    fd, path = tempfile.mkstemp(suffix=".xyz")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(content)
    return path


class TestReadGamessInput(unittest.TestCase):
    def _read(self, text):
        fd, path = tempfile.mkstemp(suffix=".inp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        self.addCleanup(os.remove, path)
        return io_reader.read_structure(path)

    def test_structure_is_read(self):
        structure = self._read(" $CONTRL ICHARG=0 $END\n $DATA\nH2\nC1\nH 1.0 0 0 0\nH 1.0 0 0 0.74\n $END\n")
        self.assertEqual((structure.symbols, structure.coords[1], structure.comment),
                         (["H", "H"], [0.0, 0.0, 0.74], "H2"))

    def test_broken_file_raises_structure_error(self):
        with self.assertRaises(io_reader.StructureError):
            self._read(" $CONTRL ICHARG=0 $END\n")


class TestReadXyz(unittest.TestCase):
    def test_valid_water(self):
        xyz = (
            "3\n"
            "water molecule\n"
            "O   0.000000   0.000000   0.000000\n"
            "H   0.000000   0.000000   0.960000\n"
            "H   0.930000   0.000000  -0.240000\n"
        )
        path = _write_tmp_xyz(xyz)
        structure = io_reader.read_xyz(path)
        self.assertEqual(structure.symbols, ["O", "H", "H"])
        self.assertEqual(len(structure.coords), 3)
        self.assertAlmostEqual(structure.coords[1][2], 0.96)

    def test_lowercase_and_mixed_case_symbol_is_normalized(self):
        xyz = "1\ncomment\nhe 0.0 0.0 0.0\n"
        path = _write_tmp_xyz(xyz)
        structure = io_reader.read_xyz(path)
        self.assertEqual(structure.symbols, ["He"])

    def test_unknown_element_raises(self):
        xyz = "1\ncomment\nXx 0.0 0.0 0.0\n"
        path = _write_tmp_xyz(xyz)
        with self.assertRaises(io_reader.StructureError):
            io_reader.read_xyz(path)

    def test_truncated_file_raises(self):
        xyz = "3\ncomment\nO 0.0 0.0 0.0\n"  # 原子数3のはずが1行しかない
        path = _write_tmp_xyz(xyz)
        with self.assertRaises(io_reader.StructureError):
            io_reader.read_xyz(path)

    def test_non_numeric_atom_count_raises(self):
        xyz = "abc\ncomment\nO 0.0 0.0 0.0\n"
        path = _write_tmp_xyz(xyz)
        with self.assertRaises(io_reader.StructureError):
            io_reader.read_xyz(path)


class TestValidateStructure(unittest.TestCase):
    def test_empty_structure_raises(self):
        structure = io_reader.Structure(symbols=[], coords=[])
        with self.assertRaises(io_reader.StructureError):
            io_reader.validate_structure(structure)

    def test_overlapping_atoms_raise(self):
        structure = io_reader.Structure(
            symbols=["C", "C"], coords=[[0.0, 0.0, 0.0], [0.01, 0.0, 0.0]])
        with self.assertRaises(io_reader.StructureError):
            io_reader.validate_structure(structure, min_distance=0.4)

    def test_normal_bond_length_passes(self):
        # C-H結合(約1.09Å)は問題なく通ること
        structure = io_reader.Structure(
            symbols=["C", "H"], coords=[[0.0, 0.0, 0.0], [1.09, 0.0, 0.0]])
        io_reader.validate_structure(structure, min_distance=0.4)  # 例外が出なければOK


class TestChargeAndMultiplicity(unittest.TestCase):
    def test_water_singlet_is_valid(self):
        # H2O, 電荷0, 多重度1(全電子数10, 偶数) -> 妥当
        structure = io_reader.Structure(symbols=["O", "H", "H"], coords=[[0, 0, 0]] * 3)
        io_reader.validate_charge_and_multiplicity(structure, charge=0, multiplicity=1)

    def test_multiplicity_below_one_raises(self):
        structure = io_reader.Structure(symbols=["O", "H", "H"], coords=[[0, 0, 0]] * 3)
        with self.assertRaises(io_reader.StructureError):
            io_reader.validate_charge_and_multiplicity(structure, charge=0, multiplicity=0)

    def test_parity_mismatch_raises(self):
        # 全電子数10(偶数)なのに多重度2(不対電子1個=奇数)を指定 -> 化学的に矛盾
        structure = io_reader.Structure(symbols=["O", "H", "H"], coords=[[0, 0, 0]] * 3)
        with self.assertRaises(io_reader.StructureError):
            io_reader.validate_charge_and_multiplicity(structure, charge=0, multiplicity=2)

    def test_radical_doublet_is_valid(self):
        # OHラジカル相当: 全電子数9(奇数) + 多重度2(不対電子1個) -> 妥当
        structure = io_reader.Structure(symbols=["O", "H"], coords=[[0, 0, 0]] * 2)
        io_reader.validate_charge_and_multiplicity(structure, charge=0, multiplicity=2)

    def test_excessive_positive_charge_raises(self):
        # H原子(電子1個)から電荷+2を引くと電子数が負になる
        structure = io_reader.Structure(symbols=["H"], coords=[[0, 0, 0]])
        with self.assertRaises(io_reader.StructureError):
            io_reader.validate_charge_and_multiplicity(structure, charge=2, multiplicity=1)


class TestReadStructureDispatch(unittest.TestCase):
    """read_structure()の拡張子による振り分けロジックのテスト。"""

    def test_xyz_extension_uses_builtin_parser(self):
        xyz = "1\ncomment\nHe 0.0 0.0 0.0\n"
        path = _write_tmp_xyz(xyz)
        structure = io_reader.read_structure(path)
        self.assertEqual(structure.symbols, ["He"])

    def test_mol_extension_gives_clear_unsupported_message(self):
        with self.assertRaises(io_reader.StructureError) as ctx:
            io_reader.read_structure("dummy.mol")
        self.assertIn("RDKit", str(ctx.exception))

    def test_sdf_extension_gives_clear_unsupported_message(self):
        with self.assertRaises(io_reader.StructureError) as ctx:
            io_reader.read_structure("dummy.sdf")
        self.assertIn("RDKit", str(ctx.exception))

    def test_totally_unknown_extension_raises(self):
        with self.assertRaises(io_reader.StructureError):
            io_reader.read_structure("dummy.docx")


def _write_tmp(content, suffix):
    handle = tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False, encoding="utf-8")
    with handle:
        handle.write(content)
    return handle.name


class TestReadXyzErrors(unittest.TestCase):
    def test_too_few_columns_and_non_numeric_coordinates_are_rejected(self):
        for line in ("H 0.0 0.0", "H 0.0 zero 0.0"):
            with self.assertRaisesRegex(io_reader.StructureError, "3行目"):
                io_reader.read_structure(_write_tmp(f"1\nc\n{line}\n", ".xyz"))


@unittest.skipUnless(importlib.util.find_spec("ase"), "ASEがないためスキップ")
class TestReadWithAse(unittest.TestCase):
    GAUSSIAN = "#p hf/3-21g\n\nwater\n\n0 1\nO 0.0 0.0 0.0\nH 0.96 0.0 0.0\nH -0.24 0.93 0.0\n\n"
    PDB = ("HETATM    1  O   HOH A   1       0.000   0.000   0.000  1.00  0.00           O\n"
           "HETATM    2  H1  HOH A   1       0.960   0.000   0.000  1.00  0.00           H\n"
           "HETATM    3  H2  HOH A   1      -0.240   0.930   0.000  1.00  0.00           H\n"
           "END\n")

    def test_gaussian_input_and_pdb_files_are_read(self):
        for suffix, text in ((".com", self.GAUSSIAN), (".gjf", self.GAUSSIAN), (".pdb", self.PDB)):
            structure = io_reader.read_structure(_write_tmp(text, suffix))
            self.assertEqual(structure.symbols, ["O", "H", "H"], suffix)
            self.assertAlmostEqual(structure.coords[1][0], 0.96, places=3)

    def test_unreadable_content_is_reported(self):
        with self.assertRaisesRegex(io_reader.StructureError, "読み込めませんでした"):
            io_reader.read_structure(_write_tmp("not a structure", ".com"))

    def test_missing_ase_is_reported(self):
        with mock.patch.dict(sys.modules, {"ase.io": None}):
            with self.assertRaisesRegex(io_reader.StructureError, "ASE"):
                io_reader.read_structure(_write_tmp(self.PDB, ".pdb"))


if __name__ == "__main__":
    unittest.main()
