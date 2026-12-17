"""
common_backend.gamess_input
---------------------------
GAMESSのインプットファイル(.inp)の読み書き。画面にも計算エンジンにも依存しない。

書式は、GAMESSのマニュアル「Input Description」に従う。
    https://www.msg.chem.iastate.edu/gamess/GAMESS_Manual/docs-input.txt

読み込みで対応する範囲:
    - $DATA の対称性は C1 だけ(他の点群は、対称性で独立な原子しか書かれないため、エラーにする)
    - $CONTRL の COORD は UNIQUE(既定)・CART、UNITS は ANGS(既定)・BOHR
    - 基底関数は、$BASIS グループで指定する形式と、$DATA の中に直接書く形式の両方

読み込みで問題があれば、利用者にそのまま表示できる日本語メッセージの ValueError を送出する。
"""

import re

from qchem_colab_app.common_backend import elements

_BOHR_TO_ANGSTROM = 0.529177210903   # CODATA 2018
_SYMBOL_BY_NUMBER = {number: symbol for symbol, number in elements.ATOMIC_NUMBERS.items()}
_TITLE_LIMIT = 72                    # GAMESSは、1行の80文字目までしか読まない
# $DATAの基底関数の行のうち、スケール因子を書くと原子の行と同じ5列になりうるもの(「N21 3 1.0 1.0 1.0」等)
_SCALED_BASIS_NAMES = ("STO", "N21", "N31", "N311")


def _group_body(text, name):
    """$name から $END までの中身を返す。グループがなければ None。"""
    match = re.search(r"\$" + name + r"\b(.*?)\$END", text, re.IGNORECASE | re.DOTALL)
    return match.group(1) if match else None


def _is_number(token):
    try:
        float(token)
    except ValueError:
        return False
    return True


def _looks_like_atom(line):
    """「名前 核電荷 x y z」の形の行かどうか。"""
    fields = line.split()
    return (len(fields) == 5 and not _is_number(fields[0]) and all(_is_number(f) for f in fields[1:])
            and fields[0].upper() not in _SCALED_BASIS_NAMES)


def _parse_atom(line, scale):
    """$DATA の原子の行「名前 核電荷 x y z」を、(元素記号, [x, y, z]) にする。"""
    fields = line.split()
    if len(fields) != 5 or _is_number(fields[0]) or not all(_is_number(f) for f in fields[1:]):
        raise ValueError(f"$DATAの原子の行を読み取れません: '{line.strip()}'")
    nuclear_charge = float(fields[1])
    symbol = _SYMBOL_BY_NUMBER.get(round(nuclear_charge))
    if symbol is None or abs(nuclear_charge - round(nuclear_charge)) > 0.01:
        raise ValueError(f"対応していない核電荷です: '{line.strip()}'")
    return symbol, [float(f) * scale for f in fields[2:]]


def parse_gamess_input(text):
    """インプットファイルの文字列を読み、辞書を返す。

    辞書のキー: symbols, coords[Å], charge, multiplicity, title
    """
    text = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("!"))
    contrl = {key.upper(): value.upper() for key, value in
              re.findall(r"([A-Za-z0-9]+)\s*=\s*([^\s=,]+)", _group_body(text, "CONTRL") or "")}

    coord_type = contrl.get("COORD", "UNIQUE")
    if coord_type not in ("UNIQUE", "CART"):
        raise ValueError(f"COORD={coord_type} には対応していません(UNIQUE・CARTに対応しています)。")
    try:
        charge = int(contrl.get("ICHARG", "0"))
        multiplicity = int(contrl.get("MULT", "1"))
    except ValueError:
        raise ValueError("$CONTRLのICHARG・MULTを整数として読み取れません。")

    data = _group_body(text, "DATA")
    if data is None:
        raise ValueError("$DATAグループ($DATA から $END まで)が見つかりません。")
    lines = data.split("\n")   # [0]は「$DATA」の行の残り、[1]がタイトル、[2]が対称性
    if len(lines) < 3 or lines[2].split()[:1] not in (["C1"], ["c1"]):
        raise ValueError("$DATAの対称性は、C1だけに対応しています。")

    scale = _BOHR_TO_ANGSTROM if contrl.get("UNITS") == "BOHR" else 1.0
    has_basis_group = _group_body(text, "BASIS") is not None
    symbols, coords = [], []
    expect_atom = True
    for line in lines[3:]:
        if not line.strip():
            expect_atom = True
            continue
        # $BASISがない場合は、原子の行の後に基底関数の行が続き、空行で次の原子に移る。
        # 基底関数を省いて原子の行が続くファイルもあるため、原子の行の形の行は、必ず原子として読む
        if expect_atom or has_basis_group or _looks_like_atom(line):
            symbol, position = _parse_atom(line, scale)
            symbols.append(symbol)
            coords.append(position)
            expect_atom = False
    if not symbols:
        raise ValueError("$DATAに原子がありません。")
    return {"symbols": symbols, "coords": coords, "charge": charge,
            "multiplicity": multiplicity, "title": lines[1].strip()}


def format_gamess_input(symbols, coords, charge=0, multiplicity=1, title="",
                        run_type="OPTIMIZE", groups=()):
    """構造と電荷・スピン多重度から、インプットファイルの文字列を作る。

    groups は、$CONTRL以外に出力するグループの行(例: "$BASIS GBASIS=N21 NGAUSS=3 $END")。
    スピン多重度が1ならRHF、2以上ならUHFにする。
    """
    scf_type = "RHF" if multiplicity == 1 else "UHF"
    safe_title = title.encode("ascii", "replace").decode("ascii").replace("\n", " ")[:_TITLE_LIMIT]
    lines = [f" $CONTRL SCFTYP={scf_type} RUNTYP={run_type} ICHARG={charge} "
             f"MULT={multiplicity} COORD=UNIQUE $END"]
    lines += [f" {group.strip()}" for group in groups]
    lines += [" $DATA", safe_title or "molecule", "C1"]
    for symbol, (x, y, z) in zip(symbols, coords):
        number = float(elements.ATOMIC_NUMBERS[symbol])
        lines.append(f"{symbol:<2s} {number:6.1f} {x:15.8f} {y:15.8f} {z:15.8f}")
    lines.append(" $END")
    return "\n".join(lines) + "\n"
