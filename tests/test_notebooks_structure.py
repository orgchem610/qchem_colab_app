"""
tests/test_notebooks_structure.py
---------------------------------
ColabApp.ipynb / ColabApp_UMA.ipynb の、セルの番号の並びと、特定のセルの位置の確認。
ノートブックをColabで編集・保存し直したときに、番号の飛びや、セルの順序の乱れがないかを検知する。
Colab上での実際の動作の確認の代わりにはならない。
"""

import json
import os
import re
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

EXPECTED_NUMBERS = {
    "ColabApp.ipynb": ["1-a", "1-b", "1-c", "2-a", "2-b", "2-c", "3", "4", "5"],
    "ColabApp_UMA.ipynb": ["1-a", "1-b", "1-c", "2", "3-a", "3-b", "3-c", "4", "5", "6"],
}


def _cells(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        cells = json.load(f)["cells"]
    for index, cell in enumerate(cells):
        cell["text"] = "".join(cell["source"])
        cell["index"] = index
    return cells


def _code(name):
    return [c for c in _cells(name) if c["cell_type"] == "code"]


class TestCellNumbers(unittest.TestCase):
    def test_code_cells_are_numbered_in_order(self):
        for name, expected in EXPECTED_NUMBERS.items():
            numbers = [re.match(r"#@title (\S+?)\.", c["text"]).group(1) for c in _code(name)]
            self.assertEqual(numbers, expected, name)

    def test_every_code_cell_is_valid_python(self):
        for name in EXPECTED_NUMBERS:
            for cell in _code(name):
                lines = [ln for ln in cell["text"].splitlines() if not ln.lstrip().startswith(("!", "%"))]
                compile("\n".join(lines), f"{name} cell {cell['index']}", "exec")


class TestFetchCell(unittest.TestCase):
    def test_the_first_code_cell_fetches_the_code(self):
        for name in EXPECTED_NUMBERS:
            first = _code(name)[0]["text"]
            self.assertTrue(first.startswith("#@title 1-a. コードを取得する"), name)
            self.assertIn("clone", first)
            self.assertIn("BRANCH", first)

    def test_branches_and_tags_are_listed_only_when_the_fetch_fails(self):
        for name in EXPECTED_NUMBERS:
            code = _code(name)
            self.assertEqual([c["index"] for c in code if "ls-remote" in c["text"]], [code[0]["index"]], name)
            fail_function = re.search(r"def fail\(.*?raise RuntimeError", code[0]["text"], re.S)
            self.assertIsNotNone(fail_function, name)
            self.assertIn("print_branches_and_tags()", fail_function.group(0), name)
            # 一覧を表示する関数は、fail() 以外から呼ばれない
            self.assertEqual(len(re.findall(r"^\s+print_branches_and_tags\(\)", code[0]["text"], re.M)), 1, name)


class TestWidgetCell(unittest.TestCase):
    def test_the_widget_cell_is_in_the_setup_section_after_the_install(self):
        for name in EXPECTED_NUMBERS:
            cells = _cells(name)
            widget = [c for c in cells if c["cell_type"] == "code" and "enable_custom_widget_manager" in c["text"]]
            self.assertEqual(len(widget), 1, name)
            install = [c for c in cells if c["cell_type"] == "code" and '"install"' in c["text"]]
            execution = next(c for c in cells if c["text"].startswith("## II. Execution Section"))
            self.assertLess(max(c["index"] for c in install), widget[0]["index"], name)
            self.assertLess(widget[0]["index"], execution["index"], name)


if __name__ == "__main__":
    unittest.main()
