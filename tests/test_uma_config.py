"""
tests/test_uma_config.py
------------------------
config/uma_defaults.yaml と config/uma_models.yaml のスキーマ(必要な項目・値の型・
他ファイルとの整合性)のテスト。設定ファイルを編集して項目を消したり、
存在しない最適化アルゴリズムを指定したりしたときに、実行前に気づけるようにする。
"""

import os
import re
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from qchem_colab_app.common_backend.config_loader import load_yaml  # noqa: E402
from qchem_colab_app.uma_backend import uma_engine, uma_optimize  # noqa: E402

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


class TestUmaDefaults(unittest.TestCase):
    def setUp(self):
        self.cfg = load_yaml("uma_defaults.yaml")

    def test_required_sections_exist(self):
        for section in ("gui_defaults", "uma", "geometry_optimization", "frequency", "validation"):
            self.assertIn(section, self.cfg)

    def test_gui_defaults(self):
        gui = self.cfg["gui_defaults"]
        self.assertIsInstance(gui["charge"], int)
        self.assertGreaterEqual(gui["multiplicity"], 1)
        self.assertIsInstance(gui["do_frequency"], bool)

    def test_default_model_is_one_of_the_listed_models(self):
        keys = [m["key"] for m in load_yaml("uma_models.yaml")]
        self.assertIn(self.cfg["gui_defaults"]["model"], keys)

    def test_task_name_is_set(self):
        self.assertTrue(self.cfg["uma"]["task_name"])

    def test_inference_setting_is_one_fairchem_accepts(self):
        # fairchem-core 2.27.0以降は、推論モードの指定が必須で、古い名前("default"など)は、このアプリでは使わない
        self.assertIn(self.cfg["uma"]["inference_settings"], uma_engine.INFERENCE_SETTINGS)

    def test_the_default_inference_setting_runs_on_any_gpu(self):
        # UMA Nitro(md・md_high_precision)は、A100以上のGPUだけで動く。既定は、T4でも動くモードにする
        self.assertIn(self.cfg["uma"]["inference_settings"], ("single_point", "single_point_fp64"))

    def test_the_required_fairchem_version_accepts_the_inference_setting_names(self):
        with open(os.path.join(REPO_ROOT, "requirements-uma.txt"), encoding="utf-8") as f:
            lines = [ln for ln in f.read().splitlines() if ln.startswith("fairchem-core")]
        self.assertEqual(len(lines), 1)
        lower = re.search(r">=\s*(\d+)\.(\d+)", lines[0])
        self.assertIsNotNone(lower, lines[0])
        self.assertGreaterEqual((int(lower.group(1)), int(lower.group(2))), (2, 27))

    def test_optimizer_settings_are_valid(self):
        opt = self.cfg["geometry_optimization"]
        self.assertIn(opt["optimizer"], uma_optimize.ALLOWED_OPTIMIZERS)
        self.assertGreater(opt["fmax_ev_per_angstrom"], 0)
        self.assertGreaterEqual(opt["max_steps"], 1)

    def test_frequency_and_validation_settings_are_positive(self):
        freq = self.cfg["frequency"]
        for key in ("displacement_angstrom", "warn_natoms", "small_imaginary_cm1"):
            self.assertGreater(freq[key], 0)
        self.assertGreater(self.cfg["validation"]["min_interatomic_distance_angstrom"], 0)


class TestUmaModels(unittest.TestCase):
    def setUp(self):
        self.models = load_yaml("uma_models.yaml")

    def test_every_model_has_label_and_key(self):
        self.assertGreaterEqual(len(self.models), 1)
        for m in self.models:
            self.assertTrue(m["label"])
            self.assertTrue(m["key"])

    def test_keys_are_unique(self):
        keys = [m["key"] for m in self.models]
        self.assertEqual(len(keys), len(set(keys)))

    def test_archived_model_is_not_offered(self):
        # uma-s-1(初版)はモデルカード上でアーカイブ扱い(既知の不具合あり)のため載せない
        self.assertNotIn("uma-s-1", [m["key"] for m in self.models])


class TestMissingFile(unittest.TestCase):
    def test_missing_yaml_raises_a_helpful_error(self):
        with self.assertRaises(FileNotFoundError) as ctx:
            load_yaml("does_not_exist.yaml")
        self.assertIn("config/", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
