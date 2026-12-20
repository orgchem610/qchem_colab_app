"""
qchem_colab_app.gui.builder_view
--------------------------------
構造ビルダーの3D表示と操作部分(py3Dmol + gui/builder_editor.js)を作る。

構造の表示は、py3Dmolが組み立てるスクリプトに、builder_editor.js を追記して描く
。JavaScriptは、操作の受付・当たり判定・表示だけを行い、
構造の変更は、Colabのコールバックを通して、Python側(builder_backend)で行う。
選んだ原子の結合長・結合角・二面角も、同じコールバックでPython側(common_backend.geometry)が計算する
(measure_selection_response)。
"""

import json
import os

from qchem_colab_app.common_backend import geometry
from qchem_colab_app.gui import plot_common
from qchem_colab_app.gui.colab_widgets import check_safe_id

_SCRIPT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "builder_editor.js")


def build_state(mol, can_undo=False, can_redo=False, error="", measure=None):
    """分子を、JavaScriptに渡す辞書にする。

    mol は、symbols・coords・bonds・formal_charges を持つ分子(builder_backend.molecule.Molecule)。
    measure は、数値調整で選んでいる原子の (種類, 値)。
    """
    return {
        "atoms": [{"elem": symbol, "x": x, "y": y, "z": z, "q": charge,
                   "r": plot_common.base_sphere_radius(symbol)}
                  for symbol, (x, y, z), charge in zip(mol.symbols, mol.coords, mol.formal_charges)],
        "bonds": [list(bond) for bond in mol.bonds],
        "canUndo": bool(can_undo),
        "canRedo": bool(can_redo),
        "error": error,
        "measure": {"kind": measure[0], "value": measure[1]} if measure else None,
    }


def render_builder_view(state, callback_name, element_symbols, default_element,
                        auto_hydrogen=False, descriptions=None, show_symbols=True, width=500, height=400):
    """ビルダーの表示(py3Dmolのview)を作る。

    state は build_state() の辞書、callback_name は操作を受け取るColabのコールバックの登録名、
    element_symbols は周期表に出す元素記号(原子番号の順)。auto_hydrogen は、
    「自動で水素原子を追加・削除する」の最初の状態。descriptions は、選択中のボタンとモードの機能名と説明
    (config/builder.yaml の descriptions)。show_symbols は、「元素記号を表示する」の最初の状態。
    """
    return _view({
        "callback": check_safe_id(callback_name, "callback_name"),
        "state": state,
        "elements": list(element_symbols),
        "defaultElement": default_element,
        "autoHydrogen": bool(auto_hydrogen),
        "descriptions": descriptions or {},
        "showSymbols": bool(show_symbols),
    }, width, height)


def render_structure_view(state, width=500, height=400, callback_name=None):
    """表示専用のview(ビルダーと同じ見た目で、元素記号と結合次数を表示する)を作る。

    原子ごとの電荷は表示しない。原子は、クリックで選べる(Shift/Ctrl/Command+クリックで複数選択)。
    callback_name は、選んだ原子の結合長・結合角・二面角を求めるColabのコールバックの登録名
    (`{"op": "measure_selection", "indices": [...]}` を受け取り、measure_selection_response() の辞書を返すもの)。
    省略すると(Colab以外)、1個選んだときの元素と原子ラベルだけを表示する。
    """
    atoms = [{**atom, "q": 0} for atom in state["atoms"]]
    config = {"readOnly": True, "state": {**state, "atoms": atoms}, "elements": [],
              "defaultElement": "", "autoHydrogen": False}
    if callback_name is not None:
        config["callback"] = check_safe_id(callback_name, "callback_name")
    return _view(config, width, height)


def measure_selection_response(coords, indices):
    """選んだ原子(選んだ順の番号)の結合長・結合角・二面角を求めて、JavaScriptに返す辞書にする。

    2個は結合長、3個は2番目が頂点の結合角、4個は二面角(common_backend.geometry.measure_selection)。
    戻り値は `{"measure": {"kind": 種類, "value": 値} または None, "error": エラー文(なければ空)}`。
    種類は geometry.DISTANCE・ANGLE・DIHEDRAL。求められないとき(原子が同じ位置・一直線上など)は、
    measure を None にして、理由を error に入れる。
    """
    if not isinstance(indices, (list, tuple)):
        return {"measure": None, "error": "選んだ原子の番号を読み取れません。"}
    try:
        measured = geometry.measure_selection(coords, indices)
    except (ValueError, TypeError) as e:
        return {"measure": None, "error": str(e)}
    if measured is None:
        return {"measure": None, "error": ""}
    return {"measure": {"kind": measured[0], "value": measured[1]}, "error": ""}


def _view(config, width, height):
    import py3Dmol

    config = {**config, "baseStyle": plot_common._BASE_STYLE, "selectedStyle": plot_common._SELECTED_STYLE}
    with open(_SCRIPT_PATH, "r", encoding="utf-8") as f:
        script = f.read()
    view = py3Dmol.view(width=width, height=height)
    # "<" は、HTMLのscript要素を閉じる文字列にならないように置き換える
    view.startjs += (script + "\nqchemBuilder(viewer_UNIQUEID, "
                     + json.dumps(config).replace("<", "\\u003c") + ");\n")
    return view
