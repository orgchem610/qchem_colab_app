"""
uma_backend.uma_notice
------------------
UMAのライセンス・利用規定・引用に関する、一次情報へのリンク。

【方針】
    我々の解釈や要約を加えず、一次情報(ライセンス全文・モデルカード)の所在だけを、エンドユーザーに伝える。
    ライセンスの条文の意味や、どのような場合に何をすべきかは、ここでは説明しない。
    論文を引用するかどうか、どのように引用するかも、プログラムからは指示せず、
    利用者が一次情報(モデルカードに、引用の依頼と書誌がある)を読んで判断する。
    そのため、論文のURLや書誌は、このモジュールに持たない。

【どこに表示するか】
    - ノートブック(ColabApp_UMA.ipynb)の冒頭にだけ表示する。GUI(gui/uma_screen.py)には表示しない。
      ノートブックのリンクは、このモジュールの定数と同じものに保つ
      (tests/test_uma_notebook.py が、リンクが一致していることと、引用の指示が書かれていないことを確認する)。
    - 計算ログのファイルの末尾に、同じ一次情報へのリンクを記載する(notice_text)。

【一次情報】(確認日: 2026-10-10)
    ライセンス : https://huggingface.co/facebook/UMA/blob/main/LICENSE (FAIR Chemistry License v1)
    モデルカード: https://huggingface.co/facebook/UMA (Acceptable Use Policy・引用の依頼を含む)
"""

UMA_LICENSE_NAME = "FAIR Chemistry License v1"
LICENSE_URL = "https://huggingface.co/facebook/UMA/blob/main/LICENSE"
MODEL_CARD_URL = "https://huggingface.co/facebook/UMA"
FAIRCHEM_URL = "https://github.com/facebookresearch/fairchem"


def notice_text():
    """計算ログの末尾に入れる、一次情報へのリンク(プレーンテキスト)。引用の指示は書かない。"""
    return "\n".join([
        "[UMAのライセンスと引用]",
        "UMAの利用・引用にあたっては、以下の一次情報をご確認ください。",
        f"- ライセンス({UMA_LICENSE_NAME}): {LICENSE_URL}",
        f"- Acceptable Use Policy・モデルカード: {MODEL_CARD_URL}",
    ])
