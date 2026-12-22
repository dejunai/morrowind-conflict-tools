# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller multi-EXE --onedir spec for Morrowind Conflict Tools.

Builds conflict-tools.exe (console) and ConflictToolsGUI.exe (windowed) into a
single dist/conflict-tools/ directory sharing one _internal/ folder.

Run via: py -3.14 build_exe.py
Credit: dej (dejunai).
"""
import glob
import os

ROOT = os.path.abspath(SPECPATH)
GUI_DIR = os.path.join(ROOT, "gui")
ICON_PATH = os.path.join(GUI_DIR, "conflict_tools.ico")
ICON = ICON_PATH if os.path.isfile(ICON_PATH) else None
# Windows FileVersion/ProductVersion resource, written by build_exe.py; None (no resource) when absent.
_VERSION_FILE = os.path.join(ROOT, "dist", "file_version_info.txt")
VERSION_INFO = _VERSION_FILE if os.path.isfile(_VERSION_FILE) else None

# Collect all core Python modules dynamically so newly added mwdialog_* modules are never missed.
CORE_HIDDEN = sorted(
    os.path.splitext(os.path.basename(p))[0]
    for p in glob.glob(os.path.join(ROOT, "*.py"))
    if os.path.basename(p).startswith(("mwdialog_", "vortex_tidy", "lua_fingerprint", "conflict_tools_cli"))
)

GUI_HIDDEN = ["grades", "mwmanager_theme", "plain_help", "prompt_bridge", "run_summary"]

# Unused heavy or dev-only packages to keep the bundle lean.
EXCLUDES = [
    "PIL",
    "Pillow",
    "lupa",
    "pytest",
    "numpy",
    "scipy",
    "matplotlib",
    "pydoc",
    "doctest",
    "IPython",
    "setuptools",
    "pkg_resources",
    "pip",
    "wheel",
    "distutils",
]

CLI_EXCLUDES = EXCLUDES + ["tkinter", "_tkinter", "tcl", "tk"]

GUI_DATAS = []
if ICON:
    # Bundle icon at both _MEIPASS root and _MEIPASS/gui so Tk finds it via _MEIPASS, TOOLS, or gui/.
    GUI_DATAS.append((ICON, "."))
    GUI_DATAS.append((ICON, "gui"))

cli_a = Analysis(
    [os.path.join(ROOT, "conflict_tools_cli.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[],
    hiddenimports=CORE_HIDDEN,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=CLI_EXCLUDES,
    noarchive=False,
    optimize=0,
)

gui_a = Analysis(
    [os.path.join(GUI_DIR, "conflict_tools_gui.py")],
    pathex=[ROOT, GUI_DIR],
    binaries=[],
    datas=GUI_DATAS,
    hiddenimports=CORE_HIDDEN + GUI_HIDDEN,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
)

# Deduplicate shared binaries and datas so MERGE/COLLECT produces a single clean _internal/ folder.
MERGE(
    (cli_a, "conflict-tools", "conflict-tools.exe"),
    (gui_a, "ConflictToolsGUI", "ConflictToolsGUI.exe"),
)

cli_pyz = PYZ(cli_a.pure)
cli_exe = EXE(
    cli_pyz,
    cli_a.scripts,
    [("X utf8", "", "OPTION")],                     # Python UTF-8 mode: stdin/stdout/open default to UTF-8
    exclude_binaries=True,
    name="conflict-tools",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=ICON,
    version=VERSION_INFO,
)

gui_pyz = PYZ(gui_a.pure)
gui_exe = EXE(
    gui_pyz,
    gui_a.scripts,
    [("X utf8", "", "OPTION")],                     # Python UTF-8 mode: stdin/stdout/open default to UTF-8
    exclude_binaries=True,
    name="ConflictToolsGUI",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=ICON,
    version=VERSION_INFO,
)

coll = COLLECT(
    cli_exe,
    cli_a.binaries,
    cli_a.datas,
    gui_exe,
    gui_a.binaries,
    gui_a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="conflict-tools",
)
