"""CT101-01 / B7: build provenance (build_exe.py stamp, release.py --exe checks) and the EXE zip allowlist.
Temp folders, fake build folders and stubbed --version runs only; nothing is compiled."""
import json
import os
import subprocess
import sys
import types
import zipfile

import pytest

import build_exe
import mwdialog_version as MV
import release

_REAL_VERSION_CHECK = release.check_exe_version


def _fake_build(tmp_path, stamp=True, **over):
    exe_dir = tmp_path / "conflict-tools"
    (exe_dir / "_internal").mkdir(parents=True)
    (exe_dir / "conflict-tools.exe").write_bytes(b"CLI")
    (exe_dir / "ConflictToolsGUI.exe").write_bytes(b"GUI")
    (exe_dir / "_internal" / "base_library.zip").write_bytes(b"LIB")
    lic = exe_dir / "THIRD_PARTY_LICENSES"
    lic.mkdir()
    (lic / "Python-LICENSE.txt").write_text("PSF", encoding="utf-8")
    (exe_dir / "mwdialog.lock").write_bytes(b"")
    (exe_dir / ".build_provenance.json").write_text("{}", encoding="utf-8")
    if stamp:
        head = release.git("rev-parse", "HEAD")
        data = {"git_commit": head, "version": MV.__version__, "dirty": False}
        data.update(over)
        (tmp_path / "build_provenance.json").write_text(json.dumps(data), encoding="utf-8")
    return exe_dir


@pytest.fixture
def env(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    dist.mkdir()
    ver = "v" + MV.__version__
    (dist / release.release_notes_name(ver)).write_bytes(b"# notes\n")
    monkeypatch.setattr(release, "DIST", str(dist))
    monkeypatch.setattr(release, "shipped_dirty", lambda: "")
    monkeypatch.setattr(release, "check_exe_version", lambda version, exe_dir: [])
    return types.SimpleNamespace(tmp=tmp_path, dist=dist, ver=ver)


def _package(env, exe_dir):
    return release.main(["--exe", "--exe-dir", str(exe_dir), env.ver])


def test_clean_matching_build_packages(env):
    exe_dir = _fake_build(env.tmp)
    assert _package(env, exe_dir) == 0
    with zipfile.ZipFile(env.dist / f"conflict-tools-{env.ver}.zip") as zf:
        names = zf.namelist()
    assert "conflict-tools/conflict-tools.exe" in names
    assert "conflict-tools/THIRD_PARTY_LICENSES/Python-LICENSE.txt" in names
    assert "conflict-tools/mwdialog.lock" not in names
    assert not any(n.endswith("build_provenance.json") for n in names)


def test_dirty_shipped_input_fails(env, monkeypatch):
    exe_dir = _fake_build(env.tmp)
    monkeypatch.setattr(release, "shipped_dirty", lambda: " M mwdialog_check.py")
    with pytest.raises(SystemExit) as e:
        _package(env, exe_dir)
    assert "uncommitted" in str(e.value)


def test_missing_stamp_fails(env):
    exe_dir = _fake_build(env.tmp, stamp=False)
    with pytest.raises(SystemExit) as e:
        _package(env, exe_dir)
    assert "missing build provenance" in str(e.value) and "build_exe.py --clean" in str(e.value)


def test_mismatched_commit_fails(env):
    exe_dir = _fake_build(env.tmp, git_commit="0" * 40)
    with pytest.raises(SystemExit) as e:
        _package(env, exe_dir)
    assert "commit" in str(e.value)


def test_mismatched_version_fails(env):
    exe_dir = _fake_build(env.tmp, version="0.0.1-beta")
    with pytest.raises(SystemExit) as e:
        _package(env, exe_dir)
    assert "version" in str(e.value)


def test_dirty_stamp_fails(env):
    exe_dir = _fake_build(env.tmp, dirty=True)
    with pytest.raises(SystemExit) as e:
        _package(env, exe_dir)
    assert "uncommitted" in str(e.value)


@pytest.mark.parametrize("rc,text", [(0, "Morrowind Conflict Tools 0.0.1-beta (mwdialog_check)\n"), (3, "")])
def test_exe_version_mismatch_or_failure_fails(env, monkeypatch, rc, text):
    exe_dir = _fake_build(env.tmp)
    monkeypatch.setattr(release, "check_exe_version", _REAL_VERSION_CHECK)
    real_run = subprocess.run

    def fake_run(cmd, *a, **k):
        if isinstance(cmd, list) and cmd and str(cmd[0]).endswith("conflict-tools.exe"):
            return types.SimpleNamespace(returncode=rc, stdout=text, stderr="")
        return real_run(cmd, *a, **k)
    monkeypatch.setattr(release.subprocess, "run", fake_run)
    with pytest.raises(SystemExit) as e:
        _package(env, exe_dir)
    assert "--version" in str(e.value)


def test_exe_version_match_passes(tmp_path, monkeypatch):
    monkeypatch.setattr(release.subprocess, "run", lambda *a, **k: types.SimpleNamespace(
        returncode=0, stdout=f"Morrowind Conflict Tools {MV.__version__} (mwdialog_check)\n", stderr=""))
    assert release.check_exe_version("v" + MV.__version__, str(tmp_path)) == []


def test_allowlist_excludes_stray_files(tmp_path):
    exe_dir = _fake_build(tmp_path)
    files = release.exe_dir_files(str(exe_dir))
    assert "mwdialog.lock" not in files
    assert ".build_provenance.json" not in files
    assert set(files) == {"conflict-tools.exe", "ConflictToolsGUI.exe", "_internal/base_library.zip",
                          "THIRD_PARTY_LICENSES/Python-LICENSE.txt"}


def test_version_info_generation(tmp_path):
    text = build_exe.version_info_text("0.101.2-beta")
    assert "filevers=(0, 101, 2, 0)" in text
    assert "prodvers=(0, 101, 2, 0)" in text
    assert "StringStruct('ProductVersion', '0.101.2-beta')" in text
    assert build_exe.version_tuple("v0.101-beta") == (0, 101, 0, 0)
    ns = {}
    try:
        from PyInstaller.utils.win32 import versioninfo
    except ImportError:
        versioninfo = None
    if versioninfo is not None:
        path = tmp_path / "v.txt"
        path.write_text(text, encoding="utf-8")
        versioninfo.load_version_info_from_text_file(str(path))


def test_spec_passes_version_to_both_exes():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    spec = open(os.path.join(root, "conflict_tools.spec"), encoding="utf-8").read()
    assert spec.count("version=VERSION_INFO") == 2


def test_third_party_licenses_copied(tmp_path):
    written = build_exe.copy_third_party_licenses(str(tmp_path))
    assert "Python-LICENSE.txt" in written or not os.path.exists(os.path.join(sys.base_prefix, "LICENSE.txt"))
