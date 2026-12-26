"""
common_backend.single_point
---------------------------
エネルギー一点計算の結果を入れる入れ物(PySCF版・UMA版で共通)。

PySCFにも、ASEにも、UMAにも依存しない。構造最適化の結果
(common_backend/optimization.py の OptimizationResult)と同じ構成である。
"""


class SinglePointResult:
    """エネルギー一点計算の結果。

    symbols         : 元素記号のリスト 例: ["O", "H", "H"]
    coords          : 座標 [Å]。要素は [x, y, z]
    energy_hartree  : 全エネルギー [Hartree]
    elapsed_seconds : 所要時間 [秒]
    """

    def __init__(self):
        self.symbols = []
        self.coords = []
        self.energy_hartree = None
        self.elapsed_seconds = 0.0
