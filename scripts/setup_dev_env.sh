#!/bin/bash
# scripts/setup_dev_env.sh
# ------------------------
# 手元(Mac)の単体テスト用の仮想環境(.venv)を、`main`ブランチのlockファイル
# (requirements-lock.txt・requirements-uma-lock.txt)から作る。
#
# lockファイルは`main`にだけ存在し、`develop`・`feature/*`には存在しない。そのため、どのブランチにいても、
# `git show origin/main:ファイル名`で、`main`のlockファイルを読む(ブランチを切り替えなくてよい)。
#
# lockファイルは、Colab(Linux)で生成した記録のため、Macに入れられないパッケージ(GPU4PySCF・CUDA関連など)は
# 除き、`+cu128`のようなローカルバージョンは外す。PySCF版とUMA版のlockファイルで、同じパッケージの版が
# 違うときは、新しい版を使い、警告を出す。
# 単体テストで実物を使う ipython・ipywidgets は、lockファイルになくても入れる(版は指定しない)。
#
# lockファイルの版には、Mac用のビルド済みパッケージ(wheel)がまだないものがある(Colab用のLinux版だけが
# 公開されている場合など)。その版をソースからビルドしようとすると、時間がかかるうえ、失敗することがある
# (例: PySCFのビルドで cmake が失敗する)。そのため、lockの版(==)を「その版以下」(<=)として、ビルド済みの
# パッケージを優先して(--prefer-binary)入れる。lockの版と違う版が入ったときは、警告を出す。
# pyscf は、ソースビルドに失敗するため、ビルド済みのパッケージだけを使う(--only-binary pyscf)。
# 「<=」だけでは版が下がりすぎる(例: fairchem-core が、UMA版に必要な2.27より古くなる)ため、作業中のブランチの
# requirements.txt・requirements-uma.txt の下限・上限も、同時に指定する。lockの版が下限より古い場合は、lockの版を使わない。
#
# 使い方(リポジトリ直下で):
#   bash scripts/setup_dev_env.sh              .venvを作る(あれば更新する)
#   bash scripts/setup_dev_env.sh --recreate   .venvを削除して、作り直す
#   bash scripts/setup_dev_env.sh --dry-run    インストールせず、入れるパッケージの一覧を表示する
#   bash scripts/setup_dev_env.sh --test       作った後に、単体テストを実行する
#   bash scripts/setup_dev_env.sh --ref REF    `origin/main`の代わりに、別の参照(タグなど)のlockファイルを使う
# Pythonの版は、config/colab_runtime.yaml の runtime.python(Colabのランタイムと同じ版。例: 3.13)から読み、
# その版のPython(python3.13 など)で .venv を作る。Colabのランタイムが更新されて、Pythonの版が変わったら、
# その設定を更新して、--recreate を付けて実行する。
# 環境変数 PYTHON で、Pythonの実行ファイルを変えられる(設定ファイルの版より優先する)。

set -euo pipefail

REF="origin/main"
RECREATE=0
DRY_RUN=0
RUN_TESTS=0

usage() {
  sed -n '2,/^set -euo/p' "$0" | sed -e '$d' -e 's/^# \{0,1\}//'
}

while [ $# -gt 0 ]; do
  case "$1" in
    --recreate) RECREATE=1 ;;
    --dry-run) DRY_RUN=1 ;;
    --test) RUN_TESTS=1 ;;
    --ref)
      if [ $# -lt 2 ]; then echo "エラー: --ref には参照名が必要です" >&2; exit 2; fi
      REF="$2"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "エラー: 不明な引数です: $1(--help で使い方を表示します)" >&2; exit 2 ;;
  esac
  shift
done

if ! ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"; then
  echo "エラー: Gitのリポジトリの中で実行してください。" >&2
  exit 1
fi
cd "$ROOT"

# .venvを有効にしたまま実行すると、python3.x が .venv の中を指し、--recreate で削除した後に使えなくなるため、PATHから外す
CLEAN_PATH=""
IFS=':' read -r -a path_dirs <<< "$PATH"
for dir in "${path_dirs[@]}"; do
  if [ -n "$dir" ] && ! [ "$dir" -ef "$ROOT/.venv/bin" ]; then
    CLEAN_PATH="${CLEAN_PATH:+$CLEAN_PATH:}$dir"
  fi
done
PATH="$CLEAN_PATH"

PY_VERSION=""
if [ -z "${PYTHON:-}" ]; then
  CONFIG="$ROOT/config/colab_runtime.yaml"
  if [ ! -f "$CONFIG" ]; then
    echo "エラー: config/colab_runtime.yaml がないため、Pythonの版を読めません。環境変数 PYTHON で指定してください。" >&2
    exit 1
  fi
  # runtime.python(メジャー.マイナー)の行。expected_environment の python(3.12.13のような完全な版)は、対象外
  PY_VERSION="$(sed -n 's/^  python: *"\([0-9][0-9]*\.[0-9][0-9]*\)".*/\1/p' "$CONFIG" | head -1)"
  if [ -z "$PY_VERSION" ]; then
    echo "エラー: config/colab_runtime.yaml の runtime.python(例: \"3.12\")を読めません。" >&2
    exit 1
  fi
  PYTHON="python$PY_VERSION"
fi
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "エラー: $PYTHON が見つかりません。Colabのランタイムと同じ版のPythonを入れてください(例: brew install python@${PY_VERSION:-3.13})。" >&2
  exit 1
fi

if [ "$REF" = "origin/main" ]; then
  git fetch origin main --quiet || echo "警告: origin/main を取得できませんでした(オフライン?)。手元の origin/main を使います。" >&2
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# --- lockファイルを、REFから取り出す(なければ、作業中のブランチのrequirementsで代用する) ---
for name in requirements-lock.txt requirements-uma-lock.txt; do
  if git cat-file -e "$REF:$name" 2>/dev/null; then
    git show "$REF:$name" > "$TMP/$name"
    echo "$REF の $name を使います。" >&2
  else
    base="${name%-lock.txt}.txt"
    echo "警告: $REF に $name がないため、作業中のブランチの $base(版の下限だけの指定)を使います。" >&2
    cp "$base" "$TMP/$name"
  fi
done

# --- Macに入れられないものを除き、2つのlockファイルを1つにまとめる ---
"$PYTHON" - "$TMP/requirements-lock.txt" "$TMP/requirements-uma-lock.txt" \
  requirements.txt requirements-uma.txt > "$TMP/merged.txt" <<'PY'
import re
import sys

# Colab(Linux・NVIDIA GPU)専用で、Macに入れられないパッケージ
EXCLUDE = re.compile(r"^(gpu4pyscf.*|cupy.*|cutensor.*|cutensornet.*|cuda-.*|nvidia-.*|triton|google-colab.*)$")
LINE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]*\])?\s*(.*)$")


def normalize(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def version_key(version):
    return tuple(int(part) if part.isdigit() else 0 for part in re.split(r"[.\-]", version))


# 単体テストで実物を使うが、requirements*.txt(Colab標準を使うため指定しない)にないパッケージ
TEST_PACKAGES = ("ipython", "ipywidgets")


def padded(version):
    key = version_key(version)
    return key + (0,) * (6 - len(key))


lower_bounds = {}    # 正規化した名前 -> requirements*.txt の下限(>=)
for path in sys.argv[3:]:
    with open(path, encoding="utf-8") as f:
        for raw in f:
            match = LINE.match(raw.split("#", 1)[0].strip())
            if not match:
                continue
            bound = re.search(r">=\s*([0-9][0-9.]*)", match.group(3))
            if bound:
                key = normalize(match.group(1))
                lower_bounds[key] = max(lower_bounds.get(key, bound.group(1)), bound.group(1), key=padded)

merged = {}          # 正規化した名前 -> (元の名前, extras, 指定)
for path in sys.argv[1:3]:
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.split("#", 1)[0].split(";", 1)[0].strip()
            if not line or line.startswith("-"):
                continue
            match = LINE.match(line)
            if not match:
                print(f"警告: 読み取れない行を無視しました: {line}", file=sys.stderr)
                continue
            name, extras, spec = match.group(1), match.group(2) or "", match.group(3).strip()
            key = normalize(name)
            if EXCLUDE.match(key):
                print(f"除外(Macに入れられない): {name}", file=sys.stderr)
                continue
            spec = re.sub(r"\+[A-Za-z0-9.]+", "", spec)      # ローカルバージョン(+cu128など)を外す
            spec = re.sub(r"\s+", "", spec)
            if key not in merged:
                merged[key] = (name, extras, spec)
                continue
            old_name, old_extras, old_spec = merged[key]
            if spec == old_spec:
                continue
            pins = [re.fullmatch(r"==([^,]+)", s) for s in (old_spec, spec)]
            if all(pins):
                newer = max(pins, key=lambda m: version_key(m.group(1))).group(1)
                print(f"警告: {name} の版が、2つのlockファイルで違います({old_spec} と {spec})。"
                      f"新しい {newer} を使います。", file=sys.stderr)
                merged[key] = (old_name, old_extras or extras, f"=={newer}")
            else:
                combined = ",".join(sorted({s for s in (old_spec + "," + spec).split(",") if s}))
                print(f"警告: {name} の指定が違います({old_spec} と {spec})。両方を満たす {combined} にします。",
                      file=sys.stderr)
                merged[key] = (old_name, old_extras or extras, combined)

for key, (name, extras, spec) in list(merged.items()):
    pin = re.fullmatch(r"==([^,]+)", spec)
    if pin and key in lower_bounds and padded(pin.group(1)) < padded(lower_bounds[key]):
        print(f"警告: lockファイルの {name}=={pin.group(1)} は、requirements の下限 {lower_bounds[key]} より古いため、"
              "版を指定しません。", file=sys.stderr)
        merged[key] = (name, extras, "")

for name in TEST_PACKAGES:
    merged.setdefault(name, (name, "", ""))

for name, extras, spec in sorted(merged.values(), key=lambda item: item[0].lower()):
    print(f"{name}{extras}{spec}")
PY

echo "--- 入れるパッケージ($(grep -c . "$TMP/merged.txt")個) ---" >&2
if [ "$DRY_RUN" = 1 ]; then
  cat "$TMP/merged.txt"
  exit 0
fi

# --- 仮想環境の作成とインストール ---
VENV="$ROOT/.venv"
if [ "$RECREATE" = 1 ] && [ -d "$VENV" ]; then
  echo ".venv を削除します。" >&2
  rm -rf "$VENV"
fi
if [ -d "$VENV" ]; then
  have="$("$VENV/bin/python" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
  want="$("$PYTHON" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
  if [ "$have" != "$want" ]; then
    echo "エラー: .venv は Python $have ですが、$PYTHON は $want です。--recreate を付けて、作り直してください。" >&2
    exit 1
  fi
else
  "$PYTHON" -m venv "$VENV"
fi
"$VENV/bin/python" -m pip install --upgrade pip --quiet || echo "警告: pip を更新できませんでした。" >&2
# lockの版(==)は、「その版以下」(<=)にして、ビルド済みのパッケージがある版を優先する
sed 's/==/<=/' "$TMP/merged.txt" > "$TMP/install.txt"
if ! "$VENV/bin/python" -m pip install --prefer-binary --only-binary pyscf \
    -r "$TMP/install.txt" -r requirements.txt -r requirements-uma.txt; then
  echo "エラー: インストールに失敗しました。上の表示で、失敗したパッケージを確認してください。" >&2
  echo "Macに入れられないパッケージは、scripts/setup_dev_env.sh の EXCLUDE に足せます。" >&2
  exit 1
fi

# lockの版と違う版が入ったものを、警告する(Mac用のビルド済みパッケージがない版などは、古い版になる)
"$VENV/bin/python" - "$TMP/merged.txt" >&2 <<'PY'
import re
import sys
from importlib import metadata

for line in open(sys.argv[1], encoding="utf-8"):
    match = re.match(r"^([A-Za-z0-9._-]+)(\[[^\]]*\])?==(\S+)$", line.strip())
    if not match:
        continue
    name, pinned = match.group(1), match.group(3)
    try:
        installed = metadata.version(name)
    except metadata.PackageNotFoundError:
        print(f"警告: {name} が入っていません。")
        continue
    if installed.split("+")[0] != pinned:
        print(f"警告: lockファイルの {name}=={pinned} は入れられないため(Mac用のビルド済みパッケージがない場合など)、{installed} を入れました。")
PY

{
  echo "参照: $REF ($(git rev-parse --short "$REF" 2>/dev/null || echo 不明))"
  echo "作成: $(date '+%Y-%m-%d %H:%M:%S')"
} > "$VENV/dev-env-source.txt"

echo "--- 主なパッケージの版 ---" >&2
"$VENV/bin/python" -m pip list --format=freeze \
  | grep -i -E '^(pyscf|fairchem-core|ase|numpy|scipy|torch|ipywidgets|py3dmol|geometric|networkx)==' >&2 || true
echo "完了しました。有効にするコマンド: source .venv/bin/activate" >&2

if [ "$RUN_TESTS" = 1 ]; then
  "$VENV/bin/python" -m unittest discover -s tests -p "test_*.py"
fi
