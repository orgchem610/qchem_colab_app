"""
qchem_colab_app.gui
-------------------
画面の層。ノートブックは、このパッケージの画面(pyscf_screen・uma_screen)を呼び出す。

    共通の画面部品(計算エンジンのパッケージをimportしない):
        parts.py          複合部品(構造ファイルの入力・エネルギーグラフと構造表示・振動・ダウンロード・電荷・スピン多重度)
        inputs.py         入力まわりの関数(アップロードされたファイルの取り出し・読み込みと検証・電荷の表示と読み取り)
        outputs.py        出力まわりの関数(ダウンロード名・ダウンロード項目)
        colab_widgets.py  ブラウザ側JavaScript ↔ Colabのコールバック(ドロップ領域・コールバック登録)
        energy_plot.py    クリックできるエネルギー収束グラフ(SVG)
        plot_common.py    構造・振動アニメーションの3D表示(py3Dmol)
    各画面(計算エンジンのパッケージを呼び出す):
        pyscf_screen.py   PySCF版の画面
        uma_screen.py     UMA版の画面
        calculation_screen.py  上の2画面に共通する組み立てと実行の手順(基底クラス)
    計算の画面の中に置く画面:
        builder_screen.py 構造ビルダー(分子の組み立て・inputファイルの作成)

このファイルでは、何もimportしない(パッケージを読み込んだだけで、ipywidgetsが必要にならないようにするため)。
"""
