"""build_exe.py - build conflict-tools.exe and ConflictToolsGUI.exe via PyInstaller (--onedir).

Produces dist/conflict-tools/ containing:
  - conflict-tools.exe       (unified CLI, console=True)
  - ConflictToolsGUI.exe     (Tkinter GUI, console=False)
  - _internal/               (single shared Python + Tcl/Tk runtime)

Usage:
  py -3.14 build_exe.py [--clean]
Credit: dej (dejunai).
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = os.path.join(HERE, "conflict_tools.spec")
OUT_DIR = os.path.join(HERE, "dist", "conflict-tools")
BUILD_DIR = os.path.join(HERE, "build")


def _pyinstaller_cmd():
    """Prefer current interpreter if PyInstaller is importable; else try py -3.14."""
    try:
        import PyInstaller  # noqa: F401
        return [sys.executable, "-m", "PyInstaller"]
    except ImportError:
        py = shutil.which("py")
        if py:
            return [py, "-3.14", "-m", "PyInstaller"]
        raise SystemExit("build_exe.py: PyInstaller is not installed in this Python (expected Python 3.14).")


def _dir_stats(path):
    files = 0
    total = 0
    for root, _dirs, names in os.walk(path):
        for n in names:
            files += 1
            try:
                total += os.path.getsize(os.path.join(root, n))
            except OSError:
                pass
    return files, total


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    clean = "--clean" in argv
    if not os.path.isfile(SPEC):
        raise SystemExit(f"build_exe.py: missing spec file: {SPEC}")
    cmd = _pyinstaller_cmd() + ["--noconfirm"]
    if clean:
        cmd.append("--clean")
    cmd.append(SPEC)
    print("Running:", " ".join(cmd))
    r = subprocess.run(cmd, cwd=HERE)
    if r.returncode != 0:
        return r.returncode
    cli_exe = os.path.join(OUT_DIR, "conflict-tools.exe")
    gui_exe = os.path.join(OUT_DIR, "ConflictToolsGUI.exe")
    internal = os.path.join(OUT_DIR, "_internal")
    missing = [p for p in (cli_exe, gui_exe, internal) if not os.path.exists(p)]
    if missing:
        raise SystemExit("build_exe.py: expected build outputs missing: " + ", ".join(missing))
    n_files, n_bytes = _dir_stats(OUT_DIR)
    print(f"Built {OUT_DIR}: {n_files} files, {n_bytes / (1024 * 1024):.1f} MB")
    print(f"  conflict-tools.exe:   {os.path.getsize(cli_exe):,} bytes")
    print(f"  ConflictToolsGUI.exe: {os.path.getsize(gui_exe):,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
