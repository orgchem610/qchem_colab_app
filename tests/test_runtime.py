"""
tests/test_runtime.py
---------------------
common_backend.runtime(GPUの有無の判定・実行環境の版の確認)の単体テスト。
nvidia-smi の結果は、実物の subprocess.CompletedProcess で作る(コマンド自体は実行しない)。
torchは、入っていれば実物を使い、CUDAの有無を返す関数だけを差し替える(GPUがない環境でも、GPUがある場合を確認できる)。
torchが入っていない環境では、torchを使うテストだけをスキップする。
"""

import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import real_molecules as rm  # noqa: E402
from qchem_colab_app.common_backend import runtime  # noqa: E402

SKIP_NO_TORCH = "torchがインストールされていないためスキップ"


def _completed(returncode):
    """nvidia-smi を実行したときの戻り値(実物の CompletedProcess)。"""
    return subprocess.CompletedProcess(args=["nvidia-smi"], returncode=returncode)


class TestNvidiaGpuDetected(unittest.TestCase):
    def test_true_when_nvidia_smi_succeeds(self):
        with mock.patch.object(runtime.subprocess, "run", return_value=_completed(0)) as run:
            self.assertTrue(runtime.nvidia_gpu_detected())
        self.assertEqual(run.call_args[0][0], ["nvidia-smi"])

    def test_false_when_nvidia_smi_fails(self):
        with mock.patch.object(runtime.subprocess, "run", return_value=_completed(9)):
            self.assertFalse(runtime.nvidia_gpu_detected())

    def test_false_when_the_command_does_not_exist(self):
        with mock.patch.object(runtime.subprocess, "run", side_effect=FileNotFoundError):
            self.assertFalse(runtime.nvidia_gpu_detected())

    def test_false_when_the_command_times_out(self):
        with mock.patch.object(runtime.subprocess, "run",
                               side_effect=subprocess.TimeoutExpired("nvidia-smi", 15)):
            self.assertFalse(runtime.nvidia_gpu_detected())


class TestTorchCudaAvailable(unittest.TestCase):
    @unittest.skipUnless(rm.HAS_TORCH, SKIP_NO_TORCH)
    def test_true_when_torch_can_use_cuda(self):
        import torch
        with mock.patch.object(torch.cuda, "is_available", return_value=True):
            self.assertIs(runtime.torch_cuda_available(), True)

    @unittest.skipUnless(rm.HAS_TORCH, SKIP_NO_TORCH)
    def test_false_when_torch_cannot_use_cuda(self):
        import torch
        with mock.patch.object(torch.cuda, "is_available", return_value=False):
            self.assertIs(runtime.torch_cuda_available(), False)

    def test_false_when_torch_is_not_installed(self):
        with mock.patch.dict(sys.modules, {"torch": None}):
            self.assertIs(runtime.torch_cuda_available(), False)


@unittest.skipUnless(rm.HAS_TORCH, SKIP_NO_TORCH)
class TestTheTwoQuestionsAreIndependent(unittest.TestCase):
    def test_a_gpu_runtime_with_a_cpu_only_torch(self):
        import torch
        with mock.patch.object(runtime.subprocess, "run", return_value=_completed(0)), \
                mock.patch.object(torch.cuda, "is_available", return_value=False):
            self.assertTrue(runtime.nvidia_gpu_detected())
            self.assertFalse(runtime.torch_cuda_available())


class TestCurrentEnvironment(unittest.TestCase):
    def _environment(self, os_release):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "os-release")
            with open(path, "w", encoding="utf-8") as f:
                f.write(os_release)
            return runtime.current_environment(path)

    def test_reads_ubuntu_and_python_versions(self):
        current = self._environment('ID=ubuntu\nVERSION_ID="22.04"\n')
        self.assertEqual(current["ubuntu"], "22.04")
        self.assertEqual(current["python"], "%d.%d.%d" % sys.version_info[:3])

    def test_other_systems_have_no_ubuntu_version(self):
        self.assertIsNone(self._environment('ID=debian\nVERSION_ID="12"\n')["ubuntu"])
        self.assertIsNone(runtime.current_environment("/no/such/file")["ubuntu"])

    def test_local_labels_are_removed_and_missing_packages_are_none(self):
        def version(name):
            if name == "torch":
                return "2.11.0+cu128"
            raise runtime.importlib.metadata.PackageNotFoundError(name)

        with mock.patch.object(runtime.importlib.metadata, "version", side_effect=version):
            current = runtime.current_environment()
        self.assertEqual(current["torch"], "2.11.0")
        self.assertIsNone(current["numpy"])


class TestEnvironmentReport(unittest.TestCase):
    def setUp(self):
        self.expected = dict(runtime.load_yaml("colab_runtime.yaml")["expected_environment"])

    def test_the_recorded_environment_is_reported_as_the_same(self):
        report = runtime.environment_report(self.expected)
        self.assertIn("✓", report)
        self.assertNotIn("⚠", report)

    def test_differences_are_warned(self):
        report = runtime.environment_report({**self.expected, "python": "9.99.0", "torch": None})
        self.assertIn("ランタイムが更新された可能性があります", report)
        self.assertIn(f"Python: 確認済み {self.expected['python']} / 現在 9.99.0", report)
        self.assertIn("現在 (なし)", report)
        self.assertNotIn("numpy: 確認済み", report)


class TestChooseRequirementsFile(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.lock = os.path.join(directory.name, "lock.txt")
        self.plain = os.path.join(directory.name, "plain.txt")
        with open(self.lock, "w", encoding="utf-8") as f:
            f.write("ase==3.30.0\n")
        self.expected = dict(runtime.load_yaml("colab_runtime.yaml")["expected_environment"])

    def test_the_lock_file_is_used_in_the_recorded_environment(self):
        path, reason = runtime.choose_requirements_file(self.lock, self.plain, self.expected)
        self.assertEqual(path, self.lock)
        self.assertIn("lockファイルでインストールします", reason)

    def test_any_different_version_selects_the_plain_requirements(self):
        for key in self.expected:
            path, reason = runtime.choose_requirements_file(self.lock, self.plain, {**self.expected, key: "0.0"})
            self.assertEqual(path, self.plain, key)
            self.assertIn("lockファイルを使わず", reason)

    def test_the_plain_requirements_are_used_without_a_lock_file(self):
        os.remove(self.lock)
        path, reason = runtime.choose_requirements_file(self.lock, self.plain, self.expected)
        self.assertEqual(path, self.plain)
        self.assertIn("lockファイルがない", reason)

    def test_the_current_environment_is_checked_when_not_given(self):
        with mock.patch.object(runtime, "current_environment", return_value=self.expected):
            self.assertEqual(runtime.choose_requirements_file(self.lock, self.plain)[0], self.lock)


if __name__ == "__main__":
    unittest.main()
