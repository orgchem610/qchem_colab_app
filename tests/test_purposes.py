"""
tests/test_purposes.py
----------------------
common_backend.purposes(計算目的の設定と、関数の対応表の検証)の単体テスト。
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from qchem_colab_app.common_backend.purposes import validate_purpose_handlers  # noqa: E402

PURPOSES = [{"key": "a"}, {"key": "b"}]


class TestValidatePurposeHandlers(unittest.TestCase):
    def test_matching_keys_are_accepted(self):
        validate_purpose_handlers(PURPOSES, {"a": print, "b": print})

    def test_a_purpose_without_a_handler_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "関数がないkey: \\['b'\\]"):
            validate_purpose_handlers(PURPOSES, {"a": print})

    def test_a_handler_missing_from_the_config_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "設定にないkey: \\['c'\\]"):
            validate_purpose_handlers(PURPOSES, {"a": print, "b": print, "c": print})

    def test_duplicated_keys_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "重複したkey: \\['a'\\]"):
            validate_purpose_handlers([{"key": "a"}, {"key": "a"}], {"a": print})


if __name__ == "__main__":
    unittest.main()
