r"""release.py - build the beta zips players download under dist\:

  - Compiled EXE Main File:     dist\conflict-tools-<version>.zip          (--exe)
      conflict-tools\ holding conflict-tools.exe, ConflictToolsGUI.exe, _internal\,
      tools\, lua tools\, docs\, README.md, LICENSE + root Release Notes.
  - Python Scripts Optional:    dist\conflict-tools-<version>-scripts.zip  (--scripts)
      conflict-tools\ holding the .py scripts, .bat launchers, gui\ (no gui\tests\),
      tools\, lua tools\, docs\, README.md, LICENSE + root Release Notes.
  - Both zips:                  python release.py --both [--exe-dir DIR] [VERSION]
  - Legacy single scripts zip:  python release.py [VERSION]
  - Verify any zip layout:      python release.py --check ZIP

Python 3.9+, standard library only. Credit: dej (dejunai).
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile

import mwdialog_version

import deploy

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, "dist")
DEFAULT_EXE_DIR = os.path.join(DIST, "conflict-tools")

# Paths that stay out of the legacy release zip: the checkbox GUI until tested, and planning docs.
RELEASE_EXCLUDE = ("gui/**", "docs/dev/No-Pack/**")

# Paths excluded from the scripts optional zip (includes gui/, excludes gui/tests/ and No-Pack).
SCRIPTS_EXCLUDE = ("gui/tests/**", "docs/dev/No-Pack/**")

# Paths excluded from the compiled EXE zip's git-archive payload (EXEs replace .py/.bat/gui/).
EXE_ARCHIVE_EXCLUDE = ("*.py", "*.bat", "gui/**", "docs/dev/No-Pack/**")

# "Release Notes v0.97 Beta.md" or "Release Notes v0.97.1 Beta.md" at the zip root only.
NOTES_NAME = re.compile(r"^Release Notes v\d+\.\d+(?:\.\d+)? Beta\.md$")


def git(*args):
    return subprocess.run(["git", "-C", HERE, *args], capture_output=True, text=True, check=True).stdout.strip()


PROVENANCE_NAME = "build_provenance.json"      # written by build_exe.py beside the build output folder

# What the compiled EXE zip takes from the build folder: an allowlist, so stray files (mwdialog.lock, a
# provenance stamp, anything a run left there) never get in.
EXE_DIR_FILES = ("conflict-tools.exe", "ConflictToolsGUI.exe")
EXE_DIR_DIRS = ("_internal", "THIRD_PARTY_LICENSES")

VERSION_TIMEOUT = 120


def _norm_version(v):
    v = str(v or "").strip()
    return v[1:] if v[:1] in "vV" and len(v) > 1 and v[1:2].isdigit() else v


def exe_dir_files(exe_dir):
    """Relative paths (with '/') under exe_dir that the EXE zip ships, by the allowlist."""
    out = []
    for name in EXE_DIR_FILES:
        if os.path.isfile(os.path.join(exe_dir, name)):
            out.append(name)
    for d in EXE_DIR_DIRS:
        base = os.path.join(exe_dir, d)
        for root, _dirs, names in os.walk(base):
            for name in sorted(names):
                full = os.path.join(root, name)
                out.append(os.path.relpath(full, exe_dir).replace("\\", "/"))
    return out


def shipped_dirty():
    """git status lines for shipped inputs / build inputs with uncommitted changes (modified, staged, or
    untracked under those paths). Unrelated untracked scratch files elsewhere do not count."""
    specs = ["*.py", "*.bat", "conflict_tools.spec", "gui", "lua tools", "tools", "docs", "README.md", "LICENSE",
             "deploy_manifest.txt"]
    return git("status", "--porcelain", "--untracked-files=all", "--", *specs)


def check_provenance(version, exe_dir):
    """Problems with the build provenance stamp for this release ([] when it matches HEAD and version)."""
    stamp_path = os.path.join(os.path.dirname(os.path.abspath(exe_dir)), PROVENANCE_NAME)
    hint = "run build_exe.py --clean"
    if not os.path.isfile(stamp_path):
        return [f"missing build provenance stamp {stamp_path}; {hint}"]
    try:
        with open(stamp_path, encoding="utf-8") as f:
            stamp = json.load(f)
    except (OSError, ValueError) as e:
        return [f"unreadable build provenance stamp {stamp_path} ({e}); {hint}"]
    out = []
    head = git("rev-parse", "HEAD")
    if stamp.get("git_commit") != head:
        out.append(f"the build was made from commit {stamp.get('git_commit')}, but HEAD is {head}; {hint}")
    if _norm_version(stamp.get("version")) != _norm_version(version):
        out.append(f"the build is version {stamp.get('version')}, but the release is {version}; {hint}")
    if stamp.get("dirty"):
        out.append(f"the build was made from a tree with uncommitted changes; commit them, then {hint}")
    out += check_exe_hashes(stamp, exe_dir)
    return out


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def check_exe_hashes(stamp, exe_dir):
    """Problems when the EXEs in exe_dir are not the ones build_exe.py stamped ([] when both SHA-256 match)."""
    hint = "run build_exe.py --clean"
    recorded = stamp.get("exe_sha256")
    if not isinstance(recorded, dict) or not recorded:
        return [f"the build provenance stamp records no EXE SHA-256 hashes; {hint}"]
    out = []
    for name in EXE_DIR_FILES:
        want = recorded.get(name)
        if not isinstance(want, str) or not want:
            out.append(f"the build provenance stamp records no SHA-256 for {name}; {hint}")
            continue
        path = os.path.join(exe_dir, name)
        if not os.path.isfile(path):
            out.append(f"missing compiled build output: {path}; {hint}")
            continue
        got = sha256_file(path)
        if got != want.strip().lower():
            out.append(f"{name} does not match the SHA-256 recorded by build_exe.py "
                       f"(the EXE was changed or replaced after the build); {hint}")
    return out


def check_exe_version(version, exe_dir):
    """Problems from running conflict-tools.exe --version ([] when it reports the release version)."""
    exe = os.path.join(exe_dir, "conflict-tools.exe")
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=VERSION_TIMEOUT,
                           cwd=exe_dir, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        return [f"could not run {exe} --version ({e})"]
    text = (r.stdout or "") + (r.stderr or "")
    if r.returncode != 0:
        return [f"{exe} --version exited {r.returncode}: {text.strip()}"]
    want = _norm_version(version)
    words = [w.strip("(),") for w in text.split()]
    if want not in [_norm_version(w) for w in words]:
        return [f"{exe} --version reports {text.strip()!r}, not {version}; run build_exe.py --clean"]
    return []


def check_exe_build(version, exe_dir):
    """All provenance checks before packaging the compiled EXE zip; exits cleanly on any problem."""
    problems = []
    dirty = shipped_dirty()
    if dirty:
        problems.append("shipped inputs have uncommitted changes; commit them before packaging:\n" + dirty)
    problems += check_provenance(version, exe_dir)
    if not problems:
        problems += check_exe_version(version, exe_dir)
    if problems:
        sys.exit("release.py: " + "\n  ".join(problems))


def release_files(ship, exclude=RELEASE_EXCLUDE):
    """Source paths from deploy.ship_list(...) that go in the zip; exclude wins."""
    return [src for src, _dst in ship if not any(deploy.matches(p, src) for p in exclude)]


def release_notes_name(version):
    """'Release Notes v0.97.1 Beta.md' from 'v0.97.1-beta' or '0.97.1-beta'."""
    got = version[1:] if version[:1] in "vV" and len(version) > 1 and version[1:2].isdigit() else version
    if got.lower().endswith("-beta"):
        got = got[:-5]
    return f"Release Notes v{got} Beta.md"


def _is_nopack_path(name):
    """True when a zip entry is under docs/dev/No-Pack (any prefix, any slash style)."""
    parts = name.replace("\\", "/").lower().strip("/").split("/")
    return any(parts[i:i + 3] == ["docs", "dev", "no-pack"] for i in range(len(parts) - 2))


def _is_tests_path(name):
    """True when a zip entry is inside a tests/ folder (e.g. conflict-tools/tests/ or conflict-tools/gui/tests/)."""
    parts = name.replace("\\", "/").lower().strip("/").split("/")
    return "tests" in parts[:-1] or (parts and parts[-1] == "tests")


def zip_problems(path):
    """Why a zip isn't one conflict-tools/ tree (compiled EXE or Python scripts) plus one root Release Notes file;
    [] when it is."""
    names = [n.replace("\\", "/") for n in zipfile.ZipFile(path).namelist()]
    outside = [n for n in names if not n.startswith("conflict-tools/")]
    notes = [n for n in outside if NOTES_NAME.match(n)]
    other = [n for n in outside if n not in notes]
    out = [f"outside conflict-tools/: {n}" for n in other][:5]
    if len(notes) != 1:
        if not notes:
            out.append("missing Release Notes v... Beta.md at the zip root")
        else:
            out.append(f"Release Notes should be once, at the zip root: {notes}")
    name_set = set(names)
    has_cli_exe = "conflict-tools/conflict-tools.exe" in name_set
    has_gui_exe = "conflict-tools/ConflictToolsGUI.exe" in name_set
    has_internal = any(n.startswith("conflict-tools/_internal/") for n in names)
    checkers = [n for n in names if n.rsplit("/", 1)[-1] == "mwdialog_check.py"]
    if has_cli_exe or has_gui_exe or has_internal:
        if not has_cli_exe:
            out.append("compiled zip missing conflict-tools/conflict-tools.exe")
        if not has_gui_exe:
            out.append("compiled zip missing conflict-tools/ConflictToolsGUI.exe")
        if not has_internal:
            out.append("compiled zip missing conflict-tools/_internal/")
    elif checkers != ["conflict-tools/mwdialog_check.py"]:
        out.append(f"mwdialog_check.py should be once, at conflict-tools/: {checkers}")
    nopack = [n for n in names if _is_nopack_path(n)]
    if nopack:
        out.append("docs/dev/No-Pack should not be in the zip: " + ", ".join(nopack[:5]))
    tests = [n for n in names if _is_tests_path(n)]
    if tests:
        out.append("tests/ should not be in the zip: " + ", ".join(tests[:5]))
    return out


def _check_version_and_notes(version):
    want = mwdialog_version.__version__
    got = version[1:] if version[:1] in "vV" and len(version) > 1 and version[1:2].isdigit() else version
    exp = want[1:] if want[:1] in "vV" and len(want) > 1 and want[1:2].isdigit() else want
    if got != exp:
        sys.exit(f"release.py: VERSION {version} does not match __version__ ({want})")
    notes_name = release_notes_name(version)
    notes_src = os.path.join(DIST, notes_name)
    if not os.path.isfile(notes_src):
        sys.exit(f"release.py: missing release notes: {notes_src}")
    return notes_name, notes_src


def _build_archive_zip(out, files, notes_name, notes_src):
    dirty = git("status", "--porcelain", "--", *files)
    if dirty:
        print("These shipped files have uncommitted changes; the zip holds the committed versions:\n" + dirty)
    os.makedirs(DIST, exist_ok=True)
    # git archive writes each file as a checkout would (.gitattributes: LF, .bat files CRLF)
    subprocess.run(["git", "-C", HERE, "archive", "--format=zip", "--prefix=conflict-tools/", "-o", out, "HEAD",
                    "--", *files], check=True)
    with open(notes_src, "rb") as fh:
        notes = fh.read()
    with zipfile.ZipFile(out, "a") as zf:
        zf.writestr(notes_name, notes, compress_type=zipfile.ZIP_DEFLATED)


def build_scripts_zip(version, suffix="", exclude=RELEASE_EXCLUDE):
    """Build a Python-scripts zip from HEAD + release notes and verify it."""
    notes_name, notes_src = _check_version_and_notes(version)
    ship = deploy.ship_list(deploy.tracked_files(HERE), deploy.read_manifest())
    files = release_files(ship, exclude=exclude)
    renamed = [f"{src} => {dst}" for src, dst in ship if src != dst and src in files]
    if renamed:
        sys.exit("release.py can't ship renamed files yet:\n  " + "\n  ".join(renamed))
    out = os.path.join(DIST, f"conflict-tools-{version}{suffix}.zip")
    _build_archive_zip(out, files, notes_name, notes_src)
    bad = zip_problems(out)
    if bad:
        sys.exit(f"{out}:\n  " + "\n  ".join(bad))
    print(f"{out}: {len(files) + 1} files")
    return out


def build_exe_zip(version, exe_dir=None):
    """Build the compiled EXE main zip from exe_dir (dist/conflict-tools) + HEAD data files + release notes."""
    notes_name, notes_src = _check_version_and_notes(version)
    exe_dir = os.path.abspath(exe_dir or DEFAULT_EXE_DIR)
    for req in ("conflict-tools.exe", "ConflictToolsGUI.exe", "_internal"):
        if not os.path.exists(os.path.join(exe_dir, req)):
            sys.exit(f"release.py: missing compiled build output: {os.path.join(exe_dir, req)}")
    check_exe_build(version, exe_dir)
    ship = deploy.ship_list(deploy.tracked_files(HERE), deploy.read_manifest())
    files = release_files(ship, exclude=EXE_ARCHIVE_EXCLUDE)
    out = os.path.join(DIST, f"conflict-tools-{version}.zip")
    _build_archive_zip(out, files, notes_name, notes_src)
    added = 0
    with zipfile.ZipFile(out, "a", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in exe_dir_files(exe_dir):
            zf.write(os.path.join(exe_dir, *rel.split("/")), f"conflict-tools/{rel}")
            added += 1
    bad = zip_problems(out)
    if bad:
        sys.exit(f"{out}:\n  " + "\n  ".join(bad))
    print(f"{out}: {len(files) + added + 1} files ({added} compiled)")
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--check"] and len(argv) == 2:
        bad = zip_problems(argv[1])
        print("\n".join(bad) or f"{argv[1]}: one conflict-tools/ tree and release notes")
        return 1 if bad else 0
    mode = "legacy"
    exe_dir = None
    rest = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--exe", "--scripts", "--both"):
            mode = a[2:]
        elif a == "--exe-dir" and i + 1 < len(argv):
            exe_dir = argv[i + 1]
            i += 1
        elif a.startswith("--exe-dir="):
            exe_dir = a.split("=", 1)[1]
        else:
            rest.append(a)
        i += 1
    version = rest[0] if rest else git("describe", "--tags", "--always")
    if mode == "legacy":
        build_scripts_zip(version, suffix="", exclude=RELEASE_EXCLUDE)
    elif mode == "scripts":
        build_scripts_zip(version, suffix="-scripts", exclude=SCRIPTS_EXCLUDE)
    elif mode == "exe":
        build_exe_zip(version, exe_dir=exe_dir)
    elif mode == "both":
        build_exe_zip(version, exe_dir=exe_dir)
        build_scripts_zip(version, suffix="-scripts", exclude=SCRIPTS_EXCLUDE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
