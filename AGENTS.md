# AGENTS.md

このリポジトリの開発・保守のための管理文書。コードを読む・書く人(AIエージェントを含む)向けに、
作業のルール、設計の方針、今後の予定、バージョン管理・ブランチ運用、ディレクトリ構成、
各モジュール・関数の仕様(末尾の「仕様書」)を、このファイル1つにまとめている。

**このファイルには、現在の状態と、今後行うべきことだけを書く。過去の経緯(変更の履歴、検討して見送った案とその比較、
不具合の原因調査の記録、旧名称との対応)は書かない。** 変更の履歴は、Gitのコミット・マージコミット・タグ・GitHubのReleasesに残る。
内容を変えるときは、古い記述を残さず、現在の状態に書き換える。

**`main`ブランチではGit管理の対象外、`develop`・`feature/*`ブランチではGit管理の対象**にしている
(運用は、「`AGENTS.md`のGit管理」の節を参照)。`main`には存在しないため、`README.md`・`tests/`・
ソースコードからは、このファイルを参照しない(参照すると、`main`でテストが失敗する)。
`develop`・`feature/*`はGitHubにpushされるため、GitHubが公開リポジトリの場合、そのブランチ上のこのファイルは
第三者にも読める。パスワード・トークン・個人情報は、書かない。

このファイルの内容とコードが食い違う時にはコードを正とし、発見した食い違いを返答に全て含めること。

ユーザーインターフェースに関して、可能な限りレイアウトに説明を持たせ、余計なセカンダリラベルを含めないようにすること。

## 作業のルール

- ソースコードを変更するときは、同時に、このファイル末尾の「仕様書」(各モジュールと関数の仕様[引数・戻り値・目的・呼出先・呼出元]・
  テストの対象)、上の「ディレクトリ構成」、`README.md`も更新する(`README.md`は利用者向けの内容だけ。
  実装に関するメモは、このファイルに書く)。仕様書の書き方は、「仕様(モジュールと関数)」の冒頭を参照する。
- **変更に必要なファイルは、次の手順で洗い出す**(Claudeは、利用者にファイルを求める前に、この手順で、必要なものを自分で特定する)。
  1. 変更するソースファイルの見出し(「仕様」の`- \`ファイル名\``)を探し、そのファイルの各項目の「呼出元」を見る(呼出元が変わる・増えるなら、そのファイルも必要)。
  2. 同じ項目の「関連テスト」を全部集める(ファイルの関連テスト = 各項目の関連テストの和集合)。逆引きは、「テスト」の節の`対象:`で、
     そのモジュールの名前を探す。例: `uma_backend/uma_engine.py`は`tests/test_uma_engine.py`・`tests/test_uma_pipeline.py`(設定の`config/uma_defaults.yaml`は`tests/test_uma_config.py`)。
  3. 設定は、`config/*.yaml`の名前を、仕様の中で探す(`load_yaml("名前.yaml")`の呼出元がある項目)。依存パッケージは、
     `requirements*.txt`と、`tests/test_requirements.py`。ノートブックは、「呼出元」に`ColabApp*.ipynb`が出る項目と、`tests/test_*notebook*.py`。
  4. 画面の変更は、`gui/parts.py`・`gui/*_screen.py`の両方と、`tests/test_gui_parts.py`・`tests/fake_gui_env.py`を確認する。
  5. 洗い出した一覧に、判断の根拠(どの項目の関連テストか)を添えて、利用者に伝える。
- **修正が必要なテストを探すときは、変更した項目の「関連テスト」を見る**(`python tests/spec_analysis.py --fix`で、最新にしてから)。
  このリポジトリで定義しているクラス(`Structure`・`FrequencyResult`・`OptimizationResult`など)の代用品には、`SimpleNamespace`ではなく、
  実物のクラスを使う(属性だけを真似る代用品は、属性名の変更や削除が、関連テストから見つからず、テストが古いまま残るため)。
  `gui`・`common_backend`のテストでは、エンジンのパッケージをimportしないため、共通の親クラス(`common_backend.optimization.OptimizationResult`等)を使う。
  外部ライブラリのオブジェクト(PySCFのMole・SCF、ASEのAtoms、py3Dmol、ipywidgetsのFileUpload、torchなど)も、実物を使う
  (外部ライブラリの版が上がって、属性名や戻り値の形が変わったときに、代用品だと、テストが通ったまま、実機で初めて壊れるため。
  実際に、実物のPySCFで確認して、虚振動が検出されない誤りが見つかった)。小さな分子・SCFの結果は、`tests/real_molecules.py`を使う
  (どれも1秒未満)。ライブラリが入っていない環境では、`@unittest.skipUnless(real_molecules.HAS_...)`で、そのテストだけをスキップする。
  代用品を使ってよいのは、実物では作れないときだけ(今のライブラリが作らない形の値、実際には起こらない値、Hugging Faceへの接続・
  モデルのダウンロード・GPUが必要なもの)。使うときは、テストファイルの冒頭の説明に、理由を書く。
- パッケージの依存の向きは、`gui` → `pyscf_backend`・`uma_backend`・`builder_backend` → `common_backend`(一方向)。`builder_backend`を呼び出す画面は`gui/builder_screen.py`だけ。`pyscf_backend/`と
  `uma_backend/`は、お互いをimportしない。バックエンド(`common_backend`・`builder_backend`・`pyscf_backend`・`uma_backend`)は、`gui`・
  `ipywidgets`・`IPython`をimportしない。`gui`の共通部品(`parts`など)は、`pyscf_backend`・`uma_backend`をimportしない。
  すべて`tests/test_package_layering.py`で検査する。新しいパッケージを足すときは、このテストの`LAYERS`に、許す依存先を書く。
  新しい画面モジュールを足すときは、`GUI_SCREENS`に、その画面が呼んでよい計算エンジンを書く。
- 再エクスポート(他のモジュールの名前を、別のパッケージの名前としても公開すること)はしない。他のモジュールの名前は、定義元から直接importする
  (`load_yaml`は`common_backend.config_loader`から、`__version__`は`common_backend.version`から)。各パッケージの`__init__.py`は、説明だけを書き、
  何もimportしない(`tests/test_package_layering.py`が検査する)。
- このファイルでは、最上位パッケージ名`qchem_colab_app`を省略して、`gui.parts`・`pyscf_backend.pipeline`のように書く
  (実際の`import`は、`from qchem_colab_app.gui import parts`の形)。
- 命名: 最上位パッケージは、プロジェクト固有の名前`qchem_colab_app`を1つだけ置く(`gui`・`common`のような一般的な名前は、
  他のライブラリと衝突しうるため、最上位に置かない)。計算エンジンのパッケージは`<エンジン>_backend`、画面のモジュールは
  `gui/<エンジン>_screen.py`(共通の基底クラスは`gui/calculation_screen.py`)、config/のYAMLを読む共通モジュールは`common_backend/config_loader.py`とする。
  モジュール名は短い名詞(役割を表す)にし、動作を表す動詞句は関数名にする。
- PySCF版とUMA版で似たコードがあっても、将来それぞれ独立に変えていく可能性があるものは、無理に共通化しない。
  - 共通化しているもの: 電荷・スピン多重度の入力欄、構造の読み込みと検証、最適化の標準出力2ファイルとダウンロード項目、
    ダウンロード名の既定値、設定の読み込み(`common_backend.config_loader.load_yaml`)と`__version__`(`common_backend.version`)、
    エネルギーの単位換算(`common_backend.energy`)、cubeファイルの読み取り(`common_backend.cube`)、
    振動数解析の数値計算と結果の入れ物(`common_backend.vibration`。数値計算を使うのは現在UMA版だけ。`FrequencyResult`は両方が使い、
    PySCF版は子クラスで熱力学量の項目を足す)、
    最適化の結果の入れ物(`common_backend.optimization`。`OptimizationResult`は両方が使い、PySCF版・UMA版は子クラスでエンジン固有の項目を足す)、
    エネルギー一点計算の結果の入れ物(`common_backend.single_point`)、計算目的の設定の検証(`common_backend.purposes`)、
    計算目的ごとの結果の表示(`gui.purpose_views`)、元素のデータ(`common_backend.elements`)、GPUの判定(`common_backend.runtime`)、
    ASEのAtomsへの変換(`common_backend.ase_bridge`)、原子電荷の描画(`gui.plot_common`)、
    計算の画面の組み立てと実行の手順(`gui.calculation_screen.CalculationScreen`)。
    1か所からしか呼ばれていなくても、特定のエンジンに依存しない部品は、共通のパッケージに置く方針である。
  - 独立のまま残しているもの: エラー表示の`except`の連鎖、進捗・ログの文面、計算の流れの結果クラス(`CalculationResult`)、
    設定ファイル(`defaults.yaml`・`uma_defaults.yaml`)、扱える元素の範囲、ノートブックの「1-a〜1-c」セル(リポジトリ取得前に動くため)。
- `AGENTS.md`は、`develop`・`feature/*`では追跡し、`main`では追跡しない。Claudeが`main`へのマージの手順を案内するときは、
  必ず「`AGENTS.md`のGit管理」と「`main`ブランチへのリリース(マージ)の手順」の4(`--no-ff --no-commit`でマージ →
  `git rm --cached --ignore-unmatch AGENTS.md` → 確認 → コミット)を含める。
- 新しいタグを打つ前に、単体テストを通し、Colab実機で動作を確認する(単体テストでは、PySCF・fairchem・
  Colab上のJavaScript連携は確認できない)。Colab実機では、`import qchem_colab_app`が、リポジトリ直下の`qchem_colab_app/`から
  読まれることも確認する(ノートブックが、リポジトリのフォルダを`sys.path`に追加するため)。
- GitHubのリポジトリは`orgchem610/qchem_colab_app`のみを対象にする。履歴を消す操作(強制プッシュ等)はしない。

## 開発・動作確認の進め方

コードの作成と単体テストは、利用者のMacの仮想環境(下の「ローカルの開発環境」)と、Claudeのサンドボックス(PyPIからライブラリを
入れられる)で行う。PySCF・ASE・py3Dmol・geomeTRIC・ipywidgetsは、実物を使って確認できる。UMAのモデルの実際の読み込みと推論
(Hugging Faceのトークンが必要)、GPU(GPU4PySCF・CUDA)、Google Colab実機でのJavaScript連携(ドラッグ&ドロップ・グラフのクリック)は、
単体テストでは確認できないため、リリース前にColab実機で確認してから、タグを打つ。単体テストで確認できる範囲は`tests/`にある。

### 確認の順序(単体テスト → GitHubへの反映 → Colab実機での動作確認)

利用者は、Colab実機での動作確認を、GitHubにコミットしたあと、GitHub上のノートブックへのリンクから開いて行う
(「1-a」セルの`BRANCH`に、確認するブランチ名を指定する)。そのため、Claudeは、手順を案内するとき、次の順序を守る。

1. **単体テスト**: 変更を反映したあと、`python -m unittest discover -s tests -p "test_*.py"`(と、仕様書を変更したときは
   `python tests/spec_analysis.py --fix`)を実行して、通ることを確認する。通らなければ、GitHubに反映しない。
2. **GitHubへの反映**: `feature/名前`にコミットして、`git push origin feature/名前`する。Colabは、GitHubにあるファイルを使うため、
   pushしないと、Colab実機に変更が届かない。
3. **Colab実機での動作確認**: GitHub上の`feature/名前`のノートブックへのリンクを開き(計算やインストールに関わる変更は、PySCF版をGPUランタイムでも確認する)、「1-a」セルの`BRANCH`を`feature/名前`にして、
   上から実行する(PySCF版・UMA版のうち、変更に関係する版を確認する。変更が共通の画面部品に及ぶときは、両方)。
4. 確認が取れたら、`develop`に合流させる(「基本の流れ」の3)。確認で問題が見つかったら、`feature/名前`で直して、1からやり直す。

Claudeが、コミット・pushのコマンドを案内するのは、単体テストが通ったことを、利用者が報告してからにする
(コマンドは案内に含めてよいが、実行の順序は、上の1→2→3とする)。

### ローカルの開発環境(利用者のMac)

- OS・CPU: macOS(Darwin)、Apple silicon(arm64)。NVIDIAのGPUはないため、GPU4PySCFは入れていない
- Python: `config/colab_runtime.yaml`の`runtime.python`と同じ版。仮想環境を有効にして、コマンドは版を付けず`python`と書く
- 仮想環境: プロジェクトルート直下の`.venv/`(Gitの管理外)。有効にするコマンドは`source .venv/bin/activate`
  (有効にすると、プロンプトの先頭に`(.venv)`が付く)
- 仮想環境の作成・更新: リポジトリ直下で`bash scripts/setup_dev_env.sh`を実行する。必要なもの: Git、`runtime.python`の版のPython
  (例: `brew install python@3.13`)、macOS 14以降(`torch` 2.13のビルド済みパッケージの条件)

  | 指定 | 動作 |
  |---|---|
  | なし | `.venv`を作る。あれば更新する |
  | `--recreate` | `.venv`を削除して作り直す |
  | `--dry-run` | インストールせず、入れるパッケージの一覧を表示する(Pythonと`origin/main`の参照は必要) |
  | `--test` | 作った後に単体テストを実行する |
  | `--ref REF` | `origin/main`の代わりに、REFのlockファイルを使う |

- 版の決め方:
  - `main`のlockファイルの版を「その版以下」にして、ビルド済みパッケージを優先する。作業中のブランチの`requirements*.txt`の下限・上限も
    同時に指定する(「以下」だけでは、`fairchem-core`がUMA版に必要な2.27より古くなるため)。lockの版が下限より古い場合は使わない
  - `pyscf`はビルド済みパッケージだけを使う(ソースビルドに失敗するため)。そのため、Colabより古い版が入ることがある
  - `ipython`・`ipywidgets`は版を指定せずに入れる。Macは8.x系、Colabは7.7.1のため、7.x系の動作はColab実機で確認する
  - lockにも`requirements*.txt`にもないパッケージ(`torch`・`numpy`・`scipy`など)は、依存関係から決まる
- 主なライブラリの版(2026-12-21に`setup_dev_env.sh`で作った`.venv`で確認): ase 3.30.0、fairchem-core 2.27.0、geometric 1.1.1、
  huggingface_hub 1.23.0、ipython 9.19.1、ipywidgets 8.1.9、networkx 3.6.1、numpy 2.4.6、py3Dmol 3.0.0、pyscf 2.15.0、PyYAML 6.0.3、
  scipy 1.18.1、torch 2.13.0。版が変わったら、ここを更新する(確認のコマンド: `python -m pip list`)
- 単体テストの実行: `python -m unittest discover -s tests -p "test_*.py"`(1分以内)。仕様書の更新: `python tests/spec_analysis.py --fix`
- このファイルは、GitHubにも送られるため、ユーザー名を含むフォルダの絶対パス・トークン等は書かない

## ディレクトリ構成(各ファイルの役割)

```
qchem_colab_app/
├── ColabApp.ipynb              # PySCF版ノートブック(Setup Section / Execution Section)
├── ColabApp_UMA.ipynb           # UMA版ノートブック(T4 GPUが記録済み。ランタイムの版は固定しない)
├── README.md                     # 利用者向けの説明
├── AGENTS.md                       # 開発・保守の管理文書(作業のルール・設計の方針・仕様書)。develop・feature/*だけで追跡し、mainでは追跡しない
├── THIRD_PARTY_NOTICES.md         # UMA版が利用する外部ソフトウェア・データのライセンスへのリンク
├── requirements.txt               # PySCF版の依存パッケージのバージョン指定(初回インストール用の目安)
├── requirements-gpu.txt            # PySCF版のGPUランタイムで追加するパッケージ(GPU4PySCF・CuPy)
├── requirements-uma.txt            # UMA版の依存パッケージ(PySCFは使わない)
├── requirements-lock.txt           # Colab実行時に自動生成される「動作確認済み」の正確な記録。mainブランチだけGit管理
├── requirements-gpu-lock.txt        #   (同上。GPU4PySCF・CuPy)
├── requirements-uma-lock.txt        #   (同上。UMA版。他のブランチでは.gitignoreの対象で、存在しない)
├── .gitignore
├── .githooks/                  # mainにAGENTS.mdを入れないためのgitフック(全ブランチで追跡。使うには、クローンごとに設定が必要)
│   ├── check-agents.sh           # 検査の本体(main上でAGENTS.mdが追跡されていれば失敗)
│   ├── pre-commit                # コミット前に、check-agents.shを呼ぶ
│   ├── pre-merge-commit          # マージのコミット前に、check-agents.shを呼ぶ
│   └── pre-push                  # main・タグへのpushにAGENTS.mdが含まれていれば、pushを中止する
├── config/
│   ├── colab_runtime.yaml    # 動作を確認したColabのランタイムの記録
│   ├── builder.yaml          # 構造ビルダーの既定値(元素・結合の判定・ファイル名・.inpの出力内容)
│   ├── purposes.yaml         # PySCF版の計算目的の選択肢(構造最適化・エネルギー一点計算)
│   ├── functionals.yaml      # 計算手法の選択肢(HF, B3LYP)
│   ├── basis_sets.yaml       # 基底関数の選択肢(3-21G, 6-31G, 6-31G*, 6-31G**)
│   ├── defaults.yaml         # 電荷・多重度・収束条件などの既定値(PySCF版)
│   ├── uma_defaults.yaml     # UMA版の既定値(最適化の収束条件・振動数計算の刻み幅など)
│   └── uma_models.yaml       # UMA版で選べるモデルの一覧
├── qchem_colab_app/             # 最上位パッケージ(名前空間。下の5つのパッケージを入れる。ここ以外には、.pyファイルを置かない)
│   ├── __init__.py                 # パッケージの説明だけ(何もimportしない)
│   ├── common_backend/             # バックエンドの共通部品(画面にも計算エンジンにも依存しない。PySCF版・UMA版の両方が使う)
│   │   ├── __init__.py
│   │   ├── config_loader.py          # config/のYAMLの読み込み(pyscf_backend・uma_backendの両方が使う)
│   │   ├── cube.py                    # cubeファイルの値の読み取り(PySCFに依存しない)
│   │   ├── elements.py                # 元素のデータ(原子番号・共有結合半径。H〜Xe)
│   │   ├── gamess_input.py            # GAMESSのインプットファイル(.inp)の読み書き
│   │   ├── runtime.py                  # GPUの判定・実行環境の版の確認
│   │   ├── ase_bridge.py               # 共通の構造→ASEのAtoms
│   │   ├── version.py                 # バージョン番号(__version__。リポジトリ全体で1か所だけ)
│   │   ├── io_reader.py             # 構造ファイルの読み込み・入力バリデーション
│   │   ├── writer_xyz.py             # xyz出力(単一構造・多フレーム・最適化の標準出力2ファイル)
│   │   ├── energy.py                  # エネルギーの単位換算(Hartree・eV・kcal/mol)・相対エネルギー(バックエンドと画面の両方が使う)
│   │   ├── geometry.py                # 結合長・結合角・二面角の計算(純粋なnumpy。構造表示で選んだ原子の数値に使う)
│   │   ├── optimization.py             # 構造最適化の結果の入れ物(OptimizationResult。PySCF版・UMA版の共通の親クラス。エンジンに依存しない)
│   │   ├── purposes.py                 # 計算目的の設定(YAML)と、実行する関数の対応表の検証
│   │   ├── single_point.py             # エネルギー一点計算の結果の入れ物(SinglePointResult。エンジンに依存しない)
│   │   └── vibration.py                # 振動数解析の数値計算(中心差分のHessian・並進回転を除いた調和解析・ZPE。純粋なnumpy)
│   ├── builder_backend/            # 構造ビルダーのバックエンド(common_backendだけを使う)
│   │   ├── __init__.py               # 説明だけ(何もimportしない)
│   │   ├── molecule.py                 # 編集する分子のデータ・結合の判定・多重度の整合
│   │   ├── editing.py                  # 分子の編集操作(追加・置換・結合・電荷・削除・移動)
│   │   ├── valence.py                  # 原子価のデータと、結合次数・形式電荷の推定
│   │   ├── hydrogens.py                # 水素原子の自動追加・削除
│   │   ├── rings.py                    # 原子団(環)の追加(分子として・水素との置換・縮環)
│   │   ├── measure.py                  # 結合長・結合角・二面角の測定と、数値を指定した調整
│   │   ├── cleanup.py                  # 結合方向の整理(結合長・結合角・平面性・重なりを整える)
│   │   └── session.py                  # 現在の分子と、戻る・進むの履歴、画面から届く操作の反映
│   ├── gui/                        # 画面の層(ipywidgets・ColabのJavaScript連携・3D表示・SVGグラフ)
│   │   ├── __init__.py               # 説明だけ(何もimportしない)
│   │   ├── colab_widgets.py            # ブラウザ側JavaScript ↔ Colabのコールバック(ドロップ領域・コールバック登録)
│   │   ├── energy_plot.py                # クリックできるエネルギー収束グラフ(SVG)と、目盛りの計算
│   │   ├── plot_common.py             # 構造・振動アニメーション・原子電荷の3D表示(py3Dmol)と、電荷の表。原子を選択できる構造表示は持たない
│   │   ├── inputs.py                  # 画面の入力まわりの関数(アップロードされたファイルの取り出し・読み込みと検証・電荷の表示と読み取り)
│   │   ├── outputs.py                 # 画面の出力まわりの関数(ダウンロード名・ダウンロード項目)
│   │   ├── parts.py                   # 共通の画面部品(ファイル入力・グラフ+構造表示・振動・ダウンロード・電荷入力・スピン多重度入力)。構造表示は渡された関数で作る
│   │   ├── purpose_views.py            # 計算目的ごとの結果の表示(PySCF版・UMA版で共通)
│   │   ├── builder_screen.py           # 構造ビルダーの画面と、「①」「③」の構造表示(StructurePreview)。PySCF版・UMA版の中に置く。builder_backendを呼び出す
│   │   ├── calculation_screen.py       # 計算の画面の共通部分(組み立てと実行の手順の基底クラス)
│   │   ├── builder_view.py             # 構造ビルダーの編集表示・表示専用の表示(py3Dmol+builder_editor.js)と、選んだ原子の数値の応答を作る
│   │   ├── builder_editor.js           # 構造ビルダーと、「①」「③」の構造表示のブラウザ側(操作の受付・当たり判定・表示)
│   │   ├── pyscf_screen.py             # PySCF版の画面(ColabApp.ipynbから呼ぶ。pyscf_backendを呼び出す)
│   │   └── uma_screen.py               # UMA版の画面(ColabApp_UMA.ipynbから呼ぶ。uma_backendを呼び出す)
│   ├── pyscf_backend/                     # PySCFを計算エンジンとするab initio計算専用(uma_backendからは呼ばない)
│   │   ├── __init__.py               # パッケージの説明だけ(何もimportしない。別名・再エクスポートは置かない)
│   │   ├── analysis_pyscf.py          # 分子軌道の選択肢(HOMO/LUMO/SOMO)・Mulliken電荷など、SCF結果からの情報の取り出し
│   │   ├── engine.py                  # Mole構築・SCF実行(GPU4PySCF自動フォールバック含む)
│   │   ├── optimize.py                 # geomeTRICによる構造最適化
│   │   ├── pipeline.py                 # PySCF版の計算の流れ(最適化→CPU再計算→振動数→出力ファイル)。GUI・ファイル入力に依存しない
│   │   ├── freq.py                      # Hessian・振動数解析
│   │   ├── writer_molden.py              # moldenファイル出力
│   │   └── visualizer_pyscf.py            # 分子軌道の等値面(PySCFのMole・SCFに依存する可視化)
│   └── uma_backend/                   # UMA(機械学習ポテンシャル)専用(pyscf_backendには依存しない)
│       ├── __init__.py               # パッケージの説明だけ(何もimportしない。別名・再エクスポートは置かない)
│       ├── uma_hf.py                   # Hugging Faceのトークン・アクセス確認、UmaSetupError
│       ├── uma_engine.py              # モデルの読み込み、計算デバイスの判定、ASEのAtoms/Calculator
│       ├── uma_optimize.py             # ASE(LBFGS等)+UMAによる構造最適化
│       ├── uma_pipeline.py             # UMA版の計算の流れ(アクセス確認→モデル→最適化→振動数→出力ファイル)。GUI・ファイル入力に依存しない
│       ├── uma_freq.py                  # UMAの力から数値Hessianを作る振動数解析(数値計算の本体はcommon_backend/vibration.py)
│       ├── uma_notice.py                  # UMAのライセンス・引用の一次情報へのリンク
│       └── uma_report.py                   # 計算ログの組み立て
├── scripts/
│   └── setup_dev_env.sh            # Macの単体テスト用の仮想環境(.venv)を作る開発用スクリプト
└── tests/
    ├── test_dev_env.py              # setup_dev_env.shの動作(一時的なgitリポジトリと、手元のパッケージ置き場を使用)
    ├── test_io_reader.py / test_config.py / test_visualizer.py   # 入力・設定・分子軌道の可視化(PySCF非依存部分)
    ├── test_cube.py                  # cubeファイルの値の読み取り(common_backend)
    ├── test_colab_runtime.py         # 動作確認した環境の記録と、単体テストのPythonの版
    ├── test_purposes.py              # 計算目的の設定と、関数の対応表の検証(common_backend)
    ├── test_purpose_views.py         # 計算目的ごとの結果の表示(gui。実物のipywidgets)
    ├── test_gamess_input.py          # GAMESSのインプットファイルの読み書き(common_backend)
    ├── test_builder_backend.py       # 分子の編集と、戻る・進むの履歴(builder_backend)
    ├── test_builder_chemistry.py     # 原子価・結合次数の推定・水素原子の自動追加(builder_backend)
    ├── test_builder_geometry.py      # 原子団の追加・数値調整・結合方向整理・ラベルの入れ替え(builder_backend)
    ├── test_builder_screen.py        # 構造ビルダーの画面と表示部分(gui。ipywidgets・Colabの代用品を使用)
    ├── test_plot_common.py          # 原子電荷の色分け・数値ラベル・電荷表・原子のクリック選択(gui。呼び出しを記録する代用品と、実物のpy3Dmolを使用)
    ├── test_geometry.py              # 結合距離・結合角・二面角(common_backend。解析解・ASEとの照合)
    ├── test_optimization.py           # 最適化の結果の共通の親クラスと、PySCF版・UMA版の子クラス(common_backend)
    ├── test_vibration.py              # 振動数解析の数値計算・FrequencyResult(common_backend。バネのモデルの解析解・ASEとの照合)
    ├── test_elements.py / test_runtime.py / test_ase_bridge.py   # 元素表・GPU判定・ASEへの変換(common_backend。torch・ASEの代用品を使用)
    ├── test_freq.py                   # PySCF版の振動数解析の結果の組み立て(pyscf.hessian.thermoの代用品を使用)
    ├── test_agents_spec.py            # AGENTS.mdの仕様書が、ソース・テストと合っているか(spec_analysis.pyの解析を使用)
    ├── spec_analysis.py               # 開発用の道具(テストではない): 呼出先・呼出元・関連テストの解析と、AGENTS.mdの更新
    ├── test_analysis_pyscf.py       # 分子軌道の選択肢・Mulliken電荷(PySCFなしの代用オブジェクトで確認)
    ├── test_engine.py                # GPUランタイムの判定(PySCFなし)
    ├── test_pipeline.py              # PySCF版の計算の流れ(engine等を代用の関数に差し替えて確認)
    ├── test_pyscf_screen.py         # PySCF版の画面の完了時の表示(実物のipywidgets・PySCF・geomeTRIC)
    ├── test_pyscf_notebook.py       # PySCF版ノートブックのGPU4PySCF導入セル(コマンドを差し替えて実行)
    ├── test_uma_screen.py           # UMA版の画面の完了時の表示(実物のipywidgets・計算は差し替え)
    ├── test_writer_xyz.py            # xyz出力・最適化の標準出力2ファイル
    ├── test_colab_widgets.py       # ドロップ領域(JavaScriptを含むHTMLの生成)・識別子の安全確認
    ├── test_energy.py                 # エネルギーの単位換算・相対エネルギー(common_backend)
    ├── test_energy_plot.py           # クリックできるエネルギー収束グラフ(SVG)・目盛り(gui)
    ├── test_config_loader.py          # config/のYAMLの読み込み(backendが別名を公開していないこと)
    ├── test_gui_input.py             # ファイルの取り出し・構造の読み込みと検証・電荷の表示と読み取り
    ├── test_gui_output.py            # ダウンロード名・ダウンロード項目
    ├── test_gui_parts.py             # 共通の画面部品(電荷・スピン多重度の入力を含む。ipywidgets・Colabの代用品を使用)
    ├── test_notebooks_hidden_code.py  # 両ノートブックのコードセルが、既定でコード非表示になっているか
    ├── test_notebooks_structure.py    # 両ノートブックのセルの番号の並びと、取得セル・ウィジェット準備セルの位置
    ├── fake_gui_env.py                # test_gui_parts.py用の、ipywidgets・Colabの代用品
    ├── real_molecules.py                # 実物のライブラリの有無の判定と、小さな分子・SCFの結果(PySCF)。テストの代用品ではなく、実物を使うための補助
    ├── screen_harness.py              # 画面のテストの共通の補助(実物のipywidgetsで組み立て、ボタンを押す)
    ├── test_builder_editor_operations.py  # builder_editor.jsの編集の操作(node)
    ├── test_optimize_writer.py        # 最適化の履歴記録の補助処理・molden出力
    ├── test_uma_*.py                   # UMA版(振動数の結果のまとめ・最適化・認証・計算の流れ・ログ・設定・ノートブックの構成など)
    ├── test_requirements.py             # requirements*.txtの方針(ipywidgetsを指定しない、など)
    ├── test_githooks.py                  # .githooksの動作(一時的なgitリポジトリで、mainでのAGENTS.mdの拒否・pushの中止を確認)
    ├── test_package_layering.py            # パッケージ構成と依存の向き(gui → *_backend → common_backend)・ノートブックのimportの検査
    └── test_version_sync.py / test_readme.py   # バージョン番号が1か所だけであること・README.mdとの整合
```

`references/`(`ColabReaction.ipynb`・利用者マニュアル・ライセンス)は、UI・操作設計の比較資料としてのみ保管する外部資料で、
アプリケーションから実行時に使わない。`.venv/`・`__pycache__/`・`.pytest_cache/`・`.ipynb_checkpoints/`・`.DS_Store`は
使い捨てのため、構成と仕様の対象外とする。

テストは、次のコマンドで実行できる(PySCF・ASE・py3Dmol・ipywidgets・torch・fairchemが入っていない環境では、それを使う
テストだけがスキップされる。詳しくは「ローカルの開発環境」)。

```
python -m unittest discover -s tests -p "test_*.py"
```

## パッケージ構成の目的

ノートブック → 画面(`gui`) → バックエンド(`pyscf_backend`・`uma_backend`・`builder_backend`) → 共通部品(`common_backend`)の向きに、
一方向に依存させるための構成である。

- `common_backend`: 画面にも計算エンジンにも依存しない共通部品(設定の読み込み・バージョン・構造の読み込み・xyz出力・
  エネルギーの換算・元素のデータ・GPUの判定・ASEへの変換・振動数解析の数値計算・結合距離/結合角/二面角の計算・最適化と一点計算の結果の入れ物・計算目的の設定の検証)。引数は、プレーンなPythonの値(元素記号・座標・エネルギーの数列等)で完結しており、PySCF版・UMA版の両方が使う。
- `pyscf_backend`: PySCF専用。PySCFのMole/SCFオブジェクトに直接依存しており、UMA版では使えない。
- `uma_backend`: UMA専用。`pyscf_backend`を一切importしない(PySCFがインストールされていない環境でも動くようにするため)。
- `builder_backend`: 構造ビルダー(インプットファイル作成)の分子の編集と履歴。画面にも計算エンジンにも依存しない。
- `gui`: 画面。共通の画面部品(`parts`・`inputs`・`outputs`・`colab_widgets`・`energy_plot`・`plot_common`・`purpose_views`)は、
  計算エンジンのパッケージをimportせず、エネルギー・座標・振動数などのプレーンな値だけを受け取る。エンジンごとに違う部分
  (構造表示の見出しに足す情報など)は、部品に関数を渡して差し替える。計算エンジンを呼び出すのは、各画面
  (`pyscf_screen`・`uma_screen`)だけ。構造ビルダーの画面(`gui/builder_screen.py`)は、計算の画面の中に置き、
  「ビルド→計算」を1つのノートブックでできるようにする(PySCF版・UMA版の両方)。
- ノートブックが読み込んでよいのは、(1)`gui`の画面と、(2)環境準備用の関数(`uma_backend.uma_hf`)だけ。(2)は、トークンを
  画面(ウィジェット)に置かない設計のため、ノートブックのセルが直接受け取る(画面の関心事ではない)。

## 設計の方針

### GUI部品(ドラッグ&ドロップ・グラフのクリック)

- ファイルの**ドラッグ&ドロップ**とエネルギーグラフの**点のクリック**は、`gui/colab_widgets.py`(ドロップ領域・コールバック登録)と
  `gui/energy_plot.py`(グラフ)にある「ブラウザ側のJavaScript → Colabのコールバック → Python」という、Colab公式の仕組み
  (`google.colab.output.register_callback`と`google.colab.kernel.invokeFunction`)で実現する。外部のライブラリ(Plotly.js等)には依存しない。
- ドロップ領域: ドロップされたファイルをJavaScriptが読み取り、Python側の関数に渡す(拡張子・5 MBの上限は、JavaScript側と
  Python側の両方で確認する)。枠をクリックしてファイルを選ぶこともできる(Colabでは、枠の下のファイル選択ボタンは置かない)。
- エネルギーグラフ: 素のSVGで描き、点をクリックすると、その点の番号がPython側に渡されて、対応する構造が表示される。選択中の点は
  赤い菱形で強調する。点そのものは静的なSVGなので、クリックの連携が動かない環境でも必ず表示され、スライダーで同じ操作ができる。
- Colab以外の環境: ドロップ領域は出さず、通常のファイル選択ボタンとスライダーだけで動作する。
- JavaScriptを含むHTMLは、`ipywidgets.HTML`ではなく、`Output`ウィジェットの中で`display(HTML(...))`して表示する
  (`ipywidgets.HTML`では`script`が実行されないため)。
- 共通の画面部品は`gui/parts.py`(`StructureFileInput`・`EnergyStructureViewer`・`VibrationViewer`・`DownloadPanel`・
  `ChargeInput`・`MultiplicityInput`)。ipywidgets 7.x・8.xのどちらでも動くように書き、`tests/test_gui_parts.py`で、
  ipywidgetsとColabの代用品を使って部品どうしのつなぎ方を検査する(見た目とJavaScriptの動作は、Colab実機で確認する)。
- 構造表示の原子の選択(Colabのみ)は、構造ビルダーの「構造選択」・「① 構造ファイルと計算条件」・「③ 可視化」で共通の仕組みにする。
  「①」「③」の構造表示は、どちらも`builder_editor.js`の表示専用(`config.readOnly`)で作り、数値の表示も同じ関数が行う。
  - 選んだ原子の数によって、元素と原子ラベルを表示する欄(構造表示の下の1行)に、次を表示する。
    1原子: `元素: H　ラベル: 3`、2原子: 結合長(Å)、3原子: 結合角(°。2番目に選んだ原子が頂点)、
    4原子: 二面角(°。選んだ順に1-2-3-4。符号はIUPACの規約で、−180°〜+180°)。数値の前に、選んだ順に、元素記号と
    原子ラベルをハイフンでつないで添える(例: `H(2)-O(1)-H(3): 結合角 104.52°`)。5個以上の間は何も表示しない。求められない配置
    (原子が同じ位置・一直線上など)は、その理由を赤字で表示する。
  - 選び方: 表示専用では、クリックで、その原子だけを選ぶ。Shift・Ctrl・Commandのどれかを押しながらクリックすると、選択に加える
    (選択済みの原子なら、その原子だけ外す)。何もない場所のクリックで全解除する。構造ビルダーの構造選択(通常選択・長方形選択・
    投げ縄選択)では、従来の選び方(Shift+クリック、Ctrl/Command+ドラッグで追加)のまま、原子を**1個ずつ**選んだ場合だけ表示する。
    長方形・投げ縄で複数の原子を一度に選んだ場合は、選んだ順が決まらず、結合角・二面角の頂点と符号が決まらないため、表示しない。
    結合を選んでいる間も、表示しない。
  - 数値の計算は、Python側(`common_backend/geometry.measure_selection`。`gui/builder_view.measure_selection_response`が辞書にする)で
    行う。単体テストで、解析解とASEに照合できるため。JavaScriptは、選んだ順の原子の番号(0始まり)を、
    `{op: 'measure_selection', indices: [...]}`でコールバックに渡し、返った`{measure: {kind, value}, error}`を表示する。
    構造ビルダーでは`BuilderPanel._on_request`が、「①」「③」では`StructurePreview._on_request`が応答する(どちらも構造は変えない)。
    選択が変わった後に届いた古い応答は、問い合わせの番号で捨てる。構造選択で選択した原子を平行移動したときは、座標が変わるため、
    数値を求め直す。
  - 「①」と「③」は、別々の`StructurePreview`を使う(`pyscf_screen`・`uma_screen`が作り、`StructureFileInput`と
    `EnergyStructureViewer`に、表示を作る関数として渡す)。`StructurePreview`は、最後に作った表示の座標だけを覚える。
    `gui/parts.py`が`builder_backend`を呼び出さないよう(層の規則)、結合の推定は`StructurePreview`(`builder_screen.py`)が行う。
- 原子の元素記号と形式電荷は、3Dmol.jsのラベルではなく、重ねたcanvasに描く(手前の原子に隠れる記号を描かないため)。
- ボタン・切り替え・元素・チェックボックスの状態は`window.qchemBuilderUi`に持ち、表示を作り直しても引き継ぐ。
- 「① 構造ファイルと計算条件」の構造表示は、同じ`builder_editor.js`を表示専用(`config.readOnly`)で使い、ビルダーと同じ
  見た目(元素記号・結合次数)にする。原子ごとの電荷は表示しない。結合は、常に距離から推定する
  (`gui/builder_screen.StructurePreview`)。「③ 可視化」の構造表示も同じ表示を使う。
- 原子団の追加(`builder_backend/rings.py`): 環は炭素の座標と結合次数の表で持ち、水素は`hydrogens.adjust`で付ける。
  水素原子の置き換えでは、環の外側を向く水素(いす型ではエクアトリアル)を結合に置き換え、既存の原子から最も離れる向きを選ぶ。
  縮環では、共有する原子(結合の道)に環の原子を最もよく重ねる向きを選ぶ(2原子の共有では、結合のまわりを5°刻みで探す)。
  重ね方のずれが0.35 Å以下で、水素以外の原子との距離が1.0 Å以上、共有する両端の原子価が超えない場合だけ追加する
  (水素以外の原子の追加・削除が必要になる場合は追加しない)。芳香環を縮環する場合は、追加した結合にケクレ構造を割り当てる。
  複数の結合は、「原子団」ボタンのドラッグで触れた結合を共有する(上の「視点の操作」の後の項を参照)。
- 数値調整(`builder_backend/measure.py`): 選び方の検査と値の計算はPython側で行う(JavaScriptの`measure`操作で問い合わせる)。
  3番目・4番目の原子は、直前に選んだ原子と結合していなくてもよい。動かす原子は、グループと、グループ側につながる原子(置換基など)。二面角は、2番目と3番目の結合の2番目の側をまとめて回す。
  結合が環の中にあって分けられない場合は、グループとグループだけにつながる部分を動かす。スライダーは、離すまでを1つの
  「戻る」の段階にまとめる(`stroke`)。
- 結合方向整理(`builder_backend/cleanup.py`): 結合長・1-3距離(結合角)・二重結合と芳香環の1-4距離と平面性・ねじれ形・
  近すぎる原子の反発を、距離の拘束だけで表し、`scipy.optimize.minimize`(L-BFGS-B)で最小化する。対称な形から抜け出すため、
  0.05 Åの乱数(種は固定)で始める。ラベル(原子の順番)・結合・結合次数は変えない。分子力学や量子化学計算の代わりではない。
- 原子ラベルスワップ(`editing.swap_labels`): 原子の元素・位置・形式電荷と、結合の番号を入れ替える。ラベルは入力ファイルでの
  原子の順番(1始まり)。数値入力欄で番号を入力した原子は、選択した扱いにする。
- 表示は、py3Dmolのviewに`builder_editor.js`を追記して作る。3Dmol.jsの上に透明なcanvasを重ねて操作を受け取り、
  座標の変換には`modelToScreen`・`getView`を使う。原子の追加・移動の位置は、基準の原子(何もない場所のクリックでは
  分子の重心)を通り、画面に平行な平面の上で決める。空の分子では原点に置く。
- 視点の操作: Option(Alt)+ドラッグで回転、右ドラッグ・Shift+ドラッグで平行移動(`viewer.translate(dx, -dy)`)、ホイールで拡大・縮小。
  結合(原子も結合もない場所から始めたドラッグだけ)・消しゴム(消しゴム)・電荷・数値調整(通常)・原子ラベルスワップ・
  構造選択(通常選択)では、ふつうの左ドラッグでも回転する(構造選択で、選択中の原子から始めたドラッグは、その原子の平行移動)。
  ドラッグの種類は、動き始め(4 px)に決める。
  追加選択は、クリックならShiftかCtrl/Command、長方形選択・投げ縄選択のドラッグならCtrl/Commandで行う
  (Shift+ドラッグは、平行移動に使うため)。
- 結合ボタンは、結合のクリックに加えて、原子から原子へのドラッグでも、結合次数を変える(結合削除では、結合のクリックだけ)。
- 原子団の複数の結合の共有は、原子団ボタンのドラッグで、軌跡に触れた結合(水素との結合を除く)をすべて対象にする。
  ドラッグ中、触れた結合は青く太く描く。
- 構造選択の「通常選択」はクリックだけで選び、ドラッグでの範囲選択は「長方形選択」「投げ縄選択」で行う。
  結合ボタンの「結合削除」は、結合のクリックだけで削除する(水素の自動調整は結合ボタンの設定に従う)。
- 構造表示領域の下に「元素記号を表示する」を置く(ビルダーだけ。「①」では常に表示)。オフの場合は、元素記号を描かず、
  形式電荷の記号だけを描く。原子ラベルスワップでは、元素記号の代わりにラベル(番号)を常に描く。原子を1個選んだときの
  元素とラベルの表示(構造表示領域の下)は、この設定に関係なく表示する。
  「①」「③」の表示専用の表示にも、同じチェックボックスと、原子をクリックしたときの元素・ラベルの表示がある。設定は、ビルダーとは
  別に覚える(`window.qchemPreviewUi`と`window.qchemBuilderUi`。「①」と「③」は、同じ設定を共有する)。
- ダウンロード名の既定: ビルダーにファイルをアップロードして読み込めたときだけ、ファイル名の入力欄に、ファイル名から拡張子を除いた
  文字列を入れる(アップロードのたびに上書きする。読み込めなかったときは変えない)。プレースホルダー(`config/builder.yaml`の
  `default_download_name`。既定は`input`)は変えず、空欄のときは、プレースホルダーの名前を使う。「初期構造として設定する」の
  ファイル名も、この入力欄の名前を使う。
- ファイルアップロード欄とボタンの間に、選択中のボタンとモードの機能名と説明を1行で表示する(`config/builder.yaml`の
  `descriptions`。ボタンとモードの組ごとに、[機能名, 説明]を書く)。
- 原子ラベルスワップは「交換」と「一括変更」を持つ。交換では、数値入力欄は原子を強調表示するだけ(選択は、原子のクリックで行い、
  原子をクリックすると入力欄をリセットする)。一括変更では、構造表示領域の右に、元素記号・現在のラベル・変更後のラベルの表を
  置く(現在のラベルの昇順)。入力値の検査は「原子ラベルを更新する」を押したときだけ行い、1以上原子数以下の重複しない整数
  なら`relabel`操作で一括して付け替える。不正な行は赤く示し、「更新に失敗しました」と表示する。
  構造表示領域の原子をクリックすると、その行の「変更後のラベル」にカーソルを置く。
- 結合方向整理の実行後は、構造表示領域の上端に「構造を自動調整しました」を2秒間表示する。
- 「①」の結合・結合次数は、ビルダーで作った構造も含めて、常に原子間距離から推定する。
- 電荷・スピン多重度の入力欄の値は、操作の前に分子へ記録し、戻る・進むと一緒に戻る。構造が変わって電子数と矛盾した
  多重度は、1(偶数電子)か2(奇数電子)に直す。
- `.inp`の`$CONTRL`(SCFTYP・ICHARG・MULT)と`$DATA`は構造から作り、ほかのグループは`config/builder.yaml`に書く
  (「① 構造ファイルと計算条件」の計算手法・基底関数とは連動しない)。
- `.inp`と構造ビルダーから指定した電荷・多重度は、「①」の入力欄に反映し、値を変えないまま別のファイルを選んだ場合は
  既定値に戻す。

### ipywidgetsの版

Colabのランタイムには、ipywidgets 7.7.1が入っている。Colab標準のGUI表示の仕組みは7.x向けで、8.xが読み込まれると、
Colab公式の「カスタムウィジェットマネージャー」を有効にしない限り、操作画面が表示されない(「コードスニペット」のパネルが開くだけになる)。
そのため、`requirements.txt`・`requirements-uma.txt`では、ipywidgetsの版を指定しない(`tests/test_requirements.py`が検査する)。
別のライブラリが8.xに更新してしまった場合は、両ノートブックの「ウィジェットを表示する準備」のセル(PySCF版は「3」、UMA版は「4」)が、
`output.enable_custom_widget_manager()`を実行する。

### Hugging Faceのトークン(UMA版)

`uma_hf.login_from_environment()`が環境変数`HF_TOKEN`を読み取ってログインする。入力セルの作りを変えても、`uma_backend`や
`gui/uma_screen.py`を変更する必要はない(疎結合)。トークンの入力欄をGUI(ipywidgets)に置かないのは、入力値がウィジェットの状態として
保持され、保存されるノートブックに残りうるため。ノートブックのトークン入力セルでは、`#@param`(フォーム)を使わず、変数にトークンを残さない。

### 設定ファイルによる拡張(新しい手法・基底関数を追加する)

コードを変更せず、`config/`のYAMLに1エントリ足すだけで選択肢が増える(同じ計算パイプラインの中の、パラメータ違いであるため)。

例: PBE0を追加する場合、`config/functionals.yaml`に次を追記する。

```yaml
- label: "PBE0"
  key: "pbe0"
  engine: "dft"
  xc: "pbe0"
```

例: 6-31+G**を追加する場合、`config/basis_sets.yaml`の`main_group`に次を追記する。

```yaml
- label: "6-31+G**"
  key: "6-31+g**"
  pyscf_basis: "6-31+g**"
  ecp: null
```

### 計算目的(構造最適化・エネルギー一点計算など)の追加

計算目的は、「実行される処理そのもの」が異なるため、`config/purposes.yaml`に1項目を足すだけでは済まず、新しいコードが必要になる。
追加するときは、次の3か所に、同じ`key`を登録する。

1. `config/purposes.yaml`: `key`・`label`・`supports_frequency`(振動数計算を併せて実行できるか)。
2. `pyscf_backend/pipeline.py`の`PURPOSE_HANDLERS`: `key` → 計算の流れ全体を実行する関数。関数は、結果のデータクラスを返す。
   画面の起動時に、`common_backend.purposes.validate_purpose_handlers`が、YAMLと対応表の`key`の一致を検証する。
3. `gui/purpose_views.py`の`create_views`: `key` → 結果の表示クラス(`widget`・`reset()`・`show(result)`・`download_items(result)`)。
   `tests/test_purpose_views.py`が、YAMLの全ての`key`に表示があることを検査する。

「計算目的」の選択欄と、振動数計算のチェックボックスの有効・無効は、共通の画面(`gui.calculation_screen`)が扱う。
分子軌道・原子電荷の表示は、結果の`final_mol`・`mf_final`・`final_symbols`・`final_coords`を使うため、どの計算目的の結果にも、この4項目を持たせる。

### UMA版の振動数解析

数値Hessianと、並進・回転を除いた調和解析は、自前で実装している。数値計算の本体(力の中心差分のHessian・調和解析・ZPE)は、
ASEにもUMAにも依存しない純粋なnumpyの関数として`common_backend/vibration.py`にあり、`uma_backend/uma_freq.py`は、
UMAの計算器から力の関数を作って、それらを呼び出し、結果をPySCF版と同じ項目名の`FrequencyResult`にまとめる。
ASEの`Vibrations`は、並進・回転のモードを除かず(ゼロ付近のモードが混ざった3N個を返し、虚振動の数え方が紛らわしくなる)、
変位ごとのキャッシュ管理も必要になるため、使わない。PySCF版と同じく、3N-6個(直線分子は3N-5個)のモードが得られる。
信頼性は、独立した基準との照合で担保する: `tests/test_vibration.py`は、解析解(バネのモデル)・同位体効果・回転不変性と、
ASEの`VibrationsData.from_2d`との一致を、`tests/test_uma_freq.py`は、ASEの`Vibrations`(EMTのCu₂・Cu₃・Cu₄)との一致を確認する
(ASEが入っていない環境では、ASEとの照合だけスキップされる)。照合で確認できるのは、実装(単位換算・質量の重み・並進回転の除去)の
正しさであり、UMAという機械学習モデルの精度ではない(必要なら、Colab実機で、PySCF版との比較を手動で行う)。

### UMA版の収束条件・単位・モデル

- **収束条件**: 既定は力の最大値`fmax` ≤ 0.01 eV/Å(`config/uma_defaults.yaml`)。振動数計算で小さな虚振動が出にくいよう、ASEの既定(0.05)より
  厳しくしている。最大ステップ数に達しても収束しなかった場合は、例外にせず`converged=False`の結果を返し、途中経過を表示する。
- **単位**: エネルギーは、画面・出力では、PySCF版と同じくHartreeで扱い(`OptimizationResult.energies`)、eVは`energies_ev`とログに併記する。
  換算係数は`common_backend.energy.HARTREE_TO_EV`の1か所だけに定義する。
- **モデル**: 既定は`uma-s-1p2p1`。モデルカードでアーカイブ扱い(既知の不具合あり)の`uma-s-1`は、選択肢に載せていない。

### 依存ライブラリ

- `.com`/`.gjf`/`.pdb`の読み込みに`ase`を使う(`requirements.txt`に下限のみ指定)。`.mol`/`.sdf`は、`rdkit`の追加が必要になるため、未対応。
- UMA版は、`fairchem-core`・`huggingface_hub`(`requirements-uma.txt`)を使う。PySCF版には影響しない。
- `fairchem-core`は、2.27.0から、`pretrained_mlip.get_predict_unit`の`inference_settings`の指定が必須になった(省略すると
  `ValueError`)。このアプリは、`config/uma_defaults.yaml`の`uma.inference_settings`(既定`single_point`。T4を含むどのGPU・CPUでも動く)を、
  常に渡す。UMA Nitro(`md`・`md_high_precision`)は、A100・H100・H200・GB200・GB300だけで動き、組成が変わらない1つの系の
  MD・緩和向けのため、既定にしない。`requirements-uma.txt`の下限は、この名前を受け付ける`2.27`にする(古い版は、`single_point`を
  受け付けない可能性がある)。`fairchem-core`が引数の意味を変えた場合に、「入力内容のエラー」と誤って表示されないよう、
  `uma_engine.load_predictor`が`ValueError`・`TypeError`を`UmaSetupError`にして、版を添えて知らせる。
- `requirements.txt`では、`numpy`・`scipy`・`PyYAML`などColab標準のパッケージを`==`で固定しない(Colab既存の版と食い違い、ソースビルドが
  失敗するため)。他のパッケージも、`==`ではなく`>=`で最小版を指定する。ノートブックのインストールセルは、1パッケージずつ
  インストールして、失敗したパッケージを特定できるようにする。
- 外部ライブラリのライセンス・引用の表示: コードを改変せず、依存パッケージとして利用する範囲では、画面上の法的な表示義務はない。
  ただし、実際に計算を行うソフトウェアを明記するため、`README.md`に使用ライブラリ・ライセンスの表を載せる。UMA(学習済みモデル)の
  ライセンス・引用は、一次情報へのリンクを、`THIRD_PARTY_NOTICES.md`・ノートブック冒頭・`uma_backend/uma_notice.py`に載せる。

### lockファイルを軽量に保つ

`requirements-lock.txt`・`requirements-uma-lock.txt`は、`pip freeze`の全量(Colabのプリインストール分を含め、700個以上)ではなく、
`requirements*.txt`に明示したパッケージ(GPU4PySCF関連とCuPyは別のファイル)だけを、ノートブックのセルが抜き出して生成する。
全量を書くと、インストールのセルが700回以上の`pip install`になり、非常に時間がかかるため。間接的な依存パッケージのバージョンは
固定されない。Colabのランタイムは常に最新版を使うため、基盤部分(Python・numpy・torchなど)は、ランタイムの更新で変わる。
更新は「現在の実行環境を確認する」セルが知らせる。インストールの失敗は、1パッケージずつのインストールで原因を特定する。

## ノートブックのランタイム設定(メタデータの例)

```json
"metadata": {
  "accelerator": "GPU",
  "colab": {
    "gpuType": "T4"
  }
}
```

UMA版(`ColabApp_UMA.ipynb`)は、T4 GPUを記録する。PySCF版(`ColabApp.ipynb`)は、不特定多数の利用者の
GPU割り当てを消費しないよう、「ハードウェアアクセラレータ: なし(CPU)」のままにする(GPUランタイムなら、GPU4PySCFを自動で使う)。

どちらも、ランタイムの版(`runtime_attributes.runtime_version`)は記録しない。Colabが過去の版を提供する期間は
公開から1年のため、固定すると、いずれ使えなくなる。

## Colabのランタイムが更新されたときの対応

動作を確認した環境は、`config/colab_runtime.yaml`に記録する。「現在の実行環境を確認する」セル(両ノートブックの「1-c」)が、
現在の版と記録を比べ、違えば警告する(実行は止めない)。更新するときは、次の順で進める。

1. `feature/名前`のブランチを`BRANCH`に指定し、PySCF版・UMA版を最新のランタイムで最後まで実行して、動作を確認する。環境の表示は、依存ライブラリのインストール前に確認する(実行し直すときは「ランタイムを接続解除して削除」を選ぶ。セッションの再起動では、インストール済みの版が残る)。失敗する場合は、コードや`requirements*.txt`を直す。
2. `config/colab_runtime.yaml`の`runtime`(`label`・`verified_on`・`python`)と`expected_environment`を、確認した値に更新する。
3. Pythonの版が変わった場合は、`bash scripts/setup_dev_env.sh --recreate`で、Macの仮想環境を作り直す(`tests/test_colab_runtime.py`が版の違いを検出する)。「ローカルの開発環境」のライブラリの版の記載も更新する。
4. 単体テストを通し、リリースのときに、最新のランタイムで生成したlockファイルを`main`に反映する(記録を更新するまで、`main`はlockファイルを使わない)。

## 今後の予定・検討中の事項

- **仕様書に、ファイル単位の関連テストと関連ファイルを自動で集計する**: 現在は、項目ごとの「関連テスト」の和集合を、手順(「作業のルール」)で
  求めている。`tests/spec_analysis.py`に、ソースファイルごとの「関連テスト」「関連設定(`load_yaml`の名前)」「関連ノートブック」を集計して
  表示する機能(`python tests/spec_analysis.py --files uma_backend/uma_engine.py`のような引数)を足し、`tests/test_agents_spec.py`で
  検査する案。実装の手順は、利用者が`spec_analysis.py`・`test_agents_spec.py`と`tests/`全体をそろえて、別の作業として行う。
- **UMA版のエネルギー一点計算**: 選択肢は`config/uma_purposes.yaml`(PySCF版と別のファイル。エンジンごとに、計算目的を追加する時期が
  異なりうるため)に置き、`uma_backend/uma_pipeline.py`に`PURPOSE_HANDLERS`を設ける。`gui.uma_screen`は、`CalculationScreen`に
  計算目的の一覧を渡す。表示(`gui.purpose_views.SinglePointView`)と結果の入れ物(`common_backend.single_point`)は、PySCF版と共通。
  出力は、`.xyz`と計算ログ。
- **UMA版のTS(遷移状態)探索**: `Sella`(外部パッケージ)またはASE組み込みのDimer法のどちらで実装するかは未定。
- **座標を固定した構造最適化(スキャン)**: 必要になった時点で、UMA版・PySCF版のそれぞれについて検討する。
- **UMAで最適化した構造への、PySCFによる一点計算**: 現在は、UMA版の最終構造(`.xyz`)をPySCF版に読み込ませて実行する。UMA版の画面から
  直接実行して、分子軌道・原子電荷を見られるようにする機能は、案の段階。
- **PySCF版の振動数計算でのGPU利用**: Hessian計算だけ試験的にGPUを使い、失敗したらCPUにフォールバックする案(現在は、
  最終構造のCPU再計算と振動数計算を、常にCPUで行う)。
- **`io_reader._read_with_ase`の移動**: `ase_bridge`へ移すと、`io_reader`と`ase_bridge`が互いをimportする。`Structure`・`StructureError`を
  別のモジュールに分ければ移せるが、importする側が広く変わる。必要になった時点で検討する。

## バージョン管理・ブランチ運用

### ブランチ

`main`から枝分かれした作業用のブランチで、`main`に影響を与えずに開発する。完成したら合流(merge)する。
お一人での開発のため、Gitflowの縮小版を使う。

| ブランチ | 役割 | 存続期間 |
|---|---|---|
| `main` | 常に動く状態を保つ本流。ここに乗っている各コミットが1つのリリース。タグ(`v0.2.2`等)は、必ずこのブランチ上に打つ | 恒久的 |
| `develop` | 次のリリースに向けた作業をまとめる場所。featureブランチをここに集約してから、動作確認して`main`に合流させる | 恒久的 |
| `feature/<名前>` | 1つの機能・まとまった作業ごとに`develop`から切る作業用ブランチ(例: `feature/uma-preopt`)。完成したら`develop`に合流させ、削除する | 一時的 |

`release`ブランチ・`hotfix`ブランチは作らない(複数の未完成機能が同時に動く状況がないため。`develop`が、そのまま次のリリース候補を兼ねる)。
共同開発者が増えて複数の機能が同時進行するようになったら、導入を検討する。

- `main`・`develop`・`feature/*`は、同じ1つのGitHubリポジトリに共存する。`git push origin <ブランチ名>`したブランチだけが、GitHubにも現れる。
- エンドユーザー(高校生等)から見えるのは、常に`main`だけ。Colabの共有リンクは`.../blob/main/ColabApp.ipynb`のように`main`を指すため、
  `develop`・`feature/*`の作業は、`main`にマージしてpushするまでは、公開版に影響しない。

### 基本の流れ

1. 作業の開始: `git checkout develop` → `git pull origin develop` → `git checkout -b feature/名前`
2. `feature/名前`上で、コミットを重ねる(`git add -A` → `git commit -m "..."`)。単体テストが通ったら、`git push origin feature/名前`する
   (Colab実機での動作確認には、pushが必要。詳しくは「開発・動作確認の進め方」の「確認の順序」)。
3. 動作確認(Colab実機を含む)が取れたら、`develop`に合流させて削除する(`--no-ff`で、合流専用のコミットを必ず1つ作る)。
   ```
   git checkout develop
   git merge --no-ff --no-edit feature/名前
   git branch -d feature/名前
   ```
   `--no-edit`は、合流コミットのメッセージの編集画面(`vim`など)を開かず、自動のメッセージ(`Merge branch 'feature/名前' into develop`)で
   確定する指定。`git merge`には、必ず`--no-edit`を付ける(`--no-commit`で止めて確認するときを除く)。
4. `develop`に十分な変更が溜まったら、`main`に合流させてタグを打つ(詳細は、後述の「`main`ブランチへのリリース(マージ)の手順」)。

### 変更履歴の記録

変更履歴は、`feature/*`上のコミットのメッセージ(何を、なぜ変えたかを書く)と、リリース時のタグメッセージ(`git tag -a vX.Y.Z -m "変更点"`)に書く。
合流コミットは、`--no-edit`の自動のメッセージで作るため、そこには書かない。
タグを打ったら、GitHubで、そのタグから「Create a new release」を選び、リリースノートに同じ内容を貼り付ける。`CHANGELOG.md`は使わない(二重管理になるため)。

### バージョン番号(`__version__`)の更新

`__version__`は、**リポジトリ全体のリリース番号(Gitタグ。先頭に`v`を付けた`vX.Y.Z`)と同じ値**にする。値は`common_backend/version.py`に
1か所だけ書く(画面のタイトル・UMA版の計算ログ・READMEとの整合検査が使うため、全ての層からimportできる`common_backend`に置く)。
新しい機能を`develop`から`main`へリリースする直前に、次をすべて行う。

1. `common_backend/version.py`の`__version__`を、新しい`X.Y.Z`に更新する(`__version__`を定義している場所は、ここだけ。
   `tests/test_version_sync.py`が、`pyscf_backend`・`uma_backend`に別の定義がないことを検査する)。
2. `README.md`冒頭の「現在のバージョン」を、`vX.Y.Z`に更新する(`tests/test_readme.py`が、`__version__`との一致、リンク、コードフェンス、
   記載ファイルの存在を検査する)。
3. このファイル末尾の「仕様書」と「ディレクトリ構成」を見直し、追加・変更したファイルと仕様を反映する。
4. テストが通ることを確認する(`python -m unittest discover -s tests -p "test_*.py"`)。
5. Colab実機で動作を確認したあと、`main`上で`git tag -a vX.Y.Z -m "変更内容"`を作成して、pushする。

### lockファイルの運用(`main`ブランチだけでGit管理する)

`requirements-lock.txt`(PySCF版)・`requirements-gpu-lock.txt`(PySCF版のGPU4PySCF・CuPy)・`requirements-uma-lock.txt`(UMA版)は、**`main`ブランチにだけ**含める。
開発中のブランチ(`develop`・`feature/*`)には含めない。

- **仕組み**: `.gitignore`には、`AGENTS.md`・`requirements-lock.txt`・`requirements-gpu-lock.txt`・`requirements-uma-lock.txt`の4つを**全ブランチ共通で**書いておく
  (`AGENTS.md`は、lockファイルと逆に、`main`以外で追跡する。次の節を参照)。`.gitignore`が効くのは、まだ追跡していないファイルだけである。
  `main`でlockファイルを`git add -f`(強制追加)して一度コミットすれば、以後は追跡されるため、変更は普通の`git add -A`で記録される。
  `develop`・`feature/*`には、lockファイルが存在しないため、追跡されず、`.gitignore`のとおり無視される。
- **Colab上の挙動**: ノートブックのインストールのセルは、lockファイルがあり、インストール前の版が`config/colab_runtime.yaml`の`expected_environment`と
  すべて一致する場合だけlockファイルを使い、それ以外は`requirements*.txt`を使う(`common_backend.runtime.choose_requirements_file`)。そのため、
  `main`で実行すると、常に動作確認済みの同じ組み合わせになり、開発中のブランチでは、`requirements*.txt`の指定どおりにインストールされる。
- **GPUの版の固定**: PySCF版の「2-b」は、確認済みの環境では`requirements-gpu-lock.txt`、それ以外では`requirements-gpu.txt`でインストールする。
  「2-c」は、GPU4PySCFが入っている(GPUで動作を確認できた)ときだけ、`requirements-gpu-lock.txt`を書き出す。CPUのランタイムでは書き出さない。
- **lockファイルを作る場所**: Colab上で、ノートブックが自動生成する(PySCF版は「2-c」、UMA版は「3-b」のセル)。生成先はColabの
  `/content/qchem_colab_app/`なので、リリースのときに、ダウンロードして、手元の`main`に置く。
- **リリース前の最新版の反映**: lockファイルは、ノートブックを実行すると、どのブランチでも書き出される。そのため、`develop`か`feature/*`での
  Colab実機確認の直後に、その確認で書き出された**最新のlockファイル**をダウンロードしておき、`main`へのマージ(コミットの前)で、
  `main`のlockファイルを、それに置き換える(手順は「リリースの手順」の1と4)。マージの前に反映するのは、古いlockのままの`main`を
  push・公開しないため、特に`requirements*.txt`を変更したリリースでは、古いlockに新しいパッケージが含まれず、インストールで不足が出るため。
  ダウンロードしたあとに`requirements*.txt`や依存パッケージの版が変わる変更を加えたら、確認し直して、ダウンロードし直す。
- **最新のlockファイルが手に入らなかったとき**(`requirements*.txt`を変更したリリースに限る): `main`の古いlockを`git rm`で削除して、
  pushしておく。Colabの実行で、新しいlockが生成される(手順は「リリースの手順」の5)。
- **注意(守ること)**:
  - `main`を`develop`にマージしない(lockファイルが`develop`に入ってしまう)。マージは、常に`develop`→`main`の向き。
  - `develop`・`feature/*`では、lockファイルを`git add -f`しない。
  - `main`から`develop`へ切り替えると、lockファイルが作業フォルダから消える。`main`にだけ存在するためで、正常。
  - `main`のlockファイルと`expected_environment`は、同じ環境のものにする(リリースのときに、両方を最新のColab確認の内容にする)。

### `AGENTS.md`のGit管理(`main`では追跡しない、`develop`・`feature/*`では追跡する)

`AGENTS.md`は、開発者向けの文書であり、エンドユーザーが見る`main`には載せない。一方、`develop`・`feature/*`では、GitHubに履歴とバックアップを
残すため、追跡する。

- **仕組み**:
  - `.gitignore`の`AGENTS.md`の行は、全ブランチ共通で残す(ブランチごとに`.gitignore`を変えると、マージのたびに競合や上書きが起きるため)。
    `.gitignore`は、まだ追跡していないファイルにしか効かないので、追跡している`develop`・`feature/*`では、変更は普通の`git add -A`で記録される。
  - `develop`→`main`のマージでは、`AGENTS.md`が`main`に入ってしまう。そのため、マージの直後(コミットの前)に、
    `git rm --cached --ignore-unmatch AGENTS.md`で、`main`の追跡から外す(手順は、次の「リリースの手順」の4)。
  - 2回目以降のリリースでは、「`main`では削除済み」と「`develop`で変更」がぶつかり、`CONFLICT (modify/delete): AGENTS.md`と表示される。
    これは想定どおりで、同じ`git rm --cached`で解消できる。
- **手順の漏れを防ぐ仕組み(gitフック)**: `.githooks/`に、次のフックを置いている(全ブランチで追跡)。
  - `pre-commit`・`pre-merge-commit`: `main`上で`AGENTS.md`が追跡されている状態のコミットを、拒否する(検査の本体は`check-agents.sh`)。
  - `pre-push`: `main`・タグのpushに、`AGENTS.md`を含むコミットが入っていたら、pushを中止する。
  - フックは、クローンごとに、次の設定を1回だけ行わないと有効にならない(設定は`.git/config`に保存され、リポジトリには含まれない):
    `git config core.hooksPath .githooks`と`chmod +x .githooks/*`。
  - フックは、自動で直すのではなく、間違いを止めて、直し方を表示する。`--no-verify`を付けると、フックはスキップされる(付けないこと)。
  - `tests/test_githooks.py`が、フックの動作(拒否・許可)を、一時的なリポジトリで検査する。
- **注意(守ること・起こること)**:
  - `main`を`develop`にマージしない。`main`では`AGENTS.md`が追跡されていないため、`develop`の`AGENTS.md`まで削除されてしまう。
  - `AGENTS.md`を編集したら、ブランチを切り替える前に、コミットする(未コミットのまま切り替えると、gitが警告して拒否することがある)。
  - `main`に切り替えると、`AGENTS.md`が作業フォルダから消えることがある。`develop`に戻ると、再び現れる。どちらも正常。
  - `main`に`AGENTS.md`が入った状態でコミットしてしまった場合(フックが無効だった等)は、`git rm --cached AGENTS.md` → `git commit`で
    追跡から外す。履歴を消す操作(強制プッシュ等)は、しない。`push`済みの場合は、状況を相談する。

### `main`ブランチへのリリース(マージ)の手順(Claudeが、`main`へのマージのコマンドを案内するときは、必ず次をすべて含める)

利用者はgitに不慣れなため、**実行するコマンドと、実行するタイミングを、毎回、省略せずに書く**。
`vX.Y.Z`は新しいバージョン、`feature/名前`は作業ブランチ名に置き換える。

1. **事前確認**:
   - `git status` が `nothing to commit, working tree clean` であること。
   - `grep -n "lock\|AGENTS" .gitignore` で、`.gitignore`に`AGENTS.md`・`requirements-lock.txt`・`requirements-gpu-lock.txt`・`requirements-uma-lock.txt`の4行があること。
     足りなければ、`printf 'ファイル名\n' >> .gitignore`で追加する。
   - `git config core.hooksPath`が`.githooks`と表示されること。表示されなければ、`git config core.hooksPath .githooks`と
     `chmod +x .githooks/*`を実行する。
   - `git ls-files AGENTS.md`が、`develop`上で`AGENTS.md`と表示されること(追跡されていること)。
   - **GPU4PySCFの動作確認(必須)**: `develop`か`feature/名前`を`BRANCH`にして、PySCF版を**T4 GPUランタイム**で最初から実行する
     (「ランタイムを接続解除して削除」のあと)。次の3点を確認できるまで、`main`へマージしない。
     「2-b」に「GPU4PySCFのインストールと動作確認に成功しました」と表示される。水分子の計算(振動数計算あり)が完了し、ZPEと自由エネルギーが
     表示される。計算ログに「CPUにフォールバックします」の警告がない。
   - **lockファイルの確認**(`main`だけがlockファイルを管理しているため、`main`へのマージの前に、必ず行う):
     1. `develop`か`feature/名前`を`BRANCH`にしたColab実機確認(PySCF版・UMA版の両方)のあとに、Colab左のファイルパネルで、
        `qchem_colab_app`フォルダ内の`requirements-lock.txt`・`requirements-gpu-lock.txt`(PySCF版の「2-c」が、GPUランタイムで生成)と`requirements-uma-lock.txt`(UMA版の「3-b」が生成)を、
        右クリックから「ダウンロード」して、`~/Downloads/`に置く(**この3つが、マージの前に反映する、最新のlockファイル**。
        ダウンロード後に`requirements*.txt`を変更したら、Colabで確認し直して、ダウンロードし直す)。
     2. `git diff --stat 前回のタグ develop -- requirements.txt requirements-gpu.txt requirements-uma.txt`で、前回のリリースから、依存パッケージの指定が
        変わったかを確認する(変わっていれば、`main`のlockファイルは古く、そのままでは使えない。必ず、1の最新版に置き換える)。
2. **バージョンの更新**(作業ブランチ上): `common_backend/version.py`・`README.md`冒頭を`X.Y.Z`に更新し、このファイル末尾の「仕様書」を見直し、
   テストを通して、コミットとpushをする(詳しくは「バージョン番号(`__version__`)の更新」)。
3. **`develop`への統合**: `git checkout develop` → `git pull origin develop` → `git merge --no-ff --no-edit feature/名前` →
   `git push origin develop`。
4. **`main`への統合**(`AGENTS.md`を`main`に入れない手順を含む。コミットの前に、必ず、止めて確認する):
   1. `git checkout main` → `git pull origin main`
   2. `git merge --no-ff --no-commit develop`(マージの内容を確認してからコミットするための指定。`CONFLICT (modify/delete): AGENTS.md`と出るのは、
      想定どおり。それ以外のファイルで`CONFLICT`と出たら、`git merge --abort`で中止して、状況を相談する)
   3. `git diff --name-only --diff-filter=U`(`AGENTS.md`だけが表示されるか、何も表示されないこと)
   4. `git rm --cached --ignore-unmatch AGENTS.md`
   5. `git diff --name-only --diff-filter=U`(何も表示されないこと)と、`git status`(`AGENTS.md`が出ないこと)
   6. **最新のlockファイルの反映**(コミットの前): `cp ~/Downloads/requirements-lock.txt ~/Downloads/requirements-gpu-lock.txt ~/Downloads/requirements-uma-lock.txt .` →
      `git add -f requirements-lock.txt requirements-gpu-lock.txt requirements-uma-lock.txt` →
      `git status`(3つのlockファイルが`modified:`または`new file:`で出ること。`AGENTS.md`が出ないこと)
   7. `git commit -m "vX.Y.Z: developをmainに統合"` → `git push origin main`(フックが、`AGENTS.md`の混入を検査する)。
      このコミットが、`develop`の内容と、動作確認済みの最新のlockファイルを、同時に`main`に入れる。
5. **最新のlockファイルが手に入らなかったときだけ**(`requirements*.txt`を変更したリリースに限る): `git rm --ignore-unmatch requirements-lock.txt requirements-gpu-lock.txt requirements-uma-lock.txt` →
   `git commit -m "古いlockファイルを削除(依存パッケージの変更のため)"` → `git push origin main`(`main`にlockファイルが、まだ無い場合は不要)。
6. **`main`でのColab確認**: 両ノートブックを、「1-a」セルの`BRANCH`を`main`にして、上から実行する(PySCF版はT4 GPUランタイム)。「インストールに使用するファイル」が
   `requirements-lock.txt`(UMA版は`requirements-uma-lock.txt`)になっていることと、動作に問題がないことを確認する。
   lockファイルが使われない場合は、`config/colab_runtime.yaml`の記録と現在の環境を確認する。
   このとき、「2-c」「3-b」のセルが、lockファイルを書き出し直す(上の4の6で反映した内容と同じになるのが、通常)。
7. **lockファイルの記録し直し**(書き出し直した内容が、反映済みの内容と違うときだけ): Colab左のファイルパネルで、両ファイルを
   ダウンロードして、手元のリポジトリ直下(`main`が選ばれている状態)に置く → `git add -f requirements-lock.txt requirements-gpu-lock.txt requirements-uma-lock.txt` →
   `git status`(変更した分が`modified:`で出ること。`AGENTS.md`が出ないこと) →
   `git commit -m "vX.Y.Z: 動作確認済みの依存バージョンを記録(lockファイル)"` → `git push origin main`。違いがなければ、不要。
8. **タグ**: `git tag -a vX.Y.Z -m "変更内容"` → `git push origin vX.Y.Z`(タグは、lockファイルの記録(4の6、または7)のあとに付ける。
   タグの時点のlockが、その版の依存バージョンになる)。続けて、GitHubで「Create a new release」を行う。
9. **後片付け**: `git branch -d feature/名前` → `git push origin --delete feature/名前` → `git checkout develop`
   (開発に戻る。lockファイルが作業フォルダから消え、`AGENTS.md`が現れるのは正常)。

### ロールバックの方法

- 最新版に不具合があった場合は、`git checkout v0.2.1`のようにタグを指定してチェックアウトするか、問題のコミットを`git revert <コミットID>`で打ち消す。
- `main`には、動作確認済みの依存バージョンを記録したlockファイルが含まれるため、タグを指定してチェックアウトすれば、その版の依存バージョンも再現できる。

## 開発メモ(実装上の注意)

- **テストの`ResourceWarning: unclosed file`**: PySCFの`SCF`オブジェクトは、作るたびに、チェックポイント用の一時ファイルを開く。
  オブジェクトが循環参照のまま解放されると、PySCF側で閉じられず、テストの終了時に警告が複数出る(このリポジトリの`open()`が原因ではない。
  `with`の外の`open()`がないことは、構文解析で確認した)。`tests/real_molecules.py`が、読み込み時に`pyscf.scf.hf.MUTE_CHKFILE = True`にして、
  一時ファイルを作らないようにしている。新しい警告が出たら、`python -X dev -X tracemalloc=15 -W always -m unittest ...`で、ファイルを
  開いた場所を調べる。
- **PySCFの虚振動の表現**: `pyscf.hessian.thermo.harmonic_analysis`は、既定(`imaginary_freq=True`)では、虚振動を、実部が0の複素数
  (例: `0+2268j`)で返す。実部だけを取ると`0.0`になり、虚振動が検出されない(v0.2.2で、実物のPySCF 2.14.0で確認して直した)。
  `pyscf_backend/freq.py`の`_signed_wavenumber`が、虚部の大きさを負の値にして、`common_backend/vibration.py`と同じ
  「虚振動は負の値」にそろえる。PySCFの版が変わったときは、直線の水(鞍点)で虚振動が2個になることを、`tests/test_freq.py`が確認する。
- **構造最適化のエネルギー履歴がほぼ1点しかない場合**: `pyscf_backend/optimize.py`の`_make_callback()`内で、PySCFのgeomeTRIC連携が渡す
  コールバック引数のキー名(`energy`・`e_tot`・`mol`・`coords`等)が、使っているPySCFの版と一致していない可能性がある。
  `pyscf.geomopt.geometric_solver`のソースと照らし合わせて調整する。
- **GPU**: GPUを使うかどうかは、GPUランタイムかどうか(`common_backend.runtime.nvidia_gpu_detected`が、`nvidia-smi`が成功するかで判定する)で
  自動的に決める(GUIにチェックボックスは置かない)。UMA版は、torchがGPUを使えるか(`runtime.torch_cuda_available`)で決める。
  ColabのCUDAが13系でも`gpu4pyscf-cuda12x`を使う(`gpu4pyscf-cuda13x`は、T4で`no kernel image is available`になる報告がある)。
  Colabには`cupy-cuda13x`が導入済みで、`cupy-cuda12x`と同じ`cupy/`フォルダに書き込むため、「2-b」のセルが全て削除してから
  `cupy-cuda12x[ctk]`だけを入れ直す。動作確認の計算に失敗した場合はGPU4PySCFを削除し、CPUで計算する。
- **最終構造のCPU再計算・振動数計算をCPUで行う理由**: GPU4PySCFの解析的Hessian・分子軌道(cubegen)・Mulliken電荷計算の対応状況は、
  主にDFT向けに整備されており、HFでの対応状況やGPU上のSCFオブジェクトをそのまま渡せるかが確認できていない。また、Hessian計算は
  メモリを多く使い、Colab無料枠のT4(VRAM約15GB)ではメモリ不足になりやすい。確実に動くCPU版に、一度変換する。
- **エネルギー一点計算のGPU利用**: GPU4PySCFのSCFは、CPUでのSCFの初期密度行列を作るためだけに使う。画面に出すエネルギー・
  分子軌道・電荷・moldenは、CPUのSCFの結果である。GPUでの計算が失敗した場合は、初期値なしのCPUの計算に切り替える。
- **SCFが収束しない場合**: `engine.run_scf()`が、レベルシフト付きで自動的に1回やり直す。それでも収束しなければ、画面に日本語の原因・対策を表示する。
- **moldenファイル**: MacMolPltが分子軌道の等値面表示に対応しているのはデカルト型のガウス関数だけのため、`mol.cart = True`(6D/10F)で出力する。
  実際にMacMolPltで開いての確認は、できていない。表示できない場合は、`.molden`の中身([Atoms]・[GTO]・[MO])から原因を調べる。
- **原子電荷の色付け**: Mulliken電荷を基準にする(青=正・緑=中性付近・赤=負)。ESP(静電ポテンシャル)基準にしないのは、`mol.cart = True`のとき、
  ESPの計算に使う補助分子(`fakemol_for_charges`。球面調和関数型に固定)と型が合わず、計算できないため。
- **開殻分子の分子軌道**: PySCFの開殻(UHF/UKS)では、`mo_occ`・`mo_energy`が2行、`mo_coeff`が3次元の配列になる。αスピンの軌道を基準に扱う
  (`analysis_pyscf._occupations`・`visualizer_pyscf._mo_coeff_for_cube`)。
- **UMA版のトラブルシューティング**(Hugging Faceのアクセス、`torch`の更新、GPUが使えない、など)は、
  利用者向けに、`README.md`の「トラブルシューティング」にまとめている。

# 仕様書(モジュールと関数の仕様)

この仕様書は、リポジトリに含まれるソース、設定、ノートブックおよびテストの公開的な仕様をまとめたものである。ファイルの構成は、
上の「ディレクトリ構成」を参照。`AGENTS.md`は、`develop`・`feature/*`にだけ存在し、`main`には存在しない(「`AGENTS.md`のGit管理」を参照)。

## 仕様(モジュールと関数)

各項目(関数・クラス・メソッド・プロパティ・公開定数)は、次の行に分けて書く。

- 引数: 受け取る値(ない場合は「なし」)
- 戻り値: 返す値
- 目的: 何のためにあるか
- 技術選定・例外: 技術・方式を選んだ理由、送出する例外(ある場合のみ)
- 呼出先: この項目が呼び出す、プロジェクト内の項目(ない場合は「なし」)
- 呼出元: この項目を呼び出す、プロジェクト内の項目(ない場合は「なし」)
- 関連テスト: この項目を参照しているテストファイル(ない場合は「なし」。呼出元には、テストを含めない)

呼出先・呼出元は、プロジェクト内のものだけを、テストを除いて書く。他のモジュールの項目は`gui.parts.ChargeInput`のようにパッケージ名からの名前で、同じモジュールの項目は短い名前で書く。名前の後ろの括弧は、呼出しの種類を表す(「定数」: 定数の参照、「コールバックとして登録」: 呼出しをイベントやコールバックに任せる登録、「例外の捕捉」: `except`での捕捉、「属性として参照」: プロパティの参照)。クラスの「呼出先」は、`__init__`の呼出先、「呼出元」は、そのクラスを生成する箇所である。モジュール内の項目は、ソースファイルの定義の順に並べる。

「呼出先」「呼出元」「関連テスト」の行は、**手で書かず**、`python tests/spec_analysis.py --fix`が、ソースとテストの構文解析から更新する。`tests/test_agents_spec.py`が、これらの行が最新か、ソースの定義すべてに項目があるか(逆も同じ)を検査する(`AGENTS.md`がない`main`ブランチでは、スキップする)。構文解析では分からない呼出し(型の分からない変数の属性の参照など)は、`tests/spec_analysis.py`の`MANUAL_EDGES`に足す。関連テストは、テストに、その名前があり、かつ、(名前がプロジェクト全体で1つだけ、またはテストがそのモジュールをimportしている)ときに挙げる(メソッド・プロパティは、モジュールのimportと、クラス名・メソッド名の両方が必要)。関数・クラス・メソッド・公開定数を追加・変更・削除したときは、項目の文章(引数・戻り値・目的など)を手で直してから、`--fix`を実行する。

- `ColabApp.ipynb`
  - 目的: PySCF 版の Colab 実行入口。GitHub からのブランチ／タグ選択取得、実行環境の版の確認、依存関係と任意 GPU4PySCF の導入、lock ファイルの生成、サンプル構造の作成、`gui.pyscf_screen.build_app()` の表示を順に行う。目的はブラウザだけで PySCF 計算を実行可能にすること。すべてのコードセルは、メタデータ `cellView: form` と先頭行の `#@title 題名` により、既定でコードを折りたたんで題名だけを表示する（ColabReaction と同じ方式。クリックすればコードを開ける）
  - 呼出先: `common_backend.runtime.environment_report`、`common_backend.runtime.current_environment`、`common_backend.runtime.choose_requirements_file`、`gui.pyscf_screen.build_app`
  - 呼出元: なし（利用者が Colab で開いて実行する入口）

- `ColabApp_UMA.ipynb`
  - 目的: UMA 版の Colab 実行入口。実行環境の版の確認、Hugging Face の利用案内とトークンの環境変数への設定、UMA 用依存関係の導入、GPU 確認、ウィジェット表示の準備、`gui.uma_screen.build_app()` の表示を行う。トークンをノートブックの保存状態や GUI 状態へ残さない設計を採る。すべてのコードセルは、メタデータ `cellView: form` と先頭行の `#@title 題名` により、既定でコードを折りたたんで題名だけを表示する（ColabReaction と同じ方式。クリックすればコードを開ける）
  - 呼出先: `common_backend.runtime.environment_report`、`common_backend.runtime.current_environment`、`uma_backend.uma_hf.login_from_environment`、`uma_backend.uma_hf.check_model_access`、`uma_backend.uma_hf.UmaSetupError`（例外の捕捉）、`common_backend.runtime.choose_requirements_file`、`gui.uma_screen.build_app`
  - 呼出元: なし（利用者が Colab で開いて実行する入口）

- `README.md`

  利用者向けの文書。利用目的、できること・できないこと、Colab 実行手順、UMA 版の使い方とライセンス・引用、PySCF 版・UMA 版のトラブルシューティング、使用ライブラリを説明する。冒頭の「現在のバージョン」は `common_backend.version.__version__` と一致させる。

- `THIRD_PARTY_NOTICES.md`

  PySCF 版・UMA 版で使用する第三者ソフトウェアのライセンスおよび通知情報を記録する。

- `requirements.txt` / `requirements-lock.txt`

  PySCF 版の依存関係を定義する。前者は導入時の許容範囲、後者は Colab またはローカルで確認した軽量な固定記録である。GPU4PySCF は Colab の GPU ランタイムでだけ導入し、指定は `requirements-gpu.txt`、確認した版は `requirements-gpu-lock.txt` に置く。

- `requirements-uma.txt` / `requirements-uma-lock.txt`

  UMA 版の依存関係を定義する。`fairchem-core`、ASE、Hugging Face クライアントを中心とし、Colab 標準の `ipywidgets` を維持する。

### qchem_colab_app

- `__init__.py`

  最上位パッケージ（名前空間）の識別用モジュール。公開関数は持たず、何も import しない。プロジェクト固有の名前のパッケージを1つだけ置き、その下に `gui`・`common_backend`・`builder_backend`・`pyscf_backend`・`uma_backend` を入れることで、他のライブラリの同名のモジュールとの衝突を避ける。

### common_backend

画面にも、PySCF・UMA のどちらの計算エンジンにも依存しない、バックエンドの共通部品。引数・戻り値を元素記号、座標、数値、辞書などのプレーンな値に寄せ、両アプリが同じ入出力部品を使えるようにする。プロジェクト内のどのパッケージも import しない。

- `__init__.py`

  共通部品パッケージの識別用モジュール。公開関数は持たない。

- `ase_bridge.py`

  共通の構造（`io_reader.Structure`）を ASE のオブジェクトに変換する。画面にも計算エンジンにも依存しない。電荷・スピン多重度の設定は、計算器ごとの約束のため、含まない。

  - `structure_to_atoms(structure) -> ase.Atoms`
    - 引数: 共通の構造（`symbols`・`coords`［Å］を持つ `Structure`）
    - 戻り値: 元素記号と座標だけを設定した ASE `Atoms`
    - 目的: 共通の構造を、ASE のオブジェクトに変換する。電荷・スピン多重度は、計算器ごとの約束のため、ここでは設定しない。ase は関数の中で import する
    - 呼出先: なし
    - 呼出元: `uma_backend.uma_engine.build_atoms`
    - 関連テスト: `tests/test_ase_bridge.py`、`tests/test_uma_engine.py`

- `config_loader.py`

  `config/` 配下の YAML 設定を読み込む共通関数。PySCF 版・UMA 版が同じ関数を使う。

  - `PROJECT_ROOT`
    - 目的: リポジトリのルートの場所を `pathlib.Path` で保持する。このファイルは `<リポジトリ>/qchem_colab_app/common_backend/` にあるため、3つ上をルートとする
    - 呼出先: なし
    - 呼出元: `CONFIG_DIR`（定数）
    - 関連テスト: `tests/test_config_loader.py`

  - `CONFIG_DIR`
    - 目的: `config/` の場所（`PROJECT_ROOT` の直下）を `pathlib.Path` で保持する
    - 呼出先: `PROJECT_ROOT`（定数）
    - 呼出元: `load_yaml`（定数）
    - 関連テスト: `tests/test_config_loader.py`

  - `load_yaml(filename: str) -> dict | list`
    - 引数: `config/` 内の YAML ファイル名
    - 戻り値: パース結果
    - 目的: 設定読込みを一元化し、ファイルが無いときは配置を確認する日本語メッセージの `FileNotFoundError` にする
    - 呼出先: `CONFIG_DIR`（定数）
    - 呼出元: `common_backend.runtime.choose_requirements_file`、`common_backend.runtime.environment_report`、`gui.builder_screen.BuilderPanel.__init__`、`gui.builder_screen.StructurePreview.render`、`gui.pyscf_screen.build_app`、`gui.uma_screen.build_app`、`pyscf_backend.engine._load_basis`、`pyscf_backend.engine._load_functional`、`uma_backend.uma_engine.load_predictor`
    - 関連テスト: `tests/test_builder_geometry.py`、`tests/test_colab_runtime.py`、`tests/test_config.py`、`tests/test_config_loader.py`、`tests/test_gamess_input.py`、`tests/test_pipeline.py`、`tests/test_purpose_views.py`、`tests/test_pyscf_notebook.py`、`tests/test_pyscf_screen.py`、`tests/test_runtime.py`、`tests/test_uma_config.py`

- `cube.py`

  Gaussian cube 形式のファイルの読取り。標準ライブラリだけで動き、画面にも計算エンジンにも依存しない。

  - `max_abs_value(cube_path: str) -> float`
    - 引数: Gaussian cube 形式のファイルのパス
    - 戻り値: 格子点上の値の最大絶対値（値が 1 つもなければ 0.0）
    - 目的: cube ファイルのヘッダー（コメント 2 行・原子数行・軸 3 行・原子リスト）を読み飛ばして、値の本体だけから最大絶対値を求める。分子軌道の等値面の閾値を決めるための、cube の直接読取り
    - 技術選定: 標準ライブラリだけで読む。PySCF の `cubegen.orbital` が値の配列を返さない版でも、書き出した cube ファイルから閾値のもとを得られるようにするため
    - 呼出先: なし
    - 呼出元: `pyscf_backend.visualizer_pyscf.render_orbital`
    - 関連テスト: `tests/test_cube.py`、`tests/test_visualizer.py`

- `elements.py`

  元素に関するデータ（原子番号・共有結合半径の表。H〜Xe）。画面にも計算エンジンにも依存しない。扱える元素の範囲は、この表で決まる。特定のエンジンが扱えない元素の判定（例: PySCF 版の遷移金属）は、そのエンジンのパッケージにある。

  - `ATOMIC_NUMBERS`
    - 目的: 元素記号から原子番号への表（H〜Xe）。読み込める元素の範囲の判定、電荷・スピン多重度の検証で使う全電子数の計算、軌道の数え上げに使う。表はここだけに置く
    - 呼出先: なし
    - 呼出元: `builder_backend.editing.change_charge`（定数）、`builder_backend.hydrogens.outer_electrons`（定数）、`builder_backend.molecule.matching_multiplicity`（定数）、`builder_backend.valence.allowed_valences`（定数）、`common_backend.gamess_input.format_gamess_input`（定数）、`common_backend.io_reader._read_with_ase`（定数）、`common_backend.io_reader.read_xyz`（定数）、`common_backend.io_reader.validate_charge_and_multiplicity`（定数）、`gui.builder_screen.BuilderPanel._render`（定数）、`pyscf_backend.analysis_pyscf._core_and_valence_orbital_counts`（定数）
    - 関連テスト: `tests/test_elements.py`

  - `COVALENT_RADII`
    - 目的: 元素記号から共有結合半径[Å]への表(Cordero ら, 2008。`ase.data.covalent_radii` と同じ値)。構造ビルダーの結合の判定と結合長に使う
    - 呼出先: なし
    - 呼出元: `builder_backend.cleanup._terms`（定数）、`builder_backend.editing._element`（定数）、`builder_backend.molecule.bond_length`（定数）、`builder_backend.valence.perceive_orders`（定数）
    - 関連テスト: `tests/test_elements.py`

- `energy.py`

  エネルギーの単位換算（Hartree・kcal/mol・eV）と相対エネルギー。画面にも計算エンジンにも依存しない純粋な値と関数で、バックエンド（`uma_backend`）と画面（`gui.parts`・`gui.energy_plot`）の両方が使う。

  - `HARTREE_TO_KCAL_MOL`
    - 目的: エネルギーの単位換算（1 Hartree = 627.5094740631 kcal/mol）を 1 か所で定義する
    - 呼出先: なし
    - 呼出元: `relative_energies_kcal`（定数）、`common_backend.vibration.FrequencyResult.zpe_kcal_per_mol`（定数）、`gui.parts.EnergyStructureViewer._show_structure_at_step`（定数）、`pyscf_backend.pipeline._log_thermochemistry`（定数）、`uma_backend.uma_report.build_log_text`（定数）
    - 関連テスト: `tests/test_energy.py`、`tests/test_energy_plot.py`、`tests/test_uma_freq.py`、`tests/test_vibration.py`

  - `HARTREE_TO_EV`
    - 目的: エネルギーの単位換算（1 Hartree = 27.211386245988 eV、CODATA 2018）を 1 か所で定義する。`uma_backend`・`pyscf_backend` は、Hartree と eV の換算に、この定数だけを使う
    - 呼出先: なし
    - 呼出元: `gui.purpose_views.SinglePointView.show`（定数）、`pyscf_backend.analysis_pyscf.orbital_choices`（定数）、`pyscf_backend.pipeline._run_single_point`（定数）、`uma_backend.uma_freq.run_frequency_analysis`（定数）、`uma_backend.uma_optimize.run_geometry_optimization`（定数）
    - 関連テスト: `tests/test_analysis_pyscf.py`、`tests/test_energy.py`、`tests/test_uma_freq.py`、`tests/test_uma_optimize.py`

  - `relative_energies_kcal(energies_hartree) -> list[float]`
    - 引数: 各最適化点の全エネルギー[Hartree]
    - 戻り値: 最終点をゼロとする相対エネルギー[kcal/mol]
    - 目的: グラフと構造表示で同じエネルギー基準を使う
    - 呼出先: `HARTREE_TO_KCAL_MOL`（定数）
    - 呼出元: `gui.energy_plot.build_energy_plot_html`
    - 関連テスト: `tests/test_energy.py`、`tests/test_energy_plot.py`

- `geometry.py`

  座標から結合距離・結合角・二面角を求める。純粋な numpy の計算で、画面にも計算エンジンにも依存しない。画面（`gui.builder_view.measure_selection_response`）が、構造表示で選ばれた原子の数値を求めるために使う。距離は Å、角度は度（°）。

  - `DISTANCE`
    - 目的: `measure_selection` が返す量の種類（結合距離）を表す文字列
    - 呼出先: なし
    - 呼出元: `measure_selection`（定数）
    - 関連テスト: `tests/test_geometry.py`

  - `ANGLE`
    - 目的: `measure_selection` が返す量の種類（結合角）を表す文字列
    - 呼出先: なし
    - 呼出元: `measure_selection`（定数）
    - 関連テスト: `tests/test_geometry.py`

  - `DIHEDRAL`
    - 目的: `measure_selection` が返す量の種類（二面角）を表す文字列
    - 呼出先: なし
    - 呼出元: `measure_selection`（定数）
    - 関連テスト: `tests/test_geometry.py`

  - `bond_distance(p1, p2) -> float`
    - 引数: 2 点の座標［Å］
    - 戻り値: 2 点間の距離［Å］
    - 目的: 結合距離を求める
    - 呼出先: `_vec`
    - 呼出元: `measure_selection`
    - 関連テスト: `tests/test_geometry.py`

  - `bond_angle_deg(p1, p2, p3) -> float`
    - 引数: 3 点の座標［Å］。`p2` が頂点
    - 戻り値: p1-p2-p3 の結合角［°］（0〜180）
    - 目的: 結合角を求める。`p1` または `p3` が `p2` と同じ位置のときは、方向を決められないため、`ValueError` を送出する
    - 呼出先: `_vec`
    - 呼出元: `measure_selection`
    - 関連テスト: `tests/test_geometry.py`

  - `dihedral_deg(p1, p2, p3, p4) -> float`
    - 引数: 4 点の座標［Å］
    - 戻り値: p1-p2-p3-p4 の二面角［°］（−180〜+180）
    - 目的: 二面角を求める。符号は IUPAC の規約（p2→p3 の方向に見て、手前の p1-p2 を奥の p3-p4 に重ねるために、時計回りに回すときを正とする）。p1-p2-p3 または p2-p3-p4 が一直線上にあるとき、中央の 2 点が同じ位置のときは、`ValueError` を送出する
    - 技術選定: 回転軸に垂直な成分どうしの `atan2` で求める。ASE の `Atoms.get_dihedral` と、ランダムな配置で一致することを、テストで確認している
    - 呼出先: `_vec`
    - 呼出元: `measure_selection`
    - 関連テスト: `tests/test_geometry.py`

  - `measure_selection(coords, indices) -> tuple[str, float] | None`
    - 引数: 全原子の座標［Å］、選択された原子の番号（0 始まり。選択した順）
    - 戻り値: （種類、値）。種類は `DISTANCE`・`ANGLE`・`DIHEDRAL`。2・3・4 個以外の選択では `None`
    - 目的: 選択された原子の数から、求める量を決めて計算する（2 原子は距離、3 原子は 2 番目が頂点の結合角、4 原子は 1-2-3-4 の二面角）。番号が範囲外・重複のとき、求められないときは、利用者に表示できる日本語の説明つきで `ValueError` を送出する
    - 呼出先: `DISTANCE`（定数）、`bond_distance`、`ANGLE`（定数）、`bond_angle_deg`、`DIHEDRAL`（定数）、`dihedral_deg`
    - 呼出元: `gui.builder_view.measure_selection_response`
    - 関連テスト: `tests/test_builder_screen.py`、`tests/test_geometry.py`

  - `_vec(point) -> numpy.ndarray`
    - 引数: 座標（長さ 3 の並び）
    - 戻り値: float の numpy 配列（形は 3）
    - 目的: 座標を、計算用の numpy 配列にそろえる内部補助関数
    - 呼出先: なし
    - 呼出元: `bond_angle_deg`、`bond_distance`、`dihedral_deg`
    - 関連テスト: なし

- `gamess_input.py`

  GAMESS のインプットファイル(.inp)の読み書き。書式は GAMESS のマニュアル「Input Description」に従う。画面にも計算エンジンにも依存しない。

  - `_group_body(text, name)`
    - 引数: ファイルの文字列、グループ名
    - 戻り値: `$name` から `$END` までの中身(なければ None)
    - 目的: グループを取り出す。内部補助関数
    - 呼出先: なし
    - 呼出元: `parse_gamess_input`
    - 関連テスト: なし

  - `_is_number(token)`
    - 引数: 文字列
    - 戻り値: bool
    - 目的: 数値として読めるかを調べる。内部補助関数
    - 呼出先: なし
    - 呼出元: `_looks_like_atom`、`_parse_atom`
    - 関連テスト: なし

  - `_looks_like_atom(line)`
    - 引数: `$DATA` の1行
    - 戻り値: bool
    - 目的: 原子の行(名前・核電荷・x・y・z)の形かを調べる。スケール因子付きの基底関数の行は除く。内部補助関数
    - 呼出先: `_is_number`
    - 呼出元: `parse_gamess_input`
    - 関連テスト: なし

  - `_parse_atom(line, scale)`
    - 引数: 原子の行、座標の倍率
    - 戻り値: (元素記号, 座標[Å])
    - 目的: 原子の行を読む。元素は核電荷で決める。内部補助関数
    - 技術選定・例外: 読めない場合は ValueError
    - 呼出先: `_is_number`
    - 呼出元: `parse_gamess_input`
    - 関連テスト: なし

  - `parse_gamess_input(text) -> dict`
    - 引数: ファイルの文字列
    - 戻り値: `symbols`・`coords`[Å]・`charge`・`multiplicity`・`title` の辞書
    - 目的: インプットファイルを読む。`$DATA` は C1、`COORD` は UNIQUE・CART、`UNITS` は ANGS・BOHR に対応する
    - 技術選定・例外: 対応していない内容は ValueError。原子を黙って読み飛ばさないように、原子の行の形の行はすべて原子として読む
    - 呼出先: `_group_body`、`_looks_like_atom`、`_parse_atom`
    - 呼出元: `common_backend.io_reader._read_gamess`、`gui.builder_screen.BuilderPanel._on_file_received`、`gui.builder_screen.ConditionSync.on_input_file`
    - 関連テスト: `tests/test_gamess_input.py`

  - `format_gamess_input(symbols, coords, charge=0, multiplicity=1, title="", run_type="OPTIMIZE", groups=()) -> str`
    - 引数: 元素記号、座標[Å]、電荷、多重度、タイトル、RUNTYP、`$CONTRL` 以外のグループの行
    - 戻り値: ファイルの文字列
    - 目的: インプットファイルを作る。多重度 1 は RHF、2 以上は UHF
    - 技術選定・例外: GAMESS は 1 行の 80 文字目までしか読まないため、タイトルを切り詰め、ASCII にする
    - 呼出先: `common_backend.elements.ATOMIC_NUMBERS`（定数）
    - 呼出元: `gui.builder_screen.BuilderPanel._inp_text`
    - 関連テスト: `tests/test_gamess_input.py`

- `io_reader.py`

  構造ファイルの読込みと、計算前の元素・座標・電荷・スピン検証を担当する。元素の表は `common_backend.elements` を使う。`.xyz` は自前のパーサー、`.com`・`.gjf`・`.pdb` は ASE 経由、`.inp` は `gamess_input` で読み込む。特定のエンジンが扱えない元素の判定は、そのエンジンのパッケージにある。

  - `SUPPORTED_EXTENSIONS`
    - 目的: `read_structure` が受け付ける拡張子（`.xyz`・`.com`・`.gjf`・`.pdb`・`.inp`）の集合。エラーメッセージで、対応形式を案内するために使う
    - 呼出先: なし
    - 呼出元: `read_structure`（定数）
    - 関連テスト: なし

  - `StructureError(ValueError)`
    - 目的: 利用者に表示可能な構造入力エラーを表す例外
    - 呼出先: なし
    - 呼出元: `_read_gamess`、`_read_with_ase`、`read_structure`、`read_xyz`、`validate_charge_and_multiplicity`、`validate_structure`、`gui.builder_screen.BuilderPanel._on_download_clicked`（例外の捕捉）、`gui.inputs.extract_uploaded_file`、`gui.parts.StructureFileInput._update_preview`（例外の捕捉）、`gui.pyscf_screen.PyscfScreen.report_error`（コールバックとして登録）、`gui.uma_screen.UmaScreen.report_error`（コールバックとして登録）、`pyscf_backend.pipeline.run_calculation`
    - 関連テスト: `tests/test_gui_input.py`、`tests/test_gui_parts.py`、`tests/test_io_reader.py`、`tests/test_pipeline.py`

  - `Structure(symbols: list[str], coords: list[list[float]], comment: str = "")`
    - 目的: 元素記号、Å 単位座標、注釈を保持するデータクラス。PySCF/UMA 共通入力形式
    - 呼出先: なし
    - 呼出元: `_read_gamess`、`_read_with_ase`、`read_xyz`、`gui.builder_screen.BuilderPanel._inp_text`
    - 関連テスト: `tests/test_ase_bridge.py`、`tests/test_builder_screen.py`、`tests/test_engine.py`、`tests/test_gui_input.py`、`tests/test_io_reader.py`、`tests/test_pipeline.py`、`tests/test_uma_engine.py`、`tests/test_uma_pipeline.py`

  - `read_xyz(filepath: str) -> Structure`
    - 引数: XYZ ファイルパス
    - 戻り値: `Structure`
    - 目的: 外部ライブラリなしで標準 XYZ を読む
    - 技術選定: 最小形式を自前実装し、基本入力の依存関係を減らす
    - 呼出先: `StructureError`、`common_backend.elements.ATOMIC_NUMBERS`（定数）、`Structure`
    - 呼出元: `read_structure`
    - 関連テスト: `tests/test_io_reader.py`

  - `_read_with_ase(filepath: str, ase_format: str) -> Structure`
    - 引数: ファイルのパス、ASE に渡す形式名
    - 戻り値: 読み込んだ構造
    - 目的: .com／.gjf／.pdb を ASE（`ase.io.read`）で読み込み、H〜Xe 以外の元素記号があればエラーにする。ASE が入っていない場合・読み込めない場合は、`StructureError` を送出する。内部補助関数
    - 呼出先: `StructureError`、`common_backend.elements.ATOMIC_NUMBERS`（定数）、`Structure`
    - 呼出元: `read_structure`
    - 関連テスト: なし

  - `_read_gamess(filepath: str) -> Structure`
    - 引数: ファイルのパス
    - 戻り値: 読み込んだ構造
    - 目的: `.inp` の構造を読み込む(電荷・多重度は使わない)。内部補助関数
    - 技術選定・例外: 読めない場合は StructureError
    - 呼出先: `common_backend.gamess_input.parse_gamess_input`、`StructureError`、`Structure`
    - 呼出元: `read_structure`
    - 関連テスト: なし

  - `read_structure(filepath: str) -> Structure`
    - 引数: 入力ファイルパス
    - 戻り値: `Structure`
    - 目的: `.xyz` は `read_xyz`、`.inp` は `_read_gamess`、`.com`/`.gjf`/`.pdb` は ASE に振り分ける
    - 呼出先: `read_xyz`、`_read_gamess`、`_read_with_ase`、`StructureError`、`SUPPORTED_EXTENSIONS`（定数）
    - 呼出元: `gui.inputs.read_uploaded_structure`
    - 関連テスト: `tests/test_gui_input.py`、`tests/test_io_reader.py`

  - `validate_structure(structure: Structure, min_distance: float = 0.4) -> None`
    - 引数: 構造、原子間最小距離[Å]
    - 戻り値: 正常時はなし、異常時は `StructureError`
    - 目的: 空構造、配列不整合、原子重なりを検出する
    - 呼出先: `StructureError`
    - 呼出元: `gui.inputs.load_uploaded_structure`
    - 関連テスト: `tests/test_gui_input.py`、`tests/test_io_reader.py`

  - `validate_charge_and_multiplicity(structure: Structure, charge: int, multiplicity: int) -> None`
    - 引数: 構造、総電荷、スピン多重度
    - 戻り値: 正常時はなし、矛盾時は `StructureError`
    - 目的: 電子数・多重度の化学的整合性を確認する
    - 呼出先: `StructureError`、`common_backend.elements.ATOMIC_NUMBERS`（定数）
    - 呼出元: `gui.builder_screen.BuilderPanel._inp_text`、`gui.inputs.load_uploaded_structure`
    - 関連テスト: `tests/test_gui_input.py`、`tests/test_io_reader.py`

- `optimization.py`

  構造最適化の結果の入れ物。PySCF にも ASE にも UMA にも依存しない。PySCF 版・UMA 版の共通の親クラス `OptimizationResult` を置き、それぞれの `OptimizationResult`（`pyscf_backend.optimize`・`uma_backend.uma_optimize`）は、この親クラスの子クラスとして、エンジン固有の項目を足す（振動数解析の `common_backend.vibration.FrequencyResult` と同じ構成）。画面（`gui.parts.EnergyStructureViewer`）と出力関数（`common_backend.writer_xyz.write_optimization_outputs`）は、共通の項目だけを使う。

  - `OptimizationResult()`
    - 引数: なし
    - 戻り値: `symbols`（元素記号のリスト）、`energies`（各ステップのエネルギー [Hartree]）、`coords_history`（各ステップの座標 [Å]。要素は `[[x, y, z], ...]`）、`converged`（収束したか）、`elapsed_seconds`（所要時間 [秒]）を持つ結果
    - 目的: 構造最適化の結果を入れる、PySCF 版・UMA 版の共通の親クラス
    - 呼出先: なし
    - 呼出元: なし
    - 関連テスト: `tests/test_gui_parts.py`、`tests/test_optimization.py`、`tests/test_writer_xyz.py`

- `purposes.py`

  「計算目的」の設定(`config/purposes.yaml`)と、実行する関数の対応表の検証。画面にも計算エンジンにも依存しない。

  - `validate_purpose_handlers(purposes, handlers) -> None`
    - 引数: YAMLの項目のリスト、`key` → 関数の辞書
    - 戻り値: なし
    - 目的: 設定の項目と対応表の食い違いを、画面の起動時に見つける
    - 例外: `key`の重複、関数がない`key`、設定にない`key`があるときは`ValueError`
    - 呼出先: なし
    - 呼出元: `gui.pyscf_screen.build_app`
    - 関連テスト: `tests/test_purposes.py`

- `runtime.py`

  計算を実行する環境（GPU の有無・Colab のランタイムの版）の判定。画面にも計算エンジンにも依存しない。`nvidia_gpu_detected`（GPU ランタイムが割り当てられているか）と `torch_cuda_available`（PyTorch が CUDA を使えるか）は、答える問いが違う。PySCF 版は、GPU4PySCF を読み込む前に決めるため前者を、UMA 版は、推論が torch で動くため後者を使う。

  - `nvidia_gpu_detected() -> bool`
    - 引数: なし
    - 戻り値: GPU ランタイム（NVIDIA GPU）が割り当てられていれば `True`
    - 目的: Colab の実行環境で GPU4PySCF を試す可否を、`nvidia-smi` の成否で判定する。`nvidia-smi` が無い・失敗・タイムアウトのときは `False`
    - 技術選定: torch が入っていない環境（PySCF 版）でも動くよう、コマンドの成否で判定する
    - 呼出先: なし
    - 呼出元: `pyscf_backend.pipeline.run_calculation`
    - 関連テスト: `tests/test_pipeline.py`、`tests/test_runtime.py`

  - `torch_cuda_available() -> bool`
    - 引数: なし
    - 戻り値: PyTorch が CUDA（GPU）を使えれば `True`。torch が入っていなければ `False`
    - 目的: UMA の推論に使うデバイス（GPU か CPU）を決める。GPU ランタイムでも、CPU 版の torch が入っていれば `False` になる。torch は関数の中で import する
    - 呼出先: なし
    - 呼出元: `uma_backend.uma_pipeline.run_calculation`
    - 関連テスト: `tests/test_runtime.py`、`tests/test_uma_pipeline.py`

  - `_ubuntu_version(os_release_path)`
    - 引数: os-release ファイルのパス
    - 戻り値: Ubuntu の版。Ubuntu 以外・読めない場合は `None`
    - 目的: OS の版を調べる
    - 呼出先: なし
    - 呼出元: `current_environment`
    - 関連テスト: なし

  - `_package_version(name)`
    - 引数: パッケージ名
    - 戻り値: ローカルバージョンを除いた版。未導入は `None`
    - 目的: import せずに版を調べる
    - 呼出先: なし
    - 呼出元: `current_environment`
    - 関連テスト: なし

  - `current_environment(os_release_path="/etc/os-release") -> dict`
    - 引数: os-release ファイルのパス（テストで差し替える）
    - 戻り値: `ubuntu`・`python`・`numpy`・`torch` の版。分からないものは `None`
    - 目的: 現在の実行環境の版を調べる。`+cu128` などは除き、torch は import しない
    - 呼出先: `_ubuntu_version`、`_package_version`
    - 呼出元: `ColabApp.ipynb`、`ColabApp_UMA.ipynb`、`choose_requirements_file`、`environment_report`
    - 関連テスト: `tests/test_runtime.py`

  - `_environment_differences(expected, current) -> list`
    - 引数: 確認済みの版の辞書、現在の版の辞書
    - 戻り値: 版が違う項目の (キー, 表示名) の一覧
    - 目的: 表示とlockファイルの選択で、同じ判定を使う
    - 呼出先: なし
    - 呼出元: `choose_requirements_file`、`environment_report`
    - 関連テスト: なし

  - `choose_requirements_file(lock_path, plain_path, current=None) -> tuple`
    - 引数: lockファイルのパス、`requirements*.txt`のパス、インストール前の版の辞書(省略時は現在の環境)
    - 戻り値: (インストールに使うファイルのパス, 選んだ理由の文章)
    - 目的: 現在の環境が記録と一致する場合だけlockファイルを選び、更新後のランタイムで古い版の指定が原因の失敗を防ぐ
    - 呼出先: `current_environment`、`_environment_differences`、`common_backend.config_loader.load_yaml`
    - 呼出元: `ColabApp.ipynb`、`ColabApp_UMA.ipynb`
    - 関連テスト: `tests/test_runtime.py`

  - `environment_report(current=None) -> str`
    - 引数: 版の辞書（省略時は現在の環境）
    - 戻り値: 画面表示用の文章
    - 目的: `config/colab_runtime.yaml` の記録と完全一致で比べ、違いを警告する
    - 呼出先: `common_backend.config_loader.load_yaml`、`current_environment`、`_environment_differences`
    - 呼出元: `ColabApp.ipynb`、`ColabApp_UMA.ipynb`
    - 関連テスト: `tests/test_runtime.py`

- `single_point.py`

  エネルギー一点計算の結果の入れ物。PySCF にも ASE にも UMA にも依存しない。

  - `SinglePointResult()`
    - 引数: なし
    - 戻り値: `symbols`(元素記号のリスト)、`coords`(座標 [Å])、`energy_hartree`(全エネルギー [Hartree])、`elapsed_seconds`(所要時間 [秒])を持つ結果
    - 目的: エネルギー一点計算の結果を入れる、PySCF版・UMA版で共通のクラス
    - 呼出先: なし
    - 呼出元: `pyscf_backend.pipeline._run_single_point`
    - 関連テスト: `tests/test_pipeline.py`

- `version.py`

  リポジトリ全体のリリース番号 `__version__`（Git タグと同じ値）を 1 か所だけで定義する。画面のタイトル（`gui.pyscf_screen`・`gui.uma_screen`）、`pyscf_backend.pipeline`・`uma_backend.uma_pipeline` の出力 xyz のコメント、UMA 版の計算ログ、README との整合検査が、この値を直接 import して使う（`pyscf_backend`・`uma_backend` には別名を置かない）。更新手順は「バージョン管理・ブランチ運用」の「バージョン番号（`__version__`）の更新」を参照する。

  - `__version__`
    - 目的: リポジトリ全体のリリース番号（Git タグと同じ値）を保持する
    - 呼出先: なし
    - 呼出元: `gui.builder_screen.BuilderPanel._inp_text`（定数）、`gui.builder_screen.BuilderPanel._xyz_text`（定数）、`gui.pyscf_screen.PyscfScreen.title_html`（定数）、`gui.uma_screen.UmaScreen.title_html`（定数）、`pyscf_backend.pipeline._run_geometry_optimization`（定数）、`pyscf_backend.pipeline._run_single_point`（定数）、`uma_backend.uma_pipeline.run_calculation`（定数）
    - 関連テスト: `tests/test_pipeline.py`、`tests/test_readme.py`、`tests/test_uma_pipeline.py`、`tests/test_version_sync.py`

- `vibration.py`

  振動数解析の、計算エンジンに依存しない数値計算（中心差分による Hessian、並進・回転を除いた調和解析、ゼロ点エネルギー）。純粋な numpy で、ASE にも UMA にも PySCF にも依存しない。現在使うのは `uma_backend.uma_freq` だけで、PySCF 版は PySCF 自身の解析的 Hessian と `pyscf.hessian.thermo` を使う。結果の入れ物 `FrequencyResult` は、PySCF 版・UMA 版の共通の親で、PySCF 版は子クラスで熱力学量を足す。数値の検証は `tests/test_vibration.py` が行う。

  - `compute_hessian_fd(forces_fn, positions, delta: float = 0.01, progress = None) -> numpy.ndarray`
    - 引数: 座標（N,3）[Å] から力（N,3）[eV/Å] を返す関数、平衡座標、変位幅 [Å]、任意の進捗コールバック（完了した原子数, 全原子数）
    - 戻り値: Hessian（shape (3N, 3N)、単位 eV/Å²、対称化済み）
    - 目的: 各原子の各方向を ±δ だけ動かし、力の中心差分から Hessian を作る。進捗コールバックは、原子ごとに呼ぶ
    - 技術選定: UMA は解析的な Hessian を返さず力だけを返すため、数値微分を使う。ASE にも UMA にも依存しない純粋な numpy の関数なので、バネのモデルで厳密な値と照合できる
    - 呼出先: なし
    - 呼出元: `uma_backend.uma_freq.run_frequency_analysis`
    - 関連テスト: `tests/test_vibration.py`

  - `harmonic_analysis(masses, positions, hessian, rank_tol: float = 1e-8) -> tuple[numpy.ndarray, numpy.ndarray]`
    - 引数: 原子質量 [amu]、座標 [Å]、Hessian [eV/Å²]、並進・回転の次元を判定する特異値の閾値
    - 戻り値: 振動数 [cm⁻¹]（昇順、虚振動は負）と、基準振動モード（shape (モード数, 原子数, 3)、各モードの変位を長さ 1 に規格化）。原子が 1 個だけのときは、空の結果
    - 目的: 質量で重み付けし、並進 3 つ・回転 3 つ（直線分子は回転 2 つ）の方向を除いた空間で対角化して、振動モードだけ（3N-6 個。直線分子は 3N-5 個）を求める
    - 技術選定: 特異値でランクを判定し、直線分子でも正しい個数のモードを得る。ASE の `Vibrations` は並進・回転に由来するゼロ付近のモードが混ざり、虚振動の数え方が紛らわしくなるため使わない
    - 呼出先: なし
    - 呼出元: `uma_backend.uma_freq.run_frequency_analysis`
    - 関連テスト: `tests/test_freq.py`、`tests/test_vibration.py`

  - `zero_point_energy_ev(frequencies_cm1) -> float`
    - 引数: 調和振動数 [cm⁻¹] のリスト
    - 戻り値: ゼロ点エネルギー [eV]
    - 目的: ZPE = (1/2)Σhν を求める。虚振動（負の値）は含めない。Hartree・kcal/mol への換算は、呼出し側が `common_backend.energy` の係数で行う
    - 呼出先: なし
    - 呼出元: `uma_backend.uma_freq.run_frequency_analysis`
    - 関連テスト: `tests/test_vibration.py`

  - `FrequencyResult()`
    - 引数: なし
    - 戻り値: `frequencies_cm1`（振動数 [cm⁻¹]、虚振動は負）、`normal_modes`（shape (モード数, 原子数, 3)。なければ `None`）、`zpe_hartree`（ゼロ点エネルギー。なければ `None`）、`elapsed_seconds`、`warning_message` を持つ結果
    - 目的: 振動数解析の結果を入れる、PySCF 版・UMA 版の共通の親クラス。UMA 版はそのまま使い、PySCF 版は子クラスで熱力学量を足す。画面（`gui.parts.VibrationViewer`）は `frequencies_cm1` と `normal_modes` だけを使う
    - 呼出先: なし
    - 呼出元: `pyscf_backend.freq.FrequencyResult.__init__`、`uma_backend.uma_freq.run_frequency_analysis`
    - 関連テスト: `tests/test_freq.py`、`tests/test_gui_parts.py`、`tests/test_uma_freq.py`、`tests/test_uma_notice_report.py`、`tests/test_uma_pipeline.py`、`tests/test_vibration.py`
    - `n_imaginary`（プロパティ）
      - 戻り値: 虚振動（負の振動数）の数
      - 目的: `frequencies_cm1` から求めるため、振動数と食い違わない
      - 呼出先: なし
      - 呼出元: `pyscf_backend.freq.run_frequency_analysis`、`uma_backend.uma_freq.run_frequency_analysis`（属性として参照）、`uma_backend.uma_pipeline.run_calculation`
      - 関連テスト: `tests/test_freq.py`、`tests/test_uma_freq.py`、`tests/test_vibration.py`
    - `zpe_kcal_per_mol`（プロパティ）
      - 戻り値: ゼロ点エネルギー [kcal/mol]。`zpe_hartree` が `None` なら `None`
      - 目的: `zpe_hartree` を、`common_backend.energy.HARTREE_TO_KCAL_MOL` で換算する
      - 呼出先: `common_backend.energy.HARTREE_TO_KCAL_MOL`（定数）
      - 呼出元: `uma_backend.uma_report.build_log_text`
      - 関連テスト: `tests/test_freq.py`、`tests/test_uma_freq.py`、`tests/test_vibration.py`

- `writer_xyz.py`

  XYZ 形式の単一構造・複数構造を文字列またはファイルとして出力する。

  - `FINAL_STRUCTURE_FILENAME`
    - 目的: 最終構造の出力ファイル名（`final_structure_for_ColabReaction.xyz`）を PySCF 版・UMA 版で共通にする
    - 呼出先: なし
    - 呼出元: `write_optimization_outputs`（定数）
    - 関連テスト: なし

  - `TRAJECTORY_FILENAME`
    - 目的: 最適化トラジェクトリの出力ファイル名（`optimization_trajectory.xyz`）を PySCF 版・UMA 版で共通にする
    - 呼出先: なし
    - 呼出元: `write_optimization_outputs`（定数）
    - 関連テスト: なし

  - `_format_xyz_block(symbols, coords, comment: str = "") -> str`
    - 引数: 元素記号のリスト、座標のリスト、コメント
    - 戻り値: 1 フレーム分の XYZ 形式の文字列（末尾に改行なし）
    - 目的: すべての XYZ 出力（ファイル・文字列・アニメーション）の整形を 1 か所にまとめる内部補助関数
    - 呼出先: なし
    - 呼出元: `multiframe_xyz_string`、`write_final_structure`、`write_trajectory`、`xyz_string`
    - 関連テスト: なし

  - `write_final_structure(symbols, coords, filepath: str, comment: str = "Optimized structure") -> None`
    - 引数: 元素、座標、出力先、コメント
    - 戻り値: なし
    - 目的: 最終構造 XYZ を保存する
    - 呼出先: `_format_xyz_block`
    - 呼出元: `write_optimization_outputs`、`pyscf_backend.pipeline._run_single_point`
    - 関連テスト: `tests/test_writer_xyz.py`

  - `write_trajectory(symbols, coords_history, filepath: str, energies = None) -> None`
    - 引数: 元素、座標履歴、出力先、任意のエネルギー
    - 戻り値: なし
    - 目的: 最適化履歴を多フレーム XYZ として保存する
    - 呼出先: `_format_xyz_block`
    - 呼出元: `write_optimization_outputs`
    - 関連テスト: `tests/test_writer_xyz.py`

  - `write_optimization_outputs(out_dir: str, final_symbols, final_coords, final_comment: str, opt_result) -> tuple[str, str]`
    - 引数: 出力先フォルダ、最終構造の元素・座標・コメント、`symbols`・`coords_history`・`energies` を持つ最適化結果（`common_backend.optimization.OptimizationResult`、またはその子クラス）
    - 戻り値: 最終構造とトラジェクトリのパス
    - 目的: 構造最適化の標準の出力 2 ファイルを同じ名前・形式で書き出す
    - 呼出先: `FINAL_STRUCTURE_FILENAME`（定数）、`write_final_structure`、`TRAJECTORY_FILENAME`（定数）、`write_trajectory`
    - 呼出元: `pyscf_backend.pipeline._run_geometry_optimization`、`uma_backend.uma_pipeline.run_calculation`
    - 関連テスト: `tests/test_optimization.py`、`tests/test_writer_xyz.py`

  - `xyz_string(symbols, coords, comment: str = "") -> str`
    - 引数: 元素記号のリスト、座標のリスト、任意のコメント
    - 戻り値: XYZ 形式の文字列（末尾に改行つき）
    - 目的: ファイルに書き出さず、py3Dmol などへ直接渡すための XYZ 文字列を作る
    - 呼出先: `_format_xyz_block`
    - 呼出元: `gui.builder_screen.BuilderPanel._xyz_text`
    - 関連テスト: `tests/test_writer_xyz.py`

  - `multiframe_xyz_string(symbols, coords_list, comments = None) -> str`
    - 引数: 元素記号のリスト、複数フレームの座標、任意のコメントのリスト
    - 戻り値: 多フレームの XYZ 文字列
    - 目的: py3Dmol の振動アニメーション用に、複数フレームを 1 つの文字列にまとめる
    - 呼出先: `_format_xyz_block`
    - 呼出元: `gui.plot_common.render_vibration`
    - 関連テスト: `tests/test_writer_xyz.py`

### builder_backend

構造ビルダーのバックエンド。`common_backend` だけを import する。

- `__init__.py`

  パッケージの説明だけを持つ。

- `molecule.py`

  編集する分子のデータと、結合の判定。

  - `Molecule(symbols=(), coords=(), bonds=(), charge=0, multiplicity=1, formal_charges=())`
    - 引数: 元素記号、座標[Å]、結合 (i, j, 次数)、全体の電荷、多重度、原子ごとの形式電荷
    - 目的: 変更できない分子のデータ
    - 呼出先: なし
    - 呼出元: `from_atoms`、`builder_backend.rings._complete_ring`、`builder_backend.rings.fuse_ring`、`builder_backend.session.BuilderSession.__init__`
    - 関連テスト: なし

    - `__post_init__()`
      - 目的: 形式電荷の足りない分を0にする
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: なし

  - `bond_length(symbol_a, symbol_b)`
    - 引数: 元素記号 2 つ
    - 戻り値: 標準の結合長[Å](共有結合半径の和。H2は0.74)
    - 目的: 追加・置換する原子の結合長と、読み込み時の結合の判定に使う
    - 呼出先: `common_backend.elements.COVALENT_RADII`（定数）
    - 呼出元: `builder_backend.cleanup._terms`、`builder_backend.editing.add_bonded_atom`、`builder_backend.editing.replace_element`、`builder_backend.hydrogens.adjust`、`perceive_bonds`、`builder_backend.rings.attach_ring`
    - 関連テスト: なし

  - `perceive_bonds(symbols, coords, tolerance)`
    - 引数: 元素記号、座標、許容幅[Å]
    - 戻り値: 単結合のタプル
    - 目的: 原子間距離が共有結合半径の和+許容幅以下の原子対を結合とする
    - 呼出先: `bond_length`
    - 呼出元: `from_atoms`
    - 関連テスト: なし

  - `from_atoms(symbols, coords, charge=0, multiplicity=1, tolerance=0.4)`
    - 引数: 元素記号、座標、電荷、多重度、許容幅
    - 戻り値: `Molecule`
    - 目的: 結合・結合次数・形式電荷を判定して分子を作る
    - 呼出先: `builder_backend.valence.perceive_orders`、`perceive_bonds`、`Molecule`
    - 呼出元: `builder_backend.session.BuilderSession.load`、`gui.builder_screen.StructurePreview.render`
    - 関連テスト: `tests/test_builder_backend.py`、`tests/test_builder_chemistry.py`、`tests/test_builder_screen.py`

  - `matching_multiplicity(symbols, charge, multiplicity)`
    - 引数: 元素記号、電荷、多重度
    - 戻り値: 電子数と矛盾しない多重度
    - 目的: 矛盾しない指定はそのまま、矛盾する指定は 1(偶数電子)か 2(奇数電子)にする
    - 呼出先: `common_backend.elements.ATOMIC_NUMBERS`（定数）
    - 呼出元: `gui.builder_screen.BuilderPanel._show_values`
    - 関連テスト: `tests/test_builder_backend.py`

- `editing.py`

  分子の編集操作。引数の分子は変更せず、新しい分子を返す。指定の誤りは ValueError。

  - `_element(symbol)`
    - 引数: 元素記号
    - 戻り値: 元素記号
    - 目的: 対応する元素かを検査する。内部補助関数
    - 呼出先: `common_backend.elements.COVALENT_RADII`（定数）
    - 呼出元: `add_atom`、`add_bonded_atom`、`replace_element`
    - 関連テスト: なし

  - `checked_atom_index(mol, index)`
    - 引数: 分子、原子番号(0始まり)
    - 戻り値: 原子番号
    - 目的: 範囲を検査する。内部補助関数
    - 呼出先: なし
    - 呼出元: `add_atom_bonded_at`、`add_bond`、`add_bonded_atom`、`change_charge`、`delete`、`replace_element`、`set_bond`、`swap_labels`、`translate`、`builder_backend.measure.resolve`、`builder_backend.rings._ordered_path`、`builder_backend.rings.attach_ring`
    - 関連テスト: なし

  - `checked_vector(values)`
    - 引数: 3個の数値
    - 戻り値: タプル
    - 目的: 有限の3次元ベクトルかを検査する。内部補助関数
    - 呼出先: なし
    - 呼出元: `add_atom`、`add_bonded_atom`、`translate`、`builder_backend.rings.add_ring`
    - 関連テスト: なし

  - `add_atom(mol, element, position)`
    - 引数: 分子、元素、座標
    - 戻り値: 新しい分子
    - 目的: 原子を1個追加する
    - 呼出先: `_element`、`checked_vector`
    - 呼出元: `add_atom_bonded_at`
    - 関連テスト: `tests/test_builder_backend.py`、`tests/test_builder_chemistry.py`、`tests/test_builder_editor_operations.py`、`tests/test_builder_geometry.py`

  - `replace_element(mol, index, element)`
    - 引数: 分子、原子番号、元素
    - 戻り値: 新しい分子
    - 目的: 元素を入れ替える(結合は保つ。結合が1本の原子は結合長を合わせる。形式電荷は0にする)
    - 呼出先: `checked_atom_index`、`_element`、`builder_backend.molecule.bond_length`
    - 呼出元: なし
    - 関連テスト: `tests/test_builder_backend.py`、`tests/test_builder_chemistry.py`、`tests/test_builder_editor_operations.py`、`tests/test_builder_screen.py`

  - `add_bond(mol, first, second)`
    - 引数: 分子、原子番号 2 つ
    - 戻り値: 新しい分子
    - 目的: 単結合を追加する(結合があれば変えない)
    - 呼出先: `checked_atom_index`
    - 呼出元: `add_atom_bonded_at`、`builder_backend.rings.attach_ring`、`builder_backend.rings.fuse_ring`
    - 関連テスト: `tests/test_builder_backend.py`、`tests/test_builder_editor_operations.py`、`tests/test_builder_geometry.py`

  - `set_bond(mol, first, second, order)`
    - 引数: 分子、原子番号 2 つ、結合次数(1〜3)
    - 戻り値: 新しい分子
    - 目的: 結合を指定の次数にする(なければ追加する)
    - 呼出先: `checked_atom_index`
    - 呼出元: `builder_backend.rings._alternate`
    - 関連テスト: `tests/test_builder_chemistry.py`、`tests/test_builder_editor_operations.py`

  - `change_charge(mol, index, delta)`
    - 引数: 分子、原子番号、+1か-1
    - 戻り値: 新しい分子
    - 目的: 原子の形式電荷と全体の電荷を変える
    - 技術選定・例外: ありえない電荷は ValueError
    - 呼出先: `checked_atom_index`、`common_backend.elements.ATOMIC_NUMBERS`（定数）
    - 呼出元: なし
    - 関連テスト: `tests/test_builder_chemistry.py`、`tests/test_builder_editor_operations.py`、`tests/test_builder_geometry.py`、`tests/test_builder_screen.py`

  - `add_atom_bonded_at(mol, anchor, element, position)`
    - 引数: 分子、結合先、元素、座標
    - 戻り値: 新しい分子
    - 目的: 指定の位置に原子を追加し、結合させる
    - 呼出先: `checked_atom_index`、`add_atom`、`add_bond`
    - 呼出元: `add_bonded_atom`
    - 関連テスト: `tests/test_builder_backend.py`、`tests/test_builder_editor_operations.py`、`tests/test_builder_geometry.py`

  - `add_bonded_atom(mol, anchor, element, direction)`
    - 引数: 分子、結合先、元素、向き
    - 戻り値: 新しい分子
    - 目的: 結合先から指定の向きに、共有結合半径の和だけ離して原子を追加し、結合させる
    - 呼出先: `checked_atom_index`、`checked_vector`、`builder_backend.molecule.bond_length`、`_element`、`add_atom_bonded_at`
    - 呼出元: なし
    - 関連テスト: `tests/test_builder_backend.py`、`tests/test_builder_chemistry.py`、`tests/test_builder_editor_operations.py`、`tests/test_builder_geometry.py`

  - `delete(mol, atoms=(), bonds=())`
    - 引数: 分子、原子番号、結合の原子番号の組
    - 戻り値: 新しい分子
    - 目的: 原子と結合を削除して番号を詰め、削除した原子の形式電荷を全体の電荷から引く
    - 呼出先: `checked_atom_index`
    - 呼出元: `builder_backend.hydrogens.adjust`、`builder_backend.hydrogens.delete`、`builder_backend.rings.attach_ring`
    - 関連テスト: `tests/test_builder_backend.py`、`tests/test_builder_geometry.py`

  - `relabel(mol, labels)`
    - 引数: 分子、各原子の新しいラベル(1始まり)のリスト
    - 戻り値: 新しい分子
    - 目的: 全原子のラベル(入力ファイルでの順番)を一括で付け替える。位置・元素・形式電荷・結合の番号も入れ替わる
    - 呼出先: なし
    - 呼出元: なし
    - 関連テスト: `tests/test_builder_geometry.py`、`tests/test_builder_screen.py`
  - `swap_labels(mol, first, second)`
    - 引数: 分子、原子番号 2 つ
    - 戻り値: 新しい分子
    - 目的: 2原子の番号(入力ファイルでの順番)を入れ替える。位置・元素・形式電荷・結合の番号も入れ替わる
    - 呼出先: `checked_atom_index`
    - 呼出元: なし
    - 関連テスト: `tests/test_builder_editor_operations.py`、`tests/test_builder_geometry.py`

  - `translate(mol, atoms, vector)`
    - 引数: 分子、原子番号、移動量
    - 戻り値: 新しい分子
    - 目的: 指定の原子を平行移動する
    - 呼出先: `checked_atom_index`、`checked_vector`
    - 呼出元: なし
    - 関連テスト: `tests/test_builder_backend.py`、`tests/test_builder_editor_operations.py`

- `valence.py`

  原子価のデータと、読み込んだ構造の結合次数・形式電荷の推定。

  - `allowed_valences(symbol, charge=0)`
    - 引数: 元素記号、形式電荷
    - 戻り値: 原子価のタプル(定めていなければ空)
    - 目的: 電荷を持つ原子は、電子数が同じ元素の原子価にする
    - 呼出先: `common_backend.elements.ATOMIC_NUMBERS`（定数）
    - 呼出元: `target_valence`
    - 関連テスト: なし

  - `target_valence(symbol, charge, bond_sum)`
    - 引数: 元素記号、形式電荷、結合次数の和
    - 戻り値: 満たすべき原子価(定めていなければ None)
    - 目的: 水素の数を決める
    - 呼出先: `allowed_valences`
    - 呼出元: `builder_backend.hydrogens.adjust`、`builder_backend.rings._alternate`、`builder_backend.rings.fuse_ring`
    - 関連テスト: `tests/test_builder_chemistry.py`

  - `_neutral_target(symbol, degree, terminals)`
    - 引数: 元素記号、結合している原子の数、末端のO・Sの数
    - 戻り値: 原子価
    - 目的: 構造式で使う原子価を決める(超原子価・ニトロ基など)。内部補助関数
    - 呼出先: なし
    - 呼出元: `perceive_orders`
    - 関連テスト: なし

  - `perceive_orders(symbols, coords, bonds, total_charge=0)`
    - 引数: 元素記号、座標、単結合の一覧、全体の電荷
    - 戻り値: (結合次数を入れた結合, 形式電荷)
    - 目的: 構造式を推定する
    - 技術選定・例外: NetworkX の max_weight_matching を使う。一酸化炭素やアジドなど、形式電荷が隣り合う構造は正しく推定できない場合がある
    - 呼出先: `common_backend.elements.COVALENT_RADII`（定数）、`_neutral_target`
    - 呼出元: `builder_backend.molecule.from_atoms`
    - 関連テスト: なし

- `hydrogens.py`

  水素原子の自動追加・削除。

  - `_add(a, b, scale=1.0)`
    - 引数: ベクトル2つ、倍率
    - 戻り値: ベクトル
    - 目的: a + b×倍率。内部補助関数
    - 呼出先: なし
    - 呼出元: `_directions`、`_perpendicular`、`adjust`
    - 関連テスト: なし

  - `_cross(a, b)`
    - 引数: ベクトル2つ
    - 戻り値: ベクトル
    - 目的: 外積。内部補助関数
    - 呼出先: なし
    - 呼出元: `_directions`
    - 関連テスト: なし

  - `_unit(vector)`
    - 引数: ベクトル
    - 戻り値: 単位ベクトルか None
    - 目的: 正規化する。内部補助関数
    - 呼出先: なし
    - 呼出元: `_directions`、`_perpendicular`、`adjust`
    - 関連テスト: なし

  - `_perpendicular(axis, hint=None)`
    - 引数: 単位ベクトル、向きの候補
    - 戻り値: 単位ベクトル
    - 目的: 垂直な向きを作る。内部補助関数
    - 呼出先: `_unit`、`_add`
    - 呼出元: `_directions`
    - 関連テスト: なし

  - `outer_electrons(symbol)`
    - 引数: 元素記号
    - 戻り値: 最外殻電子の数
    - 目的: 非共有電子対の数の計算に使う。内部補助関数
    - 呼出先: `common_backend.elements.ATOMIC_NUMBERS`（定数）
    - 呼出元: `builder_backend.cleanup._ideal_angle`、`adjust`
    - 関連テスト: なし

  - `_directions(existing, count, steric, reference)`
    - 引数: 既存の結合の向き、水素の数、電子対の数、ねじれの基準
    - 戻り値: 向きのリスト
    - 目的: 混成に合わせた水素の向きを作る。内部補助関数
    - 呼出先: `_unit`、`_add`、`_perpendicular`、`_cross`
    - 呼出元: `adjust`
    - 関連テスト: なし

  - `adjust(mol, atoms, reposition=())`
    - 引数: 分子、対象の原子番号、置き直す原子番号
    - 戻り値: 新しい分子
    - 目的: 水素の数を原子価に合わせる
    - 呼出先: `builder_backend.valence.target_valence`、`_unit`、`_add`、`outer_electrons`、`_directions`、`builder_backend.molecule.bond_length`、`builder_backend.editing.delete`
    - 呼出元: `delete`、`builder_backend.rings._complete_ring`、`builder_backend.rings.fuse_ring`、`builder_backend.session._adjust`、`builder_backend.session._adjust_replaced`
    - 関連テスト: なし

  - `delete(mol, atoms=(), bonds=())`
    - 引数: 分子、原子番号、結合の原子番号の組
    - 戻り値: 新しい分子
    - 目的: 削除して、水素を調整する
    - 呼出先: `builder_backend.editing.delete`、`adjust`
    - 呼出元: `builder_backend.session._delete_with_hydrogens`
    - 関連テスト: なし

- `rings.py`

  原子団(環)の追加。追加できない指定は、そのまま表示できる日本語メッセージの ValueError。

  - `RINGS`
    - 目的: 原子団の名前から、炭素原子の座標と結合次数の表(`benzene`・`cyclopropane`・`cyclobutane`・`cyclopentane`・`chair`・`boat`)
    - 呼出先: なし
    - 呼出元: `_template`（定数）、`attach_ring`（定数）
    - 関連テスト: なし

  - `_polygon(size, length)`
    - 引数: 辺の数、辺の長さ
    - 戻り値: 座標
    - 目的: 正多角形の頂点を作る。内部補助関数
    - 呼出先: なし
    - 呼出元: `_cyclopentane`
    - 関連テスト: なし

  - `_rotation(axis, degrees)`
    - 引数: 軸、角度
    - 戻り値: 回転行列
    - 目的: 軸まわりの回転行列を作る。内部補助関数
    - 呼出先: なし
    - 呼出元: `_cyclopentane`、`_placements`、`_rotation_between`、`attach_ring`
    - 関連テスト: なし

  - `_rotation_between(source, target)`
    - 引数: 単位ベクトル2つ
    - 戻り値: 回転行列
    - 目的: source を target に重ねる回転行列を作る。内部補助関数
    - 呼出先: `_rotation`
    - 呼出元: `_placements`、`attach_ring`
    - 関連テスト: なし

  - `_cyclobutane(length=1.55, pucker=0.13)`
    - 引数: 辺の長さ、折れ曲がり
    - 戻り値: 座標
    - 目的: 折れ曲がったシクロブタンの炭素の座標。内部補助関数
    - 呼出先: なし
    - 呼出元: なし
    - 関連テスト: なし

  - `_cyclopentane(length=1.54, flap=25.0)`
    - 引数: 辺の長さ、折り曲げ角
    - 戻り値: 座標
    - 目的: 封筒形のシクロペンタンの炭素の座標。内部補助関数
    - 呼出先: `_polygon`、`_rotation`
    - 呼出元: なし
    - 関連テスト: なし

  - `_chair(length=1.53)`
    - 引数: 辺の長さ
    - 戻り値: 座標
    - 目的: いす型シクロヘキサンの炭素の座標。内部補助関数
    - 呼出先: なし
    - 呼出元: なし
    - 関連テスト: なし

  - `_boat(length=1.53)`
    - 引数: 辺の長さ
    - 戻り値: 座標
    - 目的: 舟型シクロヘキサンの炭素の座標。内部補助関数
    - 呼出先: なし
    - 呼出元: なし
    - 関連テスト: なし

  - `_template(name)`
    - 引数: 原子団の名前
    - 戻り値: (重心を原点にした座標, 結合次数)
    - 目的: 名前から環の表を取り出す。内部補助関数
    - 呼出先: `RINGS`（定数）
    - 呼出元: `_complete_ring`、`fuse_ring`
    - 関連テスト: なし

  - `_as_tuples(array)`
    - 引数: 配列
    - 戻り値: タプル
    - 目的: 座標をタプルにする。内部補助関数
    - 呼出先: なし
    - 呼出元: `_complete_ring`、`attach_ring`、`fuse_ring`
    - 関連テスト: なし

  - `_merge(mol, fragment)`
    - 引数: 分子2つ
    - 戻り値: 分子
    - 目的: 2つの分子を1つにまとめる。内部補助関数
    - 呼出先: なし
    - 呼出元: `add_ring`、`attach_ring`、`fuse_ring`
    - 関連テスト: なし

  - `_complete_ring(name, rotation=None, center=(0.0, 0.0, 0.0))`
    - 引数: 名前、回転、中心
    - 戻り値: 分子
    - 目的: 水素原子まで付いた環の分子を作る。内部補助関数
    - 呼出先: `_template`、`builder_backend.molecule.Molecule`、`_as_tuples`、`builder_backend.hydrogens.adjust`
    - 呼出元: `add_ring`、`attach_ring`
    - 関連テスト: なし

  - `add_ring(mol, ring, position, axes)`
    - 引数: 分子、名前、座標、画面の右向き・上向き
    - 戻り値: 新しい分子
    - 目的: 何もない場所に、画面に向けた環の分子を追加する
    - 呼出先: `builder_backend.editing.checked_vector`、`_merge`、`_complete_ring`
    - 呼出元: なし
    - 関連テスト: `tests/test_builder_editor_operations.py`、`tests/test_builder_geometry.py`

  - `_neighbors(mol, index)`
    - 引数: 分子、原子番号
    - 戻り値: 番号のリスト
    - 目的: 結合している原子を返す。内部補助関数
    - 呼出先: なし
    - 呼出元: `attach_ring`、`fuse_ring`
    - 関連テスト: `tests/test_builder_geometry.py`

  - `_clearance(points, others)`
    - 引数: 座標2組
    - 戻り値: 最小の距離
    - 目的: 2組の点の間の最小距離を返す。内部補助関数
    - 呼出先: なし
    - 呼出元: `attach_ring`、`fuse_ring`
    - 関連テスト: なし

  - `attach_ring(mol, ring, atom)`
    - 引数: 分子、名前、水素原子の番号
    - 戻り値: 新しい分子
    - 目的: 水素原子を環に置き換える
    - 技術選定・例外: 水素原子以外・重なる場合は ValueError
    - 呼出先: `builder_backend.editing.checked_atom_index`、`_neighbors`、`_complete_ring`、`RINGS`（定数）、`_rotation_between`、`builder_backend.molecule.bond_length`、`_rotation`、`_clearance`、`builder_backend.editing.delete`、`_as_tuples`、`_merge`、`builder_backend.editing.add_bond`
    - 呼出元: なし
    - 関連テスト: `tests/test_builder_editor_operations.py`、`tests/test_builder_geometry.py`

  - `_ordered_path(mol, bonds)`
    - 引数: 分子、結合の組
    - 戻り値: 原子番号の道
    - 目的: 選んだ結合が、1本につながった道であれば順に並べる。内部補助関数
    - 呼出先: `builder_backend.editing.checked_atom_index`
    - 呼出元: `fuse_ring`
    - 関連テスト: なし

  - `_fit(source, target)`
    - 引数: 点群2組
    - 戻り値: (回転行列, 平行移動)
    - 目的: source を target に最もよく重ねる(鏡映なし)。内部補助関数
    - 呼出先: なし
    - 呼出元: `_placements`
    - 関連テスト: なし

  - `_placements(template, shared)`
    - 引数: 環の座標、共有する原子の座標
    - 戻り値: (並び, 座標) の候補
    - 目的: 共有する原子に重ねる環の置き方の候補を作る。内部補助関数
    - 呼出先: `_fit`、`_rotation_between`、`_rotation`
    - 呼出元: `fuse_ring`
    - 関連テスト: なし

  - `fuse_ring(mol, ring, bonds, auto=False)`
    - 引数: 分子、名前、結合の組、水素の自動調整
    - 戻り値: 新しい分子
    - 目的: 指定した結合(の道)を共有する環を追加する
    - 技術選定・例外: 重ね方のずれ0.35 Å超、水素以外の原子との距離1.0 Å未満、原子価超過は ValueError
    - 呼出先: `_template`、`_ordered_path`、`_neighbors`、`_placements`、`_clearance`、`builder_backend.valence.target_valence`、`_merge`、`builder_backend.molecule.Molecule`、`_as_tuples`、`builder_backend.editing.add_bond`、`_alternate`、`builder_backend.hydrogens.adjust`
    - 呼出元: なし
    - 関連テスト: `tests/test_builder_editor_operations.py`、`tests/test_builder_geometry.py`

  - `_alternate(mol, chain)`
    - 引数: 分子、追加した結合の原子の並び
    - 戻り値: 新しい分子
    - 目的: 追加した結合に二重結合を割り当てる(ケクレ構造)。内部補助関数
    - 呼出先: `builder_backend.valence.target_valence`、`builder_backend.editing.set_bond`
    - 呼出元: `fuse_ring`
    - 関連テスト: なし

- `measure.py`

  結合長・結合角・二面角の測定と、数値を指定した調整。

  - `_adjacency(mol)`
    - 引数: 分子
    - 戻り値: 集合のリスト
    - 目的: 結合している原子の一覧を作る。内部補助関数
    - 呼出先: なし
    - 呼出元: `_moving`、`resolve`
    - 関連テスト: なし

  - `_reach(adjacency, starts, blocked=(), cut=())`
    - 引数: 結合の一覧、出発点、通らない原子・結合
    - 戻り値: 原子番号の集合
    - 目的: 結合をたどって到達できる原子を返す。内部補助関数
    - 呼出先: なし
    - 呼出元: `_moving`、`resolve`
    - 関連テスト: なし

  - `resolve(mol, group, others)`
    - 引数: 分子、グループ、2〜4番目の原子
    - 戻り値: グループの基準の原子
    - 目的: 選び方を検査する
    - 技術選定・例外: グループは2番目の原子と1本の結合(別の分子なら最も近い原子)、3番目・4番目は結合していなくてもよい。違反は ValueError
    - 呼出先: `builder_backend.editing.checked_atom_index`、`_adjacency`、`_reach`
    - 呼出元: `measure`、`set_value`
    - 関連テスト: `tests/test_builder_geometry.py`

  - `_angle(a, b)`
    - 引数: ベクトル2つ
    - 戻り値: 角度[°]
    - 目的: 2つのベクトルの角度。内部補助関数
    - 呼出先: なし
    - 呼出元: `_value`
    - 関連テスト: `tests/test_builder_geometry.py`

  - `_dihedral(p1, p2, p3, p4)`
    - 引数: 座標4つ
    - 戻り値: 二面角[°]
    - 目的: 二面角を返す。内部補助関数
    - 技術選定・例外: 一直線の場合は ValueError
    - 呼出先: なし
    - 呼出元: `_value`
    - 関連テスト: `tests/test_builder_geometry.py`

  - `_value(coords, reference, others)`
    - 引数: 座標、基準の原子、原子の列
    - 戻り値: 値
    - 目的: 原子の数に応じて、結合長・結合角・二面角を返す。内部補助関数
    - 呼出先: `_angle`、`_dihedral`
    - 呼出元: `measure`、`set_value`
    - 関連テスト: なし

  - `measure(mol, group, others)`
    - 引数: 分子、グループ、2〜4番目の原子
    - 戻り値: (種類, 値)
    - 目的: 選んだ原子の値を返す(種類は length・angle・dihedral。原子が足りなければ None)
    - 呼出先: `resolve`、`_value`
    - 呼出元: `builder_backend.session.BuilderSession.measure`
    - 関連テスト: `tests/test_builder_editor_operations.py`、`tests/test_builder_geometry.py`、`tests/test_builder_screen.py`

  - `_moving(mol, group, reference, others)`
    - 引数: 分子、グループ、基準の原子、2〜4番目の原子
    - 戻り値: 原子番号の集合
    - 目的: 調整で動かす原子を決める。内部補助関数
    - 呼出先: `_adjacency`、`_reach`
    - 呼出元: `set_value`
    - 関連テスト: なし

  - `_rotate(coords, moving, origin, axis, degrees)`
    - 引数: 座標、動かす原子、軸の位置・向き、角度
    - 戻り値: 座標
    - 目的: 指定の原子を軸まわりに回す。内部補助関数
    - 呼出先: なし
    - 呼出元: `set_value`
    - 関連テスト: なし

  - `set_value(mol, group, others, value)`
    - 引数: 分子、グループ、2〜4番目の原子、値
    - 戻り値: 新しい分子
    - 目的: 結合長(平行移動)・結合角・二面角(回転)を指定の値にする
    - 技術選定・例外: 範囲外は ValueError
    - 呼出先: `resolve`、`_moving`、`_value`、`_rotate`
    - 呼出元: なし
    - 関連テスト: `tests/test_builder_geometry.py`、`tests/test_builder_screen.py`、`tests/test_gui_parts.py`

- `cleanup.py`

  結合方向の整理。原子・結合次数・原子の順番は変えず、座標だけを整える。

  - `_aromatic_rings(mol, graph, rings)`
    - 引数: 分子、結合のグラフ、環の一覧
    - 戻り値: 芳香環の一覧
    - 目的: 6員環(全原子が二重結合を持つ)と5員環(二重結合2本と孤立電子対)を芳香環とする。内部補助関数
    - 呼出先: なし
    - 呼出元: `_terms`
    - 関連テスト: なし

  - `_ideal_angle(mol, graph, atom, aromatic_atoms)`
    - 引数: 分子、グラフ、原子、芳香環の原子
    - 戻り値: 結合角[°]
    - 目的: 原子を中心とする結合角の目安を返す(配位数が5以上は None)。内部補助関数
    - 呼出先: `builder_backend.hydrogens.outer_electrons`
    - 呼出元: `_terms`
    - 関連テスト: なし

  - `_third_side(a, b, degrees)`
    - 引数: 辺2つ、間の角
    - 戻り値: 距離
    - 目的: 余弦定理で、1-3距離を返す。内部補助関数
    - 呼出先: なし
    - 呼出元: `_terms`
    - 関連テスト: なし

  - `_end_distance(a, b, c, first, second, dihedral)`
    - 引数: 結合長3つ、結合角2つ、二面角
    - 戻り値: 距離
    - 目的: 4原子の両端の距離(1-4距離)を返す。内部補助関数
    - 呼出先: なし
    - 呼出元: `_terms`
    - 関連テスト: なし

  - `_current_dihedral(x, i, j, k, m)`
    - 引数: 座標、原子番号4つ
    - 戻り値: 二面角[°]
    - 目的: 現在の二面角を返す。内部補助関数
    - 呼出先: なし
    - 呼出元: `_terms`
    - 関連テスト: なし

  - `_terms(mol, x)`
    - 引数: 分子、座標
    - 戻り値: (距離の拘束, 反発, 平面性の拘束)
    - 目的: 力場の項を作る。内部補助関数
    - 呼出先: `_aromatic_rings`、`builder_backend.molecule.bond_length`、`_ideal_angle`、`_third_side`、`_current_dihedral`、`_end_distance`、`common_backend.elements.COVALENT_RADII`（定数）
    - 呼出元: `clean`
    - 関連テスト: なし

  - `clean(mol)`
    - 引数: 分子
    - 戻り値: 新しい分子
    - 目的: 座標を最小化して、結合長・結合角・平面性・重なりを整える
    - 技術選定・例外: 結果が毎回同じになるように、乱数の種を固定する
    - 呼出先: `_terms`
    - 呼出元: なし
    - 関連テスト: `tests/test_builder_geometry.py`

- `session.py`

  現在の分子と、戻る・進むの履歴。

  - `_adjust(*keys, added=False, reposition=False)`
    - 引数: 対象の原子を指す項目名、追加した原子を含めるか、水素を置き直すか
    - 戻り値: 規則の関数
    - 目的: 水素原子を合わせる規則を作る内部関数
    - 呼出先: `builder_backend.hydrogens.adjust`
    - 呼出元: なし
    - 関連テスト: なし

  - `_adjust_replaced(request, before, after)`
    - 引数: 操作の辞書、操作の前後の分子
    - 戻り値: 新しい分子
    - 目的: 元素の入替えの水素原子を調整する
    - 呼出先: `builder_backend.hydrogens.adjust`
    - 呼出元: なし
    - 関連テスト: なし

  - `_delete_with_hydrogens(request, before, after)`
    - 引数: 操作の辞書、操作の前後の分子
    - 戻り値: 新しい分子
    - 目的: 削除を、水素原子の扱いを含めて行う
    - 呼出先: `builder_backend.hydrogens.delete`
    - 呼出元: なし
    - 関連テスト: なし

  - `_Operation(function, keys, hydrogens=None, takes_auto=False)`
    - 引数: 編集の関数、項目名、水素の規則、自動調整の有無を渡すか
    - 戻り値: 不変のデータ
    - 目的: 操作1種類の定義。操作の追加は `_OPERATIONS` への1件の追加で行う
    - 呼出先: なし
    - 呼出元: なし
    - 関連テスト: なし

  - `BuilderSession(bond_tolerance=0.4, history_limit=100)`
    - 引数: 結合の判定の許容幅、履歴の上限
    - 戻り値: `molecule`(現在の分子)を持つオブジェクト
    - 目的: 編集の状態を保持する
    - 呼出先: `builder_backend.molecule.Molecule`
    - 呼出元: `gui.builder_screen.BuilderPanel.__init__`
    - 関連テスト: `tests/test_builder_backend.py`、`tests/test_builder_chemistry.py`、`tests/test_builder_geometry.py`
    - `can_undo（プロパティ）`
      - 戻り値: bool
      - 目的: 戻れるか
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: `tests/test_builder_backend.py`
    - `can_redo（プロパティ）`
      - 戻り値: bool
      - 目的: 進めるか
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: `tests/test_builder_backend.py`
    - `_commit(new_molecule)`
      - 引数: 新しい分子
      - 戻り値: なし
      - 目的: 変化があれば履歴に積んで差し替える。内部補助メソッド
      - 呼出先: なし
      - 呼出元: `BuilderSession.apply`、`BuilderSession.load`
      - 関連テスト: なし
    - `load(symbols, coords, charge=0, multiplicity=1)`
      - 引数: 読み込んだ構造と条件
      - 戻り値: なし
      - 目的: 構造を置き換える(戻るで元に戻せる)
      - 呼出先: `BuilderSession._commit`、`builder_backend.molecule.from_atoms`
      - 呼出元: なし
      - 関連テスト: `tests/test_builder_backend.py`、`tests/test_builder_chemistry.py`、`tests/test_builder_geometry.py`
    - `set_charge_and_multiplicity(charge, multiplicity)`
      - 引数: 電荷、多重度
      - 戻り値: なし
      - 目的: 現在の分子の条件を書き換える(履歴に残さない)
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: なし
    - `measure(request)`
      - 引数: `group`・`others` を持つ辞書
      - 戻り値: (種類, 値)
      - 目的: 選んだ原子の結合長・結合角・二面角を返す(構造は変えない)。選び方の誤りは ValueError
      - 呼出先: `builder_backend.measure.measure`
      - 呼出元: なし
      - 関連テスト: `tests/test_builder_geometry.py`
    - `undo()`
      - 引数: なし
      - 戻り値: なし
      - 目的: 1段階戻る
      - 呼出先: なし
      - 呼出元: `BuilderSession.apply`
      - 関連テスト: `tests/test_builder_backend.py`、`tests/test_builder_chemistry.py`、`tests/test_builder_geometry.py`
    - `redo()`
      - 引数: なし
      - 戻り値: なし
      - 目的: 1段階進む
      - 呼出先: なし
      - 呼出元: `BuilderSession.apply`
      - 関連テスト: `tests/test_builder_backend.py`
    - `apply(request)`
      - 引数: 操作の辞書(`op` と引数)
      - 戻り値: なし
      - 目的: 画面から届いた操作を反映する(`autoHydrogen` が真なら水素も調整する)。誤りがあれば ValueError で、状態は変えない
      - 呼出先: `BuilderSession.undo`、`BuilderSession.redo`、`BuilderSession._commit`
      - 呼出元: なし
      - 関連テスト: `tests/test_builder_backend.py`、`tests/test_builder_chemistry.py`、`tests/test_builder_geometry.py`

### gui

画面の層。ipywidgets・Colab の JavaScript 連携・3D 表示・SVG グラフを扱う。共通の画面部品（`parts`・`inputs`・`outputs`・`colab_widgets`・`energy_plot`・`plot_common`）は計算エンジンのパッケージを import せず、各画面（`pyscf_screen`・`uma_screen`）だけが自分の計算エンジンを呼び出す。ノートブックは、このパッケージの画面を呼び出す。

- `__init__.py`

  画面パッケージの識別用モジュール。公開関数は持たず、何も import しない（import しただけで ipywidgets が必要にならないようにするため）。

- `builder_editor.js`

  構造ビルダーのブラウザ側。`function qchemBuilder(viewer, config)` が、ボタン・周期表・切り替えの一覧・数値調整とラベルの入力欄・透明なcanvasを作り、クリック・ドラッグ・キー操作を当たり判定して、操作をコールバックに渡し、返った状態で描き直す。`builder_view.render_builder_view`(編集)と`render_structure_view`(表示専用。「①」「③」の構造表示)が読み込んで使う。構造選択(原子を1個ずつ選んだ場合)と表示専用(クリックで1個、Shift/Ctrl/Command+クリックで複数選択)では、原子を2〜4個選ぶと、結合長・結合角・二面角を、元素と原子ラベルを表示する欄に表示する。数値は、`config.callback`に`{op: 'measure_selection', indices: [...]}`を渡して、Python側に求めさせる(選択が変わった後に届いた応答は捨てる)。

- `builder_screen.py`

  構造ビルダーの画面。ファイルの受取り、編集表示の描画、電荷・多重度、「①」への設定、ダウンロードを受け持つ。

  - `StructurePreview(callback_prefix: str = "qchem_preview")`
    - 引数: Colabコールバックの接頭辞
    - 戻り値: 表示を作る部品(`render`・`render_structure`)
    - 目的: 「①」「③」の構造表示を、ビルダーと同じ見た目で作る。原子をクリックして選ぶと(Colabのみ)、1個なら元素と原子ラベル、2〜4個なら結合長・結合角・二面角を表示する。数値は、最後に作った表示の座標から、`measure_selection`の要求に応えて求める。1つの部品で作る表示は1度に1つだけ使う(「①」と「③」は別々の部品)
    - 技術選定: 結合の推定に`builder_backend`が要るため、`builder_backend`を呼び出してよい`builder_screen.py`に置く(`gui/parts.py`は呼び出せない)。`gui/parts.py`の部品には、表示を作る関数として渡す
    - 呼出先: `gui.colab_widgets.register_callback`、`StructurePreview._on_request`（コールバックとして登録）
    - 呼出元: `gui.calculation_screen.CalculationScreen._build_input_box`、`gui.calculation_screen.CalculationScreen._build_result_box`
    - 関連テスト: `tests/test_builder_screen.py`
    - `render(symbols, coords) -> py3Dmol.view`
      - 引数: 元素記号、Å座標
      - 戻り値: 表示専用のview
      - 目的: 結合を距離から推定して、表示専用のviewを作る。座標を覚える
      - 呼出先: `common_backend.config_loader.load_yaml`、`builder_backend.molecule.from_atoms`、`gui.builder_view.render_structure_view`、`gui.builder_view.build_state`
      - 呼出元: `StructurePreview.render_structure`、`gui.calculation_screen.CalculationScreen._build_result_box`（コールバックとして登録）
      - 関連テスト: なし
    - `render_structure(structure) -> py3Dmol.view`
      - 引数: 共通の構造
      - 戻り値: 表示専用のview
      - 目的: 構造から`render`で、表示専用のviewを作る(`StructureFileInput`の`structure_renderer`に渡す)
      - 呼出先: `StructurePreview.render`
      - 呼出元: `gui.calculation_screen.CalculationScreen._build_input_box`（コールバックとして登録）
      - 関連テスト: なし
    - `_on_request(request) -> IPython.display.JSON`
      - 引数: 要求の辞書(`{"op": "measure_selection", "indices": [...]}`)
      - 戻り値: `{"measure": ..., "error": ...}`のJSON
      - 目的: JavaScriptから呼ばれ、選んだ原子の数値を返す。表示を作る前、別の種類の要求、辞書でない要求には、空の応答を返す
      - 呼出先: `gui.builder_view.measure_selection_response`
      - 呼出元: `StructurePreview.__init__`（コールバックとして登録）
      - 関連テスト: なし
  - `ConditionSync(charge_input, mult_input, default_charge, default_multiplicity)`
    - 引数: 電荷の入力欄、多重度の入力欄、それぞれの既定値
    - 戻り値: `.inp`・構造ビルダーが指定した値を入力欄に反映するオブジェクト
    - 目的: 「①」の電荷・多重度の反映を、PySCF版・UMA版で共通にする
    - 呼出先: なし
    - 呼出元: `gui.calculation_screen.CalculationScreen._build_input_box`
    - 関連テスト: `tests/test_builder_screen.py`
    - `_set(charge, multiplicity)`
      - 引数: 電荷、多重度
      - 戻り値: なし
      - 目的: 入力欄に値を入れる。内部補助メソッド
      - 呼出先: なし
      - 呼出元: `ConditionSync.apply_built`、`ConditionSync.on_input_file`
      - 関連テスト: なし
    - `on_input_file(content, filename)`
      - 引数: ファイルの中身、ファイル名
      - 戻り値: なし
      - 目的: 利用者がファイルを選んだときに呼ぶ。`.inp`は電荷・多重度を反映し、ほかのファイルは、直前の指定値が変わっていなければ既定値に戻す
      - 呼出先: `common_backend.gamess_input.parse_gamess_input`、`ConditionSync._set`
      - 呼出元: なし
      - 関連テスト: なし
    - `apply_built(charge, multiplicity)`
      - 引数: 電荷、多重度
      - 戻り値: なし
      - 目的: 構造ビルダーからの設定を反映する
      - 呼出先: `ConditionSync._set`
      - 呼出元: なし
      - 関連テスト: なし
  - `BuilderPanel(on_apply)`
    - 引数: 「初期構造として設定する」の処理 `on_apply(中身, ファイル名, 電荷, 多重度)`
    - 戻り値: `widget` を公開する画面部品
    - 目的: 開閉ボタンと、開いたときの中身を組み立てる
    - 呼出先: `common_backend.config_loader.load_yaml`、`builder_backend.session.BuilderSession`、`gui.colab_widgets.register_callback`、`BuilderPanel._on_request`（コールバックとして登録）、`gui.parts.StructureFileInput`、`BuilderPanel._on_file_received`（コールバックとして登録）、`gui.parts.ChargeInput`、`gui.parts.MultiplicityInput`、`BuilderPanel._on_open_clicked`（コールバックとして登録）、`BuilderPanel._on_apply_clicked`（コールバックとして登録）、`BuilderPanel._on_download_clicked`（コールバックとして登録）
    - 呼出元: `gui.calculation_screen.CalculationScreen._build_input_box`
    - 関連テスト: `tests/test_builder_screen.py`
    - `_on_open_clicked(_)`
      - 引数: ボタン
      - 戻り値: なし
      - 目的: 開閉する(開くたびに表示を作り直す)
      - 呼出先: `BuilderPanel._render`
      - 呼出元: `BuilderPanel.__init__`（コールバックとして登録）
      - 関連テスト: なし
    - `_render()`
      - 引数: なし
      - 戻り値: なし
      - 目的: 現在の分子で編集表示を作り直す。Colab以外では、表示だけを行う
      - 呼出先: `gui.plot_common.render_single_structure`、`gui.builder_view.render_builder_view`、`gui.builder_view.build_state`、`common_backend.elements.ATOMIC_NUMBERS`（定数）
      - 呼出元: `BuilderPanel._on_file_received`、`BuilderPanel._on_open_clicked`
      - 関連テスト: なし
    - `_say(text, error=False)`
      - 引数: 文章、エラーかどうか
      - 戻り値: なし
      - 目的: 結果やエラーの理由を表示する
      - 呼出先: なし
      - 呼出元: `BuilderPanel._on_apply_clicked`、`BuilderPanel._on_download_clicked`、`BuilderPanel._on_file_received`、`BuilderPanel._on_request`
      - 関連テスト: なし
    - `_store_values()`
      - 引数: なし
      - 戻り値: なし
      - 目的: 入力欄の電荷・多重度を分子に記録する
      - 呼出先: なし
      - 呼出元: `BuilderPanel._on_apply_clicked`、`BuilderPanel._on_download_clicked`、`BuilderPanel._on_file_received`、`BuilderPanel._on_request`
      - 関連テスト: なし
    - `_show_values()`
      - 引数: なし
      - 戻り値: なし
      - 目的: 分子の電荷・多重度を入力欄に表示する(矛盾する多重度は直す)
      - 呼出先: `builder_backend.molecule.matching_multiplicity`
      - 呼出元: `BuilderPanel._on_file_received`、`BuilderPanel._on_request`
      - 関連テスト: なし
    - `_on_file_received(content, filename)`
      - 引数: ファイルの中身とファイル名
      - 戻り値: なし
      - 目的: ファイルの構造を読み込んで表示する(`.inp` は電荷・多重度も使う)。読み込めたときだけ、ダウンロード名の入力欄に、ファイル名から拡張子を除いた文字列を入れる(プレースホルダーは変えない)
      - 呼出先: `gui.inputs.read_uploaded_structure`、`common_backend.gamess_input.parse_gamess_input`、`BuilderPanel._say`、`BuilderPanel._store_values`、`BuilderPanel._show_values`、`BuilderPanel._render`
      - 呼出元: `BuilderPanel.__init__`（コールバックとして登録）
      - 関連テスト: なし
    - `_on_request(request)`
      - 引数: 操作の辞書
      - 戻り値: 状態の `IPython.display.JSON`
      - 目的: JavaScriptから呼ばれ、操作を反映する(`measure`は、構造を変えずに数値調整で選んだ原子の値を返す。`measure_selection`は、構造を変えずに、構造選択で選んだ原子(選んだ順の番号)の結合長・結合角・二面角を返す)
      - 呼出先: `gui.builder_view.measure_selection_response`、`BuilderPanel._store_values`、`BuilderPanel._show_values`、`BuilderPanel._say`、`gui.builder_view.build_state`
      - 呼出元: `BuilderPanel.__init__`（コールバックとして登録）
      - 関連テスト: なし
    - `_file_stem()`
      - 引数: なし
      - 戻り値: ファイル名(拡張子なし)
      - 目的: 入力欄の名前を安全な形にする(空欄はプレースホルダーと同じ既定の名前)
      - 呼出先: `gui.outputs.sanitize_filename_stem`
      - 呼出元: `BuilderPanel._on_apply_clicked`、`BuilderPanel._on_download_clicked`
      - 関連テスト: なし
    - `_xyz_text(mol)`
      - 引数: 分子
      - 戻り値: .xyzの文字列
      - 目的: `.xyz` の内容を作る
      - 呼出先: `common_backend.writer_xyz.xyz_string`、`common_backend.version.__version__`（定数）
      - 呼出元: `BuilderPanel._on_apply_clicked`、`BuilderPanel._on_download_clicked`
      - 関連テスト: なし
    - `_inp_text(mol)`
      - 引数: 分子
      - 戻り値: .inpの文字列
      - 目的: 電荷・多重度を検査して `.inp` の内容を作る
      - 呼出先: `common_backend.io_reader.validate_charge_and_multiplicity`、`common_backend.io_reader.Structure`、`common_backend.gamess_input.format_gamess_input`、`common_backend.version.__version__`（定数）
      - 呼出元: `BuilderPanel._on_download_clicked`
      - 関連テスト: なし
    - `_on_apply_clicked(_)`
      - 引数: ボタン
      - 戻り値: なし
      - 目的: 構造と条件を `on_apply` に渡す
      - 呼出先: `BuilderPanel._store_values`、`BuilderPanel._say`、`BuilderPanel._xyz_text`、`BuilderPanel._file_stem`
      - 呼出元: `BuilderPanel.__init__`（コールバックとして登録）
      - 関連テスト: なし
    - `_on_download_clicked(_)`
      - 引数: ボタン
      - 戻り値: なし
      - 目的: 選んだ形式のファイルをダウンロードする(Colab以外ではパスを表示する)
      - 呼出先: `BuilderPanel._store_values`、`BuilderPanel._say`、`BuilderPanel._inp_text`、`BuilderPanel._xyz_text`、`common_backend.io_reader.StructureError`（例外の捕捉）、`BuilderPanel._file_stem`
      - 呼出元: `BuilderPanel.__init__`（コールバックとして登録）
      - 関連テスト: なし

- `builder_view.py`

  構造ビルダーの編集表示を作る。

  - `build_state(mol, can_undo=False, can_redo=False, error="", measure=None)`
    - 引数: 分子、戻る・進むの可否、エラー文、数値調整の(種類, 値)
    - 戻り値: 原子・結合などの辞書
    - 目的: JavaScriptに渡す状態を作る
    - 呼出先: `gui.plot_common.base_sphere_radius`
    - 呼出元: `gui.builder_screen.BuilderPanel._on_request`、`gui.builder_screen.BuilderPanel._render`、`gui.builder_screen.StructurePreview.render`
    - 関連テスト: `tests/test_builder_screen.py`

  - `render_builder_view(state, callback_name, element_symbols, default_element, auto_hydrogen=False, descriptions=None, show_symbols=True, width=500, height=400)`
    - 引数: 状態、コールバック名、周期表の元素記号、最初の元素、水素の自動追加の初期値、ボタンとモードの説明、元素記号の表示の初期値、大きさ
    - 戻り値: py3Dmolのview
    - 目的: `builder_editor.js` を追記した表示を作る
    - 技術選定・例外: コールバック名が英数字とアンダースコア以外なら ValueError
    - 呼出先: `_view`、`gui.colab_widgets.check_safe_id`
    - 呼出元: `gui.builder_screen.BuilderPanel._render`
    - 関連テスト: `tests/test_builder_screen.py`

  - `render_structure_view(state, width=500, height=400, callback_name=None)`
    - 引数: 状態、大きさ、選んだ原子の数値を求めるコールバックの登録名(省略すると、1個選んだときの元素とラベルだけを表示)
    - 戻り値: py3Dmolのview
    - 目的: ビルダーと同じ見た目の表示専用viewを作る(元素記号と結合次数を表示。原子ごとの電荷は表示しない。原子は、Shift/Ctrl/Command+クリックで複数選択できる)
    - 技術選定・例外: コールバック名が英数字とアンダースコア以外なら ValueError
    - 呼出先: `gui.colab_widgets.check_safe_id`、`_view`
    - 呼出元: `gui.builder_screen.StructurePreview.render`
    - 関連テスト: `tests/test_builder_screen.py`

  - `measure_selection_response(coords, indices)`
    - 引数: 全原子の座標[Å]、選んだ原子の番号(0始まり。選んだ順)
    - 戻り値: `{"measure": {"kind": 種類, "value": 値} または None, "error": エラー文}`
    - 目的: 選んだ原子の結合長(2個)・結合角(3個。2番目が頂点)・二面角(4個)を求めて、JavaScriptに返す辞書にする。2〜4個以外では`measure`を`None`(エラーなし)にする。求められないとき(原子が同じ位置・一直線上・範囲外・重複など)や、リストでない引数は、`measure`を`None`にして、理由を`error`に入れる
    - 呼出先: `common_backend.geometry.measure_selection`
    - 呼出元: `gui.builder_screen.BuilderPanel._on_request`、`gui.builder_screen.StructurePreview._on_request`
    - 関連テスト: `tests/test_builder_screen.py`

  - `_view(config, width, height)`
    - 引数: 設定の辞書、大きさ
    - 戻り値: py3Dmolのview
    - 目的: `builder_editor.js` を追記したviewを作る。内部補助関数
    - 呼出先: `gui.plot_common.BASE_STYLE`（定数）、`gui.plot_common.SELECTED_STYLE`（定数）
    - 呼出元: `render_builder_view`、`render_structure_view`
    - 関連テスト: `tests/test_builder_screen.py`

- `calculation_screen.py`

  計算の画面（PySCF 版・UMA 版）に共通する組み立てと、実行ボタンを押したあとの手順（前回の結果の消去、入力の読込みと検証、計算、完了の表示、結果の表示とダウンロード、例外の表示）と、「計算目的」の選択欄を持つ。計算エンジンのパッケージは import しない。実行ボタンは計算中は無効化して二重実行を防ぐ。子クラスは `CALLBACK_PREFIX`・`DOWNLOAD_DESCRIPTION_WIDTH` と抽象メソッドを定める。画面に表示する文面は子クラスが持つ。

  - `CalculationScreen(defaults: dict, purposes: list = None)`
    - 引数: 設定（`gui_defaults` と `validation` を持つ辞書）、計算目的の一覧（省略すると、選択欄を置かず、構造最適化だけを行う）
    - 戻り値: 画面の基底クラス（抽象クラス）
    - 目的: 画面の組み立てと実行の手順を共通化する
    - 呼出先: なし
    - 呼出元: なし
    - 関連テスト: なし

    - `build()`
      - 引数: なし
      - 戻り値: 画面全体の `VBox`
      - 目的: 構造ビルダー、入力欄、実行ボタン、ログ欄、可視化欄、ダウンロード欄を組み立てる
      - 呼出先: `CalculationScreen._build_input_box`、`CalculationScreen._build_result_box`、`gui.parts.DownloadPanel`、`CalculationScreen._on_run_clicked`（コールバックとして登録）
      - 呼出元: なし
      - 関連テスト: なし

    - `purpose_key`（プロパティ）
      - 引数: なし
      - 戻り値: 選ばれている計算目的の `key`（選択欄がない画面は `geometry_optimization`）
      - 目的: 実行する処理と、結果の表示を決める
      - 呼出先: なし
      - 呼出元: `CalculationScreen._select_view`（属性として参照）、`CalculationScreen._show_results`（属性として参照）
      - 関連テスト: なし

    - `title_html()`
      - 引数: なし
      - 戻り値: 見出しの HTML
      - 目的: 抽象メソッド
      - 呼出先: なし
      - 呼出元: `CalculationScreen._build_input_box`
      - 関連テスト: なし

    - `create_engine_widgets()`
      - 引数: なし
      - 戻り値: エンジン固有の入力欄のリスト
      - 目的: 抽象メソッド
      - 呼出先: なし
      - 呼出元: `CalculationScreen._build_input_box`
      - 関連テスト: なし

    - `run_calculation(structure, charge, multiplicity, filename)`
      - 引数: 構造、電荷、多重度、ファイル名
      - 戻り値: 計算結果
      - 目的: 抽象メソッド
      - 呼出先: なし
      - 呼出元: `CalculationScreen._run`
      - 関連テスト: なし

    - `report_completion(result)`
      - 引数: 計算結果
      - 戻り値: なし
      - 目的: 抽象メソッド。計算の終了をログ欄に表示する
      - 呼出先: なし
      - 呼出元: `CalculationScreen._run`
      - 関連テスト: なし

    - `report_error(error)`
      - 引数: 例外
      - 戻り値: なし
      - 目的: 抽象メソッド。例外を利用者向けの文面で表示する
      - 呼出先: なし
      - 呼出元: `CalculationScreen._run`
      - 関連テスト: なし

    - `extra_download_items(result)`
      - 引数: 計算結果
      - 戻り値: ダウンロード項目のリスト
      - 目的: 抽象メソッド。xyz 以外の項目を返す
      - 呼出先: なし
      - 呼出元: `CalculationScreen._show_results`
      - 関連テスト: なし

    - `create_result_widgets()`
      - 引数: なし
      - 戻り値: 表示欄のリスト（既定は空）
      - 目的: エンジン固有の可視化欄を作る
      - 呼出先: なし
      - 呼出元: `CalculationScreen._build_result_box`
      - 関連テスト: なし

    - `show_engine_results(result)`
      - 引数: 計算結果
      - 戻り値: なし
      - 目的: エンジン固有の結果を表示する（既定は何もしない）
      - 呼出先: なし
      - 呼出元: `CalculationScreen._show_results`
      - 関連テスト: なし

    - `reset_results()`
      - 引数: なし
      - 戻り値: なし
      - 目的: すべての計算目的の表示とダウンロードの表示を消し、選ばれている計算目的の表示欄だけを出す
      - 呼出先: `CalculationScreen._select_view`、`gui.purpose_views.OptimizationView.reset`、`gui.purpose_views.SinglePointView.reset`
      - 呼出元: `CalculationScreen._run`
      - 関連テスト: なし

    - `_build_input_box()`
      - 引数: なし
      - 戻り値: 入力欄の `VBox`
      - 目的: ①の入力欄と構造ビルダーを作る内部メソッド
      - 呼出先: `CalculationScreen.title_html`、`gui.parts.ChargeInput`、`gui.parts.MultiplicityInput`、`gui.builder_screen.ConditionSync`、`gui.builder_screen.StructurePreview`、`gui.parts.StructureFileInput`、`gui.builder_screen.StructurePreview.render_structure`（コールバックとして登録）、`gui.builder_screen.BuilderPanel`、`CalculationScreen._apply_built_structure`（コールバックとして登録）、`CalculationScreen.create_engine_widgets`、`gui.parts.dropdown_from_list`、`CalculationScreen._on_purpose_changed`
      - 呼出元: `CalculationScreen.build`
      - 関連テスト: なし

    - `_build_result_box()`
      - 引数: なし
      - 戻り値: 可視化欄の `VBox`
      - 目的: ③の可視化欄（計算目的ごとの表示と、エンジン固有の表示）を作る内部メソッド
      - 呼出先: `gui.builder_screen.StructurePreview`、`gui.purpose_views.create_views`、`gui.builder_screen.StructurePreview.render`（コールバックとして登録）、`CalculationScreen._select_view`、`CalculationScreen.create_result_widgets`
      - 呼出元: `CalculationScreen.build`
      - 関連テスト: なし

    - `_select_view()`
      - 引数: なし
      - 戻り値: なし
      - 目的: ③の欄に、選ばれている計算目的の表示だけを出す内部メソッド
      - 呼出先: `CalculationScreen.purpose_key`（属性として参照）
      - 呼出元: `CalculationScreen._build_result_box`、`CalculationScreen.reset_results`
      - 関連テスト: なし

    - `_on_purpose_changed(change=None)`
      - 引数: ipywidgets の値変更通知（使わない）
      - 戻り値: なし
      - 目的: 振動数計算ができない計算目的では、チェックを外して無効にする。できる計算目的に戻したら、前の値にする
      - 呼出先: なし
      - 呼出元: `CalculationScreen._build_input_box`
      - 関連テスト: なし

    - `_apply_built_structure(content, filename, charge, multiplicity)`
      - 引数: 構造ファイルの中身、ファイル名、電荷、多重度
      - 戻り値: なし
      - 目的: 構造ビルダーの構造を①の入力に反映する
      - 呼出先: なし
      - 呼出元: `CalculationScreen._build_input_box`（コールバックとして登録）
      - 関連テスト: なし

    - `_on_run_clicked(_)`
      - 引数: ボタン（使わない）
      - 戻り値: なし
      - 目的: 二重実行を防いで `_run` を呼ぶ
      - 呼出先: `CalculationScreen._run`
      - 呼出元: `CalculationScreen.build`（コールバックとして登録）
      - 関連テスト: なし

    - `_run()`
      - 引数: なし
      - 戻り値: なし
      - 目的: 実行の手順。例外は `report_error` に渡す
      - 呼出先: `CalculationScreen.reset_results`、`gui.inputs.load_uploaded_structure`、`CalculationScreen.run_calculation`、`CalculationScreen.report_completion`、`CalculationScreen._show_results`、`CalculationScreen.report_error`
      - 呼出元: `CalculationScreen._on_run_clicked`
      - 関連テスト: なし

    - `_show_results(result, filename)`
      - 引数: 計算結果、入力ファイル名
      - 戻り値: なし
      - 目的: 計算目的ごとの表示・エンジン固有の結果・ダウンロード項目を表示する
      - 呼出先: `CalculationScreen.purpose_key`（属性として参照）、`CalculationScreen.show_engine_results`、`CalculationScreen.extra_download_items`、`gui.outputs.default_download_stem`、`gui.purpose_views.OptimizationView.download_items`、`gui.purpose_views.OptimizationView.show`、`gui.purpose_views.SinglePointView.download_items`、`gui.purpose_views.SinglePointView.show`
      - 呼出元: `CalculationScreen._run`
      - 関連テスト: なし

- `colab_widgets.py`

  Colab の JavaScript と Python コールバックを接続する部品。ipywidgets の表示差異を回避するため、ドラッグ＆ドロップ領域を外部 JavaScript ライブラリなしで生成する。クリックできるエネルギーグラフは `energy_plot.py` が担当する。

  - `ALLOWED_STRUCTURE_EXTENSIONS`
    - 目的: ドロップ・選択を受け付ける構造ファイルの拡張子（`.xyz`・`.com`・`.gjf`・`.pdb`・`.inp`）
    - 呼出先: なし
    - 呼出元: `build_drop_zone_html`（定数）、`parse_dropped_payload`（定数）
    - 関連テスト: なし

  - `MAX_DROPPED_FILE_BYTES`
    - 目的: ドロップされる構造ファイルの大きさの上限（5 MB）
    - 呼出先: なし
    - 呼出元: `build_drop_zone_html`（定数）、`parse_dropped_payload`（定数）
    - 関連テスト: `tests/test_colab_widgets.py`

  - `register_callback(func, prefix: str = "qchem_cb") -> str | None`
    - 引数: JavaScript から呼ばれる関数、登録名接頭辞
    - 戻り値: Colab では一意なコールバック名、それ以外は `None`
    - 目的: `google.colab.output.register_callback` を安全に隠蔽する
    - 呼出先: なし
    - 呼出元: `gui.builder_screen.BuilderPanel.__init__`、`gui.builder_screen.StructurePreview.__init__`、`gui.parts.EnergyStructureViewer.__init__`、`gui.parts.StructureFileInput.__init__`
    - 関連テスト: なし

  - `check_safe_id(value: str, label: str) -> str`
    - 引数: DOM 識別子・コールバック名と表示名
    - 戻り値: 検証済みの識別子
    - 目的: JavaScript に埋め込む識別子を英数字とアンダースコアに限定し、注入を防ぐ
    - 呼出先: なし
    - 呼出元: `gui.builder_view.render_builder_view`、`gui.builder_view.render_structure_view`、`build_drop_zone_html`、`gui.energy_plot.build_energy_plot_html`
    - 関連テスト: `tests/test_colab_widgets.py`、`tests/test_energy_plot.py`

  - `parse_dropped_payload(payload: dict, allowed_extensions = ALLOWED_STRUCTURE_EXTENSIONS, max_bytes: int = MAX_DROPPED_FILE_BYTES) -> tuple[str, bytes]`
    - 引数: ファイル名と Base64 本文を含むブラウザ通知、許可拡張子、最大サイズ
    - 戻り値: 正規化済みファイル名とバイト列
    - 目的: ドロップ入力の拡張子・サイズ・Base64 を検証する
    - 技術選定: ブラウザからの入力を直接ファイルとして扱わず、上限を設けて安全にする
    - 呼出先: `ALLOWED_STRUCTURE_EXTENSIONS`（定数）、`MAX_DROPPED_FILE_BYTES`（定数）
    - 呼出元: `gui.parts.StructureFileInput._on_file_dropped`
    - 関連テスト: `tests/test_colab_widgets.py`

  - `build_drop_zone_html(callback_name: str, uid: str | None = None, extensions = ALLOWED_STRUCTURE_EXTENSIONS, max_bytes: int = MAX_DROPPED_FILE_BYTES) -> str`
    - 引数: 登録済みコールバック名、DOM 識別子、許可拡張子、最大サイズ
    - 戻り値: JavaScript を含むドロップ領域 HTML
    - 目的: ドロップとクリック選択の両方を受け付ける Colab UI を作る
    - 呼出先: `ALLOWED_STRUCTURE_EXTENSIONS`（定数）、`MAX_DROPPED_FILE_BYTES`（定数）、`check_safe_id`
    - 呼出元: `gui.parts.StructureFileInput.__init__`
    - 関連テスト: `tests/test_colab_widgets.py`

- `energy_plot.py`

  クリックできるエネルギー収束グラフ（SVG）と、その目盛りの計算。外部 JavaScript ライブラリに頼らず、素の SVG と Colab の `google.colab.kernel.invokeFunction` だけで点のクリックを Python 側へ伝える。

  - `_nice_step(raw_step: float) -> float`
    - 引数: 目盛りの刻み幅の候補（正の数）
    - 戻り値: 候補以上で最小の、1・2・5 × 10ⁿ の刻み幅
    - 目的: SVG 軸の目盛りを、きりの良い間隔にする内部補助関数
    - 呼出先: なし
    - 呼出元: `nice_ticks`
    - 関連テスト: なし

  - `nice_ticks(vmin: float, vmax: float, target: int = 5, integer_only: bool = False) -> tuple[list[float], float]`
    - 引数: 値域、目標目盛り数、整数目盛り限定フラグ
    - 戻り値: 目盛り値と刻み
    - 目的: SVG グラフの読みやすい軸目盛りを作る
    - 呼出先: `_nice_step`
    - 呼出元: `build_energy_plot_html`
    - 関連テスト: `tests/test_energy_plot.py`

  - `_format_tick(value: float, step: float) -> str`
    - 引数: 目盛り値、刻み幅
    - 戻り値: 整形済みの文字列（刻み幅に応じた小数点以下の桁数。「-0」は避ける）
    - 目的: SVG 軸の目盛りの表示を安定させる内部補助関数
    - 呼出先: なし
    - 呼出元: `build_energy_plot_html`
    - 関連テスト: なし

  - `build_energy_plot_html(energies_hartree, selected_index: int | None = None, callback_name: str | None = None, uid: str | None = None, width: int = 640, height: int = 360) -> str`
    - 引数: エネルギー履歴、選択点、任意のクリックコールバック、DOM 識別子、描画サイズ
    - 戻り値: SVG と任意のクリック JavaScript を含む HTML
    - 目的: 点選択で対応構造を示すエネルギー収束グラフを描く
    - 技術選定: Colab で FigureWidget が空表示になる事例を避け、素の SVG を採用する
    - 呼出先: `common_backend.energy.relative_energies_kcal`、`gui.colab_widgets.check_safe_id`、`nice_ticks`、`_format_tick`
    - 呼出元: `gui.parts.EnergyStructureViewer._draw_energy_plot`
    - 関連テスト: `tests/test_energy_plot.py`

- `inputs.py`

  ipywidgets 本体に依存しない、GUI の「入力」まわりの関数。アップロードされたファイルの取り出し、構造の読込みと検証、電荷の表示と読取り。

  - `extract_uploaded_file(upload_widget, dropped_file: dict | None = None) -> tuple[bytes, str]`
    - 引数: FileUpload 相当の値、任意のドロップ済みファイル
    - 戻り値: 内容とファイル名
    - 目的: ipywidgets 7/8 の異なる値形式を吸収し、ドロップ入力を優先する
    - 呼出先: `common_backend.io_reader.StructureError`
    - 呼出元: `gui.parts.StructureFileInput.read`
    - 関連テスト: `tests/test_gui_input.py`

  - `read_uploaded_structure(content: bytes, filename: str) -> Structure`
    - 引数: 構造ファイルの中身、ファイル名
    - 戻り値: 読み込んだ構造
    - 目的: 拡張子つきの一時ファイルへ書き出して読み込み、一時ファイルを削除する。原子間距離や電荷・多重度の検証はしない（受け取った構造の自動表示に使う）
    - 呼出先: `common_backend.io_reader.read_structure`
    - 呼出元: `gui.builder_screen.BuilderPanel._on_file_received`、`load_uploaded_structure`、`gui.parts.StructureFileInput._update_preview`
    - 関連テスト: `tests/test_gui_input.py`

  - `describe_structure(structure: Structure, filename: str) -> str`
    - 引数: 構造、ファイル名
    - 戻り値: 「ファイル: …  原子数: …  組成: …」の 1 行
    - 目的: 計算前のログと、受け取った構造の表示で、同じ概要文を使う
    - 呼出先: なし
    - 呼出元: `load_uploaded_structure`、`gui.parts.StructureFileInput._update_preview`
    - 関連テスト: `tests/test_gui_input.py`

  - `load_uploaded_structure(content: bytes, filename: str, charge: int, multiplicity: int, min_distance: float, log = print) -> Structure`
    - 引数: 構造ファイルの中身、ファイル名、電荷、スピン多重度、原子間距離の下限[Å]、ログ出力関数
    - 戻り値: 検証済みの共通構造
    - 目的: 構造の読込み（`read_uploaded_structure`）、概要のログ出力（`describe_structure`）、原子間距離の検証、電荷・多重度の検証を、PySCF 版・UMA 版で同じ手順にする。エンジンごとに異なる確認（遷移金属の判定など）は呼出元で行う
    - 呼出先: `read_uploaded_structure`、`describe_structure`、`common_backend.io_reader.validate_structure`、`common_backend.io_reader.validate_charge_and_multiplicity`
    - 呼出元: `gui.calculation_screen.CalculationScreen._run`
    - 関連テスト: `tests/test_gui_input.py`

  - `ChargeInputError(ValueError)`
    - 目的: GUI の電荷文字列が整数として読めないことを示す例外。メッセージはそのまま画面に表示できる
    - 呼出先: なし
    - 呼出元: `parse_charge`、`gui.parts.ChargeInput._on_text_changed`（例外の捕捉）
    - 関連テスト: `tests/test_gui_input.py`

  - `format_charge(value: int) -> str`
    - 引数: 電荷の整数
    - 戻り値: 表示用の符号つき文字列（正の値だけ `+1` の形。0 は `0`、負の値は `-1`）
    - 目的: 電荷の入力欄の表示を `+1` の形にそろえる
    - 呼出先: なし
    - 呼出元: `gui.parts.ChargeInput.__init__`、`gui.parts.ChargeInput._on_text_changed`、`gui.parts.ChargeInput._step`、`gui.parts.ChargeInput.set_value`
    - 関連テスト: `tests/test_gui_input.py`

  - `parse_charge(text: str) -> int`
    - 引数: 利用者が入力した文字列
    - 戻り値: 読み取った電荷の整数
    - 目的: `+1`、全角数字、Unicode の符号、符号と数字の間の空白を含む電荷入力を安全に読み取る。整数として読み取れないときは `ChargeInputError` を送出する
    - 呼出先: `ChargeInputError`
    - 呼出元: `gui.parts.ChargeInput._on_text_changed`
    - 関連テスト: `tests/test_gui_input.py`

- `outputs.py`

  ipywidgets 本体に依存しない、GUI の「出力」（ダウンロード）まわりの関数。ファイル名の整形と既定名、最終構造・トラジェクトリと一点計算の構造のダウンロード項目。

  - `sanitize_filename_stem(raw: str) -> str`
    - 引数: 任意のファイル名幹
    - 戻り値: 禁止文字を除いた名前、空なら `result`
    - 目的: ダウンロード名を安全にする
    - 呼出先: なし
    - 呼出元: `gui.builder_screen.BuilderPanel._file_stem`、`gui.parts.DownloadPanel.show`
    - 関連テスト: `tests/test_gui_output.py`

  - `default_download_stem(input_filename: str) -> str`
    - 引数: 入力ファイル名
    - 戻り値: `<入力名>_result` 形式の既定名
    - 目的: 出力ファイル群の名前を入力に対応付ける。PySCF 版・UMA 版の両方で同じ既定名（`<入力名>_result`）を使う
    - 呼出先: なし
    - 呼出元: `gui.calculation_screen.CalculationScreen._show_results`
    - 関連テスト: `tests/test_gui_output.py`

  - `xyz_download_items(final_xyz_path: str, trajectory_path: str) -> list[tuple[str, str, str, str]]`
    - 引数: 最終構造・トラジェクトリのパス
    - 戻り値: `DownloadPanel.show` に渡す項目（説明、パス、ダウンロード名の末尾、ボタン名）2 件
    - 目的: 両 GUI で共通の 2 つのダウンロード項目を 1 か所で定義する。エンジンごとの項目（molden・計算ログ）は呼出元が足す
    - 呼出先: なし
    - 呼出元: `gui.purpose_views.OptimizationView.download_items`
    - 関連テスト: `tests/test_gui_output.py`

  - `single_point_download_items(xyz_path: str) -> list[tuple[str, str, str, str]]`
    - 引数: 一点計算の構造ファイルのパス
    - 戻り値: `DownloadPanel.show` に渡す項目 1 件
    - 目的: エネルギー一点計算の構造のダウンロード項目を定義する
    - 呼出先: なし
    - 呼出元: `gui.purpose_views.SinglePointView.download_items`
    - 関連テスト: `tests/test_gui_output.py`

- `parts.py`

  PySCF 版と UMA 版で共有する ipywidgets の複合部品。

  - `dropdown_from_list(items: list[dict], description: str, width: str = "420px") -> ipywidgets.Dropdown`
    - 引数: `label`/`key` を持つ設定項目、表示名、幅
    - 戻り値: ドロップダウン
    - 目的: YAML の選択肢を画面へ変換する
    - 呼出先: なし
    - 呼出元: `gui.calculation_screen.CalculationScreen._build_input_box`、`gui.pyscf_screen.PyscfScreen.create_engine_widgets`、`gui.uma_screen.UmaScreen.create_engine_widgets`
    - 関連テスト: `tests/test_gui_parts.py`

  - `ChargeInput(value: int = 0, description: str = "電荷")`
    - 引数: 初期電荷、表示名
    - 戻り値: `controls`（入力欄と −1/+1 ボタンの HBox）、`message`（エラー表示欄）、`value`（現在の電荷の整数）を公開する部品
    - 目的: 電荷を `+1` の形で表示するテキスト入力欄を PySCF 版・UMA 版で共通にする。Enter／欄外クリックで値を整え、読み取れない入力は直前の値へ戻してメッセージを出す
    - 技術選定: 数値ウィジェット（IntText）では正の値に `+` を付けて表示できないため、Text と関数（`gui.inputs.format_charge`, `parse_charge`）を組み合わせる
    - 呼出先: `gui.inputs.format_charge`、`ChargeInput._on_text_changed`（コールバックとして登録）、`ChargeInput._step`
    - 呼出元: `gui.builder_screen.BuilderPanel.__init__`、`gui.calculation_screen.CalculationScreen._build_input_box`
    - 関連テスト: `tests/test_builder_screen.py`、`tests/test_gui_parts.py`
    - `value`（プロパティ）
      - 戻り値: 現在の電荷（整数）
      - 目的: 入力欄で読み取れた最後の値を返す。読み取れない入力があっても、直前の有効な値のままになる
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: `tests/test_gui_parts.py`
    - `set_value(value)`
      - 引数: 電荷
      - 戻り値: なし
      - 目的: 電荷をプログラムから指定する
      - 呼出先: `gui.inputs.format_charge`
      - 呼出元: なし
      - 関連テスト: `tests/test_gui_parts.py`
    - `_on_text_changed(change: dict) -> None`
      - 引数: ipywidgets の値変更通知
      - 戻り値: なし
      - 目的: 入力文字列を `parse_charge` で読み取り、読み取れたら「+1」の形に整え、読み取れなければ直前の値に戻してメッセージを出す内部イベント処理
      - 呼出先: `gui.inputs.parse_charge`、`gui.inputs.ChargeInputError`（例外の捕捉）、`gui.inputs.format_charge`
      - 呼出元: `ChargeInput.__init__`（コールバックとして登録）
      - 関連テスト: なし
    - `_step(delta: int) -> None`
      - 引数: 増減量（−1／+1 ボタンから ±1）
      - 戻り値: なし
      - 目的: −1／+1 ボタンの処理。値を増減して、入力欄を「+1」の形で更新する内部イベント処理
      - 呼出先: `gui.inputs.format_charge`
      - 呼出元: `ChargeInput.__init__`
      - 関連テスト: なし

  - `MultiplicityInput(value: int = 1, description: str = "スピン多重度")`
    - 引数: 初期スピン多重度、表示名
    - 戻り値: `widget`（整数の入力欄 IntText）と `value`（現在の多重度の整数）を公開する部品
    - 目的: 電荷の入力欄と同じ幅・説明欄の幅にそろえ、PySCF 版・UMA 版で同じ見た目にする。値の範囲や電子数との整合は、この部品ではなく計算前の検証（`gui.inputs.load_uploaded_structure`）で確認する
    - 呼出先: なし
    - 呼出元: `gui.builder_screen.BuilderPanel.__init__`、`gui.calculation_screen.CalculationScreen._build_input_box`
    - 関連テスト: `tests/test_builder_screen.py`、`tests/test_gui_parts.py`
    - `set_value(value)`
      - 引数: 多重度
      - 戻り値: なし
      - 目的: 入力欄の値を整数で書き換える
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: `tests/test_gui_parts.py`

    - `value`（プロパティ）
      - 戻り値: 現在のスピン多重度（整数）
      - 目的: 入力欄（`IntText`）の値を整数で返す
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: `tests/test_gui_parts.py`

  - `StructureFileInput(callback_prefix: str = "qchem_drop", show_preview: bool = True, on_received=None, structure_renderer=None)`
    - 引数: Colab コールバック名接頭辞、受け取った構造を表示するか、利用者がファイルを選ぶたびに呼ぶ関数 `on_received(中身, ファイル名)`、3D表示を作る関数 `structure_renderer(構造)`(省略時は ball and stick)
    - 戻り値: `widgets` 属性に、Colab ではドロップ領域・状態表示・説明・構造の表示欄を、それ以外ではファイル選択ボタン（`upload`）・説明・構造の表示欄を並べる入力部品
    - 目的: ドラッグ＆ドロップ（枠をクリックしても選べる）と通常のファイル選択を統一する
    - 技術選定: Colab では `gui.colab_widgets`、それ以外では標準 FileUpload をフォールバックにする。Colab では、枠をクリックしても選べるため、枠の下のファイル選択ボタンは置かない
    - 呼出先: `gui.colab_widgets.register_callback`、`StructureFileInput._on_file_dropped`（コールバックとして登録）、`gui.colab_widgets.build_drop_zone_html`、`StructureFileInput._on_upload_changed`（コールバックとして登録）
    - 呼出元: `gui.builder_screen.BuilderPanel.__init__`、`gui.calculation_screen.CalculationScreen._build_input_box`
    - 関連テスト: `tests/test_gui_parts.py`
    - `set_file(content, filename)`
      - 引数: ファイルの中身、ファイル名
      - 戻り値: なし
      - 目的: プログラムから入力ファイルを指定する(`on_received` は呼ばない)
      - 呼出先: `StructureFileInput._update_preview`
      - 呼出元: なし
      - 関連テスト: `tests/test_gui_parts.py`
    - `_notify_received()`
      - 引数: なし
      - 戻り値: なし
      - 目的: 利用者がファイルを選んだ後に、表示と `on_received` の呼び出しを行う
      - 呼出先: `StructureFileInput._update_preview`、`StructureFileInput.read`
      - 呼出元: `StructureFileInput._on_file_dropped`、`StructureFileInput._on_upload_changed`
      - 関連テスト: なし
    - `_on_file_dropped(payload: dict) -> None`
      - 引数: Colab の JavaScript から渡されるペイロード（ファイル名と Base64 本文）
      - 戻り値: なし（Colab のコールバックとして、受取結果を返す）
      - 目的: ドロップされたファイルを検証して最新の入力として記録し、`_notify_received` を呼ぶ。検証に失敗したときは、理由を表示して、記録を無効にする
      - 呼出先: `gui.colab_widgets.parse_dropped_payload`、`StructureFileInput._clear_preview`、`StructureFileInput._notify_received`
      - 呼出元: `StructureFileInput.__init__`（コールバックとして登録）
      - 関連テスト: `tests/test_gui_parts.py`
    - `_on_upload_changed(change: dict) -> None`
      - 引数: ipywidgets の値変更通知
      - 戻り値: なし
      - 目的: ボタンで選び直されたファイルを最新の入力とし、前のドロップ入力を無効にして、入力方法間の優先順位（最後に受け取ったものを使う）を保つ。構造の表示も更新する
      - 呼出先: `StructureFileInput._notify_received`、`StructureFileInput._clear_preview`
      - 呼出元: `StructureFileInput.__init__`（コールバックとして登録）
      - 関連テスト: なし
    - `_clear_preview() -> None`
      - 引数: なし
      - 戻り値: なし
      - 目的: `preview_output` の表示を消す（ファイルの受取りに失敗したとき、ボタンの選択が空になったとき）
      - 呼出先: なし
      - 呼出元: `StructureFileInput._on_file_dropped`、`StructureFileInput._on_upload_changed`
      - 関連テスト: なし
    - `_update_preview() -> None`
      - 引数: なし
      - 戻り値: なし
      - 目的: 受け取った構造ファイルを（計算前の検証はせずに）読み込み、概要（原子数・組成）と 3D 表示を `preview_output`（`widgets` の最後）に出す。読み込めないときは理由を表示し、ファイルの受取り自体は妨げない
      - 呼出先: `StructureFileInput.read`、`gui.inputs.read_uploaded_structure`、`gui.inputs.describe_structure`、`gui.plot_common.render_single_structure`、`common_backend.io_reader.StructureError`（例外の捕捉）
      - 呼出元: `StructureFileInput._notify_received`、`StructureFileInput.set_file`
      - 関連テスト: なし
    - `read() -> tuple[bytes, str]`
      - 引数: なし
      - 戻り値: 最後に選択された構造ファイルの内容と名前
      - 目的: 計算パイプラインに入力を渡す
      - 呼出先: `gui.inputs.extract_uploaded_file`
      - 呼出元: `StructureFileInput._notify_received`、`StructureFileInput._update_preview`
      - 関連テスト: `tests/test_gui_parts.py`

  - `default_step_label(step_index: int, relative_energy_kcal: float, result) -> str`
    - 引数: ステップ番号、相対エネルギー、最適化結果
    - 戻り値: 構造表示の説明文
    - 目的: 共通の標準ラベルを作る
    - 呼出先: なし
    - 呼出元: `EnergyStructureViewer.__init__`（コールバックとして登録）
    - 関連テスト: なし

  - `EnergyStructureViewer(callback_prefix: str = "qchem_plot", step_label = None, structure_renderer = None)`
    - 引数: Colab コールバック接頭辞、任意の構造表示ラベル生成関数、任意の構造表示を作る関数（元素記号、Å 座標から view を作る）
    - 戻り値: `widget` 属性でグラフ、スライダー、3D 表示を公開する部品
    - 目的: エネルギー点、スライダー、対応構造を同期する。配置は、左に構造（幅 510px）、右にグラフ（480×400）とスライダーで、画面の幅が足りないときは上下に折り返す。構造表示は `structure_renderer` で作る（画面は、原子を選択でき、結合長・結合角・二面角を表示する `gui.builder_screen.StructurePreview.render` を渡す。省略すると、原子を選択できない `plot_common.render_single_structure`）。表示する構造を切り替えると、表示が作り直されるため、原子の選択も解除される
    - 技術選定: SVG のクリック連携とスライダーの双方を提供し、通信失敗時も構造選択を可能にする。原子の選択と数値の表示は、渡された表示が行う（`gui/parts.py` は `builder_backend` を呼び出せないため、結合の推定を含む表示は、呼び出し側から渡す）。
    - 呼出先: `default_step_label`（コールバックとして登録）、`EnergyStructureViewer._on_slider_changed`（コールバックとして登録）、`gui.colab_widgets.register_callback`、`EnergyStructureViewer._on_plot_clicked`（コールバックとして登録）
    - 呼出元: `gui.purpose_views.OptimizationView.__init__`
    - 関連テスト: `tests/test_gui_parts.py`
    - `show(result) -> None`
      - 引数: `energies` と `coords_history` を持つ最適化結果
      - 戻り値: なし
      - 目的: 対応するエネルギー・座標だけを UI に反映する
      - 呼出先: `EnergyStructureViewer._draw_energy_plot`、`EnergyStructureViewer._show_structure_at_step`
      - 呼出元: なし
      - 関連テスト: `tests/test_gui_parts.py`
    - `reset() -> None`
      - 引数: なし
      - 戻り値: なし
      - 目的: 前回の結果（グラフ・構造・スライダー・保持している結果）を消す。新しい計算を始めるときに呼ぶ
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: `tests/test_gui_parts.py`
    - `_show_structure_at_step(step_index: int) -> None`
      - 引数: 表示するステップの番号
      - 戻り値: なし
      - 目的: そのステップの構造を、見出し（相対エネルギーなど）つきで 3D 表示する内部処理。表示は、`structure_renderer`（省略時は `plot_common.render_single_structure`）で作る
      - 呼出先: `gui.plot_common.render_single_structure`（コールバックとして登録）、`common_backend.energy.HARTREE_TO_KCAL_MOL`（定数）
      - 呼出元: `EnergyStructureViewer._on_plot_clicked`、`EnergyStructureViewer._on_slider_changed`、`EnergyStructureViewer.show`
      - 関連テスト: なし
    - `_draw_energy_plot(selected_index: int) -> None`
      - 引数: 赤い菱形で強調するステップの番号
      - 戻り値: なし
      - 目的: エネルギー収束グラフ（クリックできる SVG）を描き直す内部処理。描画に失敗しても、スライダーで構造を切り替えられるよう、メッセージだけを出す
      - 呼出先: `gui.energy_plot.build_energy_plot_html`
      - 呼出元: `EnergyStructureViewer._on_slider_changed`、`EnergyStructureViewer.show`
      - 関連テスト: なし
    - `_on_slider_changed(change: dict) -> None`
      - 引数: ipywidgets の値変更通知
      - 戻り値: なし
      - 目的: スライダーの変更に合わせて、構造とグラフを同期する内部イベント処理。点のクリックが原因の変更では、JavaScript 側がすでに赤い菱形を動かしているため、グラフは描き直さない
      - 呼出先: `EnergyStructureViewer._show_structure_at_step`、`EnergyStructureViewer._draw_energy_plot`
      - 呼出元: `EnergyStructureViewer.__init__`（コールバックとして登録）
      - 関連テスト: なし
    - `_on_plot_clicked(index: int) -> None`
      - 引数: クリックされた点の番号（Colab の JavaScript から渡される）
      - 戻り値: なし（Colab のコールバックとして、結果を返す）
      - 目的: グラフ上の点のクリックを受けて、スライダーを動かし、その構造を表示する内部イベント処理。失敗したときは、スライダーを使うよう案内するメッセージを出す
      - 呼出先: `EnergyStructureViewer._show_structure_at_step`
      - 呼出元: `EnergyStructureViewer.__init__`（コールバックとして登録）
      - 関連テスト: なし

  - `VibrationViewer()`
    - 引数: なし
    - 戻り値: `widget` 属性でモード選択と表示ボタンを公開する部品
    - 目的: 振動数解析結果に基づく振動アニメーションを表示する
    - 呼出先: `VibrationViewer._on_button_clicked`（コールバックとして登録）
    - 呼出元: `gui.purpose_views.OptimizationView.__init__`
    - 関連テスト: `tests/test_gui_parts.py`
    - `reset() -> None`
      - 引数: なし
      - 戻り値: なし
      - 目的: 前回の振動アニメーションの表示を消す。`setup(None, None, None)` と同じ
      - 呼出先: `VibrationViewer.setup`
      - 呼出元: なし
      - 関連テスト: `tests/test_gui_parts.py`
    - `setup(freq_result, symbols, coords) -> None`
      - 引数: 振動数結果、元素記号、最終座標
      - 戻り値: なし
      - 目的: 計算の有無とモードに応じて操作部を有効化する
      - 呼出先: なし
      - 呼出元: `VibrationViewer.reset`
      - 関連テスト: `tests/test_gui_parts.py`
    - `_on_button_clicked(_) -> None`
      - 引数: ボタンのクリック通知
      - 戻り値: なし
      - 目的: 選択されたモードの振動アニメーションを 3D ビューへ描画する内部イベント処理
      - 呼出先: `gui.plot_common.render_vibration`
      - 呼出元: `VibrationViewer.__init__`（コールバックとして登録）
      - 関連テスト: なし

  - `DownloadPanel(tmp_prefix: str = "qchem_dl_", description_width: str = "280px")`
    - 引数: 一時保存先接頭辞、説明欄の幅
    - 戻り値: `widget` 属性でダウンロード欄を公開する部品
    - 目的: Colab では任意名でダウンロードし、ローカルでは出力パスを表示する
    - 呼出先: なし
    - 呼出元: `gui.calculation_screen.CalculationScreen.build`
    - 関連テスト: `tests/test_gui_parts.py`
    - `reset() -> None`
      - 引数: なし
      - 戻り値: なし
      - 目的: 前回のダウンロードボタンを消す。新しい計算を始めるときに呼ぶ
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: `tests/test_gui_parts.py`
    - `show(items, default_stem: str = "") -> None`
      - 引数: （説明、ファイルのパス、ダウンロード名の末尾、ボタンの表示名）の一覧、ファイル名の既定の幹
      - 戻り値: なし
      - 目的: 現在の計算結果に対応するダウンロードの画面を作り直す。各ボタンに、Colab の `files.download` の呼出しを束縛し、すべての出力に同じ安全なファイル名の規則を適用する
      - 呼出先: `gui.outputs.sanitize_filename_stem`
      - 呼出元: なし
      - 関連テスト: `tests/test_gui_parts.py`

- `plot_common.py`

  py3Dmol による、計算エンジン非依存の可視化部品（構造・振動アニメーション・原子電荷の色分け）と、原子電荷の HTML の表。引数は、PySCF の Mole などではなく、元素記号・座標・電荷のプレーンな値に限る。エネルギー収束グラフは `gui.energy_plot.build_energy_plot_html` が自前の SVG で描く。原子電荷の関数は、PySCF の Mole などに依存しない。原子を選択できる構造表示は、このモジュールではなく `gui.builder_screen.StructurePreview`（`builder_editor.js` の表示専用モード）が作る。

  - `BASE_STYLE`
    - 目的: 標準の構造表示の形式（py3Dmol の指定）
    - 呼出先: なし
    - 呼出元: `gui.builder_view._view`（定数）、`base_sphere_radius`（定数）、`render_single_structure`（定数）
    - 関連テスト: なし

  - `SELECTED_STYLE`
    - 目的: 選択した原子の表示形式
    - 呼出先: なし
    - 呼出元: `gui.builder_view._view`（定数）
    - 関連テスト: なし

  - `base_sphere_radius(symbol)`
    - 引数: 元素記号
    - 戻り値: 球の半径[Å]
    - 目的: 標準の表示の球の大きさを返す(構造ビルダーの当たり判定に使う)
    - 呼出先: `BASE_STYLE`（定数）
    - 呼出元: `gui.builder_view.build_state`
    - 関連テスト: なし

  - `render_single_structure(symbols, coords, width: int = 500, height: int = 400) -> py3Dmol.view`
    - 引数: 元素記号、Å 座標、表示サイズ
    - 戻り値: 1 構造の 3D ビュー
    - 目的: 1 構造を、原子を選択できない簡易な表示（ball and stick）で作る。原子を選択でき、結合長・結合角・二面角を表示する構造表示は、`gui.builder_screen.StructurePreview` が作る
    - 呼出先: `BASE_STYLE`（定数）
    - 呼出元: `gui.builder_screen.BuilderPanel._render`、`gui.parts.EnergyStructureViewer._show_structure_at_step`（コールバックとして登録）、`gui.parts.StructureFileInput._update_preview`
    - 関連テスト: `tests/test_gui_parts.py`、`tests/test_plot_common.py`

  - `render_vibration(symbols, final_coords, frequencies_cm1, normal_modes, mode_index: int = 0, amplitude: float = 0.6, n_frames: int = 20, width: int = 500, height: int = 400) -> tuple[py3Dmol.view, str]`
    - 引数: 最終構造、振動数、正規モード、表示モード、振幅、フレーム数、サイズ
    - 戻り値: 3D ビューと説明文
    - 目的: 選択モードの変位をループ表示する
    - 呼出先: `common_backend.writer_xyz.multiframe_xyz_string`
    - 呼出元: `gui.parts.VibrationViewer._on_button_clicked`
    - 関連テスト: `tests/test_gui_parts.py`、`tests/test_plot_common.py`

  - `atomic_charges_table_html(charges) -> str`
    - 引数: 原子電荷 [(元素記号, 電荷), ...]（原子と同じ順）
    - 戻り値: 原子番号・元素・Mulliken 電荷を並べた HTML の表
    - 目的: 原子電荷を、符号つきの数値の表で示す
    - 呼出先: なし
    - 呼出元: `gui.pyscf_screen.OrbitalChargeViewer._on_charge_button_clicked`
    - 関連テスト: `tests/test_plot_common.py`、`tests/test_visualizer.py`

  - `add_atom_charge_labels(view, coords, charges, font_size: int = 12) -> view`
    - 引数: py3Dmol のビュー、Å 単位の座標のリスト、原子電荷 [(元素記号, 電荷), ...]、フォントの大きさ
    - 戻り値: ラベルを追加したビュー
    - 目的: 各原子の位置に、電荷の数値ラベルを描く。正電荷は青系、負電荷は赤系の背景にする
    - 技術選定: PySCF の Mole ではなく、座標と電荷だけを受け取るため、電荷を出すエンジンから独立している
    - 呼出先: なし
    - 呼出元: `render_charges`
    - 関連テスト: `tests/test_plot_common.py`、`tests/test_visualizer.py`

  - `_charge_gradient_color(charge: float, max_abs_charge: float) -> str`
    - 引数: 電荷、その分子の最大絶対電荷
    - 戻り値: 色（`#rrggbb`）
    - 目的: 電荷を、青（正）・緑（中性付近）・赤（負）のグラデーション色にする内部補助関数。最大絶対電荷を基準に −1〜+1 に正規化して、緑から青または赤へ線形補間する
    - 呼出先: なし
    - 呼出元: `add_atom_charge_spheres`
    - 関連テスト: `tests/test_plot_common.py`、`tests/test_visualizer.py`

  - `add_atom_charge_spheres(view, coords, charges, opacity: float = 0.85, size_variation: float = 0.2) -> view`
    - 引数: py3Dmol のビュー、Å 単位の座標のリスト、原子電荷 [(元素記号, 電荷), ...]、不透明度、大きさの変化の幅
    - 戻り値: 球を追加したビュー
    - 目的: 原子ごとに、電荷に応じた色の半透明の球を重ねる。球の大きさは、元素ごとのファンデルワールス半径を基準にし、電荷の絶対値が大きいほど、わずかに大きくする
    - 技術選定: 電子密度そのものは符号を持たないため、符号を持つ量として Mulliken 電荷を使う。静電ポテンシャルで表面を塗り分ける方法（ESP マッピング）は、3Dmol.js 側の API を実機で検証できていないため、確実に動くこの球の表示にしている
    - 呼出先: `_charge_gradient_color`
    - 呼出元: `render_charges`
    - 関連テスト: `tests/test_plot_common.py`、`tests/test_visualizer.py`

  - `render_charges(symbols, coords, charges, show_labels: bool = True, width: int = 500, height: int = 400) -> py3Dmol.view`
    - 引数: 元素記号のリスト、Å 単位の座標のリスト、原子電荷 [(元素記号, 電荷), ...]、ラベルの表示の有無、表示の大きさ
    - 戻り値: 電荷を色分けした 3D ビュー
    - 目的: 構造（ball and stick）の上に、電荷に応じた色の球と、（任意で）数値ラベルを重ねて表示する。原子数が多いと、ラベルが重なって見づらいため、ラベルは非表示にできる
    - 呼出先: `add_atom_charge_spheres`、`add_atom_charge_labels`
    - 呼出元: `gui.pyscf_screen.OrbitalChargeViewer._render_charges`
    - 関連テスト: `tests/test_plot_common.py`、`tests/test_pyscf_screen.py`、`tests/test_visualizer.py`

- `purpose_views.py`

  「計算目的」ごとの、結果の表示（③の欄の一部）と、構造のダウンロード項目。PySCF 版・UMA 版で共通で、計算エンジンのパッケージは import しない。

  - `OptimizationView(callback_prefix, step_label=None, structure_renderer=None)`
    - 引数: エネルギーグラフのコールバック名の接頭辞、構造表示の見出しを作る関数、構造表示を作る関数
    - 戻り値: `widget`・`energy_viewer`・`vib_viewer` を持つ表示
    - 目的: 構造最適化のエネルギー収束グラフと振動アニメーションを表示する
    - 呼出先: `gui.parts.EnergyStructureViewer`、`gui.parts.VibrationViewer`
    - 呼出元: `create_views`
    - 関連テスト: なし

    - `reset()`
      - 引数: なし
      - 戻り値: なし
      - 目的: グラフと振動アニメーションの表示を消す
      - 呼出先: なし
      - 呼出元: `gui.calculation_screen.CalculationScreen.reset_results`
      - 関連テスト: なし

    - `show(result)`
      - 引数: 構造最適化の計算結果
      - 戻り値: なし
      - 目的: グラフと振動の操作部を表示する
      - 呼出先: なし
      - 呼出元: `gui.calculation_screen.CalculationScreen._show_results`
      - 関連テスト: なし

    - `download_items(result)`
      - 引数: 構造最適化の計算結果
      - 戻り値: 最終構造とトラジェクトリのダウンロード項目
      - 目的: 構造のダウンロード項目を返す
      - 呼出先: `gui.outputs.xyz_download_items`
      - 呼出元: `gui.calculation_screen.CalculationScreen._show_results`
      - 関連テスト: なし

  - `SinglePointView()`
    - 引数: なし
    - 戻り値: `widget`（HTML）を持つ表示
    - 目的: エネルギー一点計算の全エネルギーを表示する
    - 呼出先: なし
    - 呼出元: `create_views`
    - 関連テスト: なし

    - `reset()`
      - 引数: なし
      - 戻り値: なし
      - 目的: 表示を消す
      - 呼出先: なし
      - 呼出元: `gui.calculation_screen.CalculationScreen.reset_results`
      - 関連テスト: なし

    - `show(result)`
      - 引数: `sp_result` を持つ計算結果
      - 戻り値: なし
      - 目的: 全エネルギーを Hartree と eV で表示する
      - 呼出先: `common_backend.energy.HARTREE_TO_EV`（定数）
      - 呼出元: `gui.calculation_screen.CalculationScreen._show_results`
      - 関連テスト: なし

    - `download_items(result)`
      - 引数: `xyz_path` を持つ計算結果
      - 戻り値: 構造のダウンロード項目
      - 目的: 構造のダウンロード項目を返す
      - 呼出先: `gui.outputs.single_point_download_items`
      - 呼出元: `gui.calculation_screen.CalculationScreen._show_results`
      - 関連テスト: なし

  - `create_views(callback_prefix, step_label=None, structure_renderer=None) -> dict`
    - 引数: `OptimizationView` に渡す値
    - 戻り値: 計算目的の `key` → 表示の辞書
    - 目的: 画面が持つ表示を 1 か所で定義する
    - 呼出先: `OptimizationView`、`SinglePointView`
    - 呼出元: `gui.calculation_screen.CalculationScreen._build_result_box`
    - 関連テスト: `tests/test_purpose_views.py`

- `pyscf_screen.py`

  PySCF 版の画面。`gui.calculation_screen.CalculationScreen` の子クラスで、計算手法・基底関数の選択、分子軌道・原子電荷の表示、PySCF の呼び出し、表示する文面を持つ。計算目的ごとの計算の流れは `pyscf_backend/pipeline.py` に委譲する。構造最適化が未収束の場合は、完了の表示の代わりに警告を表示する（結果の表示とダウンロードは行う）。

  - `OrbitalChargeViewer()`
    - 引数: なし
    - 戻り値: `widgets` を公開する部品
    - 目的: 分子軌道と Mulliken 電荷の表示欄
    - 呼出先: `OrbitalChargeViewer._on_mo_button_clicked`（コールバックとして登録）、`OrbitalChargeViewer._on_charge_button_clicked`（コールバックとして登録）、`OrbitalChargeViewer._on_labels_toggled`（コールバックとして登録）
    - 呼出元: `PyscfScreen.create_result_widgets`
    - 関連テスト: なし

    - `reset()`
      - 引数: なし
      - 戻り値: なし
      - 目的: 表示を消して操作を無効にする
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: なし

    - `show(result)`
      - 引数: PySCF 版の計算結果
      - 戻り値: なし
      - 目的: 分子軌道の一覧を作り、操作を有効にする。開殻分子では α スピンの軌道と注記を表示する
      - 呼出先: `pyscf_backend.analysis_pyscf.orbital_choices`
      - 呼出元: なし
      - 関連テスト: なし

    - `_on_mo_button_clicked(_)`
      - 引数: ボタン（使わない）
      - 戻り値: なし
      - 目的: 選んだ分子軌道を表示する
      - 呼出先: `pyscf_backend.visualizer_pyscf.render_orbital`
      - 呼出元: `OrbitalChargeViewer.__init__`（コールバックとして登録）
      - 関連テスト: なし

    - `_on_charge_button_clicked(_)`
      - 引数: ボタン（使わない）
      - 戻り値: なし
      - 目的: 電荷を計算して表と図を表示する
      - 呼出先: `pyscf_backend.analysis_pyscf.compute_mulliken_charges`、`gui.plot_common.atomic_charges_table_html`、`OrbitalChargeViewer._render_charges`
      - 呼出元: `OrbitalChargeViewer.__init__`（コールバックとして登録）
      - 関連テスト: なし

    - `_on_labels_toggled(change)`
      - 引数: チェックボックスの変更
      - 戻り値: なし
      - 目的: ラベルの表示を切り替えて図を作り直す
      - 呼出先: `OrbitalChargeViewer._render_charges`
      - 呼出元: `OrbitalChargeViewer.__init__`（コールバックとして登録）
      - 関連テスト: なし

    - `_render_charges()`
      - 引数: なし
      - 戻り値: なし
      - 目的: 原子電荷の図を表示する
      - 呼出先: `gui.plot_common.render_charges`
      - 呼出元: `OrbitalChargeViewer._on_charge_button_clicked`、`OrbitalChargeViewer._on_labels_toggled`
      - 関連テスト: なし

  - `PyscfScreen(defaults: dict, purposes: list, functionals: list, basis_items: list)`
    - 引数: 設定と選択肢
    - 戻り値: PySCF 版の画面
    - 目的: 共通の画面に PySCF 固有の部分を定める
    - 呼出先: なし
    - 呼出元: `build_app`
    - 関連テスト: なし

    - `title_html()`
      - 引数: なし
      - 戻り値: 見出しの HTML
      - 目的: PySCF 版の見出しを返す
      - 呼出先: `common_backend.version.__version__`（定数）
      - 呼出元: なし
      - 関連テスト: なし

    - `create_engine_widgets()`
      - 引数: なし
      - 戻り値: 計算手法・基底関数の選択欄
      - 目的: 入力欄を作る
      - 呼出先: `gui.parts.dropdown_from_list`
      - 呼出元: なし
      - 関連テスト: なし

    - `create_result_widgets()`
      - 引数: なし
      - 戻り値: 分子軌道・原子電荷の表示欄
      - 目的: `OrbitalChargeViewer` を作る
      - 呼出先: `OrbitalChargeViewer`
      - 呼出元: なし
      - 関連テスト: なし

    - `reset_results()`
      - 引数: なし
      - 戻り値: なし
      - 目的: 共通の表示に加えて、分子軌道・原子電荷の表示を消す
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: なし

    - `run_calculation(structure, charge, multiplicity, filename)`
      - 引数: 構造、電荷、多重度、ファイル名
      - 戻り値: PySCF 版の計算結果
      - 目的: 選択欄の条件で計算する
      - 呼出先: `pyscf_backend.pipeline.CalculationSettings`、`pyscf_backend.pipeline.run_calculation`
      - 呼出元: なし
      - 関連テスト: なし

    - `report_completion(result)`
      - 引数: 計算結果
      - 戻り値: なし
      - 目的: 一点計算の結果と収束した最適化は完了を、未収束の最適化は警告を表示する
      - 呼出先: `pyscf_backend.pipeline.SinglePointCalculationResult`（コールバックとして登録）
      - 呼出元: なし
      - 関連テスト: なし

    - `report_error(error)`
      - 引数: 例外
      - 戻り値: なし
      - 目的: 入力・SCF・計算・予期しないエラーに分けて表示する
      - 呼出先: `common_backend.io_reader.StructureError`（コールバックとして登録）、`pyscf_backend.engine.SCFConvergenceError`（コールバックとして登録）
      - 呼出元: なし
      - 関連テスト: なし

    - `show_engine_results(result)`
      - 引数: 計算結果
      - 戻り値: なし
      - 目的: 分子軌道・原子電荷の操作を有効にする
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: なし

    - `extra_download_items(result)`
      - 引数: 計算結果
      - 戻り値: molden の項目
      - 目的: molden ファイルを足す
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: なし

  - `build_app() -> ipywidgets.VBox`
    - 引数: なし
    - 戻り値: 完成した PySCF GUI
    - 目的: YAML 設定を読み、計算目的の設定を検証して、`PyscfScreen` で画面を組み立てる
    - 呼出先: `common_backend.config_loader.load_yaml`、`common_backend.purposes.validate_purpose_handlers`、`pyscf_backend.pipeline.PURPOSE_HANDLERS`（定数）、`PyscfScreen`
    - 呼出元: `ColabApp.ipynb`
    - 関連テスト: なし

- `uma_screen.py`

  UMA 版の画面。`gui.calculation_screen.CalculationScreen` の子クラスで、UMA モデルの選択、UMA の呼び出し、表示する文面を持つ。計算の流れは `uma_backend/uma_pipeline.py` に委譲する。トークンは GUI で保持せず環境変数だけから読むため、ノートブック保存時の漏えいを避ける。構造最適化が未収束の場合は、完了の表示の代わりに警告を表示する。

  - `UmaScreen(defaults: dict, models: list)`
    - 引数: 設定とモデルの選択肢
    - 戻り値: UMA 版の画面
    - 目的: 共通の画面に UMA 固有の部分を定める
    - 呼出先: なし
    - 呼出元: `build_app`
    - 関連テスト: なし

    - `title_html()`
      - 引数: なし
      - 戻り値: 見出しの HTML
      - 目的: UMA 版の見出しを返す
      - 呼出先: `common_backend.version.__version__`（定数）
      - 呼出元: なし
      - 関連テスト: なし

    - `create_engine_widgets()`
      - 引数: なし
      - 戻り値: モデルの選択欄
      - 目的: 入力欄を作る
      - 呼出先: `gui.parts.dropdown_from_list`
      - 呼出元: なし
      - 関連テスト: なし

    - `energy_step_label(step_index, relative_energy_kcal, result)`
      - 引数: ステップ番号、相対エネルギー、最適化の結果
      - 戻り値: 見出しの文字列
      - 目的: 力の最大値を添えた見出しを作る
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: なし

    - `run_calculation(structure, charge, multiplicity, filename)`
      - 引数: 構造、電荷、多重度、ファイル名
      - 戻り値: UMA 版の計算結果
      - 目的: 選択欄の条件で計算する
      - 呼出先: `uma_backend.uma_pipeline.CalculationSettings`、`uma_backend.uma_pipeline.run_calculation`
      - 呼出元: なし
      - 関連テスト: なし

    - `report_completion(result)`
      - 引数: 計算結果
      - 戻り値: なし
      - 目的: 収束の有無に応じて表示する
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: なし

    - `report_error(error)`
      - 引数: 例外
      - 戻り値: なし
      - 目的: 入力・UMA の準備・ライブラリ・計算・予期しないエラーに分けて表示する
      - 呼出先: `common_backend.io_reader.StructureError`（コールバックとして登録）、`uma_backend.uma_hf.UmaSetupError`（コールバックとして登録）
      - 呼出元: なし
      - 関連テスト: なし

    - `extra_download_items(result)`
      - 引数: 計算結果
      - 戻り値: 計算ログの項目
      - 目的: 計算ログを足す
      - 呼出先: なし
      - 呼出元: なし
      - 関連テスト: なし

  - `build_app() -> ipywidgets.VBox`
    - 引数: なし
    - 戻り値: 完成した UMA GUI
    - 目的: YAML 設定を読み、`UmaScreen` で画面を組み立てる
    - 呼出先: `UmaScreen`、`common_backend.config_loader.load_yaml`
    - 呼出元: `ColabApp_UMA.ipynb`
    - 関連テスト: なし

### pyscf_backend

PySCF を計算エンジンとする ab initio 計算パッケージ。`common_backend` を共通基盤として利用する。

- `__init__.py`

  パッケージの説明だけを書き、何も import しない。他のモジュールの名前を別名として公開しない（設定の読み込みは `common_backend.config_loader`、バージョンは `common_backend.version` を、使う側が直接 import する）。

- `engine.py`

  PySCF の Mole と SCF を構築・実行し、GPU4PySCF が使えなければ CPU へ戻す。

  - `TRANSITION_METAL_SYMBOLS`
    - 目的: PySCF 版が未対応の遷移金属元素（3d・4d・5d の一部）の元素記号の集合。扱える元素の範囲はエンジンごとに決まるため、UMA 版とは別に、このパッケージに置く
    - 呼出先: なし
    - 呼出元: `contains_transition_metal`（定数）
    - 関連テスト: なし

  - `contains_transition_metal(structure: Structure) -> bool`
    - 引数: 構造
    - 戻り値: PySCF 版が未対応の遷移金属元素（3d・4d・5d の一部）を含むか
    - 目的: 計算を始める前に、ECP 付きの基底関数が未登録の元素を、利用者へ案内するために判定する。扱える元素の範囲はエンジンごとに決まるため、このパッケージに置く
    - 呼出先: `TRANSITION_METAL_SYMBOLS`（定数）
    - 呼出元: `pyscf_backend.pipeline.run_calculation`
    - 関連テスト: `tests/test_engine.py`

  - `SCFConvergenceError(RuntimeError)`
    - 目的: 再試行後にも SCF が収束しない場合の利用者向け例外
    - 呼出先: なし
    - 呼出元: `gui.pyscf_screen.PyscfScreen.report_error`（コールバックとして登録）、`run_scf`
    - 関連テスト: `tests/test_engine.py`、`tests/test_pyscf_screen.py`

  - `_load_functional(functional_key: str) -> dict`
    - 引数: `functionals.yaml` の手法キー
    - 戻り値: 対応する設定の辞書。登録がなければ `ValueError`
    - 目的: YAML から計算手法の設定を探す内部補助関数
    - 呼出先: `common_backend.config_loader.load_yaml`
    - 呼出元: `build_scf`
    - 関連テスト: なし

  - `_load_basis(basis_key: str) -> dict`
    - 引数: `basis_sets.yaml` の基底関数キー
    - 戻り値: 対応する設定の辞書。登録がなければ `ValueError`
    - 目的: YAML から基底関数の設定を探す内部補助関数
    - 呼出先: `common_backend.config_loader.load_yaml`
    - 呼出元: `build_mole`
    - 関連テスト: なし

  - `build_mole(structure: common_backend.io_reader.Structure, charge: int, multiplicity: int, basis_key: str, verbose: int = 0) -> pyscf.gto.Mole`
    - 引数: 共通構造、電荷、多重度、基底関数キー、PySCF 詳細度
    - 戻り値: 構築済み Mole
    - 目的: YAML の基底関数・ECP を計算入力へ変換する
    - 技術選定: `cart=True` により 6D/10F の Molden 互換出力を優先する
    - 呼出先: `_load_basis`
    - 呼出元: `pyscf_backend.pipeline.run_calculation`
    - 関連テスト: `tests/test_analysis_pyscf.py`、`tests/test_engine.py`、`tests/test_pipeline.py`

  - `_try_import_gpu4pyscf() -> module | None`
    - 引数: なし
    - 戻り値: GPU4PySCF のモジュール。インポートに失敗したら `None`
    - 目的: GPU の任意依存を分離する内部補助関数。インポートできなくても、例外は出さず、CPU の計算に切り替えさせる
    - 呼出先: なし
    - 呼出元: `build_scf`
    - 関連テスト: なし

  - `to_numpy(arr) -> numpy.ndarray`
    - 引数: NumPy または CuPy の配列
    - 戻り値: CPU 上の NumPy 配列
    - 目的: GPU4PySCF が返す CuPy 配列を、CPU に転送して NumPy 配列にそろえる
    - 呼出先: なし
    - 呼出元: `pyscf_backend.optimize.run_geometry_optimization`、`pyscf_backend.pipeline._gpu_initial_density`
    - 関連テスト: `tests/test_engine.py`、`tests/test_pipeline.py`

  - `build_scf(mol, functional_key: str, try_gpu: bool = True) -> tuple[object, bool, str]`
    - 引数: Mole、手法キー、GPU 試行フラグ
    - 戻り値: SCF オブジェクト、GPU 使用有無、表示用メッセージ
    - 目的: HF/DFT と閉殻/開殻を選び SCF を初期化する
    - 技術選定: GPU 初期化失敗は計算を中断せず CPU にフォールバックする
    - 呼出先: `_load_functional`、`_try_import_gpu4pyscf`
    - 呼出元: `pyscf_backend.optimize.run_geometry_optimization`、`pyscf_backend.pipeline._gpu_initial_density`、`pyscf_backend.pipeline._run_final_scf`
    - 関連テスト: `tests/test_engine.py`、`tests/test_pipeline.py`

  - `run_scf(mf, defaults: dict, dm0 = None) -> object`
    - 引数: SCF オブジェクト、収束設定、任意の初期密度行列
    - 戻り値: 収束済み SCF オブジェクト
    - 目的: 既定条件で SCF を実行し、失敗時は緩和条件とレベルシフトで一度再試行する
    - 呼出先: `SCFConvergenceError`
    - 呼出元: `pyscf_backend.pipeline._gpu_initial_density`、`pyscf_backend.pipeline._run_final_scf`
    - 関連テスト: `tests/test_engine.py`、`tests/test_pipeline.py`

- `optimize.py`

  - `OptimizationResult(common_backend.optimization.OptimizationResult)`
    - 引数: なし
    - 戻り値: 共通の項目に加えて、`mol_final`（最適化後の Mole）、`used_gpu`（GPU4PySCF で最適化したか）、`gpu_message`（GPU の使用・フォールバックの説明）、`dm0_guess`（再計算用の密度行列。取得できなければ `None`）を持つ結果。`converged` が `False` のとき、`mol_final` は最大ステップ数に達した時点の構造
    - 目的: PySCF 版の構造最適化の結果。共通の親クラスに、最終 Mole・GPU 情報・再計算用密度行列を足す
    - 呼出先: なし
    - 呼出元: `run_geometry_optimization`
    - 関連テスト: `tests/test_optimization.py`、`tests/test_optimize_writer.py`、`tests/test_pipeline.py`

  - `_make_callback(result: OptimizationResult) -> callable`
    - 引数: 結果を入れる `OptimizationResult`
    - 戻り値: geomeTRIC の各ステップで呼ばれるコールバック関数
    - 目的: 各最適化点のエネルギーと座標を、結果に記録する。1 ステップの記録に失敗しても、最適化自体は止めない
    - 呼出先: なし
    - 呼出元: `run_geometry_optimization`
    - 関連テスト: `tests/test_optimize_writer.py`

  - `run_geometry_optimization(mol, functional_key: str, defaults: dict, try_gpu: bool = True) -> OptimizationResult`
    - 引数: 初期 Mole、手法キー、設定、GPU 試行フラグ
    - 戻り値: 最適化結果
    - 目的: geomeTRIC による構造最適化と履歴記録を行う。未収束の場合は `converged=False` の結果を返し、計算自体の失敗は `RuntimeError` を送出する
    - 実装上の注意: `geometric_solver.optimize()` は未収束でも構造だけを返すため、収束の成否も返す `geometric_solver.kernel()` を使う
    - 技術選定: 内部座標を使う geomeTRIC を採用し、有機分子の収束性を優先する
    - 呼出先: `OptimizationResult`、`pyscf_backend.engine.build_scf`、`_make_callback`、`pyscf_backend.engine.to_numpy`
    - 呼出元: `pyscf_backend.pipeline._run_geometry_optimization`
    - 関連テスト: `tests/test_pipeline.py`

- `freq.py`

  - `_get(d: dict, *keys: str, default = None) -> object`
    - 引数: PySCF の結果辞書、候補キー、既定値
    - 戻り値: 最初に見つかった値または既定値
    - 目的: PySCF の版により変わる結果キーを吸収する内部補助関数
    - 呼出先: なし
    - 呼出元: `run_frequency_analysis`
    - 関連テスト: なし

  - `_signed_wavenumber(f) -> float`
    - 引数: 振動数 [cm^-1]（実数・複素数のどちらでもよい）
    - 戻り値: 虚振動を負の値にした実数の振動数。PySCF は虚振動を、実部が 0 の複素数で返すため、虚部の大きさを負の値にする
    - 目的: 虚振動が 0.0 になって検出されない誤りを防ぐ（`common_backend.vibration` と同じ「虚振動は負の値」にそろえる）
    - 呼出先: なし
    - 呼出元: `run_frequency_analysis`
    - 関連テスト: `tests/test_freq.py`

  - `FrequencyResult(common_backend.vibration.FrequencyResult)`
    - 引数: なし
    - 戻り値: 共通の項目に加えて、`gibbs_hartree`（全自由エネルギー G_tot [Hartree]）と `temperature_K`（熱力学量を求めた温度 [K]）を持つ結果。どちらも、求められなかったときは `None`
    - 目的: PySCF 版の振動数解析の結果。PySCF の `thermo.thermo` が求める熱力学量の項目を、共通の親に足す
    - 呼出先: `common_backend.vibration.FrequencyResult`
    - 呼出元: `run_frequency_analysis`
    - 関連テスト: `tests/test_freq.py`、`tests/test_pipeline.py`

  - `run_frequency_analysis(mf, defaults: dict) -> FrequencyResult`
    - 引数: 収束済み CPU SCF、周波数設定
    - 戻り値: 振動数解析結果
    - 目的: Hessian、調和振動数、ZPE と自由エネルギーを計算する
    - 技術選定: GPU Hessian は十分に検証されていないため CPU PySCF を用いる
    - 呼出先: `FrequencyResult`、`_get`、`_signed_wavenumber`、`common_backend.vibration.FrequencyResult.n_imaginary`
    - 呼出元: `pyscf_backend.pipeline._run_geometry_optimization`
    - 関連テスト: `tests/test_freq.py`、`tests/test_pipeline.py`

- `analysis_pyscf.py`

  収束済みの PySCF の SCF オブジェクトから、軌道と電荷の情報を取り出す。描画にもウィジェットにも依存しない（描画は `visualizer_pyscf.py`）。

  - `DEGENERACY_TOLERANCE_HARTREE`
    - 目的: 軌道エネルギーが縮退しているとみなす差（既定 1e-4 Hartree）
    - 呼出先: なし
    - 呼出元: `orbital_choices`（定数）
    - 関連テスト: なし

  - `OrbitalChoices(options, default_index, open_shell)`
    - 目的: 軌道の選択肢の戻り値（表示名と軌道番号の組のリスト、最初に選ぶ軌道番号、開殻かどうか）の `namedtuple`
    - 呼出先: なし
    - 呼出元: `orbital_choices`
    - 関連テスト: なし

  - `_core_and_valence_orbital_counts(symbol: str) -> tuple[int, int]`
    - 引数: 元素記号
    - 戻り値: 1 原子あたりの（内殻軌道の数, 価電子殻の軌道の数）。表にない記号は、内殻なし・価電子殻 4 軌道とする
    - 目的: 軌道の数え上げの内部補助関数。原子番号は `common_backend.elements.ATOMIC_NUMBERS` から求める
    - 呼出先: `common_backend.elements.ATOMIC_NUMBERS`（定数）
    - 呼出元: `valence_space_size`
    - 関連テスト: `tests/test_elements.py`

  - `_atom_symbols(mol) -> list[str]`
    - 引数: PySCF の Mole
    - 戻り値: 原子ごとの元素記号のリスト
    - 目的: 軌道の数え上げのために、Mole から元素記号を取り出す内部補助関数
    - 呼出先: なし
    - 呼出元: `valence_space_size`
    - 関連テスト: なし

  - `valence_space_size(mol) -> tuple[int, int]`
    - 引数: Mole
    - 戻り値: 分子全体の（内殻軌道の数, 価電子殻の軌道の数）
    - 目的: 「各原子の最外殻だけからできる軌道」の数を、原子ごとの値の合計で数える（H・He は 1s の 1 軌道、そのほかは最外殻の s と p の 4 軌道。Ga〜Kr・In〜Xe の (n-1)d 軌道は内殻とみなす）
    - 呼出先: `_atom_symbols`、`_core_and_valence_orbital_counts`
    - 呼出元: `orbital_choices`
    - 関連テスト: `tests/test_analysis_pyscf.py`

  - `_occupations(mf) -> tuple[numpy.ndarray, numpy.ndarray, numpy.ndarray]`
    - 引数: SCF オブジェクト
    - 戻り値: 軌道ごとの総電子数、α スピンの電子数、α スピンの軌道エネルギー
    - 目的: 閉殻・開殻（ROHF を含む）の配列の形の違いを吸収する内部補助関数
    - 呼出先: なし
    - 呼出元: `orbital_choices`
    - 関連テスト: なし

  - `orbital_choices(mol, mf, degeneracy_tolerance: float = DEGENERACY_TOLERANCE_HARTREE) -> OrbitalChoices`
    - 引数: Mole、収束済み SCF オブジェクト、縮退とみなすエネルギー差
    - 戻り値: ドロップダウン用の選択肢、既定の軌道番号、開殻かどうか
    - 目的: 軌道 0 番から「内殻軌道数＋価電子殻の軌道数」番目まで（電子が入っているすべての軌道を含む）を一覧にし、表示名を「軌道n番」とする。閉殻は HOMO・LUMO に「(HOMO)」「(LUMO)」を付け（縮退する軌道すべてに付ける）、開殻は電子が 1 個だけ入っている軌道に「(SOMO)」を付ける。表示名の末尾に軌道エネルギーを eV で併記し（例: 「軌道4番(HOMO)  -13.61 eV」。開殻は α 軌道のエネルギー）、選択肢はエネルギーの低い軌道ほど下に並べる（軌道番号の大きい順）。既定は、電子が入っている（α スピンの）軌道のうち最も高いもの
    - 技術選定: 開殻（UHF/UKS）の `mo_occ`・`mo_energy` は 2 行の配列で保持されるため、α スピンの軌道を基準にする。最外殻の空軌道は軌道の数で近似する
    - 呼出先: `DEGENERACY_TOLERANCE_HARTREE`（定数）、`_occupations`、`valence_space_size`、`common_backend.energy.HARTREE_TO_EV`（定数）、`OrbitalChoices`
    - 呼出元: `gui.pyscf_screen.OrbitalChargeViewer.show`
    - 関連テスト: `tests/test_analysis_pyscf.py`

  - `compute_mulliken_charges(mol, mf) -> list[tuple[str, float]]`
    - 引数: Mole、SCF
    - 戻り値: 元素記号と Mulliken 電荷
    - 目的: 原子電荷表と色分け表示の基礎データを得る
    - 呼出先: なし
    - 呼出元: `gui.pyscf_screen.OrbitalChargeViewer._on_charge_button_clicked`
    - 関連テスト: `tests/test_analysis_pyscf.py`

- `pipeline.py`

  PySCF 版の計算の流れ。検証済みの構造 → 遷移金属の確認 → 計算目的ごとの流れ。構造最適化は、構造最適化（GPU4PySCF・CPU を自動で切替）→ 最終構造での CPU 上の SCF 再計算 → 任意の振動数解析 → 出力ファイル（xyz・molden）の書出し。エネルギー一点計算は、（GPU ランタイムのみ）GPU4PySCF での SCF → CPU 上の SCF → 出力ファイル（xyz・molden）の書出し。画面（ipywidgets）にも、アップロードされたファイルの扱いにも依存せず、進捗は `log` 関数（既定は `print`）で受け渡す。例外は捕まえずに送出し、利用者向けの文面への変換は GUI が行う。

  - `CalculationSettings(charge: int, multiplicity: int, functional_key: str, basis_key: str, do_frequency: bool = True, try_gpu: bool | None = None, purpose_key: str = "geometry_optimization")`
    - 目的: 利用者が指定する計算条件を保持する。`try_gpu` が `None` のときは、GPU ランタイムかどうかを自動で判定する
    - 呼出先: なし
    - 呼出元: `gui.pyscf_screen.PyscfScreen.run_calculation`
    - 関連テスト: `tests/test_pipeline.py`

  - `CalculationResult(structure, opt_result, final_mol, mf_final, freq_result, final_symbols, final_coords, out_dir, final_xyz_path, traj_xyz_path, molden_path, total_seconds)`
    - 目的: 構造最適化の計算結果（最適化結果、最終構造の Mole、CPU で収束させた SCF、振動数結果）と、書き出したファイルの場所を保持する。画面表示・ダウンロードにそのまま使う
    - 呼出先: なし
    - 呼出元: `_run_geometry_optimization`
    - 関連テスト: なし

  - `SinglePointCalculationResult(structure, sp_result, final_mol, mf_final, final_symbols, final_coords, out_dir, xyz_path, molden_path, total_seconds)`
    - 目的: エネルギー一点計算の結果（`SinglePointResult`、Mole、CPU で収束させた SCF）と、書き出したファイルの場所を保持する
    - 呼出先: なし
    - 呼出元: `gui.pyscf_screen.PyscfScreen.report_completion`（コールバックとして登録）、`_run_single_point`
    - 関連テスト: `tests/test_pipeline.py`

  - `_log_gpu_runtime(try_gpu: bool, log)`
    - 引数: GPU を試すか、ログ出力関数
    - 戻り値: なし
    - 目的: GPU ランタイムの検出結果を `log` に出す内部補助関数
    - 呼出先: なし
    - 呼出元: `_run_geometry_optimization`、`_run_single_point`
    - 関連テスト: なし

  - `_run_final_scf(mol, functional_key: str, defaults: dict, dm0) -> object`
    - 引数: Mole、手法キー、設定、初期密度行列（または `None`）
    - 戻り値: CPU 上で収束させた SCF オブジェクト
    - 目的: 分子軌道・電荷・molden の出力に使う SCF を、2 つの計算目的で同じ手順で求める内部補助関数
    - 呼出先: `pyscf_backend.engine.build_scf`、`pyscf_backend.engine.run_scf`
    - 呼出元: `_run_geometry_optimization`、`_run_single_point`
    - 関連テスト: なし

  - `_gpu_initial_density(mol, functional_key: str, defaults: dict, log) -> numpy.ndarray | None`
    - 引数: Mole、手法キー、設定、ログ出力関数
    - 戻り値: GPU の SCF で求めた密度行列。GPU4PySCF が使えない場合と、GPU の計算に失敗した場合は `None`
    - 目的: 一点計算の CPU の SCF を速く収束させる初期値を作る内部補助関数。失敗しても計算は止めない
    - 呼出先: `pyscf_backend.engine.build_scf`、`pyscf_backend.engine.run_scf`、`pyscf_backend.engine.to_numpy`
    - 呼出元: `_run_single_point`
    - 関連テスト: なし

  - `_run_geometry_optimization(structure, mol, settings, defaults, try_gpu, log, t_total_start) -> CalculationResult`
    - 引数: 構造、Mole、計算条件、設定、GPU を試すか、ログ出力関数、開始時刻
    - 戻り値: 構造最適化の計算結果
    - 目的: 構造最適化の流れを実行する内部関数
    - 呼出先: `_log_gpu_runtime`、`pyscf_backend.optimize.run_geometry_optimization`、`_run_final_scf`、`pyscf_backend.freq.run_frequency_analysis`、`_log_thermochemistry`、`common_backend.version.__version__`（定数）、`common_backend.writer_xyz.write_optimization_outputs`、`pyscf_backend.writer_molden.write_molden`、`CalculationResult`
    - 呼出元: `run_calculation`
    - 関連テスト: なし

  - `_run_single_point(structure, mol, settings, defaults, try_gpu, log, t_total_start) -> SinglePointCalculationResult`
    - 引数: `_run_geometry_optimization` と同じ
    - 戻り値: エネルギー一点計算の結果
    - 目的: 構造を変えずに SCF を実行し、エネルギーと出力ファイル（xyz のコメントに計算条件とエネルギー）を作る内部関数。振動数計算はしない
    - 呼出先: `_log_gpu_runtime`、`_gpu_initial_density`、`_run_final_scf`、`common_backend.single_point.SinglePointResult`、`common_backend.energy.HARTREE_TO_EV`（定数）、`common_backend.version.__version__`（定数）、`common_backend.writer_xyz.write_final_structure`、`pyscf_backend.writer_molden.write_molden`、`SinglePointCalculationResult`
    - 呼出元: `run_calculation`
    - 関連テスト: なし

  - `PURPOSE_HANDLERS`
    - 目的: 計算目的の `key` → 計算の流れを実行する関数の辞書
    - 呼出先: なし
    - 呼出元: `gui.pyscf_screen.build_app`（定数）、`run_calculation`（定数）
    - 関連テスト: `tests/test_pipeline.py`

  - `run_calculation(structure, settings: CalculationSettings, defaults: dict, log = print) -> CalculationResult | SinglePointCalculationResult`
    - 引数: 読込みと入力検証が済んだ構造、計算条件、`config/defaults.yaml` の辞書、ログ出力関数
    - 戻り値: 計算結果
    - 目的: 共通の確認（計算目的・遷移金属）と Mole の構築の後、計算目的の関数を呼ぶ
    - 技術選定: 計算の流れを画面から分け、PySCF や Colab なしで、段階の呼出し順序と受渡しを単体テストできるようにする
    - 例外: 対応していない計算目的は `ValueError`、遷移金属を含む構造は `io_reader.StructureError`、SCF 不収束は `engine.SCFConvergenceError`、構造最適化の計算の失敗は `RuntimeError`。構造最適化の未収束は例外にせず、警告を `log` に渡し、xyz のコメントを「NOT CONVERGED structure」にして後続の処理を続ける
    - 呼出先: `PURPOSE_HANDLERS`（定数）、`common_backend.runtime.nvidia_gpu_detected`、`pyscf_backend.engine.contains_transition_metal`、`common_backend.io_reader.StructureError`、`pyscf_backend.engine.build_mole`、`_run_geometry_optimization`、`_run_single_point`
    - 呼出元: `gui.pyscf_screen.PyscfScreen.run_calculation`
    - 関連テスト: `tests/test_pipeline.py`

  - `_log_thermochemistry(freq_result, defaults: dict, log)`
    - 引数: 振動数解析の結果、設定、ログ出力関数
    - 戻り値: なし
    - 目的: ZPE と自由エネルギー（温度・圧力・近似の説明を含む）を `log` に出す内部補助関数。求められなかった場合は何も出さない
    - 呼出先: `common_backend.energy.HARTREE_TO_KCAL_MOL`（定数）
    - 呼出元: `_run_geometry_optimization`
    - 関連テスト: なし

- `visualizer_pyscf.py`

  PySCF の Mole/SCF に依存する分子軌道の等値面の可視化。軌道番号や電荷の値を求める解析は `analysis_pyscf.py` が担当し、原子電荷の描画は `gui.plot_common`、cube ファイルの値の読取りは `common_backend.cube` にある。

  - `_mo_coeff_for_cube(mf, orbital_index: int) -> numpy.ndarray`
    - 引数: SCF オブジェクト、軌道番号
    - 戻り値: cube 出力用の、1 つの軌道の係数の列
    - 目的: 開殻（UHF/UKS）で 3 次元（または α・β の組）になる軌道係数から、α スピンの軌道を取り出す内部補助関数
    - 呼出先: なし
    - 呼出元: `render_orbital`
    - 関連テスト: `tests/test_visualizer.py`

  - `render_orbital(mol, mf, orbital_index: int, isoval_fraction: float = 0.12, width: int = 500, height: int = 400) -> py3Dmol.view`
    - 引数: Mole、SCF、軌道番号、等値面比率、サイズ
    - 戻り値: 軌道の正負等値面を含む 3D ビュー
    - 目的: MO を可視化する
    - 技術選定: PySCF cube 出力を py3Dmol へ渡す
    - 呼出先: `_mo_coeff_for_cube`、`common_backend.cube.max_abs_value`
    - 呼出元: `gui.pyscf_screen.OrbitalChargeViewer._on_mo_button_clicked`
    - 関連テスト: `tests/test_pyscf_screen.py`、`tests/test_visualizer.py`

- `writer_molden.py`

  - `write_molden(mf, filepath: str) -> None`
    - 引数: 収束済み CPU SCF、出力先
    - 戻り値: なし
    - 目的: 構造と分子軌道を Molden ファイルへ保存する
    - 技術選定: PySCF の版差を吸収するため高水準 API を順に試し、最後に低水準 API へフォールバックする
    - 呼出先: なし
    - 呼出元: `pyscf_backend.pipeline._run_geometry_optimization`、`pyscf_backend.pipeline._run_single_point`
    - 関連テスト: `tests/test_optimize_writer.py`、`tests/test_pipeline.py`

### uma_backend

FAIR-Chem/UMA を計算エンジンとする機械学習ポテンシャル用パッケージ。PySCF の電子状態機能には依存せず、ASE の Atoms・最適化器を利用する。

- `__init__.py`

  パッケージの説明だけを書き、何も import しない（`pyscf_backend` にも依存しない）。他のモジュールの名前を別名として公開しない（設定の読み込みは `common_backend.config_loader`、バージョンは `common_backend.version` を、使う側が直接 import する）。

- `uma_engine.py`

  UMA（fairchem-core）で計算するための土台。計算デバイスの判定、学習済みモデルの読込み、ASE の Atoms・Calculator の構築を行う。Hugging Face の認証は `uma_hf.py` が担当する。

  - `INFERENCE_SETTINGS`
    - 値: fairchem-core 2.27.0 以降が受け付ける推論モードの名前の組（`md`、`md_high_precision`、`single_point`、`single_point_fp64`、`md_multigpu`）
    - 目的: 推論モードの指定が正しいかを、fairchem を呼ぶ前に検査する。指定は、2.27.0 から必須になった
    - 呼出先: なし
    - 呼出元: `load_predictor`（定数）
    - 関連テスト: `tests/test_uma_config.py`、`tests/test_uma_engine.py`

  - `describe_device(device: str) -> str`
    - 引数: デバイス名（`"cuda"` または `"cpu"`）
    - 戻り値: ログ表示用の説明文（GPU の名前、または CPU で時間がかかる旨の注意）
    - 目的: 利用者へ、計算デバイスと性能上の注意を示す
    - 呼出先: なし
    - 呼出元: `uma_backend.uma_pipeline.run_calculation`
    - 関連テスト: `tests/test_uma_engine.py`、`tests/test_uma_pipeline.py`

  - `load_predictor(model_name: str, device: str, inference_settings: str | None = None) -> object`
    - 引数: FAIR-Chem モデル名、デバイス、推論モード（省略すると `config/uma_defaults.yaml` の `uma.inference_settings`）
    - 戻り値: 読込み済み予測器（モデル・デバイス・推論モードが同じなら使い回す）
    - 目的: UMA 学習済みモデルを取得・初期化する
    - 技術選定: `fairchem.core.pretrained_mlip` の公開 API を使う。fairchem-core 2.27.0 から `inference_settings` の指定が必須になったため、必ず渡す（既定は T4 でも動く `single_point`。UMA Nitro の `md` は A100 以上の GPU だけで動く）。ゲート付きモデルの拒否は `uma_hf.explain_hf_error` で利用者向けの文面にし、`uma_hf.UmaSetupError` として送出する（再エクスポートはしない）。fairchem が送出する `ValueError`・`TypeError`（版による呼び出し方の違い、モデル名の誤り）も、入力ファイルの誤りと区別するため、モデル名・fairchem-core の版・内部エラーを添えて `UmaSetupError` にする。推論モードの名前が `INFERENCE_SETTINGS` にないときも `UmaSetupError`。それ以外の例外は包まない
    - 呼出先: `common_backend.config_loader.load_yaml`、`INFERENCE_SETTINGS`（定数）、`uma_backend.uma_hf.UmaSetupError`、`uma_backend.uma_hf.explain_hf_error`
    - 呼出元: `uma_backend.uma_pipeline.run_calculation`
    - 関連テスト: `tests/test_uma_engine.py`、`tests/test_uma_pipeline.py`

  - `clear_predictor_cache() -> None`
    - 引数: なし
    - 戻り値: なし
    - 目的: 読み込み済みのモデルを解放する（GPU メモリを空けたいとき用）
    - 呼出先: なし
    - 呼出元: なし
    - 関連テスト: `tests/test_uma_engine.py`

  - `make_calculator(predictor, task_name: str = "omol") -> object`
    - 引数: 学習済みモデル（predict unit）、タスク名
    - 戻り値: ASE の Calculator として使える `FAIRChemCalculator`
    - 目的: UMA の予測を、ASE の最適化器から使える計算器にする
    - 呼出先: なし
    - 呼出元: `uma_backend.uma_pipeline.run_calculation`
    - 関連テスト: `tests/test_uma_engine.py`、`tests/test_uma_pipeline.py`

  - `build_atoms(structure, charge: int, multiplicity: int) -> ase.Atoms`
    - 引数: 共通の構造（`Structure`）、電荷、スピン多重度
    - 戻り値: 電荷とスピン多重度つきの ASE `Atoms`
    - 目的: UMA（omol タスク）へ渡す入力を作る。Atoms 本体は `common_backend.ase_bridge.structure_to_atoms` で作り、ここでは、電荷を `atoms.info["charge"]`、スピン多重度を `atoms.info["spin"]` に設定する（fairchem の README・ColabReaction と同じ方式。このキー名は UMA 固有の約束）
    - 呼出先: `common_backend.ase_bridge.structure_to_atoms`
    - 呼出元: `uma_backend.uma_pipeline.run_calculation`
    - 関連テスト: `tests/test_uma_engine.py`、`tests/test_uma_pipeline.py`

- `uma_optimize.py`

  - `ALLOWED_OPTIMIZERS`
    - 目的: 設定ファイルで指定できる ASE の最適化アルゴリズム（`LBFGS`・`BFGS`・`FIRE`）
    - 呼出先: なし
    - 呼出元: `run_geometry_optimization`（定数）
    - 関連テスト: `tests/test_uma_config.py`

  - `OptimizationResult(common_backend.optimization.OptimizationResult)`
    - 引数: なし
    - 戻り値: 共通の項目に加えて、`energies_ev`（各ステップのエネルギー [eV]）、`fmax_history`（各ステップの力の最大値 [eV/Å]）、`fmax_target`（収束条件 [eV/Å]）、`optimizer_name`（最適化アルゴリズム名）、`max_steps`（最大ステップ数）を持つ結果
    - 目的: UMA 版の構造最適化の結果。共通の親クラスに、eV のエネルギー・最大力の履歴・最適化の条件を足す。`final_fmax` プロパティは最終最大力 [eV/Å] を返す
    - 呼出先: なし
    - 呼出元: `run_geometry_optimization`
    - 関連テスト: `tests/test_optimization.py`、`tests/test_uma_notice_report.py`、`tests/test_uma_pipeline.py`、`tests/test_uma_screen.py`
    - `final_fmax`（プロパティ）
      - 戻り値: 最後のステップの力の最大値 [eV/Å]（履歴がなければ `None`）
      - 目的: 収束の判定と、ログ・画面の表示に使う
      - 呼出先: なし
      - 呼出元: `run_geometry_optimization`（属性として参照）、`uma_backend.uma_pipeline.run_calculation`、`uma_backend.uma_report.build_log_text`
      - 関連テスト: `tests/test_optimization.py`

  - `run_geometry_optimization(atoms: ase.Atoms, calculator, opt_cfg: dict, progress = None) -> OptimizationResult`
    - 引数: 初期 Atoms、計算器、最適化設定、任意の進捗コールバック
    - 戻り値: 最適化結果
    - 目的: LBFGS/BFGS/FIRE の設定された ASE 最適化を実行し、GUI 用の履歴を記録する
    - 技術選定: ASE 最適化器を用いて UMA Calculator と直結する
    - 呼出先: `ALLOWED_OPTIMIZERS`（定数）、`OptimizationResult`、`common_backend.energy.HARTREE_TO_EV`（定数）、`OptimizationResult.final_fmax`（属性として参照）
    - 呼出元: `uma_backend.uma_pipeline.run_calculation`
    - 関連テスト: `tests/test_uma_optimize.py`、`tests/test_uma_pipeline.py`

- `uma_freq.py`

  UMA を使った振動数解析（調和近似）。数値計算の本体は `common_backend.vibration` にあり、このモジュールは、UMA の計算器から力の関数を作り、結果を共通の `common_backend.vibration.FrequencyResult` にまとめる。

  - `run_frequency_analysis(atoms, calculator, freq_cfg: dict, progress = None) -> FrequencyResult`
    - 引数: 電荷・スピンつきの最適化後の ASE `Atoms`、UMA の計算器、`uma_defaults.yaml` の `frequency` 節、任意の進捗コールバック
    - 戻り値: 振動数・基準振動モード・ZPE・注意文を持つ共通の `FrequencyResult`（`common_backend.vibration`）
    - 目的: UMA の力から数値 Hessian を作り、調和解析して結果をまとめる。虚振動が出たときは、小さい場合（収束不足・数値誤差の可能性）と大きい場合（極小構造でない可能性）で、注意文を変える。原子が 1 個だけのときは、振動モードがない旨の注意文を返す
    - 技術選定: ASE の `Vibrations` を使わず、並進・回転を除いた振動モードだけを、PySCF 版と同じ個数・同じ形式で返す
    - 呼出先: `common_backend.vibration.FrequencyResult`、`common_backend.vibration.compute_hessian_fd`、`common_backend.vibration.harmonic_analysis`、`common_backend.vibration.zero_point_energy_ev`、`common_backend.energy.HARTREE_TO_EV`（定数）、`common_backend.vibration.FrequencyResult.n_imaginary`（属性として参照）
    - 呼出元: `uma_backend.uma_pipeline.run_calculation`
    - 関連テスト: `tests/test_uma_freq.py`

- `uma_hf.py`

  UMA の学習済みモデルを取得するための Hugging Face のトークン管理とアクセス権の確認。トークンは環境変数 `HF_TOKEN` だけを見る。

  - `MODEL_REPO_ID`
    - 目的: UMA の Hugging Face のリポジトリ名（`facebook/UMA`）
    - 呼出先: なし
    - 呼出元: `check_model_access`（定数）、`explain_hf_error`（定数）
    - 関連テスト: `tests/test_uma_engine.py`

  - `HF_TOKEN_ENV`
    - 目的: トークンの受け渡しに使う環境変数名（`HF_TOKEN`。Hugging Face 公式の標準）
    - 呼出先: なし
    - 呼出元: `login_from_environment`（定数）
    - 関連テスト: `tests/test_uma_engine.py`

  - `LICENSE_FILENAME`
    - 目的: アクセス確認のために取得する、小さなファイルの名前（`LICENSE`。約 6.5 kB）
    - 呼出先: なし
    - 呼出元: `check_model_access`（定数）
    - 関連テスト: `tests/test_uma_engine.py`

  - `UmaSetupError(RuntimeError)`
    - 目的: Hugging Face 認証、アクセス権、ライブラリ未導入など、UMA を使うための準備の問題に関する利用者向け例外。`uma_engine.py` からは再エクスポートせず、利用側は `uma_hf.UmaSetupError` と書く
    - 呼出先: なし
    - 呼出元: `ColabApp_UMA.ipynb`（例外の捕捉）、`gui.uma_screen.UmaScreen.report_error`（コールバックとして登録）、`uma_backend.uma_engine.load_predictor`、`check_model_access`、`login_from_environment`、`login_with_token`
    - 関連テスト: `tests/test_uma_engine.py`、`tests/test_uma_hf.py`、`tests/test_uma_pipeline.py`、`tests/test_uma_screen.py`

  - `login_with_token(token: str) -> None`
    - 引数: Hugging Face のトークン
    - 戻り値: なし。トークンが空のときは `UmaSetupError`
    - 目的: トークンで Hugging Face にログインし、環境変数 `HF_TOKEN` にも設定する（fairchem がモデルを取得するときに参照するため）。トークンは、画面やログに出さない
    - 呼出先: `UmaSetupError`
    - 呼出元: `login_from_environment`
    - 関連テスト: `tests/test_uma_engine.py`、`tests/test_uma_hf.py`

  - `login_from_environment() -> None`
    - 引数: なし
    - 戻り値: なし。トークンが設定されていないときは `UmaSetupError`
    - 目的: 環境変数 `HF_TOKEN` のトークンでログインする。トークンは、関数内の一時的な変数としてだけ扱い、モジュールの変数にもファイルにも残さない
    - 技術選定: 環境変数 `HF_TOKEN` を使い、ノートブックの入力方法（`getpass`・シークレット）を、このモジュールから見えなくする。入力欄を GUI（ipywidgets）に置くと、入力値が保存されるノートブックに残りうるため、採用しない
    - 呼出先: `HF_TOKEN_ENV`（定数）、`UmaSetupError`、`login_with_token`
    - 呼出元: `ColabApp_UMA.ipynb`
    - 関連テスト: `tests/test_uma_engine.py`、`tests/test_uma_hf.py`、`tests/test_uma_notebook.py`

  - `has_hf_token() -> bool`
    - 引数: なし
    - 戻り値: トークンが設定済みか（環境変数、または保存済みのログイン）
    - 目的: アクセスの確認の前に、トークンの有無を調べる
    - 呼出先: なし
    - 呼出元: `check_model_access`
    - 関連テスト: `tests/test_uma_engine.py`、`tests/test_uma_hf.py`

  - `explain_hf_error(error: Exception) -> str`
    - 引数: Hugging Face 関連の例外
    - 戻り値: 利用者向けの日本語メッセージ
    - 目的: ゲート付きモデルへの未同意・認証エラー、接続エラー、その他を区別して案内する
    - 呼出先: `MODEL_REPO_ID`（定数）
    - 呼出元: `uma_backend.uma_engine.load_predictor`、`check_model_access`
    - 関連テスト: `tests/test_uma_engine.py`、`tests/test_uma_hf.py`

  - `check_model_access() -> str`
    - 引数: なし
    - 戻り値: 取得した LICENSE ファイルのパス
    - 目的: UMA のゲート付きモデルへのアクセス権を、モデル本体を取得する前に確認する
    - 呼出先: `has_hf_token`、`UmaSetupError`、`MODEL_REPO_ID`（定数）、`LICENSE_FILENAME`（定数）、`explain_hf_error`
    - 呼出元: `ColabApp_UMA.ipynb`、`uma_backend.uma_pipeline.run_calculation`
    - 関連テスト: `tests/test_uma_engine.py`、`tests/test_uma_hf.py`、`tests/test_uma_notebook.py`、`tests/test_uma_pipeline.py`

- `uma_notice.py`

  - `UMA_LICENSE_NAME`
    - 目的: UMA のライセンス名（FAIR Chemistry License v1）
    - 呼出先: なし
    - 呼出元: `notice_text`（定数）
    - 関連テスト: `tests/test_uma_notice_report.py`

  - `LICENSE_URL`
    - 目的: ライセンス全文（一次情報）の URL
    - 呼出先: なし
    - 呼出元: `notice_text`（定数）
    - 関連テスト: `tests/test_uma_notebook.py`、`tests/test_uma_notice_report.py`

  - `MODEL_CARD_URL`
    - 目的: モデルカード（Acceptable Use Policy・引用の依頼を含む。一次情報）の URL
    - 呼出先: なし
    - 呼出元: `notice_text`（定数）
    - 関連テスト: `tests/test_uma_notebook.py`、`tests/test_uma_notice_report.py`

  - `FAIRCHEM_URL`
    - 目的: fairchem のリポジトリの URL
    - 呼出先: なし
    - 呼出元: なし
    - 関連テスト: `tests/test_uma_notebook.py`

  - `notice_text() -> str`
    - 引数: なし
    - 戻り値: UMA のライセンス・利用規定・引用についての一次情報（ライセンス全文とモデルカード）へのリンクを並べた、プレーンテキスト
    - 目的: 計算ログの末尾に入れる。我々の解釈や要約を加えず、一次情報の所在だけを伝える。引用の要否は、利用者が一次情報を読んで判断する（論文の書誌・URL は載せない）
    - 呼出先: `UMA_LICENSE_NAME`（定数）、`LICENSE_URL`（定数）、`MODEL_CARD_URL`（定数）
    - 呼出元: `uma_backend.uma_report.build_log_text`
    - 関連テスト: `tests/test_uma_notice_report.py`

- `uma_pipeline.py`

  UMA 版の計算の流れ。検証済みの構造 → Hugging Face のアクセス権の確認 → モデルの読込み（デバイスの判定）→ 構造最適化 → 任意の振動数解析 → 出力ファイル（xyz・計算ログ）の書出し。画面（ipywidgets）にも、アップロードされたファイルの扱いにも依存せず、進捗は `log` 関数（既定は `print`）で受け渡す。例外は捕まえずに送出し、利用者向けの文面への変換は GUI が行う。PySCF 版の `pyscf_backend/pipeline.py` とは独立しており（`uma_backend` は `pyscf_backend` に依存しない）、エンジンごとに別々に変えていける。

  - `CalculationSettings(charge: int, multiplicity: int, model_key: str, do_frequency: bool = True, input_filename: str = "")`
    - 目的: 利用者が指定する計算条件を保持する。`input_filename` は計算ログに記載する
    - 呼出先: なし
    - 呼出元: `gui.uma_screen.UmaScreen.run_calculation`
    - 関連テスト: `tests/test_uma_pipeline.py`

  - `CalculationResult(structure, opt_result, freq_result, final_symbols, final_coords, device_label, out_dir, final_xyz_path, traj_xyz_path, log_path, total_seconds)`
    - 目的: 計算結果（最適化結果、振動数結果、最終構造、デバイスの説明）と、書き出したファイルの場所を保持する。画面表示・ダウンロードにそのまま使う
    - 呼出先: なし
    - 呼出元: `run_calculation`
    - 関連テスト: なし

  - `run_calculation(structure, settings: CalculationSettings, defaults: dict, log = print) -> CalculationResult`
    - 引数: 読込みと入力検証が済んだ構造、計算条件、`config/uma_defaults.yaml` の辞書、ログ出力関数
    - 戻り値: 計算結果
    - 目的: 上記の流れを最初から最後まで実行し、進捗（最適化の各ステップ、Hessian 計算の進み具合）・注意（CPU での低速、収束しなかった場合、原子数が多い場合）・所要時間を `log` へ出す。未収束の場合は、xyz のコメントを「NOT CONVERGED structure」にする
    - 技術選定: 計算の流れを画面から分け、UMA・fairchem・Colab なしで、段階の呼出し順序と受渡しを単体テストできるようにする
    - 例外: トークン・アクセス権・ライブラリ未導入は `uma_hf.UmaSetupError`、ライブラリを読み込めない場合は `ImportError`、設定の誤りは `ValueError`
    - 呼出先: `uma_backend.uma_hf.check_model_access`、`common_backend.runtime.torch_cuda_available`、`uma_backend.uma_engine.describe_device`、`uma_backend.uma_engine.load_predictor`、`uma_backend.uma_engine.make_calculator`、`uma_backend.uma_engine.build_atoms`、`uma_backend.uma_optimize.run_geometry_optimization`、`uma_backend.uma_freq.run_frequency_analysis`、`common_backend.version.__version__`（定数）、`common_backend.writer_xyz.write_optimization_outputs`、`uma_backend.uma_report.build_log_text`、`CalculationResult`、`common_backend.vibration.FrequencyResult.n_imaginary`、`uma_backend.uma_optimize.OptimizationResult.final_fmax`
    - 呼出元: `gui.uma_screen.UmaScreen.run_calculation`
    - 関連テスト: `tests/test_uma_pipeline.py`

- `uma_report.py`

  - `build_log_text(*, version: str, model_key: str, task_name: str, device_label: str, input_filename: str, charge: int, multiplicity: int, opt_result, freq_result = None, total_seconds: float | None = None) -> str`
    - 引数: バージョン、計算条件、入力名、電荷・多重度、最適化結果、任意の振動数結果・合計時間
    - 戻り値: UTF-8 テキストログ
    - 目的: 再現に必要な条件、履歴、振動数、UMA 通知をひとつの出力にまとめる
    - 呼出先: `common_backend.energy.HARTREE_TO_KCAL_MOL`（定数）、`uma_backend.uma_notice.notice_text`、`common_backend.vibration.FrequencyResult.zpe_kcal_per_mol`、`uma_backend.uma_optimize.OptimizationResult.final_fmax`
    - 呼出元: `uma_backend.uma_pipeline.run_calculation`
    - 関連テスト: `tests/test_uma_notice_report.py`、`tests/test_uma_pipeline.py`

### config

YAML に選択肢と既定値を置き、既存パイプライン内の手法・基底関数・UMA モデルの追加をコード変更から分離する。

- `basis_sets.yaml`

  PySCF 用基底関数の表示名、キー、PySCF 名、ECP を定義する。`pyscf_backend.engine.build_mole` が参照する。

- `functionals.yaml`

  HF/DFT の計算エンジン種別と交換相関汎関数を定義する。`pyscf_backend.engine.build_scf` が参照する。

- `builder.yaml`

  構造ビルダーの既定の元素、水素の自動追加・元素記号の表示の初期値(オン)、ボタンとモードごとの機能名と説明(`descriptions`)、結合の判定の許容幅、ダウンロード名、`.inp` の RUNTYP と `$CONTRL` 以外のグループを定義する。

- `purposes.yaml`

  PySCF GUI の計算目的の選択肢を定義する。`key`・`label`・`supports_frequency`(振動数計算を併せて実行できるか)を持つ。`key` は、`pyscf_backend.pipeline.PURPOSE_HANDLERS` と `gui.purpose_views.create_views` の登録と一致させる。

- `defaults.yaml`

  PySCF GUI、SCF、最適化、振動数（温度・圧力、振動数計算に時間がかかる旨を表示する原子数 `warn_natoms`）、入力検証の既定値を定義する。

- `uma_models.yaml`

  UMA GUI に提示する FAIR-Chem のモデルキーと表示名を定義する。

- `colab_runtime.yaml`

  動作を確認した Colab のランタイムの記録。`runtime`（版の表記 `label`・確認日 `verified_on`・Python の版 `python`）と、`expected_environment`（インストール前の版）。`common_backend.runtime.environment_report` が読む。

- `uma_defaults.yaml`

  UMA GUI、タスク名、ASE 最適化、数値振動数解析、入力検証の既定値を定義する。

### .githooks

`main`ブランチに`AGENTS.md`を入れないための、gitフック(シェルスクリプト)。全ブランチで追跡する。使うには、クローンごとに `git config core.hooksPath .githooks`と`chmod +x .githooks/*`が必要(「`AGENTS.md`のGit管理」を参照)。

- `check-agents.sh`
  - 目的: 現在のブランチが`main`で、`AGENTS.md`が追跡されている(git のインデックスに入っている)ときは、メッセージを出して終了コード1で終わる。それ以外は0。`pre-commit`・`pre-merge-commit`が呼び出す
  - 呼出先: なし
  - 呼出元: `pre-commit`, `pre-merge-commit`

- `pre-commit`
  - 目的: `check-agents.sh` を呼び出すだけのスクリプト。通常のコミットの前に、git が自動で実行する
  - 呼出先: `check-agents.sh`
  - 呼出元: git（コミットの前に自動で実行される）

- `pre-merge-commit`
  - 目的: `check-agents.sh` を呼び出すだけのスクリプト。マージのコミットの前に、git が自動で実行する
  - 呼出先: `check-agents.sh`
  - 呼出元: git（マージのコミットの前に自動で実行される）

- `pre-push`
  - 目的: pushされる参照のうち、`refs/heads/main`・`refs/tags/*`の指すコミットに`AGENTS.md`が含まれていれば、終了コード1でpushを中止する。削除のpushは対象外
  - 呼出先: なし
  - 呼出元: git（push の前に自動で実行される）


### scripts

- `setup_dev_env.sh`
  - 引数: `--recreate`・`--dry-run`・`--test`・`--ref REF`・`-h`/`--help`。環境変数 `PYTHON`(Pythonの実行ファイル。`config/colab_runtime.yaml`より優先)
  - 戻り値(終了コード): 0は成功。1はGitのリポジトリ外・Pythonや設定の不足・版の違う`.venv`・インストール失敗。2は引数の誤り
  - 目的: `main`のlockファイルから、Macの単体テスト用の仮想環境を作る。`--dry-run`は一覧を標準出力に出す。作った参照と日時を`.venv/dev-env-source.txt`に記録する
  - 技術選定・例外: Colab専用のパッケージ(GPU4PySCF・CUDA関連など)を除き、ローカルバージョン(`+cu128`など)を外す。2つのlockで版が違えば新しい版を使う。
    `REF`にlockがなければ、作業中のブランチの`requirements*.txt`を使う。lockの版と違う版が入ったときは警告する。版の指定方法は「ローカルの開発環境」を参照。
    `.venv`を有効にしたまま`--recreate`できるように、`.venv/bin`を`PATH`から外して実行する
  - 呼出元: 開発者がターミナルで実行する

### tests

テストは `python -m unittest discover -s tests -p "test_*.py"` で実行する(「ローカルの開発環境」を参照)。PySCF・ASE・py3Dmol・geomeTRIC・ipywidgets・torch・fairchem は、入っていれば実物を使い(`real_molecules.py`)、入っていなければ、そのテストだけをスキップする。実際のモデルの読み込み・推論(Hugging Face のトークンが必要)・GPU は、フェイクの環境・差し替えで境界だけを検証する。以下は各テストモジュールが検証するプロジェクト内の関数・クラス・ファイルの完全一覧である。

- `fake_gui_env.py`

	`fake_gui_env(colab: bool = True)`、`_build_ipywidgets`、`_build_ipython_display`、`_Env` は、`test_gui_parts.py`・`test_builder_screen.py` で画面部品をブラウザや Colab 接続なしで検証するための代用品（`qchem_colab_app.gui.parts` などを読み込み直す際、`sys.modules` だけでなく、親パッケージの属性も消す）（Text・IntText・Button・Dropdown などの代用ウィジェットを含む）を提供する。

- `screen_harness.py`

	`ScreenTestCase` は、`test_pyscf_screen.py`・`test_uma_screen.py` が画面を開き、ファイルを設定し、ボタンを押して出力を確認するための基底クラス。

- `real_molecules.py`

	`HAS_PYSCF`・`HAS_GEOMETRIC`・`HAS_ASE`・`HAS_PY3DMOL`・`HAS_IPYWIDGETS`・`HAS_TORCH`・`HAS_FAIRCHEM`（ライブラリが入っているか。入っていない環境では、`unittest.skipUnless` で、そのテストだけをスキップする）、`build_mole`・`atom_mole`・`run_scf`、実物の小さな計算結果（`water_rhf`・`methyl_uhf`・`methyl_rohf`・`oxygen_triplet_uhf`・`ethanol_cation_uhf`・`benzene_rhf`・`water_equilibrium_rhf`・`linear_water_rhf`。最初に使ったときに 1 回だけ計算して使い回す。どれも 1 秒未満）、`modified_copy`（使い回す結果を、複製してから書き換える）、`hypothetical_rhf`（計算していない RHF に、仮の軌道の占有数・エネルギーを入れる）は、テストで、外部ライブラリの代用品ではなく、実物を使うための補助を提供する。PySCF は関数の中で import するため、入っていない環境でも、このモジュールは読み込める（PySCF が入っている環境では、読み込み時に `pyscf.scf.hf.MUTE_CHKFILE = True` にして、SCF オブジェクトがチェックポイント用の一時ファイルを開かないようにする。PySCF 内部の `ResourceWarning: unclosed file` を防ぐため）。

- `test_agents_spec.py`

	対象: `AGENTS.md`の仕様書(`tests/spec_analysis.py`の解析と突き合わせる)。ソースの定義すべてに仕様書の項目があること(逆も同じ)、「呼出先」「呼出元」「関連テスト」の行が最新であること(古ければ`python tests/spec_analysis.py --fix`で更新する)、`tests/`のテストファイルすべてに、この節の項目があること(逆も同じ)を検査する。`AGENTS.md`がない`main`ブランチでは、スキップする。

- `test_analysis_pyscf.py`

	対象: `pyscf_backend.analysis_pyscf.valence_space_size`, `orbital_choices`, `compute_mulliken_charges`。実物の PySCF で、水・メチルラジカル・酸素（三重項）・エタノール陽イオン・ベンゼンの SCF を実際に計算して（`real_molecules.py`、どれも 1 秒未満）、価電子殻・内殻の軌道数の数え上げ、閉殻の HOMO/LUMO 表示名と縮退（ベンゼンの 2 重に縮退した HOMO・LUMO）、開殻（UHF の α・β の 2 行配列、2 つの配列の組、ROHF）の SOMO 表示名と既定の軌道、エネルギー（eV）の併記と換算、リストの並び順（エネルギーの低い軌道が下）、軌道数の上限、元素と電荷の対応（Mulliken 電荷の和が全電荷に一致すること）を検証する。軌道エネルギーの値を指定したいテストは、実物の SCF の結果を複製して、軌道エネルギーだけを書き換える。実際には起こらない軌道の数の確認は、計算していない実物の RHF に、仮の軌道の占有数・エネルギーを入れる。元素記号の表記ゆれは、PySCF が正規化するため実物では現れないので、実物の Mole の `atom_pure_symbol` だけを差し替える。エネルギーの換算は`common_backend.energy.HARTREE_TO_EV`を使い、`analysis_pyscf`が自前の定数を持たないことも検証する。PySCF が入っていない環境では、すべてスキップする。

- `test_builder_backend.py`

	対象: `builder_backend`(結合の判定、多重度の整合、編集操作、戻る・進むの履歴、操作の辞書の検査)。

- `test_builder_chemistry.py`

	対象: `builder_backend.valence`・`builder_backend.hydrogens`(電荷を持つ原子の原子価、結合次数と形式電荷の推定、水素の数と向き、削除、電荷の操作)。

- `test_builder_geometry.py`

	対象: `builder_backend.rings`・`measure`・`cleanup`・`editing.swap_labels`・`editing.relabel`、`config/builder.yaml`の説明文が全ボタン・モードを網羅していること(各環の形、水素との置換、縮環の成否、数値調整と選び方の規則、整理後の結合長・平面性・配座の保持、ラベルの入れ替え)。環を構成する原子の結合角を変えると、その原子と置換基だけが動くことも検証する。

- `test_builder_editor_operations.py`

	対象: `gui/builder_editor.js` の編集の操作。DOM・3Dmol.js・Colab のコールバックの代用品を node で動かし、各ツールのクリック・ドラッグ・キー・入力欄の操作で Python 側へ送る内容（元素・結合・電荷・原子団・選択と平行移動・消しゴム・数値調整・ラベル入替）、表示の回転・移動・拡大、通信の失敗の表示を検証する。原子の当たり判定は代用品の座標での確認で、実際の 3Dmol.js との組み合わせは Colab 実機で確認する。node がない環境ではスキップする。

- `test_optimize_writer.py`

	対象: `pyscf_backend.optimize` の履歴記録の補助処理（コールバックの別名のキーと失敗時の警告）と `pyscf_backend.writer_molden.write_molden`（実物の PySCF。簡便関数がない場合の書出しを含む）。

- `test_builder_screen.py`

	対象: `gui.builder_screen`・`gui.builder_view`・`gui.builder_editor.js`(ファイル読込、ダウンロード名の既定(アップロードしたファイル名から拡張子を除いた名前。読み込めないときは変えない。プレースホルダーは`input`のまま)、操作の反映、「①」への設定、ダウンロード、JavaScriptの構文)。選んだ原子の数値は、`BuilderPanel`の`measure_selection`(2・3・4個、構造が変わらないこと、求められない選択の説明)、`StructurePreview`(結合の推定、コールバック名の受け渡し、2・3・4個の結合長・結合角・二面角と符号、2・3・4個以外、求められない配置・範囲外・重複の説明、最後に作った表示の座標を使うこと、表示前や別の種類の要求の無視、Colab以外ではコールバックなし)、`measure_selection_response`で確認する。nodeがあれば、`builder_editor.js`を、DOM・3Dmol.js・Colabのコールバックの代用品で動かして、原子の選択から数値の表示までの流れ(表示専用: クリックで1個・Shift/Ctrl/Commandで追加と解除・何もない場所で全解除・5個以上は何も出さない・エラーは赤字。構造選択: 1個ずつ選んだ場合の表示)を確認する。実際のブラウザ・3Dmol.jsでのクリック・ドラッグ(当たり判定)は対象外で、Colab実機で確認する。

- `test_gamess_input.py`

	対象: `common_backend.gamess_input`(書き出しと読み込みの往復、列の位置と行の長さ、基底関数の書き方、エラー)。

- `test_colab_runtime.py`

	対象: `config/colab_runtime.yaml` と `ColabApp.ipynb`, `ColabApp_UMA.ipynb`。記録の Python の版が互いに合うこと、単体テストの Python が記録の版であること、ランタイムの版を固定していないこと、環境確認セルがコード取得の後・インストールの前にあることを検証する。

- `test_colab_widgets.py`

	対象: `gui.colab_widgets.parse_dropped_payload`, `build_drop_zone_html`, `check_safe_id`。許可拡張子、Base64、サイズ制限、ディレクトリ部分の除去、HTML 識別子の安全性を検証する。

- `test_config_loader.py`

	対象: `common_backend.config_loader.load_yaml`, `CONFIG_DIR`, `PROJECT_ROOT`。`config/` の場所、YAML の読込み、存在しないファイルのエラー、`pyscf_backend`・`uma_backend` が `load_yaml`・`CONFIG_DIR`・`PROJECT_ROOT` を再エクスポートしていないことを検証する。

- `test_ase_bridge.py`

	対象: `common_backend.ase_bridge.structure_to_atoms`。ASE を代用のモジュールに差し替えて、元素記号と座標が渡ること、入力の構造と座標を共有しないこと、電荷・スピン多重度を設定しないこと、ASE 未導入時に `ImportError` になることを検証する。ASE が入っている環境では、本物の `Atoms` でも確認する(入っていなければ、この部分だけスキップ)。構造は、実物の `common_backend.io_reader.Structure` で作る。

- `test_cube.py`

	対象: `common_backend.cube.max_abs_value`。PySCF を実行せず、cube ファイルの値の最大絶対値、ヘッダー部分の値を数えないこと、値がないときの 0.0、原子数が負のヘッダーを検証する。

- `test_dev_env.py`

	対象: `scripts/setup_dev_env.sh`。`--dry-run`で、どのブランチでも`main`のlockを使うこと、Macに入れられないパッケージの除外、ローカルバージョンの除去、2つのlockの統合、下限より古いlockの版を使わないこと、`ipython`・`ipywidgets`の追加、lockがない場合の代用、引数・Python・設定のエラーを検証する。実際のインストールは、PyPIに接続せず、手元に作ったwheelとsdistで、ビルド済みパッケージの優先と警告、`pyscf`をソースビルドしないこと、有効にした`.venv`の作り直しを検証する。Macでの実際のパッケージの取得は対象外。bash・gitがない環境ではスキップする。

- `test_elements.py`

	対象: `common_backend.elements.ATOMIC_NUMBERS`。H〜Xe の 54 元素、原子番号の連続性、代表的な元素、元素記号の表記、Xe より重い元素を含まないこと、`io_reader`・`analysis_pyscf` が自前の表を持たず、表の全元素で軌道の数え上げができることを検証する。

- `test_energy.py`

	対象: `common_backend.energy.relative_energies_kcal`, `HARTREE_TO_KCAL_MOL`, `HARTREE_TO_EV`。最後の点を基準にした相対エネルギー[kcal/mol]、空のリスト・NaN のエラー、換算係数を検証する。

- `test_energy_plot.py`

	対象: `gui.energy_plot.nice_ticks`, `build_energy_plot_html`。目盛り、SVG の点・選択マーカー・ツールチップ・クリックコールバック、識別子の安全性、`colab_widgets` との分離、換算・相対エネルギーが `common_backend.energy` にだけ定義されていること（`gui.energy_plot` は同じ関数を使うだけ）を検証する。

- `test_engine.py`

	対象: `pyscf_backend.engine`。遷移金属の判定（各周期の d ブロック元素と、隣接する主族元素の区別）、GPU ランタイムの判定が `engine` に残っていないこと、`build_mole`（電荷・スピン・デカルト型の基底）、`build_scf`（閉殻・開殻、HF・B3LYP、GPU4PySCF がある場合と初期化に失敗した場合）、`run_scf`（再試行と `SCFConvergenceError`、初期密度行列）、`to_numpy`（GPU 配列の転送）を検証する。Mole・SCF は実物の PySCF で構築し（ない環境ではスキップ）、GPU4PySCF は代用品に差し替える。

- `test_freq.py`

	対象: `pyscf_backend.freq.FrequencyResult`, `run_frequency_analysis`, `_signed_wavenumber`。実物の PySCF で、水（HF/STO-3G）の Hessian・調和振動数・熱力学量を実際に計算して、振動数と基準振動モードの取り出し（PySCF を直接呼んだ結果との一致）、熱力学量（ZPE・自由エネルギー・温度）の格納、結果が共通の親クラスの子であることを検証する。虚振動は、鞍点である直線の水で実際に出し、2 個の虚振動が負の値で数えられ、注意文が出ることを検証する（PySCF は虚振動を複素数で返す）。熱力学量の計算に失敗したときも振動数が残ること（部分的な値を残さない）と、PySCF の版によるキー名の違いは、実物の `pyscf.hessian.thermo` の関数だけを差し替えて検証する。PySCF が入っていない環境では、PySCF を使うテストだけをスキップする。

- `test_githooks.py`

	対象: `.githooks/`の4つのファイル。実行権限とシバン行の確認に加え、一時的なgitリポジトリ(利用者のgit設定の影響を受けないよう、`HOME`を差し替える)で、`main`上で`AGENTS.md`を追跡したコミットの拒否、`develop`上のコミットの許可、`develop`→`main`のマージ(`--no-ff --no-commit`)が`git rm --cached`の後にだけ成功すること、自動コミットされるマージの拒否、`main`・注釈付きタグのpushの中止、`develop`のpushの許可、削除のpushが妨げられないことを検証する。gitが使えない環境では、動作の検証だけスキップする。

- `test_geometry.py`

	対象: `common_backend.geometry.bond_distance`, `bond_angle_deg`, `dihedral_deg`, `measure_selection`, `DISTANCE`, `ANGLE`, `DIHEDRAL`。3-4-5 の三角形、直角・正三角形・直線・折り返しの角、シス（0°）・トランス（180°）・±90°の二面角（IUPAC の符号）、順序の反転、一直線上・同じ位置の原子の `ValueError`、選択した原子の数と種類の対応（2・3・4 個以外は `None`）、番号の範囲外・重複を検証する。ASE が入っていれば、ランダムな配置で、実物の ASE（`get_distance`・`get_angle`・`get_dihedral`）と照合する（ASE が入っていない環境では、その部分だけスキップする）。

- `test_gui_input.py`

	対象: `gui.inputs.extract_uploaded_file`, `load_uploaded_structure`, `format_charge`, `parse_charge`, `ChargeInputError`。実物の ipywidgets 8.x の `FileUpload` で、アップロードされたファイルの取り出し（辞書のタプル・bytes への変換・先頭のファイル・何も選んでいない状態）とドロップ入力の優先順位を検証する。今の ipywidgets が作らない形の value（7.x の辞書形式・属性を持つオブジェクト・想定外の型・空の値のうちタプル以外）だけは、`SimpleNamespace` で代用する。構造の読込みと検証の順序・一時ファイルの拡張子と後始末、電荷の正負の表示・全角数字・Unicode のマイナス・空白・無効値を検証する。`load_uploaded_structure` は `io_reader` の関数を差し替え、受け渡しだけを確認する。 `read_uploaded_structure`（一時ファイルの拡張子・後始末・検証をしないこと）と `describe_structure` も検証する。構造は、実物の `common_backend.io_reader.Structure` で作る。ipywidgets が入っていない環境では、`FileUpload` を使うテストだけをスキップする。

- `test_gui_output.py`

	対象: `gui.outputs.sanitize_filename_stem`, `default_download_stem`, `xyz_download_items`, `single_point_download_items`。ファイル名の禁止文字除去、日本語名、既定の結果名、ダウンロード項目の形を検証する。

- `test_gui_parts.py`

	対象: `gui.parts.dropdown_from_list`; `StructureFileInput.__init__`, `_on_file_dropped`, `_on_upload_changed`, `read`; `EnergyStructureViewer.__init__`, `show`, `_show_structure_at_step`, `_draw_energy_plot`, `_on_slider_changed`, `_on_plot_clicked`; `VibrationViewer.__init__`, `setup`, `_on_button_clicked`; `DownloadPanel.__init__`, `show`; `ChargeInput.__init__`, `_on_text_changed`, `_step`; `MultiplicityInput.__init__`, `value`。Colab／非 Colab 入力、SVG コールバック、エネルギーと座標の対応、スライダー同期、描画失敗表示、振動モード、ダウンロード名と再描画、電荷入力の整形・無効値の巻き戻し・±1 ボタン、多重度入力の値の取得を検証する。構造表示は、渡された関数（`structure_renderer`）で作ること（元素記号と、表示するステップの座標が渡ること、ステップの切替で作り直されること、省略時は原子を選択できない既定の表示になること、原子の選択用のコールバックを部品が登録しないこと。`TestEnergyStructureViewerRenderer`）を検証する。受け取った構造の自動表示（ドロップ・ボタン、概要、読み込めない内容の説明、表示の失敗がファイルの受取りを妨げないこと）、`EnergyStructureViewer`・`VibrationViewer`・`DownloadPanel` の `reset`、`VibrationViewer.setup` による前回のアニメーションの消去も検証する。
Colab では、ファイル選択ボタンが画面に置かれていないこと（ドロップ領域だけ）、説明文が「枠をクリック」を案内すること、最後にドロップしたファイルが使われることを、Colab 以外では、ファイル選択ボタンが最初のウィジェットで、選んだファイルの読込み・構造の表示が動くことを検証する。最適化結果・振動数解析の結果は、実物の共通のクラス（`common_backend.optimization.OptimizationResult`・`common_backend.vibration.FrequencyResult`）で作る（`gui` は計算エンジンのパッケージを使わないため、親クラスを使う）。

- `test_io_reader.py`

	対象: `common_backend.io_reader.read_xyz`, `read_structure`, `validate_structure`, `validate_charge_and_multiplicity`, `Structure`, `StructureError`。XYZ の読込み、元素記号正規化、異常入力、原子重なり、電荷・多重度の整合、拡張子振り分け、実物の ASE による `.com`・`.gjf`・`.pdb` の読込みとエラーを検証する。

- `test_config.py`

	対象: `common_backend.config_loader.load_yaml` と `config/purposes.yaml`, `functionals.yaml`, `basis_sets.yaml`, `defaults.yaml`。PySCF 用 YAML の必須キー、計算目的ごとの振動数計算の可否、HF/B3LYP、基底関数、既定値を検証する。

- `test_notebooks_hidden_code.py`

	対象: `ColabApp.ipynb`, `ColabApp_UMA.ipynb`。すべてのコードセルが `cellView: form` と先頭行の `#@title 題名` を持ち（コード非表示）、題名が重複せず、セル ID が保持されていることを検証する。

- `test_notebooks_structure.py`

	対象: `ColabApp.ipynb`, `ColabApp_UMA.ipynb`。コードセルの題名の番号が、PySCF 版は 1-a〜1-c・2-a〜2-c・3〜5、UMA 版は 1-a〜1-c・2・3-a〜3-c・4〜6 の順に並び、すべてのコードセルが Python として構文上正しいことを検証する。1-a のセルが先頭のコードセルでブランチ・タグの一覧（`git ls-remote`）を `fail()` からだけ表示すること、ウィジェットを表示する準備のセル（`enable_custom_widget_manager`）がインストールのセルより後で `II. Execution Section` より前にあることも検証する。

- `test_optimization.py`

	対象: `common_backend.optimization.OptimizationResult`、および、その子クラス `pyscf_backend.optimize.OptimizationResult`・`uma_backend.uma_optimize.OptimizationResult`（`final_fmax` を含む）。空の状態、インスタンス間でリストを共有しないこと、子クラスが共通の項目を親から引き継ぎ、エンジン固有の項目だけを足していること（PySCF 版と UMA 版が、お互いの項目を持たないこと）、どちらのエンジンの結果も、共通の出力関数（`common_backend.writer_xyz.write_optimization_outputs`）が同じように受け取れることを検証する。PySCF・ASE・UMA は使わない。

- `test_pipeline.py`

	対象: `pyscf_backend.pipeline.CalculationSettings`, `CalculationResult`, `SinglePointCalculationResult`, `PURPOSE_HANDLERS`, `run_calculation`。2 通りで検証する。(1) `engine`・`optimize`・`freq`・`writer_molden`・`runtime` の関数だけを差し替え、段階の呼出し順序と引数（再計算は常に CPU、最適化時の密度行列を初期値に渡す）、振動数計算の有無、GPU の自動判定と明示指定、原子数の注意の閾値、遷移金属の拒否（計算前）、段階の例外がそのまま送出されること、出力ファイルの名前と中身、ログの内容を検証する。分子は実物の `pyscf.gto.Mole`、SCF オブジェクトは計算していない実物の RHF、構造・最適化結果・振動数結果は、実物のクラス（`common_backend.io_reader.Structure`・`pyscf_backend.optimize.OptimizationResult`・`pyscf_backend.freq.FrequencyResult`）を使う。(2) 実際の計算（`TestRealCalculation`）: 少し歪めた水（HF/3-21G）の構造最適化・CPU での再計算・振動数計算・出力（xyz・トラジェクトリ・molden）を、PySCF と geomeTRIC で、差し替えずに実際に走らせる（約 3 秒）。収束した構造（O-H 約 0.967 Å、H-O-H 約 108°）、虚振動がないこと、ZPE、出力ファイルの中身、ログ（熱力学量を含む）を検証する。最大ステップ数を1にした実際の計算（`TestRealUnconvergedOptimization`）で、未収束の結果と警告も検証する。最適化の内部で `TypeError` が発生した場合に、再実行せず `RuntimeError` にすることも検証する（`TestOptimizationFailure`）。(1) では、未収束の警告と xyz のコメント、熱力学量のログも検証する。一点計算は、(1) で最適化と振動数解析を呼ばないこと・出力ファイル・GPU の密度行列の受渡しと失敗時の切替・未対応の計算目的を、(2) で水のエネルギーが PySCF の直接の計算と一致し、構造が変わらないことを検証する。GPU4PySCF を使う計算は、Colab 実機で確認する。PySCF・geomeTRIC が入っていない環境では、このファイルのテストをスキップする（遷移金属の拒否など PySCF を使わない部分を含む。）。

- `test_purposes.py`

	対象: `common_backend.purposes.validate_purpose_handlers`。一致する場合と、関数がない・設定にない・重複した `key` の拒否を検証する。

- `test_purpose_views.py`

	対象: `gui.purpose_views.create_views`。`config/purposes.yaml` の全ての `key` に表示があること、結果がない状態での `reset` を、実物の ipywidgets で検証する。ライブラリがない環境ではスキップする。

- `test_pyscf_screen.py`

	対象: `gui.pyscf_screen.build_app`。実物の ipywidgets で画面を組み立て（`screen_harness.py`）、構造最適化の収束・未収束に応じた完了時の表示、一点計算を選んだときの振動数計算の無効化・結果の表示欄の切り替え・ダウンロード項目、分子軌道・原子電荷の表示と次の計算での消去、例外の種類ごとのエラー表示、構造ビルダーから受け取った構造・電荷・多重度を検証する（エラー表示の確認以外の計算は実物の PySCF・geomeTRIC）。必要なライブラリがない環境ではスキップする。

- `test_pyscf_notebook.py`

	対象: `ColabApp.ipynb` の「2-b」・「2-c」セル。確認済みの環境かどうかに応じた版の固定と、lock ファイルの書き分けも検証する。pip・nvidia-smi・GPU の動作確認のコマンドと導入済みパッケージの一覧を差し替えて実行し、CuPy が複数あるときに全て削除してから `cupy-cuda12x` を入れ直すこと、`cupy-cuda12x` だけのときは変更しないこと、GPU の動作確認に失敗したときに GPU4PySCF を削除することを検証する。実際の GPU での動作は Colab 実機で確認する。

- `test_uma_screen.py`

	対象: `gui.uma_screen.build_app`。実物の ipywidgets で画面を組み立て（`screen_harness.py`）、`uma_backend.uma_pipeline.run_calculation` を差し替えて、構造最適化の収束・未収束に応じた完了時の表示、例外の種類ごとのエラー表示、構造ビルダーから受け取った構造・電荷・多重度を検証する（UMA・ASE の計算は行わない）。必要なライブラリがない環境ではスキップする。

- `test_plot_common.py`

	対象: `gui.plot_common.atomic_charges_table_html`, `_charge_gradient_color`, `add_atom_charge_labels`, `add_atom_charge_spheres`, `render_charges`, `render_single_structure`, `render_vibration`。電荷表の HTML、正・中性・負の色、原子ごとのラベル・球の追加（位置・色・ファンデルワールス半径・電荷による大きさの変化）は、呼び出しを記録するテスト用のクラス（`FakeView`）で検証する。`render_charges`・`render_single_structure`・`render_vibration` は、実物の py3Dmol で `view` を作り、それが組み立てた JavaScript（`startjs`）の呼び出しと引数（球・ラベルの数と色、フレーム数、アニメーションの設定、虚振動のラベル）を検証する。`render_single_structure` が原子を選択するスクリプトを含まないことも検証する（原子を選択できる表示は、`builder_screen.StructurePreview` に統一した）。`plot_common` が計算エンジンのパッケージを import していないことも検証する。ブラウザ上での実際の 3D 表示は、Colab 実機で確認する。py3Dmol が入っていない環境では、それを使うテストだけをスキップする。

- `test_package_layering.py`

	対象: リポジトリのパッケージ構成と、import の依存の向き。ルート直下に `.py` が無いこと、`qchem_colab_app` の下が `common_backend`・`builder_backend`・`gui`・`pyscf_backend`・`uma_backend` だけであること、最上位と各パッケージの `__init__.py` が何も import しない（再エクスポートをしない）こと、各パッケージが許された依存先（`gui` → `pyscf_backend`・`uma_backend`・`builder_backend` → `common_backend`）だけを import していること（関数の中の import も含む。相対 import は不可）、バックエンドが `ipywidgets`・`IPython` を import しないこと、`gui` の共通部品が計算エンジンのパッケージを import せず、各画面が自分のエンジンだけを呼ぶこと、ノートブックが `gui` の画面・`uma_backend.uma_hf`・`common_backend.runtime` だけを import し、各ノートブックが自分の画面を1つだけ読み込むことを、ソースの構文解析で検証する（ipywidgets などが無くても動く）。

- `test_readme.py`

	対象: `README.md`, `common_backend.version.__version__`。README 冒頭の版数の表示、一対のコードフェンス、相対リンク、バッククォートで記載されたファイル、両 Colab ノートブックへのリンク、`README.md` に `build_notebook.py` が書かれていないことを検証する。

- `test_requirements.py`

	対象: `requirements.txt`, `requirements-uma.txt`。PySCF 用／UMA 用の必須パッケージ、PySCF 専用パッケージの UMA 側からの除外、`torch` と `ipywidgets` を requirements で固定しない方針を検証する。`plotly` と `kaleido` は、必須パッケージの検証対象に含めない。

- `test_runtime.py`

	対象: `common_backend.runtime.nvidia_gpu_detected`, `torch_cuda_available`, `current_environment`, `environment_report`, `choose_requirements_file`。記録との一致・不一致とlockファイルの有無によるファイルの選択、版の取得(Ubuntu・ローカルバージョンの除去・未導入)と、記録と同じ・違う場合の表示も検証する。`subprocess.run` を差し替え（戻り値は実物の `subprocess.CompletedProcess`）、`nvidia-smi` の成功・失敗・コマンド不在・タイムアウトで GPU 有無を正しく判定すること、実物の torch の `cuda.is_available` だけを差し替えて、CUDA の可否と、torch 未導入時の `False`、2 つの判定が独立であること(GPU ランタイムでも CPU 版の torch なら、前者だけが `True`)を検証する。torch が入っていない環境では、torch を使うテストだけをスキップする。

- `test_uma_config.py`

	対象: `common_backend.config_loader.load_yaml` と `config/uma_defaults.yaml`, `uma_models.yaml`。UMA の GUI・タスク・最適化・振動数・検証設定、推論モード（`uma.inference_settings`）が `uma_engine.INFERENCE_SETTINGS` のどれかで、T4 でも動くモードであること、`requirements-uma.txt` の `fairchem-core` の下限がその名前を受け付ける版（2.27 以上）であること、モデルキーの一意性と非推奨モデルの除外、存在しない YAML のエラーを検証する。

- `test_uma_engine.py`

	対象: `uma_backend.uma_engine.INFERENCE_SETTINGS`, `describe_device`, `load_predictor`, `clear_predictor_cache`, `build_atoms`。CPU 警告、GPU の名前の表示（実物の torch の `cuda.get_device_name` だけを差し替える）、`fairchem` 未導入時の準備エラー、ゲート付きモデルの拒否が `uma_hf.UmaSetupError` になること、他の例外は包まないこと、モデル名・デバイス・推論モード（省略時は設定ファイルの値）が fairchem に渡ること、同じモデル・デバイス・推論モードは 1 回だけ読み込むこと、`ValueError`・`TypeError` が準備の問題（`UmaSetupError`）として報告されること、未知の推論モードを fairchem を使う前に拒否することを、実物の fairchem の `pretrained_mlip.get_predict_unit`（モデルを取得する関数）だけを差し替えて検証する（Hugging Face への接続・ダウンロードはしない）。認証関連の名前が `uma_engine` に残っていない（再エクスポートされていない）こと、デバイスを選ぶ関数が `uma_engine` に残っていないことも検証する。`build_atoms` は、実物の ASE の `Atoms` と、`ase_bridge` の本物の変換で、電荷・スピン多重度が `atoms.info` に整数で入ることを検証する。ASE・torch・fairchem が入っていない環境では、それを使うテストだけをスキップする。

- `test_uma_hf.py`

	対象: `uma_backend.uma_hf.login_with_token`, `login_from_environment`, `has_hf_token`, `explain_hf_error`, `check_model_access`, `UmaSetupError`。Hugging Face トークンの空値・環境変数処理・非保持、ゲート付きモデル・HTTP エラーの説明、ログインとアクセス確認（`huggingface_hub` は代用品に差し替える）を検証する。

- `test_uma_freq.py`

	対象: `uma_backend.uma_freq.run_frequency_analysis`。ASE も UMA も使わず、バネのモデルの力を返す代用の Atoms・計算器で、二原子分子の振動数の個数、ZPE の Hartree・kcal/mol への換算、入力 Atoms 非変更、進捗通知、大きな虚振動と小さな虚振動での注意文の違い、原子 1 個のときの扱いを検証する。ASE が入っている環境では、さらに、結果を、ASE の`Vibrations`(EMT で緩和した Cu₂・Cu₃・Cu₄。ゼロ付近の並進・回転の値を除き、絶対値の大きい 3N-6 個[直線分子は 3N-5 個]と比較)と照合する(ASE が入っていない環境では、この部分だけスキップ)。

- `test_uma_pipeline.py`

	対象: `uma_backend.uma_pipeline.CalculationSettings`, `CalculationResult`, `run_calculation`。`uma_hf`・`uma_engine`・`uma_optimize`・`uma_freq`・`runtime` を代用の関数に差し替え、段階の呼出し順序と引数（タスク名は設定ファイルから）、振動数計算の有無と、最終構造に置いた複製への実行、デバイスごとの注意（CPU での低速）、収束しなかった場合の注意、原子数の注意の閾値、Hessian 進捗の報告間隔、アクセス権の確認が最初に行われること、段階の例外がそのまま送出されること、出力ファイルの名前と中身、計算ログへ渡す内容を検証する。構造・最適化結果・振動数結果は、実物のクラス（`common_backend.io_reader.Structure`・`uma_backend.uma_optimize.OptimizationResult`・`common_backend.vibration.FrequencyResult`）で作る（虚振動の数は、振動数から求まる）。

- `test_uma_notebook.py`

	対象: `ColabApp_UMA.ipynb` と `uma_backend.uma_notice.notice_text` が示す一次情報。ノートブックのメタデータ(T4 GPU の記録)、セル ID、保存出力、トークン非保存、トークン入力セルの順序、ライセンス案内（一次情報へのリンクと、引用の要否を利用者に委ねる文面。論文の書誌は載せない）の位置・内容を検証する。

- `test_uma_notice_report.py`

	対象: `uma_backend.uma_notice.notice_text`, `uma_backend.uma_report.build_log_text`, `uma_backend.uma_optimize.OptimizationResult`, `common_backend.vibration.FrequencyResult`。UMA の一次情報へのリンク（引用の要否は利用者に委ね、論文の書誌・URL は載せない）、計算条件、履歴、未収束表示、振動数、通知、秘匿情報を含まないログを検証する。最適化結果・振動数結果は、実物のクラスで作る（最終の最大力は、`fmax_history` の最後の値から求まる）。

- `test_uma_optimize.py`

	対象: `uma_backend.uma_optimize.run_geometry_optimization`, `OptimizationResult.final_fmax`。ASE EMT を使い、対応する最適化器の選択、収束・未収束、エネルギーの eV→Hartree 変換(換算係数を、このモジュールに持たず、`common_backend.energy.HARTREE_TO_EV`を使うこと)、重複しない履歴、入力 Atoms 非変更、進捗通知を検証する。

- `test_version_sync.py`

	対象: `common_backend.version.__version__`, `pyscf_backend`, `uma_backend`。`major.minor.patch` 形式のリリース番号であること、`pyscf_backend`・`uma_backend` が `__version__` を別に持たないことを検証する。

- `test_vibration.py`

	対象: `common_backend.vibration.compute_hessian_fd`, `harmonic_analysis`, `zero_point_energy_ev`, `FrequencyResult`。二原子・直線／非直線三原子・単原子の有限差分 Hessian、質量依存性、負の曲率、並進・回転除去、回転不変性、進捗通知、ZPE(虚振動を数えないこと)を、バネのモデルの解析解で検証する。結果の入れ物`FrequencyResult`は、空の状態、虚振動の数が振動数から求まること、ZPEの kcal/mol への換算を検証する。ASE が入っている環境では、さらに、`harmonic_analysis`の結果を、ASE の`VibrationsData.from_2d`(バネのモデルの Hessian)と照合する(ASE が入っていない環境では、この部分だけスキップ。ASE の返す値を比較用にそろえる補助関数は、ASE なしでも検証する)。

- `test_visualizer.py`

	対象: `pyscf_backend.visualizer_pyscf._mo_coeff_for_cube`, `render_orbital`。実物の PySCF（水 RHF/6-31G・メチルラジカル UHF/6-31G）で、閉殻の 2 次元の軌道係数、開殻（UHF）の 3 次元の係数、α・β の組から、α スピンの軌道を取り出すことを検証する。`render_orbital` は、実物の PySCF（cubegen）で cube ファイルを実際に作り、実物の py3Dmol が組み立てた JavaScript で、cube データの埋め込み、正・負の等値面（青・赤）、等値面の閾値が軌道の最大絶対値の割合（既定 12%）であること、割合を変えられること、開殻では α の係数を使うことを検証する。あわせて、原子電荷の描画関数や cube の読取りが、このモジュールに存在しないことも確認する。PySCF・py3Dmol が入っていない環境では、それを使うテストだけをスキップする。

- `test_writer_xyz.py`

	対象: `common_backend.writer_xyz.xyz_string`, `multiframe_xyz_string`, `write_final_structure`, `write_trajectory`, `write_optimization_outputs`。XYZ の形式、コメント、フレーム数、標準のファイル名と書出し先、最終構造がトラジェクトリの最終フレームと別でもよいことを検証する。最適化結果は、共通の親クラス `common_backend.optimization.OptimizationResult` の実物で作る。

### references

外部プロジェクト ColabReaction の notebook、利用者マニュアル、ライセンスの参照コピー。アプリケーションの実行時依存ではなく、UI・操作設計の比較資料としてのみ保管する。
