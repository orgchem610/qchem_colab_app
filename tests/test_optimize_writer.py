"""
tests/test_optimize_writer.py
-----------------------------
pyscf_backend.optimize の履歴記録の補助処理と、pyscf_backend.writer_molden の単体テスト。
moldenの書出しは実物のPySCFを使う(PySCFがない環境ではスキップする)。
"""

import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import real_molecules as rm  # noqa: E402
from qchem_colab_app.pyscf_backend import optimize, writer_molden  # noqa: E402


class TestHistoryHelpers(unittest.TestCase):
    def test_gpu_arrays_are_transferred_and_other_arrays_are_converted(self):
        self.assertEqual(optimize._to_numpy(SimpleNamespace(get=lambda: "on cpu")), "on cpu")
        self.assertIsInstance(optimize._to_numpy([1.0, 2.0]), np.ndarray)

    def test_callback_accepts_the_alternative_keys(self):
        result = optimize.OptimizationResult()
        optimize._make_callback(result)({"e_tot": -1.0, "coords": [[0.0, 0.0, 0.0]]})
        self.assertEqual((result.energies, result.coords_history), ([-1.0], [[[0.0, 0.0, 0.0]]]))

    def test_callback_failure_is_a_warning_and_does_not_stop_the_optimization(self):
        result = optimize.OptimizationResult()
        with self.assertWarnsRegex(UserWarning, "履歴記録に失敗"):
            optimize._make_callback(result)({"energy": "not a number"})


@unittest.skipUnless(rm.HAS_PYSCF, "PySCFがないためスキップ")
class TestWriteMolden(unittest.TestCase):
    def _write(self):
        from pyscf import gto, scf
        mf = scf.RHF(gto.M(atom="H 0 0 0; H 0 0 0.74", basis="3-21g", verbose=0)).run()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "h2.molden")
            writer_molden.write_molden(mf, path)
            with open(path, encoding="utf-8") as f:
                return f.read()

    def test_atoms_basis_and_orbitals_are_written(self):
        text = self._write()
        for section in ("[Atoms]", "[GTO]", "[MO]"):
            self.assertIn(section, text)

    def test_low_level_functions_are_used_when_no_shortcut_exists(self):
        from pyscf.tools import molden
        with mock.patch.object(molden, "from_scf", None), \
                mock.patch.object(molden, "dump_scf", None, create=True):
            text = self._write()
        for section in ("[Atoms]", "[GTO]", "[MO]"):
            self.assertIn(section, text)


if __name__ == "__main__":
    unittest.main()
