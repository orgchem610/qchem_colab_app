"""
tests/screen_harness.py
-----------------------
画面(gui.pyscf_screen・gui.uma_screen)のテストで共通に使う補助。
実物の ipywidgets で画面を組み立て、ファイルの設定・ボタンの操作を行い、print の出力を集める。
"""

import contextlib
import datetime
import importlib.util
import io
import tempfile
import unittest
from unittest import mock

HAS_GUI = all(importlib.util.find_spec(name) for name in ("ipywidgets", "py3Dmol", "IPython"))
WATER_XYZ = b"3\nwater\nO 0.0 0.0 0.0\nH 0.96 0.0 0.0\nH -0.24 0.93 0.0\n"
RUN_BUTTON = "計算を実行する"


def _walk(widget):
    yield widget
    for child in getattr(widget, "children", ()):
        yield from _walk(child)


class ScreenTestCase(unittest.TestCase):
    """open_screen() で画面を開き、upload()・click()・output() で操作と確認をする。"""

    def open_screen(self, screen_module):
        """画面を組み立てる。構造ビルダーが計算の画面に構造を渡す関数は、self.apply_built に残す。"""
        from qchem_colab_app.gui import builder_screen

        out_dir = tempfile.TemporaryDirectory()
        self.addCleanup(out_dir.cleanup)
        self.out_dir = out_dir.name
        self.buffer = io.StringIO()
        real_panel = builder_screen.BuilderPanel

        def panel(on_apply, *args, **kwargs):
            self.apply_built = on_apply
            return real_panel(on_apply, *args, **kwargs)

        for patcher in (mock.patch.object(tempfile, "tempdir", out_dir.name),
                        mock.patch.object(builder_screen, "BuilderPanel", panel)):
            patcher.start()
            self.addCleanup(patcher.stop)
        redirect = contextlib.redirect_stdout(self.buffer)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)
        self.nodes = list(_walk(screen_module.build_app()))

    def widgets_of(self, kind):
        return [n for n in self.nodes if isinstance(n, kind)]

    def button(self, label):
        import ipywidgets as widgets
        return next(n for n in self.widgets_of(widgets.Button) if n.description == label)

    def upload(self, content=WATER_XYZ, name="water.xyz"):
        import ipywidgets as widgets
        self.widgets_of(widgets.FileUpload)[-1].value = (
            {"name": name, "type": "", "size": len(content), "content": memoryview(content),
             "last_modified": datetime.datetime.now()},)

    def click(self, label=RUN_BUTTON):
        """ボタンを押し、押したあとに出力された文字列を返す。"""
        start = len(self.buffer.getvalue())
        self.button(label).click()
        return self.buffer.getvalue()[start:]
