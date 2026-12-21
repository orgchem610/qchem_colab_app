"""
tests/test_dev_env.py
---------------------
scripts/setup_dev_env.sh(手元のMacの単体テスト用の仮想環境を、`main`のlockファイルから作るスクリプト)の
単体テスト。一時的なGitリポジトリ(`origin`・`main`・`develop`)を作り、`--dry-run`で、入れるパッケージの一覧を確認する。
実際のインストール(pip・仮想環境の作成)は、時間とネットワークが必要なため、手元のMacで実行して確認する。
bash・gitがない環境では、スキップする。
"""

import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPT = os.path.join(REPO_ROOT, "scripts", "setup_dev_env.sh")

LOCK = """# PySCF版のlock
pyscf==2.14.0
geometric==1.1.1
ase==3.29.0
numpy==2.0.2
gpu4pyscf-cuda12x==1.4.0
cupy-cuda12x==13.3.0
torch==2.13.0+cu128
"""
UMA_LOCK = """fairchem-core==2.27.0
ase==3.29.0
numpy==2.1.0
huggingface_hub==1.23.0
nvidia-cublas-cu12==12.8.4.1
PyYAML==6.0.3  # コメント
"""
REQUIREMENTS = "pyscf>=2.9\nase>=3.22\n"
REQUIREMENTS_UMA = "fairchem-core>=2.27,<3\nase>=3.22\n"


def _make_wheel(directory, name, version):
    """中身のない、最小の wheel(ビルド済みパッケージ)を作る。"""
    dist = f"{name}-{version}.dist-info"
    files = {
        f"{name}/__init__.py": "",
        f"{dist}/METADATA": f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n",
        f"{dist}/WHEEL": "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        f"{dist}/RECORD": "",
    }
    with zipfile.ZipFile(os.path.join(directory, f"{name}-{version}-py3-none-any.whl"), "w") as wheel:
        for path, text in files.items():
            wheel.writestr(path, text)


def _make_unbuildable_sdist(directory, name, version):
    """ビルドに失敗する sdist(ソースの配布物)を作る(Mac用のwheelがなく、ソースだけがある版の代わり)。"""
    with tarfile.open(os.path.join(directory, f"{name}-{version}.tar.gz"), "w:gz") as archive:
        for path, text in ((f"{name}-{version}/PKG-INFO", f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n"),
                           (f"{name}-{version}/setup.py", "raise SystemExit('cannot build')\n")):
            data = text.encode("utf-8")
            info = tarfile.TarInfo(path)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))


def _git(cwd, env, *args):
    subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True)


@unittest.skipUnless(shutil.which("bash") and shutil.which("git"), "bash・gitがないためスキップ")
class TestSetupDevEnv(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # 利用者のgit設定(コミットの署名など)の影響を受けないよう、HOMEを差し替える(test_githooks.py と同じ)
        self.env = {**os.environ, "HOME": tmp.name, "GIT_CONFIG_NOSYSTEM": "1", "PYTHON": sys.executable}
        origin = os.path.join(tmp.name, "origin.git")
        self.work = os.path.join(tmp.name, "work")
        subprocess.run(["git", "init", "--bare", "--quiet", origin], env=self.env, check=True)
        subprocess.run(["git", "clone", "--quiet", origin, self.work], env=self.env, check=True, capture_output=True)
        for key, value in (("user.email", "test@example.com"), ("user.name", "test")):
            self._git("config", key, value)
        self._git("checkout", "-q", "-b", "main")
        os.makedirs(os.path.join(self.work, "scripts"))
        shutil.copy(SCRIPT, os.path.join(self.work, "scripts", "setup_dev_env.sh"))
        self._write("requirements.txt", REQUIREMENTS)
        self._write("requirements-uma.txt", REQUIREMENTS_UMA)
        self._write("requirements-lock.txt", LOCK)
        self._write("requirements-uma-lock.txt", UMA_LOCK)
        self._git("add", "-A")
        self._git("commit", "-q", "-m", "main")
        self._git("push", "-q", "origin", "main")
        # lockファイルは`main`にだけある。作業中のブランチ(develop)には、存在しない
        self._git("checkout", "-q", "-b", "develop")
        self._git("rm", "-q", "requirements-lock.txt", "requirements-uma-lock.txt")
        self._git("commit", "-q", "-m", "develop")

    def _git(self, *args):
        _git(self.work, self.env, *args)

    def _write(self, name, text):
        with open(os.path.join(self.work, name), "w", encoding="utf-8") as f:
            f.write(text)

    def _run(self, *args):
        return subprocess.run(["bash", "scripts/setup_dev_env.sh", *args], cwd=self.work, env=self.env,
                              capture_output=True, text=True)

    def _packages(self, *args):
        result = self._run("--dry-run", *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.splitlines(), result.stderr

    def test_the_script_has_no_syntax_error(self):
        result = subprocess.run(["bash", "-n", SCRIPT], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_lock_files_of_main_are_used_from_any_branch(self):
        self.assertFalse(os.path.exists(os.path.join(self.work, "requirements-lock.txt")))
        packages, stderr = self._packages()
        for expected in ("pyscf==2.14.0", "geometric==1.1.1", "fairchem-core==2.27.0",
                         "huggingface_hub==1.23.0", "PyYAML==6.0.3"):
            self.assertIn(expected, packages)
        self.assertIn("origin/main の requirements-lock.txt を使います", stderr)

    def test_packages_that_cannot_be_installed_on_a_mac_are_excluded(self):
        packages, stderr = self._packages()
        names = [p.split("=")[0] for p in packages]
        for excluded in ("gpu4pyscf-cuda12x", "cupy-cuda12x", "nvidia-cublas-cu12"):
            self.assertNotIn(excluded, names)
            self.assertIn(f"除外(Macに入れられない): {excluded}", stderr)

    def test_local_version_labels_are_removed(self):
        packages, _ = self._packages()
        self.assertIn("torch==2.13.0", packages)
        self.assertFalse([p for p in packages if "+" in p])

    def test_the_newer_version_is_used_when_the_two_lock_files_differ(self):
        packages, stderr = self._packages()
        self.assertIn("numpy==2.1.0", packages)
        self.assertNotIn("numpy==2.0.2", packages)
        self.assertIn("numpy の版が、2つのlockファイルで違います", stderr)

    def test_a_package_in_both_lock_files_with_the_same_version_is_listed_once(self):
        packages, stderr = self._packages()
        self.assertEqual(packages.count("ase==3.29.0"), 1)
        self.assertNotIn("ase の版が", stderr)

    def test_comments_and_blank_lines_are_ignored(self):
        packages, _ = self._packages()
        self.assertFalse([p for p in packages if "#" in p or not p.strip()])

    def test_requirements_of_the_current_branch_are_used_when_main_has_no_lock_file(self):
        self._git("checkout", "-q", "main")
        self._git("rm", "-q", "requirements-lock.txt", "requirements-uma-lock.txt")
        self._git("commit", "-q", "-m", "no lock")
        self._git("push", "-q", "origin", "main")
        self._git("checkout", "-q", "develop")
        packages, stderr = self._packages()
        self.assertIn("fairchem-core>=2.27,<3", packages)
        self.assertIn("origin/main に requirements-lock.txt がない", stderr)

    def test_a_dry_run_does_not_create_the_virtual_environment(self):
        self._packages()
        self.assertFalse(os.path.exists(os.path.join(self.work, ".venv")))

    def test_packages_for_the_unit_tests_are_added(self):
        packages, _ = self._packages()
        self.assertIn("ipython", packages)
        self.assertIn("ipywidgets", packages)

    def test_a_lock_version_below_the_requirement_is_not_used(self):
        self._write("requirements.txt", "pyscf>=2.9\nase>=3.30\n")
        packages, stderr = self._packages()
        self.assertIn("ase", packages)
        self.assertNotIn("ase==3.29.0", packages)
        self.assertIn("下限 3.30 より古い", stderr)

    def test_an_unknown_option_is_rejected(self):
        result = self._run("--unknown")
        self.assertEqual(result.returncode, 2)
        self.assertIn("不明な引数", result.stderr)

    def test_a_missing_python_is_reported_with_the_install_command(self):
        env = {**self.env, "PYTHON": "python-that-does-not-exist"}
        result = subprocess.run(["bash", "scripts/setup_dev_env.sh", "--dry-run"], cwd=self.work, env=env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("brew install python@", result.stderr)

    def _run_without_python_variable(self, *args):
        env = {key: value for key, value in self.env.items() if key != "PYTHON"}
        return subprocess.run(["bash", "scripts/setup_dev_env.sh", *args], cwd=self.work, env=env,
                              capture_output=True, text=True)

    def test_the_python_version_is_read_from_the_runtime_config(self):
        # runtime.python(メジャー.マイナー)を使う。expected_environment の python(完全な版)は使わない
        os.makedirs(os.path.join(self.work, "config"), exist_ok=True)
        self._write("config/colab_runtime.yaml",
                    'runtime:\n  label: "x"\n  python: "9.99"\nexpected_environment:\n  python: "9.99.1"\n')
        result = self._run_without_python_variable("--dry-run")
        self.assertEqual(result.returncode, 1)
        self.assertIn("python9.99 が見つかりません", result.stderr)
        self.assertIn("brew install python@9.99", result.stderr)

    def test_a_missing_runtime_config_is_reported_when_python_is_not_given(self):
        result = self._run_without_python_variable("--dry-run")
        self.assertEqual(result.returncode, 1)
        self.assertIn("config/colab_runtime.yaml がない", result.stderr)

    def test_an_unreadable_python_version_in_the_config_is_reported(self):
        os.makedirs(os.path.join(self.work, "config"), exist_ok=True)
        self._write("config/colab_runtime.yaml", 'runtime:\n  label: "x"\nexpected_environment:\n  python: "3.12.13"\n')
        result = self._run_without_python_variable("--dry-run")
        self.assertEqual(result.returncode, 1)
        self.assertIn("runtime.python", result.stderr)


def _can_make_virtual_environments():
    try:
        import ensurepip  # noqa: F401
        import venv  # noqa: F401
    except ImportError:
        return False
    return True


@unittest.skipUnless(shutil.which("bash") and shutil.which("git") and _can_make_virtual_environments(),
                     "bash・git・venvがないためスキップ")
class TestInstallPrefersBuiltPackages(unittest.TestCase):
    """実際のインストール。PyPIには接続せず、手元のフォルダ(wheelとsdist)だけを、パッケージの置き場にする。"""

    def setUp(self):
        base = TestSetupDevEnv("test_the_script_has_no_syntax_error")
        base.setUp()
        self.addCleanup(base.doCleanups)
        self.work, self.env = base.work, dict(base.env)
        self._write = base._write
        index = tempfile.TemporaryDirectory()
        self.addCleanup(index.cleanup)
        _make_wheel(index.name, "okpkg", "1.0")
        _make_wheel(index.name, "fakepkg", "1.0")               # Mac用のwheelがある、古い版
        _make_unbuildable_sdist(index.name, "fakepkg", "2.0")   # lockの版は、ソースだけで、ビルドできない
        self.env.update({"PIP_NO_INDEX": "1", "PIP_FIND_LINKS": index.name,
                         "PIP_DISABLE_PIP_VERSION_CHECK": "1"})
        base._git("checkout", "-q", "main")
        self._write("requirements-lock.txt", "okpkg==1.0\nfakepkg==2.0\n")
        self._write("requirements-uma-lock.txt", "okpkg==1.0\n")
        base._git("add", "-A")
        base._git("commit", "-q", "-m", "lock")
        base._git("push", "-q", "origin", "main")
        base._git("checkout", "-q", "develop")
        self._write("requirements.txt", "okpkg>=1.0\nfakepkg>=1.0\n")
        self._write("requirements-uma.txt", "okpkg>=1.0\n")
        for name in ("ipython", "ipywidgets"):
            _make_wheel(index.name, name, "1.0")
        self.index = index.name

    def _install(self, *args, env=None):
        return subprocess.run(["bash", "scripts/setup_dev_env.sh", *args], cwd=self.work, env=env or self.env,
                              capture_output=True, text=True)

    def _version(self, name):
        result = subprocess.run(
            [os.path.join(self.work, ".venv", "bin", "python"), "-c",
             f"import importlib.metadata as m; print(m.version('{name}'))"],
            capture_output=True, text=True)
        return result.stdout.strip()

    def test_a_version_without_a_built_package_is_replaced_by_an_older_built_one_with_a_warning(self):
        result = self._install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self._version("fakepkg"), "1.0")
        self.assertEqual(self._version("okpkg"), "1.0")
        self.assertIn("lockファイルの fakepkg==2.0 は入れられないため(Mac用のビルド済みパッケージがない場合など)、1.0 を入れました", result.stderr)
        self.assertNotIn("okpkg==1.0 は", result.stderr)           # lockの版どおりに入ったものは、警告しない
        self.assertTrue(os.path.exists(os.path.join(self.work, ".venv", "dev-env-source.txt")))

    def test_pyscf_is_never_built_from_source(self):
        _make_unbuildable_sdist(self.index, "pyscf", "1.0")
        self._write("requirements.txt", "okpkg>=1.0\npyscf>=1.0\n")
        result = self._install()
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("cannot build", result.stdout + result.stderr)

    def test_the_environment_can_be_recreated_while_it_is_activated(self):
        os.makedirs(os.path.join(self.work, "config"), exist_ok=True)
        self._write("config/colab_runtime.yaml", 'runtime:\n  python: "%d.%d"\n' % sys.version_info[:2])
        first = self._install()
        self.assertEqual(first.returncode, 0, first.stderr)
        env = {key: value for key, value in self.env.items() if key != "PYTHON"}
        # .venvの外にも、同じ版のPythonがある状態にする(Homebrewで入れたPythonの代わり)
        system = tempfile.TemporaryDirectory()
        self.addCleanup(system.cleanup)
        os.symlink(sys._base_executable, os.path.join(system.name, "python%d.%d" % sys.version_info[:2]))
        env["PATH"] = os.pathsep.join([os.path.join(self.work, ".venv", "bin"), system.name, env["PATH"]])
        result = self._install("--recreate", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
