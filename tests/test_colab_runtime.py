"""
tests/test_colab_runtime.py
---------------------------
config/colab_runtime.yaml(動作を確認したColabのランタイムの記録)と、ノートブック・単体テスト環境の整合性。
Colab実機での動作確認の代わりにはならない。
"""

import json
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from qchem_colab_app.common_backend.config_loader import load_yaml  # noqa: E402

NOTEBOOKS = ("ColabApp.ipynb", "ColabApp_UMA.ipynb")


def _load(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return json.load(f)


class TestRuntimeRecord(unittest.TestCase):
    def setUp(self):
        self.record = load_yaml("colab_runtime.yaml")

    def test_the_two_python_versions_agree(self):
        expected = self.record["expected_environment"]["python"]
        self.assertTrue(expected.startswith(self.record["runtime"]["python"] + "."))

    def test_unit_tests_run_on_the_recorded_python_version(self):
        # 記録を更新したら、Macの仮想環境も同じ版で作り直す
        running = "%d.%d" % sys.version_info[:2]
        self.assertEqual(running, self.record["runtime"]["python"],
                         "単体テストのPythonの版が、config/colab_runtime.yaml の記録と違います")


class TestNotebooks(unittest.TestCase):
    def test_the_runtime_version_is_not_pinned(self):
        for name in NOTEBOOKS:
            self.assertNotIn("runtime_attributes", _load(name)["metadata"].get("colab", {}), name)

    def test_the_check_cell_comes_after_the_code_is_fetched_and_before_the_install(self):
        for name in NOTEBOOKS:
            codes = ["".join(c["source"]) for c in _load(name)["cells"] if c["cell_type"] == "code"]
            path_cell = next(i for i, s in enumerate(codes) if "sys.path.append" in s)
            check = next(i for i, s in enumerate(codes) if "environment_report()" in s)
            install = next(i for i, s in enumerate(codes) if '"install"' in s)
            self.assertTrue(path_cell < check < install, name)


if __name__ == "__main__":
    unittest.main()
