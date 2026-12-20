"""
qchem_colab_app.gui.builder_screen
----------------------------------
構造ビルダー(インプットファイル作成)の画面。計算の画面(pyscf_screen)の
「① 構造ファイルと計算条件」の直前に置く。

構造の編集は builder_backend が行い、この画面は、ファイルの受取り、編集表示(gui/builder_view.py)の描画、
電荷・スピン多重度の入力、「①への設定」とダウンロードを受け持つ。計算エンジンは呼び出さない。
「①への設定」の処理は、呼び出し側が on_apply(中身, ファイル名, 電荷, 多重度) として渡す。
「①」「③」の構造表示を、ビルダーと同じ見た目にする部品(StructurePreview)も持つ。
"""

import html
import os
import tempfile

import ipywidgets as widgets
from IPython.display import display, clear_output, JSON

from qchem_colab_app.builder_backend import molecule, session
from qchem_colab_app.common_backend import (config_loader, elements, gamess_input, io_reader,
                                            version, writer_xyz)
from qchem_colab_app.gui import builder_view, colab_widgets, inputs, outputs, parts, plot_common

_OPEN_LABEL = "構造ビルダーを開く"
_CLOSE_LABEL = "構造ビルダーを閉じる"


class StructurePreview:
    """「① 構造ファイルと計算条件」「③ 可視化」の構造表示を、ビルダーと同じ見た目で作る部品。

    結合・結合次数は、原子間距離から推定する(ビルダーで作った構造も同じ)。原子ごとの電荷は表示しない。
    原子をクリックして選ぶと(Shift/Ctrl/Command+クリックで複数選択。Colabのみ)、1個なら元素と原子ラベル、
    2〜4個なら結合長・結合角・二面角を表示する。数値は、最後に作った表示の座標から、Python側で求める。
    1つの部品で作る表示は、1度に1つだけ使う(「①」と「③」は、別々の部品を使う)。
    """

    def __init__(self, callback_prefix="qchem_preview"):
        self._coords = None
        self._callback = colab_widgets.register_callback(self._on_request, prefix=callback_prefix)

    def render(self, symbols, coords):
        """元素記号と座標[Å]から、表示専用のview(py3Dmol)を作る。"""
        tolerance = config_loader.load_yaml("builder.yaml")["bond_tolerance_angstrom"]
        mol = molecule.from_atoms(symbols, coords, tolerance=tolerance)
        self._coords = mol.coords
        return builder_view.render_structure_view(builder_view.build_state(mol), callback_name=self._callback)

    def render_structure(self, structure):
        """共通の構造(common_backend.io_reader.Structure)から、表示専用のviewを作る。"""
        return self.render(structure.symbols, structure.coords)

    def _on_request(self, request):
        """JavaScriptから呼ばれる。`measure_selection` の要求に、選んだ原子の数値を返す。"""
        if (self._coords is None or not isinstance(request, dict)
                or request.get("op") != "measure_selection"):
            return JSON({"measure": None, "error": ""})
        return JSON(builder_view.measure_selection_response(self._coords, request.get("indices")))


class ConditionSync:
    """.inp と構造ビルダーが指定した電荷・スピン多重度を、「①」の入力欄に反映する。

    .inp(GAMESSのインプットファイル)と構造ビルダーは、構造と一緒に電荷・スピン多重度を指定する
    (.inpの指定を無視すると、+2のカチオン等が中性のまま計算されても、電子数の検証で気づけない)。
    その値を変えないまま別のファイルを選んだ場合は、前の構造の値が残らないように、既定値に戻す。
    """

    def __init__(self, charge_input, mult_input, default_charge, default_multiplicity):
        self._charge_input = charge_input
        self._mult_input = mult_input
        self._defaults = (int(default_charge), int(default_multiplicity))
        self._specified = None   # 直前に、ファイルかビルダーが指定した (電荷, 多重度)

    def _set(self, charge, multiplicity):
        self._charge_input.set_value(charge)
        self._mult_input.widget.value = multiplicity

    def on_input_file(self, content, filename):
        """利用者がファイルを選んだときに呼ぶ(parts.StructureFileInput の on_received に渡す)。"""
        previous, self._specified = self._specified, None
        if filename.lower().endswith(".inp"):
            try:
                data = gamess_input.parse_gamess_input(content.decode("utf-8", errors="replace"))
            except ValueError:
                return   # 読み込めない理由は、構造の表示欄に出る
            self._specified = (data["charge"], data["multiplicity"])
            self._set(*self._specified)
        elif previous == (self._charge_input.value, self._mult_input.value):
            self._set(*self._defaults)

    def apply_built(self, charge, multiplicity):
        """構造ビルダーから、電荷・スピン多重度を設定する。"""
        self._specified = (charge, multiplicity)
        self._set(charge, multiplicity)


class BuilderPanel:
    """構造ビルダーの画面部品。widget を画面に置いて使う。"""

    def __init__(self, on_apply):
        self._config = config_loader.load_yaml("builder.yaml")
        self._on_apply = on_apply
        self._session = session.BuilderSession(bond_tolerance=self._config["bond_tolerance_angstrom"])
        self._open = False
        self._callback = colab_widgets.register_callback(self._on_request, prefix="qchem_builder")

        self.file_input = parts.StructureFileInput(
            callback_prefix="qchem_builder_drop", show_preview=False,
            on_received=self._on_file_received)
        self.editor_output = widgets.Output()
        self.charge_input = parts.ChargeInput()
        self.mult_input = parts.MultiplicityInput()
        self.apply_button = widgets.Button(
            description="初期構造として設定する", button_style="primary",
            layout=widgets.Layout(width="220px"))
        # 空欄のままなら、プレースホルダーと同じ名前を使う(入力欄には、既定の文字列を入れない)
        self.name_input = widgets.Text(
            value="", placeholder=self._config["default_download_name"], description="ファイル名",
            style={"description_width": "70px"}, layout=widgets.Layout(width="260px"))
        self.extension_dropdown = widgets.Dropdown(
            options=[(".xyz", ".xyz"), (".inp", ".inp")], layout=widgets.Layout(width="90px"))
        self.download_button = widgets.Button(
            description="構造をダウンロード", layout=widgets.Layout(width="180px"))
        self.message = widgets.HTML()

        self.open_button = widgets.Button(description=_OPEN_LABEL, layout=widgets.Layout(width="220px"))
        self.body = widgets.VBox([])
        self.widget = widgets.VBox([self.open_button, self.body])

        self.open_button.on_click(self._on_open_clicked)
        self.apply_button.on_click(self._on_apply_clicked)
        self.download_button.on_click(self._on_download_clicked)

    # --- 開閉と描画 -----------------------------------------------------------

    def _on_open_clicked(self, _):
        self._open = not self._open
        self.open_button.description = _CLOSE_LABEL if self._open else _OPEN_LABEL
        if not self._open:
            self.body.children = []
            with self.editor_output:
                clear_output()
            return
        self.body.children = [
            *self.file_input.widgets,
            self.editor_output,
            widgets.HBox([self.charge_input.controls, self.mult_input.widget]),
            self.charge_input.message,
            self.apply_button,
            widgets.HBox([self.name_input, self.extension_dropdown, self.download_button]),
            self.message,
        ]
        self._render()

    def _render(self):
        """現在の分子で、編集表示を作り直す(視点も構造に合わせ直す)。"""
        mol = self._session.molecule
        with self.editor_output:
            clear_output(wait=True)
            if self._callback is None:
                print("構造の編集は、Google Colabでのみ利用できます。")
                if mol.symbols:
                    plot_common.render_single_structure(mol.symbols, mol.coords).show()
                return
            builder_view.render_builder_view(
                builder_view.build_state(mol, self._session.can_undo, self._session.can_redo),
                self._callback, elements.ATOMIC_NUMBERS, self._config["default_element"],
                auto_hydrogen=self._config["auto_hydrogen"], descriptions=self._config["descriptions"],
                show_symbols=self._config["show_symbols"]).show()

    def _say(self, text, error=False):
        color = "#b42318" if error else "#167a2e"
        self.message.value = f"<span style='color:{color}'>{html.escape(text)}</span>" if text else ""

    # --- 入力欄と分子の同期 -----------------------------------------------------

    def _store_values(self):
        """電荷・スピン多重度の入力欄の値を、現在の分子に記録する。"""
        self._session.set_charge_and_multiplicity(self.charge_input.value, self.mult_input.value)

    def _show_values(self):
        """現在の分子の電荷・スピン多重度を入力欄に表示する(電子数と矛盾する多重度は直す)。"""
        mol = self._session.molecule
        multiplicity = molecule.matching_multiplicity(mol.symbols, mol.charge, mol.multiplicity)
        self._session.set_charge_and_multiplicity(mol.charge, multiplicity)
        self.charge_input.set_value(mol.charge)
        self.mult_input.widget.value = multiplicity

    # --- ファイルの読み込みと編集操作 ---------------------------------------------

    def _on_file_received(self, content, filename):
        """ファイルの構造を読み込む。成功したら、ダウンロード名の既定を、ファイル名から拡張子を除いた名前にする。"""
        try:
            structure = inputs.read_uploaded_structure(content, filename)
            charge, multiplicity = 0, 1
            if filename.lower().endswith(".inp"):
                data = gamess_input.parse_gamess_input(content.decode("utf-8", errors="replace"))
                charge, multiplicity = data["charge"], data["multiplicity"]
        except ValueError as e:
            self._say(str(e), error=True)
            return
        self._store_values()
        self._session.load(structure.symbols, structure.coords, charge, multiplicity)
        self._show_values()
        self.name_input.value = os.path.splitext(filename)[0]
        self._say("")
        self._render()

    def _on_request(self, request):
        """JavaScriptから呼ばれる。操作を反映して、新しい状態を返す。

        "measure" は、構造を変えずに、数値調整で選んだ原子の結合長・結合角・二面角を返す操作。
        "measure_selection" は、構造を変えずに、構造選択で選んだ原子(選んだ順の番号)の結合長(2個)・結合角(3個)・
        二面角(4個)を返す操作(戻り値は builder_view.measure_selection_response の辞書)。
        """
        if isinstance(request, dict) and request.get("op") == "measure_selection":
            return JSON(builder_view.measure_selection_response(
                self._session.molecule.coords, request.get("indices")))
        error, measured = "", None
        try:
            name = request.get("op")
            if name != "measure":
                self._store_values()
                self._session.apply(request)
                self._show_values()
                self._say("")
            if name in ("measure", "set_geometry"):
                measured = self._session.measure(request)
        except (ValueError, TypeError, KeyError, AttributeError) as e:
            error = str(e)
        return JSON(builder_view.build_state(
            self._session.molecule, self._session.can_undo, self._session.can_redo, error, measured))

    # --- ①への設定とダウンロード --------------------------------------------------

    def _file_stem(self):
        raw = self.name_input.value.strip() or self._config["default_download_name"]
        return outputs.sanitize_filename_stem(raw)

    def _xyz_text(self, mol):
        return writer_xyz.xyz_string(
            mol.symbols, mol.coords, f"Built with qchem_colab_app v{version.__version__}")

    def _inp_text(self, mol):
        io_reader.validate_charge_and_multiplicity(
            io_reader.Structure(list(mol.symbols), [list(c) for c in mol.coords]),
            mol.charge, mol.multiplicity)
        settings = self._config["gamess"]
        return gamess_input.format_gamess_input(
            mol.symbols, mol.coords, mol.charge, mol.multiplicity,
            title=f"Built with qchem_colab_app v{version.__version__}",
            run_type=settings["run_type"], groups=settings["groups"])

    def _on_apply_clicked(self, _):
        self._store_values()
        mol = self._session.molecule
        if not mol.symbols:
            self._say("原子がありません。構造を作成してください。", error=True)
            return
        self._on_apply(self._xyz_text(mol).encode("utf-8"), f"{self._file_stem()}.xyz",
                       mol.charge, mol.multiplicity)
        self._say("「① 構造ファイルと計算条件」に設定しました。")

    def _on_download_clicked(self, _):
        self._store_values()
        mol = self._session.molecule
        if not mol.symbols:
            self._say("原子がありません。構造を作成してください。", error=True)
            return
        extension = self.extension_dropdown.value
        try:
            text = self._inp_text(mol) if extension == ".inp" else self._xyz_text(mol)
        except io_reader.StructureError as e:
            self._say(str(e), error=True)
            return
        path = os.path.join(tempfile.mkdtemp(prefix="qchem_builder_"), self._file_stem() + extension)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        try:
            from google.colab import files as colab_files
        except ImportError:
            self._say(f"ファイルを保存しました: {path}")
            return
        colab_files.download(path)
        self._say("")
