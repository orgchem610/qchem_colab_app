"""
tests/test_gamess_input.py
--------------------------
common_backend/gamess_input.py(GAMESSのインプットファイルの読み書き)の単体テスト。
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from qchem_colab_app.common_backend import config_loader, gamess_input  # noqa: E402

SYMBOLS = ["O", "H", "H"]
COORDS = [[0.0, 0.0, 0.0], [0.96, 0.0, 0.0], [-0.24, 0.93, 0.0]]

# 基底関数を $DATA に直接書く形式(原子ごとに、基底関数の行と空行が続く)
INLINE_BASIS = """ $CONTRL SCFTYP=RHF RUNTYP=ENERGY UNITS=BOHR $END
 $DATA
H2 with inline basis
C1
H 1.0 0.0 0.0 0.0
 S 3
  1 3.42525091 0.15432897
  2 0.62391373 0.53532814
  3 0.16885540 0.44463454

H 1.0 0.0 0.0 1.4
 N31 6

 $END
"""


class TestFormat(unittest.TestCase):
    def _text(self, **kwargs):
        settings = config_loader.load_yaml("builder.yaml")["gamess"]
        return gamess_input.format_gamess_input(
            SYMBOLS, COORDS, run_type=settings["run_type"], groups=settings["groups"], **kwargs)

    def test_written_file_can_be_read_back(self):
        data = gamess_input.parse_gamess_input(self._text(charge=1, multiplicity=2, title="water"))
        self.assertEqual((data["symbols"], data["charge"], data["multiplicity"], data["title"]),
                         (SYMBOLS, 1, 2, "water"))
        for written, expected in zip(data["coords"], COORDS):
            for a, b in zip(written, expected):
                self.assertAlmostEqual(a, b, places=7)

    def test_scf_type_follows_the_multiplicity(self):
        self.assertIn("SCFTYP=RHF", self._text())
        self.assertIn("SCFTYP=UHF", self._text(multiplicity=3))

    def test_groups_start_in_the_second_column_and_lines_fit_in_80_characters(self):
        lines = self._text(charge=-10, title="長いタイトル" * 30).splitlines()
        for line in lines:
            self.assertLessEqual(len(line), 80, line)
            if "$" in line:
                self.assertEqual(line.index("$"), 1, line)


class TestParse(unittest.TestCase):
    def test_inline_basis_and_bohr(self):
        data = gamess_input.parse_gamess_input(INLINE_BASIS)
        self.assertEqual(data["symbols"], ["H", "H"])
        self.assertAlmostEqual(data["coords"][1][2], 1.4 * 0.529177210903)
        self.assertEqual((data["charge"], data["multiplicity"]), (0, 1))

    def test_consecutive_atoms_without_a_basis_are_all_read(self):
        # 原子を読み飛ばすと、気づかないまま別の分子になってしまう
        text = " $DATA\nt\nC1\nO 8.0 0 0 0\nH 1.0 0.96 0 0\nH 1.0 -0.24 0.93 0\n $END\n"
        self.assertEqual(gamess_input.parse_gamess_input(text)["symbols"], SYMBOLS)

    def test_basis_lines_with_scale_factors_are_not_read_as_atoms(self):
        text = " $DATA\nt\nC1\nH 1.0 0 0 0\n N21 3 1.0 1.0 1.0\n\nH 1.0 0 0 0.74\n N21 3\n\n $END\n"
        self.assertEqual(gamess_input.parse_gamess_input(text)["symbols"], ["H", "H"])

    def test_comment_lines_are_ignored(self):
        text = "! $CONTRL ICHARG=5 $END\n $CONTRL ICHARG=-1 $END\n $DATA\nt\nC1\nF 9.0 0 0 0\n $END\n"
        self.assertEqual(gamess_input.parse_gamess_input(text)["charge"], -1)

    def test_unsupported_or_broken_input_is_an_error(self):
        base = " $BASIS GBASIS=N21 NGAUSS=3 $END\n $DATA\nt\n{group}\n{atom}\n $END\n"
        broken = [
            "",                                                     # $DATAがない
            base.format(group="Cnv 2", atom="O 8.0 0 0 0"),         # C1以外
            base.format(group="C1", atom="O 8.0 0 0"),              # 列が足りない
            base.format(group="C1", atom="X -1.0 0 0 0"),           # 対応していない核電荷
            base.format(group="C1", atom=""),                       # 原子がない
            " $CONTRL COORD=ZMT $END\n $DATA\nt\nC1\nO\n $END\n",    # Z行列
        ]
        for text in broken:
            with self.subTest(text=text), self.assertRaises(ValueError):
                gamess_input.parse_gamess_input(text)


if __name__ == "__main__":
    unittest.main()
