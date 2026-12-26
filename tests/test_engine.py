"""
tests/test_engine.py
--------------------
pyscf_backend.engine の単体テスト。遷移金属の判定と、Mole・SCFの構築と実行(実物のPySCF。
PySCFがない環境ではスキップする)を検証する。GPU4PySCFは代用品に差し替えるため、実際のGPUでの
動作はColab実機で確認する。
"""

import os
import sys
import types
import unittest
import warnings
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import real_molecules as rm  # noqa: E402

from qchem_colab_app.common_backend import io_reader  # noqa: E402
from qchem_colab_app.pyscf_backend import engine  # noqa: E402


def _structure(symbols):
    return io_reader.Structure(symbols=list(symbols), coords=[[0.0, 0.0, 0.0]] * len(symbols))


class TestToNumpy(unittest.TestCase):
    def test_gpu_arrays_are_transferred_and_other_arrays_are_converted(self):
        import numpy as np
        # cupyの配列は実機のGPUがないと作れないため、.get()を持つ代用品を使う
        self.assertEqual(engine.to_numpy(types.SimpleNamespace(get=lambda: "on cpu")), "on cpu")
        self.assertIsInstance(engine.to_numpy([1.0, 2.0]), np.ndarray)


class TestContainsTransitionMetal(unittest.TestCase):
    def test_organic_molecule_is_false(self):
        self.assertFalse(engine.contains_transition_metal(_structure(["C", "H", "H", "H", "O"])))

    def test_iron_complex_is_true(self):
        self.assertTrue(engine.contains_transition_metal(_structure(["Fe", "C", "O"])))

    def test_each_row_of_the_d_block_is_detected(self):
        for symbol in ("Sc", "Zn", "Y", "Cd", "Hf", "Pt", "Hg"):
            self.assertTrue(engine.contains_transition_metal(_structure(["C", symbol])), symbol)

    def test_main_group_elements_next_to_the_d_block_are_not_detected(self):
        for symbol in ("Ca", "Ga", "Sr", "In", "Xe"):
            self.assertFalse(engine.contains_transition_metal(_structure([symbol])), symbol)

    def test_empty_structure_is_false(self):
        self.assertFalse(engine.contains_transition_metal(_structure([])))


class TestGpuDetectionIsNotHere(unittest.TestCase):
    def test_gpu_runtime_detection_lives_in_common_backend(self):
        # GPUランタイムの判定は common_backend.runtime(tests/test_runtime.py が検査)にあり、engineには置かない
        self.assertFalse(hasattr(engine, "gpu_runtime_detected"))
        self.assertFalse(hasattr(engine, "subprocess"))


def _mole(symbols, coords, multiplicity=1, charge=0, basis="3-21g"):
    structure = io_reader.Structure(symbols=symbols, coords=coords)
    return engine.build_mole(structure, charge, multiplicity, basis)


def _water():
    return _mole(["O", "H", "H"], [[0.0, 0.0, 0.0], [0.96, 0.0, 0.0], [-0.24, 0.93, 0.0]])


@unittest.skipUnless(rm.HAS_PYSCF, "PySCFがないためスキップ")
class TestBuildMole(unittest.TestCase):
    def test_charge_spin_basis_and_cartesian_functions_are_set(self):
        mol = _mole(["O", "H"], [[0, 0, 0], [0.97, 0, 0]], multiplicity=2, basis="6-31g*")
        self.assertEqual((mol.charge, mol.spin, mol.cart), (0, 1, True))
        self.assertEqual(mol.nao_nr(), 17)     # デカルト型のd軌道(6個)を含む

    def test_unregistered_basis_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "basis_sets.yaml"):
            _mole(["He"], [[0, 0, 0]], basis="unknown")


@unittest.skipUnless(rm.HAS_PYSCF, "PySCFがないためスキップ")
class TestBuildScf(unittest.TestCase):
    def test_cpu_method_follows_the_spin_and_the_functional(self):
        closed = _water()
        opened = _mole(["O", "H"], [[0, 0, 0], [0.97, 0, 0]], multiplicity=2)
        for mol, key, name in ((closed, "hf", "RHF"), (opened, "hf", "UHF"),
                               (closed, "b3lyp", "RKS"), (opened, "b3lyp", "UKS")):
            mf, used_gpu, _ = engine.build_scf(mol, key, try_gpu=False)
            self.assertEqual((type(mf).__name__, used_gpu), (name, False))
            if key == "b3lyp":
                self.assertEqual(mf.xc, "b3lypg")

    def test_unregistered_functional_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "functionals.yaml"):
            engine.build_scf(_water(), "unknown", try_gpu=False)

    def _fake_gpu4pyscf(self, factory):
        gpu = types.ModuleType("gpu4pyscf")
        gpu.scf = types.SimpleNamespace(RHF=factory("RHF"), UHF=factory("UHF"))
        gpu.dft = types.SimpleNamespace(RKS=factory("RKS"), UKS=factory("UKS"))
        return mock.patch.dict(sys.modules, {"gpu4pyscf": gpu})

    def test_gpu_classes_are_used_when_gpu4pyscf_can_be_imported(self):
        opened = _mole(["O", "H"], [[0, 0, 0], [0.97, 0, 0]], multiplicity=2)
        with self._fake_gpu4pyscf(lambda name: lambda mol: types.SimpleNamespace(name=name)):
            for mol, key, name in ((_water(), "hf", "RHF"), (opened, "hf", "UHF"),
                                   (_water(), "b3lyp", "RKS"), (opened, "b3lyp", "UKS")):
                mf, used_gpu, _ = engine.build_scf(mol, key)
                self.assertEqual((mf.name, used_gpu), (name, True))

    def test_failed_gpu_initialization_falls_back_to_the_cpu_with_a_warning(self):
        def factory(name):
            def fail(mol):
                raise RuntimeError("no device")
            return fail

        with self._fake_gpu4pyscf(factory), self.assertWarnsRegex(UserWarning, "no device"):
            mf, used_gpu, _ = engine.build_scf(_water(), "hf")
        self.assertFalse(used_gpu)
        self.assertEqual(type(mf).__name__, "RHF")


@unittest.skipUnless(rm.HAS_PYSCF, "PySCFがないためスキップ")
class TestRunScf(unittest.TestCase):
    def _run(self, max_cycle, retry_max_cycle, dm0=None):
        scf_cfg = {"conv_tol": 1e-9, "max_cycle": max_cycle, "retry_conv_tol": 1e-6,
                   "retry_max_cycle": retry_max_cycle, "retry_level_shift": 0.0}
        mf, _, _ = engine.build_scf(_water(), "hf", try_gpu=False)
        return engine.run_scf(mf, {"scf": scf_cfg}, dm0=dm0)

    def test_retry_with_looser_settings_after_the_first_failure(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            mf = self._run(max_cycle=1, retry_max_cycle=100)
        self.assertTrue(mf.converged)
        self.assertEqual(mf.max_cycle, 100)
        self.assertTrue(any("再計算" in str(w.message) for w in caught))

    def test_failure_of_the_retry_raises_an_explanatory_error(self):
        with warnings.catch_warnings(), self.assertRaisesRegex(engine.SCFConvergenceError, "収束しませんでした"):
            warnings.simplefilter("ignore")
            self._run(max_cycle=1, retry_max_cycle=1)

    def test_an_initial_density_matrix_is_accepted(self):
        converged = self._run(max_cycle=100, retry_max_cycle=100)
        again = self._run(max_cycle=100, retry_max_cycle=100, dm0=converged.make_rdm1())
        self.assertAlmostEqual(again.e_tot, converged.e_tot, places=7)


if __name__ == "__main__":
    unittest.main()
