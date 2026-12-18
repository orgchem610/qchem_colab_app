"""
qchem_colab_app.gui.builder_screen
----------------------------------
構造ビルダー(インプットファイル作成)の画面。計算の画面(pyscf_screen)の
「① 構造ファイルと計算条件」の直前に置く。

構造の編集は builder_backend が行い、この画面は、ファイルの受取り、編集表示(gui/builder_view.py)の描画、
電荷・スピン多重度の入力、「①への設定」とダウンロードを受け持つ。計算エンジンは呼び出さない。
「①への設定」の処理は、呼び出し側が on_apply(中身, ファイル名, 電荷, 多重度, 結合) として渡す。
「①」の構造表示を、ビルダーと同じ見た目にする関数(render_structure_preview)も持つ。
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


def render_structure_preview(structure, bonds=None):
    """「① 構造ファイルと計算条件」の構造表示を、ビルダーと同じ見た目で作る。

    bonds はビルダーで指定した結合。None の場合(ファイルを選んだ場合)は、原子間距離から推定する。
    原子ごとの電荷は表示しない。
    """
    if bonds is None:
        tolerance = config_loader.load_yaml("builder.yaml")["bond_tolerance_angstrom"]
        mol = molecule.from_atoms(structure.symbols, structure.coords, tolerance=tolerance)
    else:
        mol = molecule.Molecule(tuple(structure.symbols),
                                tuple(tuple(position) for position in structure.coords), tuple(bonds))
    return builder_view.render_structure_view(builder_view.build_state(mol))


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
        self.name_input = widgets.Text(
            value=self._config["default_download_name"],
            placeholder=self._config["default_download_name"], description="ファイル名",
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
                auto_hydrogen=self._config["auto_hydrogen"]).show()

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
        self._say("")
        self._render()

    def _on_request(self, request):
        """JavaScriptから呼ばれる。操作を反映して、新しい状態を返す。

        "measure" は、構造を変えずに、選んだ原子の結合長・結合角・二面角を返す操作。
        """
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
                       mol.charge, mol.multiplicity, mol.bonds)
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
