"""
tests/test_purpose_views.py
---------------------------
gui.purpose_views(計算目的ごとの結果の表示)の単体テスト。実物の ipywidgets を使う。
結果を表示した状態は、tests/test_pyscf_screen.py が、実際の計算で確認する。
ipywidgets・py3Dmol・IPythonがない環境では、スキップする。
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import screen_harness as harness  # noqa: E402
from qchem_colab_app.common_backend.config_loader import load_yaml  # noqa: E402


@unittest.skipUnless(harness.HAS_GUI, "ipywidgets・py3Dmol・IPythonのいずれかがないためスキップ")
class TestViews(unittest.TestCase):
    def setUp(self):
        from qchem_colab_app.gui import purpose_views
        self.views = purpose_views.create_views(callback_prefix="test_views")

    def test_every_purpose_in_the_config_has_a_view(self):
        keys = [p["key"] for p in load_yaml("purposes.yaml")]
        self.assertEqual(sorted(keys), sorted(self.views))

    def test_every_view_can_be_reset_before_any_result(self):
        for view in self.views.values():
            view.reset()

    def test_reset_clears_the_energy(self):
        view = self.views["single_point"]
        view.widget.value = "前回の値"
        view.reset()
        self.assertEqual(view.widget.value, "")


if __name__ == "__main__":
    unittest.main()
