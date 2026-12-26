"""
gui.purpose_views
-----------------
「計算目的」ごとの、結果の表示(「③ 可視化」の欄)と、構造のダウンロード項目。PySCF版・UMA版で共通。

各クラスは、次を持つ。
    widget                 : 「③ 可視化」に置くウィジェット
    reset()                : 表示を消す
    show(result)           : 計算結果を表示する
    download_items(result) : 構造のダウンロード項目(parts.DownloadPanel.show の形式)

計算目的を追加するときは、クラスを足して、create_views に config/purposes.yaml と同じ key で登録する。
計算エンジンのパッケージは、importしない。
"""

import ipywidgets as widgets

from qchem_colab_app.common_backend import energy
from qchem_colab_app.gui import outputs, parts


class OptimizationView:
    """構造最適化の結果の表示。エネルギー収束グラフと、振動アニメーション。"""

    def __init__(self, callback_prefix, step_label=None, structure_renderer=None):
        self.energy_viewer = parts.EnergyStructureViewer(
            callback_prefix=callback_prefix, step_label=step_label, structure_renderer=structure_renderer)
        self.vib_viewer = parts.VibrationViewer()
        self.widget = widgets.VBox([self.energy_viewer.widget, self.vib_viewer.widget])

    def reset(self):
        self.energy_viewer.reset()
        self.vib_viewer.reset()

    def show(self, result):
        self.energy_viewer.show(result.opt_result)
        self.vib_viewer.setup(result.freq_result, result.final_symbols, result.final_coords)

    def download_items(self, result):
        return outputs.xyz_download_items(result.final_xyz_path, result.traj_xyz_path)


class SinglePointView:
    """エネルギー一点計算の結果の表示。全エネルギー。"""

    def __init__(self):
        self.widget = widgets.HTML()

    def reset(self):
        self.widget.value = ""

    def show(self, result):
        hartree = result.sp_result.energy_hartree
        self.widget.value = (f"<b>全エネルギー</b><br>{hartree:.8f} Hartree"
                             f"({hartree * energy.HARTREE_TO_EV:.6f} eV)")

    def download_items(self, result):
        return outputs.single_point_download_items(result.xyz_path)


def create_views(callback_prefix, step_label=None, structure_renderer=None):
    """計算目的の key ごとの表示を作る。引数は、構造最適化の表示(OptimizationView)に渡す。"""
    return {
        "geometry_optimization": OptimizationView(callback_prefix, step_label, structure_renderer),
        "single_point": SinglePointView(),
    }
