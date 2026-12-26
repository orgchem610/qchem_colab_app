"""
pyscf_backend.pipeline
--------------
PySCF版の「計算の流れ」をまとめたモジュール。

    検証済みの構造 → 遷移金属の確認 → 計算目的ごとの流れ(PURPOSE_HANDLERS)

    構造最適化        : 構造最適化(GPU4PySCF・CPUの自動切り替え) → 最終構造でのCPU上のSCF再計算
                        → (任意)振動数解析 → 出力ファイル(xyz・molden)の書き出し
    エネルギー一点計算: (GPUランタイムのみ)GPU4PySCFでのSCF → CPU上のSCF → 出力ファイル(xyz・molden)の書き出し

画面(ipywidgets)にも、アップロードされたファイルの扱いにも依存しない。画面に出す文面は、
log という関数(既定は print)を通して受け渡すため、GUI(gui/pyscf_screen.py)は log_output の中で
この関数を呼ぶだけでよく、ColabやPySCFなしでも、各段階の呼び出しの順序と受け渡しを
単体テストできる(engine・optimize・freq・writer_molden を差し替えて確認する)。

計算目的を追加するときは、config/purposes.yaml の項目、このファイルの PURPOSE_HANDLERS、
gui/purpose_views.py の create_views に、同じ key を登録する。

GUI側の責務(gui/pyscf_screen.py): 入力値の収集、アップロードされたファイルの読み込みと検証
(gui/inputs.load_uploaded_structure)、この関数の呼び出し、結果の表示、
例外の利用者向けメッセージへの変換。例外は、ここでは捕まえずにそのまま送出する。
"""

import os
import tempfile
import time
from dataclasses import dataclass

from qchem_colab_app.common_backend import energy, io_reader, runtime, single_point, version, writer_xyz
from qchem_colab_app.pyscf_backend import engine, freq as freq_module, optimize, writer_molden


@dataclass
class CalculationSettings:
    """利用者が指定する計算条件。"""
    charge: int
    multiplicity: int
    functional_key: str          # config/functionals.yaml の key
    basis_key: str               # config/basis_sets.yaml の key
    do_frequency: bool = True    # 構造最適化のあとに、振動数計算も行うか
    try_gpu: bool = None         # GPU4PySCFを試すか。None のときは、GPUランタイムかどうかを自動で判定する
    purpose_key: str = "geometry_optimization"   # config/purposes.yaml の key


@dataclass
class CalculationResult:
    """構造最適化の計算の結果と、書き出したファイルの場所。画面表示・ダウンロードに使う。"""
    structure: object            # common_backend.io_reader.Structure(読み込んだ構造)
    opt_result: object           # pyscf_backend.optimize.OptimizationResult
    final_mol: object            # 最適化後の構造の pyscf Mole
    mf_final: object             # 最終構造でCPU上で収束させたSCFオブジェクト
    freq_result: object          # pyscf_backend.freq.FrequencyResult(振動数計算をしなかった場合は None)
    final_symbols: list
    final_coords: list           # 単位 Å
    out_dir: str                 # 出力ファイルを書き出したフォルダ
    final_xyz_path: str
    traj_xyz_path: str
    molden_path: str
    total_seconds: float


@dataclass
class SinglePointCalculationResult:
    """エネルギー一点計算の結果と、書き出したファイルの場所。画面表示・ダウンロードに使う。"""
    structure: object            # common_backend.io_reader.Structure(読み込んだ構造)
    sp_result: object            # common_backend.single_point.SinglePointResult
    final_mol: object            # 計算した構造の pyscf Mole
    mf_final: object             # CPU上で収束させたSCFオブジェクト
    final_symbols: list
    final_coords: list           # 単位 Å
    out_dir: str                 # 出力ファイルを書き出したフォルダ
    xyz_path: str
    molden_path: str
    total_seconds: float


def _log_gpu_runtime(try_gpu, log):
    log("  GPUランタイム: " + (
        "検出されました(GPU4PySCFでの計算を試みます)" if try_gpu
        else "検出されませんでした(CPUで計算します)"))


def _run_final_scf(mol, functional_key, defaults, dm0):
    """CPU版PySCFでSCFを実行し、収束したSCFオブジェクトを返す。分子軌道・電荷・moldenの出力に使う。"""
    mf, _, _ = engine.build_scf(mol, functional_key, try_gpu=False)
    return engine.run_scf(mf, defaults, dm0=dm0)


def _gpu_initial_density(mol, functional_key, defaults, log):
    """GPU4PySCFでSCFを実行し、CPUでのSCFの初期値にする密度行列を返す。

    GPU4PySCFが使えない場合と、GPUでの計算に失敗した場合は、None を返す(CPUだけで計算する)。
    """
    mf, used_gpu, message = engine.build_scf(mol, functional_key, try_gpu=True)
    log(f"  {message}")
    if not used_gpu:
        return None
    try:
        mf = engine.run_scf(mf, defaults)
        return engine.to_numpy(mf.make_rdm1())
    except Exception as e:
        log(f"  [注意] GPUでのSCFに失敗したため、CPUだけで計算します。(内部エラー: {e})")
        return None


def _run_geometry_optimization(structure, mol, settings, defaults, try_gpu, log, t_total_start):
    """構造最適化の流れ。"""
    functional_key = settings.functional_key
    basis_key = settings.basis_key

    log("\n--- 構造最適化を開始します ---")
    _log_gpu_runtime(try_gpu, log)
    opt_result = optimize.run_geometry_optimization(mol, functional_key, defaults, try_gpu=try_gpu)
    log(f"  {opt_result.gpu_message}")
    log(f"  構造最適化 所要時間: {opt_result.elapsed_seconds:.1f} 秒"
        f"  (記録されたエネルギー点数: {len(opt_result.energies)})")
    if len(opt_result.energies) <= 1:
        log("  [注意] 記録されたエネルギー点数が非常に少ないため、"
            "エネルギー収束グラフが単調にならない可能性があります。"
            "qchem_colab_app/pyscf_backend/optimize.py の _make_callback() のキー名調整が"
            "必要かもしれません。")
    if not opt_result.converged:
        log(f"\n  [注意] 構造最適化が収束していません(上限: {defaults['geometry_optimization']['max_cycle']}ステップ)。\n"
            "  以降の結果(構造・振動数・熱力学量など)は途中の構造に対する値のため、最適化構造として使わないでください。\n"
            "  対策: ダウンロードしたxyzファイルを初期構造にして再計算する、または初期構造・電荷・スピン多重度を見直してください。")

    final_mol = opt_result.mol_final
    final_mol.cart = True  # 念のため明示(GaussView/MacMolPlt互換のデカルト型d/f軌道)
    natm = final_mol.natm
    log(f"\n--- 最終構造でCPU上のSCFを再計算しています(原子数: {natm})---\n"
        "  (分子軌道・電荷・moldenファイル出力等はCPU版PySCFで統一的に扱うため、\n"
        "   構造最適化にGPUを使った場合でもこの再計算はCPU上で行っています。\n"
        "   構造最適化時の密度行列を初期値として使うことで、通常より速く\n"
        "   収束するはずですが、原子数が多いほど時間がかかります)")
    t_cpu_scf_start = time.perf_counter()
    mf_final = _run_final_scf(final_mol, functional_key, defaults, opt_result.dm0_guess)
    log(f"  CPU再計算 所要時間: {time.perf_counter() - t_cpu_scf_start:.1f} 秒")

    freq_result = None
    if settings.do_frequency:
        if natm >= defaults["frequency"]["warn_natoms"]:
            log(f"\n  [注意] 原子数が{natm}と多いため、振動数計算(Hessian計算)は\n"
                "  CPU上でかなりの時間(数十分〜数時間程度)がかかる可能性があります。\n"
                "  Colabの接続が長時間の無出力状態で切断されることがあるため、\n"
                "  途中経過が出ない間もこのタブを開いたままにしておいてください。")
        log("\n--- 振動数計算を開始します ---")
        t_freq_start = time.perf_counter()
        freq_result = freq_module.run_frequency_analysis(mf_final, defaults)
        log(f"  振動数計算 所要時間: {freq_result.elapsed_seconds:.1f} 秒"
            f"(実測の壁時計時間: {time.perf_counter() - t_freq_start:.1f} 秒)")
        if freq_result.warning_message:
            log(f"  [注意] {freq_result.warning_message}")
        _log_thermochemistry(freq_result, defaults, log)

    total_seconds = time.perf_counter() - t_total_start
    label = "構造最適化 + 振動数計算" if settings.do_frequency else "構造最適化のみ"
    log(f"\n=== 合計所要時間({label}): {total_seconds:.1f} 秒 ===")

    out_dir = tempfile.mkdtemp(prefix="qchem_output_")
    final_symbols = [final_mol.atom_symbol(i) for i in range(final_mol.natm)]
    final_coords = [list(c) for c in final_mol.atom_coords(unit="Angstrom")]

    status = "Optimized" if opt_result.converged else "NOT CONVERGED structure"
    xyz_comment = f"{status} by qchem_colab_app (v{version.__version__}, {functional_key}/{basis_key})"
    final_xyz_path, traj_xyz_path = writer_xyz.write_optimization_outputs(
        out_dir, final_symbols, final_coords, xyz_comment, opt_result)

    molden_path = os.path.join(out_dir, "final_structure.molden")
    writer_molden.write_molden(mf_final, molden_path)

    return CalculationResult(
        structure=structure, opt_result=opt_result, final_mol=final_mol, mf_final=mf_final,
        freq_result=freq_result, final_symbols=final_symbols, final_coords=final_coords,
        out_dir=out_dir, final_xyz_path=final_xyz_path, traj_xyz_path=traj_xyz_path,
        molden_path=molden_path, total_seconds=total_seconds)


def _run_single_point(structure, mol, settings, defaults, try_gpu, log, t_total_start):
    """エネルギー一点計算の流れ。構造は変えず、振動数計算もしない(settings.do_frequency は使わない)。"""
    functional_key = settings.functional_key
    basis_key = settings.basis_key

    log("\n--- エネルギー一点計算を開始します ---")
    _log_gpu_runtime(try_gpu, log)
    t_scf_start = time.perf_counter()
    dm0 = _gpu_initial_density(mol, functional_key, defaults, log) if try_gpu else None
    if dm0 is not None:
        log("  GPUで求めた密度行列を初期値にして、CPUでSCFを実行します(分子軌道・電荷・moldenの出力のためです)。")
    mf_final = _run_final_scf(mol, functional_key, defaults, dm0)

    sp_result = single_point.SinglePointResult()
    sp_result.symbols = [mol.atom_symbol(i) for i in range(mol.natm)]
    sp_result.coords = [list(c) for c in mol.atom_coords(unit="Angstrom")]
    sp_result.energy_hartree = float(mf_final.e_tot)
    sp_result.elapsed_seconds = time.perf_counter() - t_scf_start
    log(f"  SCF 所要時間: {sp_result.elapsed_seconds:.1f} 秒")
    log(f"\n全エネルギー: {sp_result.energy_hartree:.8f} Hartree"
        f"({sp_result.energy_hartree * energy.HARTREE_TO_EV:.6f} eV)")

    out_dir = tempfile.mkdtemp(prefix="qchem_output_")
    xyz_comment = (f"Single point by qchem_colab_app (v{version.__version__}, {functional_key}/{basis_key}, "
                   f"charge={settings.charge}, multiplicity={settings.multiplicity}) "
                   f"E = {sp_result.energy_hartree:.8f} Hartree")
    xyz_path = os.path.join(out_dir, "single_point_structure.xyz")
    writer_xyz.write_final_structure(sp_result.symbols, sp_result.coords, xyz_path, xyz_comment)
    molden_path = os.path.join(out_dir, "single_point.molden")
    writer_molden.write_molden(mf_final, molden_path)

    total_seconds = time.perf_counter() - t_total_start
    log(f"\n=== 合計所要時間(エネルギー一点計算): {total_seconds:.1f} 秒 ===")

    return SinglePointCalculationResult(
        structure=structure, sp_result=sp_result, final_mol=mol, mf_final=mf_final,
        final_symbols=sp_result.symbols, final_coords=sp_result.coords, out_dir=out_dir,
        xyz_path=xyz_path, molden_path=molden_path, total_seconds=total_seconds)


# 計算目的(config/purposes.yaml の key)ごとに、実行する関数
PURPOSE_HANDLERS = {
    "geometry_optimization": _run_geometry_optimization,
    "single_point": _run_single_point,
}


def run_calculation(structure, settings, defaults, log=print):
    """PySCF版の計算を、最初から最後まで実行して、結果を返す。

    Parameters
    ----------
    structure : common_backend.io_reader.Structure(読み込みと入力検証が済んだ構造)
    settings : CalculationSettings
    defaults : config/defaults.yaml を読み込んだ辞書
    log : 進捗・注意を1行(または複数行)の文字列で受け取る関数(既定は print)

    Returns
    -------
    CalculationResult(構造最適化)または SinglePointCalculationResult(エネルギー一点計算)

    Raises
    ------
    ValueError : 対応していない計算目的のとき
    io_reader.StructureError : 遷移金属を含む構造など、このバージョンで扱えない入力のとき
    engine.SCFConvergenceError : SCFが収束しなかったとき
    RuntimeError : 構造最適化の計算に失敗したとき(optimize が送出する)

    構造最適化が未収束の場合は例外にせず、警告を log に渡して、途中の構造で後続の処理を続ける
    (結果の opt_result.converged が False になる)。
    """
    t_total_start = time.perf_counter()
    handler = PURPOSE_HANDLERS.get(settings.purpose_key)
    if handler is None:
        raise ValueError(f"計算目的 '{settings.purpose_key}' には対応していません。")
    try_gpu = settings.try_gpu if settings.try_gpu is not None else runtime.nvidia_gpu_detected()

    if engine.contains_transition_metal(structure):
        raise io_reader.StructureError(
            "アップロードされた構造に遷移金属元素が含まれています。\n"
            "現在のPySCF版は、遷移金属の計算に対応していません。\n"
            "今後のバージョンでECP付き基底関数(LANL2DZ等)を追加予定です。"
        )

    mol = engine.build_mole(structure, settings.charge, settings.multiplicity, settings.basis_key)
    return handler(structure, mol, settings, defaults, try_gpu, log, t_total_start)


def _log_thermochemistry(freq_result, defaults, log):
    """ZPEと自由エネルギーを log に渡す。求められなかった場合は何もしない(理由は warning_message にある)。"""
    zpe = freq_result.zpe_hartree
    if zpe is None:
        return
    lines = [
        f"\n--- 熱力学量({freq_result.temperature_K} K、{defaults['frequency']['pressure_Pa']} Pa)---",
        f"  ゼロ点振動エネルギー ZPE: {zpe:.6f} Hartree({zpe * energy.HARTREE_TO_KCAL_MOL:.2f} kcal/mol)",
        f"  自由エネルギー G(電子エネルギーを含む): {freq_result.gibbs_hartree:.6f} Hartree",
        "  (理想気体・剛体回転子・調和振動子の近似による値です)",
    ]
    if freq_result.n_imaginary > 0:
        lines.append("  虚振動のモードは、これらの値に含まれていません。")
    log("\n".join(lines))
