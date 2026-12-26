"""
common_backend.purposes
-----------------------
「計算目的」の設定(config/purposes.yaml)と、実行する関数の対応表が一致することを検証する。

画面にも計算エンジンにも依存しない。
"""


def validate_purpose_handlers(purposes, handlers):
    """purposes(YAMLの項目のリスト)の key と、handlers(key -> 関数)の key が一致することを確認する。

    Raises
    ------
    ValueError : key の重複、関数がない key、設定にない key があるとき
    """
    keys = [p["key"] for p in purposes]
    duplicated = sorted({k for k in keys if keys.count(k) > 1})
    missing = sorted(set(keys) - set(handlers))
    unlisted = sorted(set(handlers) - set(keys))
    if duplicated or missing or unlisted:
        raise ValueError(
            "計算目的の設定と、実行する関数の対応表が一致しません。"
            f"重複したkey: {duplicated}、関数がないkey: {missing}、設定にないkey: {unlisted}")
