r"""conflict_tools_gui.py - a window for mwdialog_check, vortex_tidy and mwdialog_luafix.

The simple view is a few preset buttons in the Quick Start's order (look, tidy, fix everything, play, undo, bug
report), with one "Saved games" choice that adds --preserve-saves to the fixes. Advanced options shows a tab of
checkboxes per tool, built from the tools' own parsers, so a new switch shows up there by itself. Only a switch's
current name is shown (the tools' older names for it work on a command line but are hidden here), and the switches of
a tab are sorted easy to advanced (grades.py), with the advanced and dev-only ones folded away. A layered switch
(--all, --full) shows what it runs as ticked and locked, and only the layered switch is passed.

All runs - both previews and game-changing runs - execute inside this window with no console black box. A run shows a
short plain summary and what to do next, and "Show details" opens the tool's full output. Anything that changes the
game asks first (except Play Morrowind), and any interactive prompts from the tool appear inline in the Result area.

In frozen EXE mode (PyInstaller --onedir), ConflictToolsGUI.exe invokes the sibling conflict-tools.exe with its
subcommand mapping. In source mode, it runs the sibling .py scripts directly:
  gui\Conflict Tools GUI.bat     (or: py -3 gui\conflict_tools_gui.py)
Everything for the GUI lives in this gui\ folder (its test in gui\tests\); the tools are one folder up.

Credit: dej (dejunai)."""
import argparse
import codecs
import io
import json
import tempfile
import os
import re
import shlex
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def is_frozen():
    """True when running from a PyInstaller frozen executable."""
    return bool(getattr(sys, "frozen", False))


def resolve_tools_dir():
    """The tools root folder: next to ConflictToolsGUI.exe when frozen, else the parent of gui/."""
    if is_frozen():
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(HERE)


TOOLS = resolve_tools_dir()
sys.path[:0] = [TOOLS, HERE]

import grades                                              # noqa: E402
import prompt_bridge                                       # noqa: E402
import run_summary                                         # noqa: E402

CLI_EXE = "conflict-tools.exe"


def gui_version():
    """The package __version__ string from mwdialog_version, or '' if unavailable."""
    try:
        import mwdialog_version
        v = getattr(mwdialog_version, "__version__", "")
        return v.strip() if isinstance(v, str) else ""
    except Exception:
        return ""


def window_title(ver=None):
    """Window title bar text including the package version when available."""
    if ver is None:
        ver = gui_version()
    return f"Morrowind Conflict Tools v{ver}" if ver else "Morrowind Conflict Tools"


def format_details_text(text, display_cmd=None, ver=None):
    """Format Technical details: version at top, tool output in the middle, raw command line last."""
    if ver is None:
        ver = gui_version()
    parts = []
    if ver:
        parts.append(f"Morrowind Conflict Tools v{ver}")
    body = (text or "").rstrip("\n")
    if body:
        parts.append(body)
    if display_cmd:
        parts.append("Command:\n" + display_cmd)
    return "\n\n".join(parts)
ICON_NAME = "conflict_tools.ico"
SUBCOMMANDS = {
    "mwdialog_check": [],
    "mwdialog_check.py": [],
    "vortex_tidy": ["tidy"],
    "vortex_tidy.py": ["tidy"],
    "mwdialog_luafix": ["luafix"],
    "mwdialog_luafix.py": ["luafix"],
}


def icon_path():
    """Locate conflict_tools.ico in frozen (_MEIPASS / TOOLS) or source (TOOLS/gui / HERE) layouts."""
    candidates = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(os.path.join(meipass, ICON_NAME))
        candidates.append(os.path.join(meipass, "gui", ICON_NAME))
    candidates.append(os.path.join(TOOLS, ICON_NAME))
    candidates.append(os.path.join(TOOLS, "gui", ICON_NAME))
    candidates.append(os.path.join(HERE, ICON_NAME))
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def game_dir():
    """The folder the tools run in, as their launchers decide: the Morrowind folder when the tools' folder is a
    subfolder of it, else the tools' folder."""
    up = os.path.dirname(TOOLS)
    if any(os.path.exists(os.path.join(up, n)) for n in ("Morrowind.exe", "Morrowind.ini")):
        return up
    return TOOLS


# ---- the Morrowind folder the GUI works on (USE-01) ----------------------------------------------------------
# The folder picked with "Find Morrowind" / "Change folder"; None means "use what the tools' location implies".
CHOSEN_GAME_DIR = None
FOLDER_DIALOG_TITLE = "Choose your Morrowind folder"
NO_GAME_TEXT = "No verified Morrowind folder is selected. Choose the folder that contains Morrowind.ini and Data Files."
NOT_GAME_TEXT = "That folder is not a verified Morrowind folder. Choose the folder that contains Morrowind.ini and Data Files."


def _has_entry(folder, name, directory=False):
    """True when folder holds an entry called name (any case); directory=True also requires it to be a folder."""
    try:
        names = os.listdir(folder)
    except OSError:
        return False
    for n in names:
        if n.lower() == name.lower():
            return not directory or os.path.isdir(os.path.join(folder, n))
    return False


def validate_game_dir(path):
    """True only for a verified Morrowind install: a folder holding Morrowind.ini and Data Files, the same check
    the CLI tools use (Freebuff H1). Morrowind.exe alone does not count.
    A tools folder, a Data Files folder, or a folder with only one of the two is not a Morrowind install."""
    if not path:
        return False
    try:
        if not os.path.isdir(path):
            return False
    except (OSError, TypeError, ValueError):
        return False
    return _has_entry(path, "Data Files", directory=True) and _has_entry(path, "Morrowind.ini")


def chosen_game_dir(path):
    """The Morrowind folder a picked path stands for: the path itself, or its parent when the user picked its
    Data Files folder. Returned even when it does not verify, so the caller can say so."""
    if not path:
        return None
    path = os.path.normpath(path)
    if not validate_game_dir(path) and os.path.basename(path).lower() == "data files":
        parent = os.path.dirname(path)
        if validate_game_dir(parent):
            return parent
    return path


def set_game_dir(path):
    """Remember the folder the user picked (None: back to the detected one)."""
    global CHOSEN_GAME_DIR
    CHOSEN_GAME_DIR = os.path.normpath(path) if path else None


def active_game_dir():
    """The verified Morrowind folder in use (the picked one, else the detected one), or None when neither is a
    verified Morrowind install."""
    cand = CHOSEN_GAME_DIR or game_dir()
    return cand if validate_game_dir(cand) else None


def run_cwd():
    """The working folder of every tool run: the verified Morrowind folder, so the tools find that install even
    when the GUI runs from somewhere else; else the folder the tools' launchers would use."""
    return active_game_dir() or game_dir()


GAME_SPECIFIC_FIELDS = ("data_dir", "--ini", "--plugins")   # Advanced fields tied to one install (CT101-USE-01)


def _option_values(args, names):
    """The values given for any of the option names in args ("--ini X" and "--ini=X")."""
    out, i, n = [], 0, len(args)
    while i < n:
        tok = args[i]
        name, eq, val = tok.partition("=")
        if name in names:
            if eq:
                out.append(val)
            elif i + 1 < n:
                out.append(args[i + 1])
                i += 1
        i += 1
    return [v.strip('"') for v in out if v and v.strip('"')]


def _game_folder_of_data_dir(data_dir, base):
    """The Morrowind folder a mwdialog_check data_dir names: its parent when it is a Data Files folder, else
    itself when it is the Morrowind folder. Relative paths are read from base (the run's working folder)."""
    p = data_dir.strip()
    if len(p) > 1 and p[0] == p[-1] == '"':
        p = p[1:-1]
    if not os.path.isabs(p) and base:
        p = os.path.join(base, p)
    p = os.path.normpath(p)
    if os.path.basename(p).lower() == "data files":
        parent = os.path.dirname(p)
        if parent and os.path.exists(parent):
            return parent
        return p
    return p


_LOCATION_OPTIONS = ("--ini", "--staging", "--vortex-dir")


def _absolute_from(base, value):
    """value as an absolute, normalized path; a relative value is read from base (the selected Morrowind folder)."""
    p = (value or "").strip()
    if len(p) > 1 and p[0] == p[-1] == '"':
        p = p[1:-1]
    if not p:
        return value
    if not os.path.isabs(p):
        p = os.path.join(base or run_cwd() or os.getcwd(), p)
    return os.path.abspath(p)


def normalize_location_args(tool, args, selected_game_dir):
    """args with every relative data_dir (mwdialog_check), --ini, --staging and --vortex-dir made absolute against
    the selected Morrowind folder, so they are never read again from the effective target's working folder
    (which would double-join a nested relative path) (CT101-USE-01)."""
    args = [a for a in (args or ()) if isinstance(a, str)]
    base = selected_game_dir
    out = []
    if tool == "mwdialog_check":
        first = True
        for flag, group in split_check_args(args):
            group = list(group)
            if flag is None and first:
                first = False
                group[0] = _absolute_from(base, group[0])
            elif flag in _LOCATION_OPTIONS:
                name, eq, val = group[0].partition("=")
                if eq:
                    group = [name + "=" + _absolute_from(base, val)] if val else group
                elif len(group) > 1:
                    group[1] = _absolute_from(base, group[1])
            out.extend(group)
        return out
    i, n = 0, len(args)
    while i < n:
        tok = args[i]
        name, eq, val = tok.partition("=")
        if name in ("--staging", "--vortex-dir"):
            if eq:
                out.append(name + "=" + _absolute_from(base, val))
            else:
                out.append(tok)
                if i + 1 < n:
                    out.append(_absolute_from(base, args[i + 1]))
                    i += 1
        else:
            out.append(tok)
        i += 1
    return out


def resolve_effective_target(tool, args, selected_game_dir):
    """The one folder a run really works on, as a dict (CT101-USE-01):

      game_dir   - the effective Morrowind folder: the folder of an explicit data_dir (mwdialog_check), else the
                   folder of an explicit --ini, else selected_game_dir
      data_dir   - the explicit data_dir, or None
      ini        - the explicit --ini, or None
      staging    - an explicit --staging / --vortex-dir (Vortex staging folder), or None
      overridden - True when an Advanced field moved the target away from selected_game_dir
      cwd        - the working folder for the child process (game_dir when it is a folder, else the usual one)
    """
    args = normalize_location_args(tool, args, selected_game_dir)
    data_dir = ini = None
    if tool == "mwdialog_check":
        for flag, group in split_check_args(args):
            if flag is None and data_dir is None:
                data_dir = group[0]
        got = _option_values(args, ("--ini",))
        ini = got[-1] if got else None
        staging = (_option_values(args, ("--vortex-dir", "--staging")) or [None])[-1]
    else:
        staging = (_option_values(args, ("--staging", "--vortex-dir")) or [None])[-1]
    if data_dir:
        game = _game_folder_of_data_dir(data_dir, selected_game_dir)
    elif ini:
        p = ini if os.path.isabs(ini) or not selected_game_dir else os.path.join(selected_game_dir, ini)
        game = os.path.dirname(os.path.normpath(p))
    else:
        game = selected_game_dir
    overridden = bool(game and selected_game_dir and
                      os.path.normcase(os.path.normpath(game)) != os.path.normcase(os.path.normpath(selected_game_dir)))
    overridden = overridden or bool(game and not selected_game_dir and (data_dir or ini))
    cwd = game if game and os.path.isdir(game) else (selected_game_dir or run_cwd())
    return {"game_dir": game, "data_dir": data_dir, "ini": ini, "staging": staging,
            "overridden": bool(overridden), "cwd": cwd}


def game_folder_text(gdir):
    """The header line for the Morrowind folder."""
    if gdir:
        return "Morrowind folder: " + gdir
    return NO_GAME_TEXT


def tools():
    """[(tab name, script, parser, {layered switch: switches it runs}, switches ticked at start)]"""
    import mwdialog_check
    import mwdialog_luafix
    import vortex_tidy
    return [("vortex_tidy", "vortex_tidy.py", vortex_tidy.tidy_parser(), {}, set()),      # a Vortex user runs it first
            ("mwdialog_check", "mwdialog_check.py", mwdialog_check.check_parser(), mwdialog_check.INCLUDES,
             {"--dry-run"}),
            ("mwdialog_luafix", "mwdialog_luafix.py", mwdialog_luafix.luafix_parser(), {}, set())]


SAVES = "{saves}"                  # in a preset's switches: the "Saved games" choice of the simple view
SAVES_QUESTION = "Are you continuing an existing character?"
# (label, mode): mode "update" or "" runs the full repairs; "preserve" adds --preserve-saves. Listed in
# prioritized order: updating saves after fixing is the recommended way to keep an existing character.
SAVES_CHOICES = [("Yes, update my saves after fixing (Recommended)", "update"),
                 ("Yes, protect my saved games", "preserve"),
                 ("No, I'm starting a new game", "")]
SAVES_TRADEOFFS = {
    "update": "Preferred alternative to protecting saves: run full repairs, then update your saves "
              "to match.",
    "preserve": "Alternative to updating saves: skip repairs that could affect an existing character.",
    "": "Allow the full range of repairs, including plugin-list and load-order changes.",
}
MAX_PROTECTION_LABEL = "Maximum protection"
MAX_PROTECTION_NOTE = "Also keep my active plugin selection unchanged. Some problems may remain."
_UPDATE_DEFAULT_NOTE = ("updating saved games after fixing is selected automatically as the recommended option. "
                        "You can switch to protecting saves or starting a new game.")
SAVES_NOTES = {
    "found": "Saved games found: " + _UPDATE_DEFAULT_NOTE,
    "confirmed_empty": "No saved games were found in this Morrowind folder, so new-game repairs are selected. "
                       "You can change this.",
    "unknown": "Could not check your Saves folder, so " + _UPDATE_DEFAULT_NOTE,
}


def effective_saves_switch(mode, max_protection=False):
    """The CLI switch for a Saved games mode: "preserve" gives --preserve-saves (or --preserve-saves=strict with
    maximum protection); "update" and "" give "" so the full repairs run. A switch passed directly is kept."""
    if mode == "preserve":
        return "--preserve-saves=strict" if max_protection else "--preserve-saves"
    if mode in ("--preserve-saves", "--preserve-saves=strict"):
        return mode
    return ""

# The simple view, in the Quick Start's order: (key, section, button, tool, switches, what it does). The key names
# the action for confirmation skipping, next-step hints and the confirmation button, so renaming a button never
# changes what it does. A preset that only previews runs at one click; one that changes anything asks first (except
# Play Morrowind), and all run inside the GUI window with inline prompts when the tool asks a question.
SECTION_CHECK = "1. Check your game"
SECTION_VORTEX = "2. Prepare Vortex mods"
SECTION_REPAIR = "3. Fix everything"
SECTION_PLAY = "4. Play"
SECTION_UNDO = "Undo"
SECTION_HELP = "Something went wrong?"
VORTEX_NOTE = "Not using Vortex? Skip this section."
VORTEX_NOT_FOUND_NOTE = "Vortex was not found on this PC. Skip these buttons if you install mods by hand."
VORTEX_KEYS = frozenset({"vortex_preview", "vortex_apply", "vortex_undo"})


def tidy_to_undo(gdir):
    """True when an earlier Vortex tidy left a journal for this game, so Undo Vortex changes has something to put
    back even when Vortex itself is no longer found (vortex_tidy's JOURNAL, by mwdialog_paths.state_path's rule,
    read without moving anything)."""
    if not gdir:
        return False
    name = "vortex_tidy_journal.jsonl"
    try:
        import mwdialog_paths as MP
        places = [os.path.join(gdir, name), os.path.join(gdir, "conflict-tools", "generated", name),
                  os.path.join(MP.GENERATED_DIR, name)]
    except Exception:
        places = [os.path.join(gdir, name)]
    return any(os.path.isfile(p) for p in places)


def detect_vortex_staging():
    """Return a usable Vortex Morrowind staging folder path if found, else None."""
    try:
        import mwdialog_paths as MP
        path = MP.resolve_staging(required=False)
        return path if path and os.path.isdir(path) else None
    except Exception:
        return None
PRESETS = [
    ("check", SECTION_CHECK, "Check my game", "mwdialog_check", ["--dry-run"],
     "Scans your plugins and lists their problems. Changes nothing."),
    ("vortex_preview", SECTION_VORTEX, "Preview Vortex changes", "vortex_tidy", [],
     "Makes a plan for tidying the mods in Vortex's staging folder. Changes nothing."),
    ("vortex_apply", SECTION_VORTEX, "Apply Vortex changes", "vortex_tidy", ["--apply"],
     "Does exactly what the plan says. Deploy in Vortex afterwards."),
    ("repair_preview", SECTION_REPAIR, "Preview repairs", "mwdialog_check", ["--full", "--dry-run", SAVES],
     "Shows what Apply recommended repairs would do. Changes nothing."),
    ("repair_apply", SECTION_REPAIR, "Apply recommended repairs...", "mwdialog_check", ["--full", SAVES],
     "Cleans, fixes, sorts, merges and patches your plugins, with backups first. It may ask you which mod "
     "should win a conflict, and remembers your answers."),
    ("play", SECTION_PLAY, "Play Morrowind", "mwdialog_check", ["--play"],
     "Checks the load order, then starts the game without the launcher. Starts at once, without asking."),
    ("vortex_undo", SECTION_UNDO, "Undo Vortex changes", "vortex_tidy", ["--undo"],
     "Puts back everything the last tidy changed. Deploy in Vortex afterwards."),
    ("restore_files", SECTION_UNDO, "Restore previous files...", "mwdialog_check", ["--undo-all"],
     "Puts every changed plugin back and turns back on the plugins that were turned off."),
    ("support_report", SECTION_HELP, "Create a support report", "vortex_tidy", ["--pack-report"],
     "Packs the report and logs into one zip, with your folder and Windows user names removed. Changes nothing."),
]
PRESET_LABELS = {p[0]: p[2] for p in PRESETS}
PRESET_BUTTON_WIDTH = max(28, max(len(p[2]) for p in PRESETS) + 2)   # characters; never clips a preset label
NO_QUESTION = {"play"}              # writes only Morrowind.ini and the Lua tools, as every start of the game does
NO_GAME_OK = {"support_report"}     # usable while no verified Morrowind folder is selected
PRIMARY = {"check", "repair_apply", "play"}
NEXT = {"support_report": "Next: click Open reports folder and attach the new zip to an issue on the GitHub page."}


def preset_switches(key):
    """The switches of the preset with this key."""
    return list(next(p[4] for p in PRESETS if p[0] == key))


def preset_args(switches, saves, max_protection=False):
    """A preset's switches with the Saved games choice filled in."""
    saves = effective_saves_switch(saves, max_protection)
    return [saves if s == SAVES else s for s in switches if s != SAVES or saves]


UNKNOWN_SAVES_NOTE = SAVES_NOTES["unknown"]


def saves_state(gdir=None):
    """Classify saved-game state as 'found', 'confirmed_empty', or 'unknown'.

    - 'found': Saves/ exists and contains at least one .ess file.
    - 'confirmed_empty': verified game folder (Morrowind.exe or Morrowind.ini present) with a readable empty Saves/.
    - 'unknown': unresolved/missing game folder, missing/unreadable Saves/, or any OSError.
    """
    if gdir is None:
        gdir = game_dir()
    if not gdir:
        return "unknown"
    try:
        saves_dir = os.path.join(gdir, "Saves")
        if not os.path.isdir(saves_dir):
            return "unknown"
        entries = os.listdir(saves_dir)
        if any(n.lower().endswith(".ess") for n in entries):
            return "found"
        if any(os.path.exists(os.path.join(gdir, n)) for n in ("Morrowind.exe", "Morrowind.ini")):
            return "confirmed_empty"
    except OSError:
        return "unknown"
    return "unknown"


def count_saves(gdir):
    """How many .ess saved games the game's Saves folder and its subfolders hold; 0 when unreadable."""
    if not gdir:
        return 0
    n = 0
    try:
        for _root, _dirs, files in os.walk(os.path.join(gdir, "Saves")):
            n += sum(1 for f in files if f.lower().endswith(".ess"))
    except (OSError, TypeError):
        return n
    return n


def asks_about_saves(tool, args):
    """True for a live mwdialog_check --full without --preserve-saves: the run whose own [y/N] about saved games
    the GUI's confirmation answers (mwdialog_check.confirm_full_if_saves)."""
    if tool != "mwdialog_check":
        return False
    flags = {flag for flag, _g in split_check_args(args) if flag}
    return "--full" in flags and "--dry-run" not in flags and not saves_mode_of(tool, args)


def saves_warning(n, saves_choice=None):
    """The confirmation's lines about the n saved games a full repair could upset (n > 0)."""
    found = f"{n} saved game was found." if n == 1 else f"{n:,} saved games were found."
    then = {"update": "Your saved games are updated to match right after the repairs.",
            "": "You chose a new game, so the saved games are not updated."}.get(
        saves_choice, "You will be asked afterwards whether to update your saved games to match.")
    return [found + " The repairs rewrite plugins and the load order, which can upset an existing character. "
            + then]


def default_saves_choice(state=None):
    """Default Saved games mode: "update" (the recommended option) when saves are found or unknown; "" (new game)
    only when the folder is confirmed to have no saved games."""
    if state is None:
        state = saves_state()
    return "" if state == "confirmed_empty" else "update"


def has_saves():
    """True when the game's Saves folder holds a saved game."""
    return saves_state() == "found"


# Explicit classification of every exposed CLI switch/positional across all 3 tools (GUI-06).
# Each entry is one of:
#   "read_only"             - does not mutate game/mod files on its own
#   "mutating_with_dry_run" - mutates unless --dry-run is also passed
#   "mutating"              - always mutates (never previewable even with --dry-run)
# Unknown tools and unknown flags fail closed (treated as mutating).
TOOL_FLAGS = {
    "vortex_tidy": {
        "--staging": "read_only",
        "--only": "read_only",
        "--skip": "read_only",
        "--apply": "mutating",
        "--yes": "read_only",
        "--undo": "mutating",
        "--force": "read_only",
        "--no-assets": "read_only",
        "--no-lua": "read_only",
        "--lua-only": "read_only",
        "--lua-level": "read_only",
        "--luajit": "read_only",
        "--lua-log": "read_only",
        "--no-reduce-textures": "read_only",
        "--no-reduce-splash": "read_only",
        "--no-coins": "read_only",
        "--pack-report": "read_only",
        "--after-mwse-update": "mutating",
        "--mwse-version-before": "read_only",
    },
    "mwdialog_luafix": {
        "paths": "read_only",
        "--staging": "read_only",
        "--apply": "mutating",
        "--yes": "read_only",
        "--undo": "mutating",
        "--force": "read_only",
        "--level": "read_only",
        "--include-own": "read_only",
        "--luajit": "read_only",
        "--no-syntax-check": "read_only",
        "--log-shim-always": "read_only",
        "--lua-log": "read_only",
        "--no-cache": "read_only",
        "--all": "read_only",
        "--json": "read_only",
        "--diff": "read_only",
        "--core-only": "mutating_with_dry_run",
        "--dry-run": "read_only",
    },
    "mwdialog_check": {
        "data_dir": "read_only",
        "--plugins": "read_only",
        "--ini": "read_only",
        "--only": "read_only",
        "--min-severity": "read_only",
        "--no-sounds": "read_only",
        "--csv": "read_only",
        "--encoding": "read_only",
        "--fix": "mutating_with_dry_run",
        "--dry-run": "read_only",
        "--yes": "read_only",
        "--cross-cell": "read_only",
        "--cross-cell-unmove": "read_only",
        "--cross-cell-moves": "read_only",
        "--restore": "mutating_with_dry_run",
        "--no-placeholders": "read_only",
        "--restore-all": "mutating_with_dry_run",
        "--undo-all": "mutating_with_dry_run",
        "--clean-up": "mutating_with_dry_run",
        "--clean-up-undo": "mutating_with_dry_run",
        "--fix-log": "read_only",
        "--multipatch": "mutating_with_dry_run",
        "--disable-mismatched": "mutating_with_dry_run",
        "--mismatch-threshold": "read_only",
        "--vortex-downloads": "read_only",
        "--no-archive-lookup": "read_only",
        "--no-master-guard": "read_only",
        "--longpaths-undo": "mutating_with_dry_run",
        "--restore-unused": "mutating_with_dry_run",
        "--repair-sounds": "mutating_with_dry_run",
        "--no-voice-carry": "read_only",
        "--no-copy-dedupe": "read_only",
        "--no-merge-objects": "read_only",
        "--no-beast-skeleton": "read_only",
        "--all": "mutating_with_dry_run",
        "--full": "mutating_with_dry_run",
        "--header": "read_only",
        "--set-author": "mutating",
        "--set-description": "mutating",
        "--conflict-all-places": "read_only",
        "--cell-conflicts": "read_only",
        "--defer-pathgrids": "read_only",
        "--only-incompatible": "read_only",
        "--only-new": "read_only",
        "--fresh-answers": "read_only",
        "--discard-fix-answers": "mutating_with_dry_run",
        "--sync-master-sizes": "mutating_with_dry_run",
        "--use-answers": "read_only",
        "--conflict-min": "read_only",
        "--conflict-top": "read_only",
        "--conflict-all": "read_only",
        "--collide-radius": "read_only",
        "--no-interactive": "read_only",
        "--vortex-dir": "read_only",
        "--no-vortex": "read_only",
        "--restore-textures": "mutating_with_dry_run",
        "--remove-generated": "mutating_with_dry_run",
        "--asset-check": "read_only",
        "--no-reduce-textures": "read_only",
        "--no-reduce-splash": "read_only",
        "--no-doubled": "read_only",
        "--scriptfix": "mutating_with_dry_run",
        "--scriptfix-report": "read_only",
        "--scriptfix-undo": "mutating_with_dry_run",
        "--scriptfix-loop-mode": "read_only",
        "--no-scriptfix": "read_only",
        "--preserve-saves": "read_only",
        "--mwrecompile": "read_only",
        "--reenable": "mutating_with_dry_run",
        "--redundant": "read_only",
        "--redundant-auto": "mutating_with_dry_run",
        "--no-redundant": "read_only",
        "--redundant-undo": "mutating_with_dry_run",
        "--trace": "read_only",
        "--clean": "mutating_with_dry_run",
        "--remove-unused-masters": "mutating_with_dry_run",
        "--sort": "mutating_with_dry_run",
        "--no-mlox-rules": "read_only",
        "--update-rules": "mutating_with_dry_run",
        "--bug-reports": "mutating_with_dry_run",
        "--no-bug-reports": "read_only",
        "--no-add-masters": "read_only",
        "--no-content-order": "read_only",
        "--restore-dates": "mutating_with_dry_run",
        "--add-all-esp": "mutating_with_dry_run",
        "--merge": "mutating_with_dry_run",
        "--auto-merge": "mutating_with_dry_run",
        "--merge-name": "read_only",
        "--merge-plan": "read_only",
        "--update-saves": "mutating_with_dry_run",
        "--update-saves-undo": "mutating_with_dry_run",
        "--plan-size": "read_only",
        "--no-follow-up": "read_only",
        "--unmerge": "mutating_with_dry_run",
        "--merge-all": "read_only",
        "--merge-with": "read_only",
        "--play": "mutating",
        "--steam-appid": "read_only",
        "--play-anyway": "read_only",
        "--exe": "read_only",
        "--play-force": "read_only",
        "--capture-logs": "read_only",
        "--rebaseline-hashes": "mutating",
    },
}

CHANGES = {
    "vortex_tidy": {k for k, v in TOOL_FLAGS["vortex_tidy"].items() if v != "read_only"},
    "mwdialog_luafix": {k for k, v in TOOL_FLAGS["mwdialog_luafix"].items() if v != "read_only"},
    "mwdialog_check": {k for k, v in TOOL_FLAGS["mwdialog_check"].items() if v == "mutating"},
}


# ---- "Update Saves Now?" after a run that changed plugins or the load order without --preserve-saves ----------

# mwdialog_check switches that change plugins, the load order or which plugins are on. Left out on purpose:
# --clean-up/--clean-up-undo (backups only), --bug-reports/--update-rules (text files), --set-author/
# --set-description (plugin header text), --repair-sounds/--restore-textures/--restore-unused/--remove-generated
# (sound and texture files), and the save tools and --play themselves.
SAVE_AFFECTING = frozenset({
    "--full", "--all", "--fix", "--patch-esm", "--sort", "--auto-merge", "--merge", "--unmerge",
    "--redundant", "--redundant-auto", "--redundant-undo", "--remove-unused-masters", "--disable-mismatched",
    "--reenable", "--restore", "--restore-all", "--restore-dates", "--undo-all", "--scriptfix", "--scriptfix-undo",
    "--multipatch", "--add-all-esp", "--cross-cell-moves", "--cross-cell-unmove", "--clean", "--longpaths-undo",
})
NO_SAVES_PROMPT = frozenset({          # never ask after these: the save tools themselves, and starting the game
    "--update-saves", "--unscrew-saves", "--unfuq-saves", "--update-saves-undo",
    "--play", "--play-anyway", "--play-force", "--rebaseline-hashes",
})
UPDATE_SAVES_TITLE = "Update Saves Now?"
UPDATE_SAVES_QUESTION = ("Your plugin list or load order changed. Update your recent saved games to match? "
                         "Each save is backed up first.")
_DONE_STATUSES = ("completed_ok", "completed_with_findings")
_BAD_LEVELS = ("problem", "blocked", "cancelled", "incomplete")

# mwdialog_check options that take a value (from its parser), for reading the target location out of a run's args
_CHECK_ONE_VALUE = frozenset({
    "--ini", "--openmw-cfg", "--min-severity", "--csv", "--encoding", "--cross-cell", "--mismatch-threshold",
    "--vortex-downloads", "--downloads", "--set-author", "--set-description", "--merge-name", "--steam-appid",
    "--exe", "--conflict-min", "--conflict-top", "--collide-radius", "--vortex-dir", "--staging",
    "--scriptfix-loop-mode", "--soundfix-loop-mode", "--mwrecompile", "--fix-log",
})
_CHECK_MANY_VALUES = frozenset({
    "--plugins", "--only", "--restore", "--header", "--merge", "--merge-with", "--trace",
    "--unmerge", "--reenable", "--redundant-undo",
})
_CHECK_OPT_VALUE = {"--preserve-saves": ("basic", "strict"), "--update-saves": None,
                    "--unscrew-saves": None, "--unfuq-saves": None}
_LOCATION_ONE = ("--ini", "--encoding", "--vortex-dir", "--staging")


def _check_options():
    return [s for s in TOOL_FLAGS["mwdialog_check"] if s.startswith("--")]


def _resolve_check_flag(name):
    """The full mwdialog_check switch for name, allowing argparse's unique abbreviations; name if unknown."""
    if name in TOOL_FLAGS["mwdialog_check"] or not name.startswith("--"):
        return name
    matches = [s for s in _check_options() if s.startswith(name)]
    return matches[0] if len(matches) == 1 else name


def _is_option(tok):
    return isinstance(tok, str) and tok.startswith("-") and tok != "-" and not _looks_negative_number(tok)


def _looks_negative_number(tok):
    try:
        float(tok)
        return True
    except ValueError:
        return False


def split_check_args(args):
    """[(flag or None, [tokens])] for a mwdialog_check argument list: each option with the values it takes, and
    each positional as (None, [token])."""
    args = [a for a in (args or ()) if isinstance(a, str)]
    out, i, n, only_positional = [], 0, len(args), False
    while i < n:
        tok = args[i]
        if not only_positional and tok == "--":
            only_positional = True
            i += 1
            continue
        if only_positional or not _is_option(tok):
            out.append((None, [tok]))
            i += 1
            continue
        name, eq, _val = tok.partition("=")
        full = _resolve_check_flag(name)
        group = [tok]
        i += 1
        if not eq:
            if full in _CHECK_ONE_VALUE and i < n:
                group.append(args[i])
                i += 1
            elif full in _CHECK_MANY_VALUES:
                while i < n and not _is_option(args[i]):
                    group.append(args[i])
                    i += 1
            elif full in _CHECK_OPT_VALUE and i < n:
                allowed = _CHECK_OPT_VALUE[full]
                if (allowed is not None and args[i] in allowed) or \
                        (allowed is None and (args[i] == "all" or args[i].isdigit())):
                    group.append(args[i])
                    i += 1
        out.append((full, group))
    return out


def should_prompt_update_saves(tool, args, rc, saves_state, gui_result=None, cancelled=False, preview=False,
                               summary_level=None):
    """True when a finished mwdialog_check run changed plugins or the load order without --preserve-saves, so the
    GUI should ask "Update Saves Now?"."""
    if tool != "mwdialog_check" or preview or cancelled or saves_state == "confirmed_empty":
        return False
    flags = {flag for flag, _g in split_check_args(args) if flag}
    if "--dry-run" in flags or flags & NO_SAVES_PROMPT or "--preserve-saves" in flags:
        return False
    if not flags & SAVE_AFFECTING:
        return False
    status = gui_result.get("status") if isinstance(gui_result, dict) else None
    if status in run_summary.VALID_STATUSES:
        return status in _DONE_STATUSES and gui_result.get("changes_applied") is True
    return rc in (0, 1) and summary_level not in _BAD_LEVELS


def update_saves_args(orig_args):
    """Arguments for mwdialog_check --update-saves on the same game as orig_args: its Data Files folder, --ini,
    --plugins, --encoding and --vortex-dir/--staging, if given. --update-saves goes last so it never takes a
    following token as its count."""
    data_dir, kept = None, []
    for flag, group in split_check_args(orig_args):
        if flag is None:
            if data_dir is None:
                data_dir = group[0]
        elif flag in _LOCATION_ONE or flag == "--plugins":
            kept.extend(group)
    return ([data_dir] if data_dir is not None else []) + kept + ["--update-saves"]


def is_preview(tool, args):
    """True only when tool and every flag are explicitly classified as non-mutating (fail-closed)."""
    known = TOOL_FLAGS.get(tool)
    if known is None:
        return False
    flag_names = set()
    for a in args:
        if not isinstance(a, str):
            return False
        if a.startswith("-"):
            name = a.split("=", 1)[0]
            if name not in known:
                return False
            flag_names.add(name)
    if any(known[f] == "mutating" for f in flag_names):
        return False
    if tool == "mwdialog_check":
        return "--dry-run" in flag_names
    if any(known[f] == "mutating_with_dry_run" for f in flag_names) and "--dry-run" not in flag_names:
        return False
    return True


def graded_rows(tool, groups):
    """Every field of a tab, easy first, then by name; the argparse groups don't matter to the user."""
    rows = [f for _title, rs in groups for f in rs]
    return sorted(rows, key=lambda f: grades.sort_key(tool, f["flag"] or f["dest"]))


HIDDEN = {"--convert-omwscripts", "--no-convert-omwscripts", "--openmw-cfg", "--patch-esm"}        # not offered in the GUI


def plan_files():
    """{plan file: mtime} for the plans the tools write (tidy's and luafix's, mwdialog_check's merge plan)."""
    import glob
    import mwdialog_paths as MP
    out = {}
    for d in {MP.PLANS_DIR, MP.GENERATED_DIR, run_cwd()}:
        for p in glob.glob(os.path.join(d, "*_plan.txt")):
            try:
                out[p] = os.path.getmtime(p)
            except OSError:
                pass
    return out


def new_plans(before, now):
    """The plans written or rewritten since 'before', both {path: mtime}."""
    return sorted(p for p, t in now.items() if before.get(p) != t)


def _field_flag(option_strings):
    """The switch the GUI shows: the current name, which a tool lists first (--scriptfix, not --soundfix)."""
    for s in option_strings:
        if s.startswith("--"):
            return s
    return option_strings[0] if option_strings else ""


def alias_map(parser):
    """{older name: current name} for every switch of the parser with more than one name."""
    # a hidden copy of a switch under older names only (--unscrew-saves for --update-saves) maps to the shown one
    shown = {}
    for a in parser._actions:
        if a.help != argparse.SUPPRESS and a.option_strings:
            shown.setdefault(a.dest, _field_flag(a.option_strings))
    out = {}
    for a in parser._actions:
        cur = shown.get(a.dest, _field_flag(a.option_strings))
        out.update({s: cur for s in a.option_strings if s.startswith("--") and s != cur})
    return out


def plain_text(text, aliases):
    """A tool's help text with older names left out: a "(was --old)" note goes, any other --old becomes the
    current name."""
    text = re.sub(r"^\(was [^)]*\)\s*", "", text or "")
    for old in sorted(aliases, key=len, reverse=True):
        text = re.sub(r"(?<![\w-])" + re.escape(old) + r"(?![\w-])", aliases[old], text)
    return text


def fields(parser):
    """[(group title, [field])] in the parser's order. A field is a dict: flag ('' for a positional), dest,
    kind ('check', 'choice' or 'text'), help, choices, default, many (several values), group (mutually
    exclusive group index or None)."""
    exclusive = {}
    for i, g in enumerate(parser._mutually_exclusive_groups):
        for a in g._group_actions:
            exclusive[a] = i
    out = []
    aliases = alias_map(parser)
    for group in parser._action_groups:
        rows = []
        for a in group._group_actions:
            if isinstance(a, (argparse._HelpAction, argparse._VersionAction)) or a.help == argparse.SUPPRESS \
                    or (a.option_strings and _field_flag(a.option_strings) in HIDDEN):
                continue
            if a.nargs == 0:
                kind = "check"
            elif a.choices:
                kind = "choice"
            else:
                kind = "text"
            # only a plain value is a default to show; a sentinel such as object() means "not given"
            plain = isinstance(a.default, (str, int, float)) and not isinstance(a.default, bool)
            default = a.default if plain and a.default != argparse.SUPPRESS else ""
            rows.append({"flag": _field_flag(a.option_strings), "dest": a.dest, "kind": kind,
                         "help": plain_text(a.help, aliases),
                         # a blank first choice when there is no default: leaves the switch out
                         "choices": ([""] if default == "" else []) + [str(c) for c in a.choices or ()],
                         "default": str(default),
                         "many": a.nargs in ("+", "*") or isinstance(a, argparse._AppendAction),
                         "append": isinstance(a, argparse._AppendAction), "group": exclusive.get(a)})
        if rows:
            out.append((group.title, rows))
    return out


QUOTE_ERROR = 'There is an open quote in %s. Add the closing " or remove it.'


def locked(values, includes):
    """The switches a ticked layered switch already runs."""
    return {c for parent, kids in includes.items() if values.get(parent) is True for c in kids}


def argv_for(groups, values, includes):
    """The arguments for these values (flag or dest -> True/False/text); locked switches are left out."""
    lock = locked(values, includes)
    pos, opt = [], []
    for _title, rows in groups:
        for f in rows:
            key = f["flag"] or f["dest"]
            v = values.get(key)
            if f["kind"] == "check":
                if v is True and key not in lock:
                    opt.append(key)
                continue
            v = (v or "").strip()
            if not v or (f["kind"] == "choice" and v == f["default"]):
                continue
            try:
                parts = shlex.split(v, posix=False) if f["many"] else [v]
            except ValueError:                    # an unclosed quote (CT101-USE-03)
                raise ValueError(QUOTE_ERROR % key)
            parts = [p[1:-1] if len(p) > 1 and p[0] == p[-1] == '"' else p for p in parts]
            if not f["flag"]:
                pos += parts
            elif f["append"]:
                for p in parts:
                    opt += [key, p]
            else:
                opt += [key] + parts
    return pos + opt


def console_python():
    """python.exe: under pythonw.exe a child should still use python.exe."""
    exe = sys.executable
    console = os.path.join(os.path.dirname(exe), "python.exe")
    if os.path.basename(exe).lower() == "pythonw.exe" and os.path.exists(console):
        exe = console
    return exe


def _subcommand_for(script):
    base = os.path.basename(script)
    if base in SUBCOMMANDS:
        return list(SUBCOMMANDS[base])
    stem = os.path.splitext(base)[0]
    return list(SUBCOMMANDS.get(stem, ()))


def cli_argv(script, args, frozen=None, tools_dir=None):
    """Build the subprocess argv: sibling conflict-tools.exe when frozen, python + script in source mode."""
    if frozen is None:
        frozen = is_frozen()
    if tools_dir is None:
        tools_dir = TOOLS
    if frozen:
        return [os.path.join(tools_dir, CLI_EXE)] + _subcommand_for(script) + list(args)
    return [console_python(), os.path.join(tools_dir, script)] + list(args)


def _quoted(path):
    """path in double quotes (for a command line the user copies into cmd.exe)."""
    return '"' + str(path).replace('"', '') + '"'


def display_command(script, args, frozen=None, cwd=None, tools_dir=None):
    """The command line shown in the Copy command bar and at the top of Show details (CT101-USE-05): the full
    executable path, quoted, and - when the run's working folder cwd is known - a cd to that folder first, so the
    copied command runs the same tool on the same game as the GUI."""
    if frozen is None:
        frozen = is_frozen()
    if tools_dir is None:
        tools_dir = TOOLS
    if frozen:
        parts = [_quoted(os.path.join(tools_dir, CLI_EXE))] + _subcommand_for(script)
    else:
        parts = [_quoted(console_python()), _quoted(os.path.join(tools_dir, script))]
    cmd = " ".join(parts + [subprocess.list2cmdline([a]) for a in args])
    if cwd:
        cmd = ("cd /d " if os.name == "nt" else "cd ") + _quoted(cwd) + " && " + cmd
    return cmd


def _close_stream(stream):
    if stream is not None:
        try:
            stream.close()
        except (BrokenPipeError, OSError, ValueError):
            pass


# ---- the confirmation before a run that changes the game (USE-04) -------------------------------------------
TAB_TITLES = {"vortex_tidy": "Vortex mods", "mwdialog_check": "Plugin tools", "mwdialog_luafix": "MWSE Lua"}
CONFIRM_LABELS = {
    ("vortex_tidy", "apply"): "Apply Vortex changes",
    ("vortex_tidy", "undo"): "Undo Vortex changes",
    ("vortex_tidy", "after_mwse_update"): "Apply Vortex changes",
    ("mwdialog_check", "undo_all"): "Restore files",
    ("mwdialog_check", "undo"): "Restore files",
    ("mwdialog_check", "play"): "Play Morrowind",
    ("mwdialog_luafix", "apply"): "Apply Lua fixes",
    ("mwdialog_luafix", "core_apply"): "Apply Lua fixes",
    ("mwdialog_luafix", "undo"): "Undo Lua fixes",
}
SAVES_MODE_TEXT = {
    "update": "Full repairs, then update saved games after fixing",
    "": "New game (full repairs)",
    "--preserve-saves": "Protect saved games",
    "--preserve-saves=strict": "Protect saved games — maximum protection",
}


def saves_confirm_text(mode, saves_choice=None, repair=True):
    """The confirmation's Saved games line for a run whose --preserve-saves mode is mode (from saves_mode_of).
    Without --preserve-saves, the simple view's choice (saves_choice) tells updating saves after fixing apart from
    a new game; a repair started from Advanced options is described as full repairs followed by updating saves.
    repair=False (Restore, Undo, Update saves) keeps the plain full-repairs wording."""
    if mode:
        return SAVES_MODE_TEXT[mode]
    if saves_choice == "" or (saves_choice is None and not repair):
        return SAVES_MODE_TEXT[""]
    return SAVES_MODE_TEXT["update"]


def saves_mode_of(tool, args):
    """The --preserve-saves mode a mwdialog_check run uses: "", "--preserve-saves" or "--preserve-saves=strict";
    None for other tools."""
    if tool != "mwdialog_check":
        return None
    mode = ""
    for flag, group in split_check_args(args):
        if flag != "--preserve-saves":
            continue
        value = group[0].partition("=")[2] if "=" in group[0] else (group[1] if len(group) > 1 else "basic")
        mode = "--preserve-saves=strict" if value == "strict" else "--preserve-saves"
    return mode


def confirm_label_for(tool, args, preview=False):
    """The action-specific label of the confirmation's primary button."""
    act = run_summary.infer_action(tool, args, preview)
    flags = {a.split("=", 1)[0] for a in args if isinstance(a, str)}
    if tool == "mwdialog_check" and flags & {"--update-saves", "--update-saves-undo"}:
        return "Update saves" if "--update-saves" in flags else "Restore files"
    return CONFIRM_LABELS.get((tool, act), "Apply repairs" if tool == "mwdialog_check" else "Make changes")


def build_confirmation_summary(what, does, tool, args, game_folder=None, label=None, target=None, saves_choice=None,
                               saves_found=0):
    """(title, body, confirm_label) for the confirmation shown before a run that changes the game: the verified
    Morrowind folder, the saved-game protection (mwdialog_check runs), and what the action will do."""
    title = "Confirm: " + what
    lines = ["Morrowind folder: " + (game_folder or "none verified")]
    if target and target.get("overridden"):
        lines.append("(set by an Advanced option, not the folder selected at the top)")
    if target and target.get("staging"):
        lines.append("Vortex staging folder: " + target["staging"] + " (set by an Advanced option)")
    act = run_summary.infer_action(tool, args, preview=False)
    flags = {a.split("=", 1)[0] for a in (args or ()) if isinstance(a, str)}
    mode = saves_mode_of(tool, args)
    is_repair = (tool == "mwdialog_check" and act in ("full", "fix")
                 and not (flags & {"--update-saves", "--update-saves-undo"}))
    if mode is not None and is_repair:
        lines.append("Saved games: " + saves_confirm_text(mode, saves_choice, repair=True))
        if saves_found and asks_about_saves(tool, args):
            lines += saves_warning(saves_found, saves_choice)
    lines.append("")
    lines.append(what + (": " + does if does else ""))
    lines.append("")
    if tool == "mwdialog_check" and act in ("undo", "undo_all"):
        lines.append("Puts back plugins from their automatic backups. If the tool has questions, they will appear "
                     "right in this window.")
    elif tool == "vortex_tidy" and act in ("apply", "after_mwse_update"):
        lines.append("This changes files in Vortex's staging folder and saves automatic backups in the "
                     "conflict-tools backup folder. Deploy in Vortex afterwards.")
    elif tool == "vortex_tidy" and act == "undo":
        lines.append("Puts back staged mod files from their automatic backups. Deploy in Vortex afterwards.")
    else:
        lines.append("This changes your game files and saves automatic backups in the conflict-tools backup folder. "
                     "If the tool has questions, they will appear right in this window.")
    return title, "\n".join(lines), label or confirm_label_for(tool, args)


def report_zip_path(text):
    """The support zip a --pack-report run saved: it prints exactly one line, the zip's full path. None when no
    printed .zip exists."""
    for line in reversed((text or "").replace("\r", "\n").splitlines()):
        s = line.strip().strip('"')
        if s.lower().endswith(".zip") and os.path.isfile(s):
            return s
    return None


def reports_folder(gdir):
    """The reports folder to open: the game's conflict-tools\reports (where --pack-report saves its zip,
    mwdialog_report.tools_dir), else the tools' state reports folder (log captures), else the tools' own. The
    first that exists; the state one when none does yet."""
    import mwdialog_paths as MP
    state = os.path.join(MP.STATE_ROOT, "reports")
    found = [os.path.join(gdir, "conflict-tools", "reports")] if gdir else []
    for cand in found + [state, os.path.join(MP.TOOL_DIR, "reports")]:
        if os.path.isdir(cand):
            return cand
    return state


SUMMARY_MAX = 7                     # result lines shown before "...more"; Next: and the details hint always stay


def cap_summary(lines, limit=SUMMARY_MAX):
    """The result's lines, at most limit of them before the closing Next: / details lines, so a long result never
    pushes the buttons out of the window (Show full report opens them all)."""
    lines = list(lines)
    tail = [ln for ln in lines if ln.startswith("Next:") or ln == run_summary.DETAILS_HINT]
    body = [ln for ln in lines if ln not in tail]
    if len(body) > limit:
        body = body[:limit - 1] + [f"...and {len(body) - limit + 1} more lines: press Show full report."]
    return body + tail


def ask_live_confirm(parent, title, body, confirm_label, ico=None):
    """A modal confirmation in the window's colours. Cancel is focused by default; Escape and closing cancel;
    Return presses whichever button has focus. Returns True only when the action button was pressed."""
    import tkinter as tk
    from tkinter import ttk
    from mwmanager_theme import COLORS

    answer = {"ok": False}
    win = tk.Toplevel(parent)
    win.title(title)
    win.configure(background=COLORS["surface"])
    win.transient(parent)
    win.resizable(False, False)
    if ico:
        try:
            win.iconbitmap(ico)
        except tk.TclError:
            pass
    tk.Label(win, text=body, justify="left", anchor="w", wraplength=560, background=COLORS["surface"],
             foreground=COLORS["text"], padx=16, pady=12).pack(fill="both", expand=True)
    row = tk.Frame(win, background=COLORS["surface"])
    row.pack(fill="x", padx=16, pady=(0, 12))

    def close(ok):
        answer["ok"] = ok
        win.destroy()

    cancel = ttk.Button(row, text="Cancel", command=lambda: close(False))
    go = ttk.Button(row, text=confirm_label, style="Primary.TButton", command=lambda: close(True))
    go.pack(side="right")
    cancel.pack(side="right", padx=(0, 8))
    win.protocol("WM_DELETE_WINDOW", lambda: close(False))
    win.bind("<Escape>", lambda _e: close(False))
    win.bind("<Return>", lambda _e: (win.focus_get().invoke() if isinstance(win.focus_get(), ttk.Button) else None))
    win.update_idletasks()
    try:
        x = parent.winfo_rootx() + max(0, (parent.winfo_width() - win.winfo_width()) // 2)
        y = parent.winfo_rooty() + max(0, (parent.winfo_height() - win.winfo_height()) // 3)
        win.geometry("+%d+%d" % (x, y))
    except tk.TclError:
        pass
    win.grab_set()
    cancel.focus_set()
    parent.wait_window(win)
    return answer["ok"]


def show_quick_start(parent, path, ico=None):
    """Open Quick Start guide in a built-in read-only Tk Toplevel window instead of launching a raw .md file."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            content = fh.read()
    except OSError as e:
        content = f"Could not read Quick Start guide:\n{e}"
    return show_text(parent, "Quick Start guide", content, ico)


def show_text(parent, title, content, ico=None):
    """A read-only text window in the GUI's colours (the Quick Start guide, a result's full report)."""
    import tkinter as tk
    from tkinter import ttk
    from mwmanager_theme import COLORS

    win = tk.Toplevel(parent)
    win.title(title)
    win.configure(background=COLORS["surface"])
    win.geometry("780x580")
    win.minsize(520, 360)
    if ico:
        try:
            win.iconbitmap(ico)
        except tk.TclError:
            pass
    body = ttk.Frame(win)
    body.pack(fill="both", expand=True, padx=10, pady=(10, 6))
    bar = ttk.Scrollbar(body, orient="vertical")
    box = tk.Text(body, wrap="word", font="TkTextFont", background=COLORS["field"],
                  foreground=COLORS["text"], yscrollcommand=bar.set, padx=10, pady=8)
    bar.configure(command=box.yview)
    bar.pack(side="right", fill="y")
    box.pack(side="left", fill="both", expand=True)
    box.insert("1.0", content)
    box.configure(state="disabled")
    row = ttk.Frame(win)
    row.pack(fill="x", padx=10, pady=(0, 10))
    ttk.Button(row, text="Close", command=win.destroy).pack(side="right")
    win.bind("<Escape>", lambda _e: win.destroy())
    return win


def confirm_stop_job(job, preview, ask_yes_no):
    """Stop policy (GUI-02): read-only previews stop immediately; live/mutating jobs require confirmation."""
    if job is None or job.finished():
        return True
    if preview:
        job.stop()
        return True
    confirmed = bool(ask_yes_no(
        "Stop running job?",
        "This run may be changing your game files right now. Stopping it early could leave changes incomplete.\n\n"
        "Stop it anyway?",
        icon="warning",
        default="no",
    ))
    if confirmed:
        job.stop()
    return confirmed


# ---- M1: stop the whole child process tree on Windows ------------------------------------------------------
def _win_kernel32():
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = ctypes.c_void_p
    k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    k32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    k32.TerminateJobObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    return k32


def _win_job_for(proc):
    """Put proc (and every process it starts) in a Win32 Job Object, so Stop can end the whole tree.

    No KILL_ON_JOB_CLOSE limit (Freebuff B1): a program the tool starts and leaves running, such as Morrowind.exe
    from --play, the log watcher or Notepad, must survive the tool's normal exit and the closing of the job handle.
    Only Job.stop() ends the tree, with TerminateJobObject.

    Returns the job handle, or None when job objects are unavailable or assignment is refused."""
    if os.name != "nt":
        return None
    handle = None
    try:
        k32 = _win_kernel32()
        handle = k32.CreateJobObjectW(None, None)
        if not handle:
            return None
        ok = k32.AssignProcessToJobObject(handle, int(proc._handle))
        if not ok:
            k32.CloseHandle(handle)
            return None
        return handle
    except Exception:
        if handle:
            try:
                _win_kernel32().CloseHandle(handle)
            except Exception:
                pass
        return None


def _win_terminate_job(handle):
    try:
        return bool(_win_kernel32().TerminateJobObject(handle, 1))
    except Exception:
        return False


def _win_close_job(handle):
    try:
        _win_kernel32().CloseHandle(handle)
    except Exception:
        pass


def _win_taskkill_tree(pid):
    try:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass


class Job:
    """A tool run inside the GUI window (no console black box): stdout and stderr are captured together for the
    summary and "Show details", and interactive runs bridge prompts via stdin/stdout."""

    def __init__(self, script, args, interactive=False, cwd=None, saves_confirmed=False):
        self.script = script
        self.args = list(args)
        self.interactive = bool(interactive)
        self.cancelled = False
        self.argv = cli_argv(script, self.args)
        self.cwd = cwd or run_cwd()
        self.display_cmd = display_command(script, self.args, cwd=self.cwd)
        env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1", CONFLICT_TOOLS_GUI="1")
        # H3: every GUI run gets [[GUI_RESULT]], but only interactive runs (stdin=PIPE) may prompt.
        env["CONFLICT_TOOLS_GUI_INTERACTIVE"] = "1" if self.interactive else "0"
        env.pop("CONFLICT_TOOLS_GUI_SAVES_CONFIRMED", None)
        if saves_confirmed:                      # the confirmation already named the saved games (mwdialog_console)
            env["CONFLICT_TOOLS_GUI_SAVES_CONFIRMED"] = "1"
        stdin_mode = subprocess.PIPE if self.interactive else subprocess.DEVNULL
        self._stream = prompt_bridge.IncrementalOutputStream()
        self._lock = threading.Lock()
        self._stdin_lock = threading.Lock()
        self._last_read = time.monotonic()
        self.rc = None
        self.proc = subprocess.Popen(
            self.argv,
            cwd=self.cwd,
            env=env,
            stdin=stdin_mode,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self._win_job_lock = threading.Lock()
        self._win_job = _win_job_for(self.proc)
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

    def _close_stdin(self):
        with self._stdin_lock:
            _close_stream(self.proc.stdin)

    def _close_streams(self):
        self._close_stdin()
        _close_stream(self.proc.stdout)
        _close_stream(self.proc.stderr)

    def _read(self):
        decode = codecs.getincrementaldecoder("utf-8")("replace")
        stdout = self.proc.stdout
        try:
            if stdout is not None:
                while True:
                    data = stdout.read1(4096)
                    if not data:
                        break
                    chunk = decode.decode(data)
                    with self._lock:
                        self._stream.feed(chunk)
                        self._last_read = time.monotonic()
            tail = decode.decode(b"", final=True)
            if tail:
                with self._lock:
                    self._stream.feed(tail)
                    self._last_read = time.monotonic()
        except (OSError, ValueError):
            pass
        finally:
            self._close_streams()
            try:
                rc = self.proc.wait()
            except OSError:
                rc = -1
            if not self.cancelled:
                self._release_win_job()      # normal exit: close the handle; programs left running keep running
            with self._lock:
                self._stream.finish()
                self.rc = rc

    def _release_win_job(self):
        """Close the Win32 Job Object handle once (after the process exited, so nothing is killed)."""
        with self._win_job_lock:
            handle, self._win_job = self._win_job, None
        if handle:
            _win_close_job(handle)

    def pending_prompt(self, idle_s=prompt_bridge.FALLBACK_IDLE_S):
        """Return pending prompt info dict when the child is waiting for input, else None (O(1))."""
        if not self.interactive or self.finished():
            return None
        with self._lock:
            idle = time.monotonic() - self._last_read
            return self._stream.pending_prompt(idle, fallback_idle=idle_s)

    def send(self, answer):
        """Send one line of user input to the running child process and record it in the details log."""
        text = "" if answer is None else str(answer)
        with self._stdin_lock:
            stdin = self.proc.stdin
            if stdin is not None and not stdin.closed:
                try:
                    stdin.write((text + "\n").encode("utf-8"))
                    stdin.flush()
                except (BrokenPipeError, OSError, ValueError):
                    _close_stream(stdin)
        with self._lock:
            self._stream.record_answer(text)
            self._last_read = time.monotonic()

    def text(self):
        with self._lock:
            return self._stream.full_text()

    def drain_display(self):
        """Return only newly arrived clean text since the last drain_display() call."""
        with self._lock:
            return self._stream.drain_display()

    def snapshot_display(self):
        """Return full clean text and clear pending deltas (used when opening Details mid-run)."""
        with self._lock:
            return self._stream.snapshot_and_clear_delta()

    def gui_result(self):
        with self._lock:
            return self._stream.gui_result

    def progress(self):
        with self._lock:
            return self._stream.progress

    def finished(self):
        return self.rc is not None

    def close(self, timeout=5.0):
        """Deterministically close subprocess streams and join the reader thread."""
        self._close_streams()
        if threading.current_thread() is not self._reader and self._reader.is_alive():
            self._reader.join(timeout=timeout)
        if self.proc.poll() is None:
            try:
                self.proc.wait(timeout=1.0)
            except (subprocess.TimeoutExpired, OSError):
                pass
        self._close_streams()
        if self.proc.poll() is not None and (not self.cancelled or self.finished()):
            self._release_win_job()

    def stop(self):
        self.cancelled = True
        self._close_stdin()
        if os.name == "nt":
            self._stop_tree_windows()
        try:
            if self.proc.poll() is None:
                self.proc.terminate()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            try:
                self.proc.kill()
            except OSError:
                pass
            try:
                self.proc.wait(timeout=2.0)
            except (subprocess.TimeoutExpired, OSError):
                pass
        except OSError:
            pass
        self.close()
        if self.proc.poll() is not None:
            self._release_win_job()

    def _stop_tree_windows(self):
        """Kill the tool and every process it started (tidy --undo, texconv, 7z, ...)."""
        with self._win_job_lock:
            handle = self._win_job
        terminated = bool(handle) and _win_terminate_job(handle)
        if not terminated or self.proc.poll() is None:
            try:
                self.proc.wait(timeout=1.0)
            except (subprocess.TimeoutExpired, OSError):
                pass
        if self.proc.poll() is None:
            _win_taskkill_tree(self.proc.pid)
            try:
                self.proc.wait(timeout=2.0)
            except (subprocess.TimeoutExpired, OSError):
                pass


# ---- writable state root, and stdout/stderr under pythonw / console=False (Audit2 B4, Freebuff H5) ----------
STATE_DIR_ENV = "MWDIALOG_STATE_DIR"
STATE_DIR_NAME = "MorrowindConflictTools"
_STDIO_SINKS = []                         # kept open for the life of the process (no ResourceWarning at exit)


def _folder_writable(folder):
    """True when this process can create a file in folder (made first if missing)."""
    try:
        os.makedirs(folder, exist_ok=True)
        fd, probe = tempfile.mkstemp(prefix=".ctwrite", dir=folder)
        os.close(fd)
        os.remove(probe)
        return True
    except (OSError, ValueError):
        return False


def gui_state_root():
    """The writable folder for the GUI's own logs, chosen like the CLI's state root: $MWDIALOG_STATE_DIR when
    set; else the tools' folder when it is writable; else %LOCALAPPDATA%\\MorrowindConflictTools, or
    %TEMP%\\MorrowindConflictTools when that cannot be written either."""
    override = os.environ.get(STATE_DIR_ENV)
    if override:
        return os.path.abspath(override)
    if _folder_writable(TOOLS):
        return TOOLS
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    local = os.path.join(base, STATE_DIR_NAME)
    if _folder_writable(local):
        return local
    return os.path.join(tempfile.gettempdir(), STATE_DIR_NAME)


SETTINGS_FILE = "gui-settings.json"


def settings_path():
    """Path to the persisted GUI settings JSON in the writable state dir."""
    return os.path.join(gui_state_root(), SETTINGS_FILE)


def load_saved_game_dir():
    """Load and re-validate the last chosen Morrowind folder from gui-settings.json, or None."""
    try:
        with open(settings_path(), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    saved = data.get("game_dir")
    if isinstance(saved, str) and validate_game_dir(saved):
        return os.path.normpath(saved)
    return None


def save_game_dir(path):
    """Persist the chosen Morrowind folder to gui-settings.json in the writable state dir."""
    try:
        root = gui_state_root()
        os.makedirs(root, exist_ok=True)
        payload = {"game_dir": os.path.normpath(path) if path else None}
        with open(settings_path(), "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
    except OSError:
        pass


def startup_game_dir():
    """Resolve the initial Morrowind folder: explicit CHOSEN_GAME_DIR, else saved setting, else auto-detect."""
    if CHOSEN_GAME_DIR and validate_game_dir(CHOSEN_GAME_DIR):
        return CHOSEN_GAME_DIR
    saved = load_saved_game_dir()
    if saved:
        set_game_dir(saved)
        return saved
    return active_game_dir()


def _open_console_log():
    """A UTF-8 text stream for gui-console.log under the state root, else an in-memory or null stream."""
    try:
        folder = os.path.join(gui_state_root(), "reports")
        os.makedirs(folder, exist_ok=True)
        return open(os.path.join(folder, "gui-console.log"), "a", encoding="utf-8", errors="replace")
    except (OSError, ValueError):
        pass
    try:
        return open(os.devnull, "w", encoding="utf-8")
    except OSError:
        return io.StringIO()


def ensure_stdio_streams():
    """pythonw.exe and a PyInstaller console=False EXE start with sys.stdout and sys.stderr set to None, so any
    print() or warning in the tools would fail. Point each missing stream at a log-backed UTF-8 sink."""
    for name in ("stdout", "stderr"):
        if getattr(sys, name, None) is None:
            sink = _open_console_log()
            _STDIO_SINKS.append(sink)
            setattr(sys, name, sink)
            if getattr(sys, "__" + name + "__", None) is None:
                setattr(sys, "__" + name + "__", sink)


def error_log_path():
    return os.path.join(gui_state_root(), "reports", "gui-errors.log")


def report_gui_error(exc_type, exc, tb):
    """pythonw / windowed EXE has no console, so a failed button or start-up would look like nothing happened: write
    the full trace to reports\\gui-errors.log and say where it is in a dialog. Returns the log path (None if unwritable)."""
    import traceback
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    path = error_log_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')}\n{text}\n")
    except OSError:
        path = None
    try:
        from tkinter import messagebox
        where = f"The details are in:\n{path}" if path else "The details could not be written to a log."
        messagebox.showerror("Conflict Tools", f"Something went wrong: {exc}\n\n{where}")
    except Exception:
        pass
    return path



ACTION_LABELS = {
    ("vortex_tidy", "pack_report"): "Create a support report",
    ("vortex_tidy", "undo"): "Undo Vortex changes",
    ("vortex_tidy", "apply"): "Apply Vortex changes",
    ("vortex_tidy", "plan"): "Preview Vortex changes",
    ("mwdialog_check", "play"): "Play Morrowind",
    ("mwdialog_check", "undo_all"): "Restore previous files",
    ("mwdialog_check", "undo"): "Restore previous files",
    ("mwdialog_check", "full_preview"): "Preview repairs",
    ("mwdialog_check", "full"): "Apply recommended repairs",
    ("mwdialog_check", "check"): "Check my game",
}


def action_label_for(tool, args, preview=True):
    """A plain name for a run started from Advanced options, for the "Last result" header (USE-10)."""
    flags = {a.split("=", 1)[0] for a in args if isinstance(a, str)}
    if tool == "mwdialog_check" and "--update-saves" in flags:
        return "Update saves"
    if tool == "mwdialog_check" and "--update-saves-undo" in flags:
        return "Undo saved-game updates"
    act = run_summary.infer_action(tool, args, preview)
    if (tool, act) in ACTION_LABELS:
        return ACTION_LABELS[(tool, act)]
    tab = TAB_TITLES.get(tool, tool)
    return tab + (" (preview)" if preview else "")


# ---- Windows DPI awareness (Audit2 B3, Freebuff H6) --------------------------------------------------------
def enable_windows_dpi_awareness():
    """Windows only, before the Tk root exists: make the process per-monitor DPI aware (2) so the window is not
    blurry at 125-150% scaling; fall back to system DPI awareness on older Windows. Returns the mode set
    ("per-monitor", "system") or None (not Windows, or neither call worked)."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
    except ImportError:
        return None
    try:
        hr = ctypes.windll.shcore.SetProcessDpiAwareness(2)
        if hr == 0:
            return "per-monitor"
    except (AttributeError, OSError):
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
        return "system"
    except (AttributeError, OSError):
        return None


def apply_tk_scaling(root):
    """Windows only: set Tk's points-to-pixels scaling from the real DPI (pixels per inch / 72)."""
    if sys.platform != "win32":
        return None
    try:
        scaling = float(root.winfo_fpixels("1i")) / 72.0
        root.tk.call("tk", "scaling", scaling)
        return scaling
    except Exception:
        return None


def preview_is_standard(tool, args, selected_game_dir):
    """True when a preview ran exactly as the Simple view runs it on the selected Morrowind folder: no Advanced
    path override and no extra switches. Only then may the Result pane offer the Simple view's Apply button, which
    always runs the Simple preset on the selected folder (CT101-USE-01)."""
    args = [a for a in (args or ()) if isinstance(a, str)]
    target = resolve_effective_target(tool, args, selected_game_dir)
    if target["overridden"] or target["staging"]:
        return False
    if tool == "mwdialog_check":
        rest = [a for a in args if a not in ("--preserve-saves", "--preserve-saves=strict")]
        return sorted(rest) in (["--dry-run"], ["--dry-run", "--full"])
    if tool == "vortex_tidy":
        return args == []
    return False


PROMPT_CTX_LINES = 4                # most lines of prompt context shown before it scrolls (CT101-USE-02)


def gui():
    ensure_stdio_streams()
    enable_windows_dpi_awareness()
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    from mwmanager_theme import COLORS, apply_theme    # a copy of MWManager's, kept unchanged
    from plain_help import NO_DETAILS, PLAIN

    root = tk.Tk()
    apply_tk_scaling(root)
    root.report_callback_exception = report_gui_error    # Tk's default prints to stderr, unseen under pythonw
    ver = gui_version()
    root.title(window_title(ver))
    ico = icon_path()
    if ico:
        try:
            root.iconbitmap(ico)
        except tk.TclError:
            pass
    root.geometry("940x800")
    root.minsize(720, 560)
    style = apply_theme(root)
    style.map("TEntry", fieldbackground=[("readonly", COLORS["surface"])])    # clam's readonly default is light
    # a disabled label keeps its own background (the theme maps none, so clam's light grey showed through)
    for lbl_style in ("TLabel", "Muted.TLabel"):
        style.map(lbl_style, background=[("disabled", style.lookup(lbl_style, "background") or COLORS["canvas"])],
                  foreground=[("disabled", COLORS["faint"])])
    # own tab bar, so the advanced luafix tab can sit apart on the right; the notebook's tabs are hidden
    style.layout("Bare.TNotebook.Tab", [])
    style.configure("Tab.Toolbutton", background=COLORS["surface"], foreground=COLORS["muted"], padding=(14, 6))
    style.map("Tab.Toolbutton", background=[("selected", COLORS["surface_alt"]), ("active", COLORS["raised"])],
              foreground=[("selected", COLORS["gold"]), ("active", COLORS["text_strong"])])
    # a themed menu button, not root's menu bar: Windows draws that bar light whatever the theme says
    style.configure("TMenubutton", background=COLORS["surface_alt"], foreground=COLORS["text"],
                    arrowcolor=COLORS["gold"], padding=(12, 5))
    style.map("TMenubutton", background=[("active", COLORS["raised"])], foreground=[("active", COLORS["text_strong"])])

    # ---- the frame: a header with the view switch, the simple or the advanced view, the result, a footer --------
    header = ttk.Frame(root)
    header.pack(side="top", fill="x", padx=10, pady=(5, 1))
    ttk.Label(header, text="Morrowind Conflict Tools", font="TkHeadingFont").pack(side="left")
    if ver:
        ttk.Label(header, text=f"v{ver}", style="Muted.TLabel").pack(side="left", padx=(8, 0))
    view_btn = ttk.Button(header, style="Toolbar.TButton")
    view_btn.pack(side="right")
    folder_row = ttk.Frame(root)
    folder_row.pack(side="top", fill="x", padx=10)
    folder_btn = ttk.Button(folder_row, style="Toolbar.TButton")
    folder_btn.pack(side="right", padx=(6, 0))
    folder_label = ttk.Label(folder_row, text="", style="Muted.TLabel", wraplength=760, justify="left")
    folder_label.pack(side="left", fill="x", expand=True)
    folder_row.bind(
        "<Configure>",
        lambda e: folder_label.configure(wraplength=max(240, e.width - folder_btn.winfo_reqwidth() - 24)),
    )
    footer = ttk.Frame(root)
    footer.pack(side="bottom", fill="x", padx=6, pady=4)
    body = ttk.Frame(root)
    body.pack(side="top", fill="both", expand=True)
    simple = ttk.Frame(body)
    simple_canvas = tk.Canvas(simple, highlightthickness=0, background=COLORS["canvas"], height=200)
    simple_bar = ttk.Scrollbar(simple, orient="vertical", command=simple_canvas.yview)
    simple_inner = ttk.Frame(simple_canvas)
    simple_win = simple_canvas.create_window((0, 0), window=simple_inner, anchor="nw")
    simple_inner.bind("<Configure>", lambda _e: simple_canvas.configure(scrollregion=simple_canvas.bbox("all")))
    def autowrap(label):
        """Wrap a label at the width it is given, so no text runs past the window edge or under the scrollbar
        (a fixed wraplength guessed the space next to the buttons wrong). Pack it with fill="x"."""
        label.bind("<Configure>", lambda e: label.configure(wraplength=max(120, e.width - 4)), add="+")

    def _on_simple_configure(e):
        simple_canvas.itemconfigure(simple_win, width=e.width)

    simple_canvas.bind("<Configure>", _on_simple_configure)
    simple_canvas.configure(yscrollcommand=simple_bar.set)
    simple_bar.pack(side="right", fill="y")
    simple_canvas.pack(side="left", fill="both", expand=True)
    adv_view = ttk.Frame(body)
    cmd_error = ttk.Label(adv_view, text="", foreground=COLORS["red"], wraplength=880, justify="left")
    adv_view.bind("<Configure>", lambda e: cmd_error.configure(wraplength=max(240, e.width - 24)))

    # ---- the result of a run: a plain summary, inline prompts, and full output behind "Show details" ------------
    tabbar = ttk.Frame(adv_view)
    book = ttk.Notebook(adv_view, style="Bare.TNotebook")
    results = ttk.LabelFrame(root, text="Result")
    details_frame = ttk.LabelFrame(root, text="Technical details")
    headline = ttk.Label(results, text="", wraplength=880, justify="left", font="TkHeadingFont")
    summary = ttk.Label(results, text="", wraplength=880, justify="left")

    # Inline prompt bar (ash-and-brass themed, shown only while a running tool asks a question)
    prompt_frame = tk.Frame(
        results,
        background=COLORS["surface_alt"],
        highlightbackground=COLORS["gold"],
        highlightcolor=COLORS["gold"],
        highlightthickness=1,
    )
    # the prompt's context: a bounded, scrollable read-only area (at most PROMPT_CTX_LINES lines), so long context
    # never squeezes the choices or pushes the entry, Send and Stop out of the window (CT101-USE-02)
    prompt_ctx_box = tk.Frame(prompt_frame, background=COLORS["surface_alt"])
    prompt_ctx = tk.Text(
        prompt_ctx_box,
        height=1,
        width=20,
        wrap="word",
        background=COLORS["surface_alt"],
        foreground=COLORS["muted"],
        relief="flat",
        borderwidth=0,
        highlightthickness=0,
        padx=0,
        pady=0,
        cursor="arrow",
        takefocus=0,
    )
    prompt_ctx_bar = ttk.Scrollbar(prompt_ctx_box, orient="vertical", command=prompt_ctx.yview)
    prompt_ctx.configure(yscrollcommand=prompt_ctx_bar.set, state="disabled")
    prompt_ctx.pack(side="left", fill="both", expand=True)
    prompt_q = tk.Label(
        prompt_frame,
        text="",
        background=COLORS["surface_alt"],
        foreground=COLORS["text_strong"],
        font="TkHeadingFont",
        justify="left",
        anchor="w",
        wraplength=860,
    )
    prompt_choices = tk.Frame(prompt_frame, background=COLORS["surface_alt"])
    choice_canvas = tk.Canvas(prompt_choices, background=COLORS["surface_alt"], highlightthickness=0, height=1)
    choice_bar = ttk.Scrollbar(prompt_choices, orient="vertical", command=choice_canvas.yview)
    choice_inner = tk.Frame(choice_canvas, background=COLORS["surface_alt"])
    choice_win = choice_canvas.create_window((0, 0), window=choice_inner, anchor="nw")
    choice_canvas.configure(yscrollcommand=choice_bar.set)
    choice_canvas.pack(side="left", fill="both", expand=True)
    choice_buttons = []                                  # the current prompt's choice buttons, laid out in rows
    prompt_input_row = tk.Frame(prompt_frame, background=COLORS["surface_alt"])
    prompt_var = tk.StringVar()
    prompt_entry = ttk.Entry(prompt_input_row, textvariable=prompt_var, width=42)
    prompt_send = ttk.Button(prompt_input_row, text="Send", style="Primary.TButton")
    prompt_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
    prompt_send.pack(side="left")

    results.bind(
        "<Configure>",
        lambda e: [w.configure(wraplength=max(300, e.width - 36)) for w in (headline, summary, prompt_q)],
    )
    buttons = ttk.Frame(results)
    details_btn = ttk.Button(buttons, text="Show technical details")
    plan_btn = ttk.Button(buttons, text="Read the plan")
    full_btn = ttk.Button(buttons, text="Show full report")     # only when the summary was cut to SUMMARY_MAX
    next_btn = ttk.Button(buttons, style="Primary.TButton")
    stop_btn = ttk.Button(buttons, text="Stop")
    details = ttk.Frame(details_frame)
    details.pack(fill="both", expand=True, padx=8, pady=(4, 8))
    details_bar = ttk.Scrollbar(details, orient="vertical")
    details_box = tk.Text(details, wrap="none", height=6, width=40, font="TkFixedFont", background=COLORS["field"],
                          foreground=COLORS["text"], yscrollcommand=details_bar.set)
    details_bar.configure(command=details_box.yview)
    headline.pack(fill="x", padx=8, pady=(6, 0))
    summary.pack(fill="x", padx=8, pady=(2, 4))
    buttons.pack(fill="x", padx=8, pady=(0, 6))
    details_btn.pack(side="left")
    details_bar.pack(side="right", fill="y")
    details_box.pack(fill="both", expand=True)
    state = {"job": None, "preview": True, "text": "", "plans": [], "open": False, "noted": 0.0,
             "prompt_open": False, "prompt_end": -1, "action_label": None, "result_shown": False,
             "details_wanted": False}
    scroll_areas = []                                    # [(outer widget, canvas or text)] filled as views are built

    def wheel_target(widget):
        while widget is not None:
            for outer, target in scroll_areas:
                if widget is outer or widget is target:
                    return target
            widget = getattr(widget, "master", None)
        return None

    def on_wheel(ev):
        try:
            under = root.winfo_containing(ev.x_root, ev.y_root)
        except (tk.TclError, KeyError):
            return None
        target = wheel_target(under)
        if target is None:
            return None
        step = int(-ev.delta / 120) or (-1 if ev.delta > 0 else 1)
        first, last = target.yview()
        if (step < 0 and first <= 0.0) or (step > 0 and last >= 1.0):
            return None                                  # already at the end: nothing to scroll
        target.yview_scroll(step, "units")
        return "break"

    root.bind_all("<MouseWheel>", on_wheel)
    scroll_areas.append((simple, simple_canvas))
    scroll_areas.append((details, details_box))
    scroll_areas.append((prompt_choices, choice_canvas))
    scroll_areas.append((prompt_ctx_box, prompt_ctx))

    def choice_width():
        w = choice_canvas.winfo_width()
        return w if w > 50 else max(300, root.winfo_width() - 60)

    laying_out = {"busy": False, "done": None}

    def layout_choices(_event=None):
        if laying_out["busy"]:
            return
        laying_out["busy"] = True
        try:
            layout_choices_now()
        finally:
            laying_out["busy"] = False

    def layout_choices_now():
        """Lay the prompt's choice buttons out in rows that wrap at the available width, inside a bounded area
        that scrolls when the rows are taller (CT101-USE-02)."""
        avail = choice_width()
        if laying_out["done"] == (avail, tuple(choice_buttons)):
            return                                   # nothing changed since the last layout
        laying_out["done"] = (avail, tuple(choice_buttons))
        gap = 6
        for b in choice_buttons:
            b.configure(wraplength=max(120, avail - 24))     # a very long mod name wraps inside its button
        x = y = row_h = 0
        for b in choice_buttons:
            bw, bh = b.winfo_reqwidth(), b.winfo_reqheight()
            if x and x + bw > avail:
                x, y, row_h = 0, y + row_h + 4, 0
            b.place(x=x, y=y)
            x += bw + gap
            row_h = max(row_h, bh)
        total = y + row_h
        choice_inner.configure(width=avail, height=max(1, total))
        choice_canvas.itemconfigure(choice_win, width=avail)
        limit = 150 if root.winfo_height() >= 700 else 96   # keep the entry, Send and Stop on screen
        choice_canvas.configure(height=max(1, min(total, limit)), scrollregion=(0, 0, avail, total))
        if total > limit:
            choice_bar.pack(side="right", fill="y")
        else:
            choice_bar.pack_forget()
            choice_canvas.yview_moveto(0)

    choice_canvas.bind("<Configure>", layout_choices)

    def fit_details():
        """Cap Result + Technical details to ~1/3 of window height, sized to content up to that cap, and keep
        Technical details open with a small scroll area on resize instead of silently closing it."""
        if not state["open"]:
            return
        root.update_idletasks()
        h = root.winfo_height()
        if h <= 1:
            return
        cap_px = max(140, h // 3)
        res_h = results.winfo_reqheight() if results.winfo_manager() == "pack" else 0
        budget = max(48, cap_px - res_h - 24)
        max_lines = max(3, min(14, budget // 16))
        content_lines = max(3, len((state.get("text") or "").splitlines()) or 3)
        details_box.configure(height=min(content_lines, max_lines))

    root.bind("<Configure>", lambda e: fit_details() if e.widget is root else None, add="+")
    level_color = {"ok": COLORS["teal"], "attention": COLORS["gold"], "problem": COLORS["red"]}

    def set_summary(text):
        """The result's summary lines; an empty summary takes no room (it left a gap above a question)."""
        summary.configure(text=text)
        if text:
            summary.pack(fill="x", padx=8, pady=(2, 4), after=headline)
        else:
            summary.pack_forget()

    def set_details(text):
        details_box.configure(state="normal")
        details_box.delete("1.0", "end")
        details_box.insert("1.0", text[-2_000_000:] if len(text) > 2_000_000 else text)
        details_box.configure(state="disabled")
        details_box.see("end")

    def append_details(chunk):
        if not chunk:
            return
        details_box.configure(state="normal")
        details_box.insert("end", chunk)
        details_box.configure(state="disabled")
        details_box.see("end")

    def result_title():
        label = state["action_label"]
        return "Last result: " + label.rstrip(". ") if label else "Result"

    def set_details_open(want):
        state["details_wanted"] = want
        state["open"] = want
        if want:
            job = state["job"]
            if job is not None:
                live = job.snapshot_display() if hasattr(job, "snapshot_display") else job.text()
                text = format_details_text(live, None, ver)
            else:
                text = state["text"]
            set_details(text)
            if results.winfo_manager() == "pack":
                details_frame.pack(side="bottom", fill="x", padx=6, pady=(0, 4), before=results)
            else:                                # no result yet: results is not packed, so no "before" anchor
                details_frame.pack(side="bottom", fill="x", padx=6, pady=(0, 4), after=footer)
            fit_details()
        else:
            details_frame.pack_forget()
        details_btn.configure(text="Hide technical details" if state["open"] else "Show technical details")

    def toggle_details():
        set_details_open(not state["open"])

    details_btn.configure(command=toggle_details)

    def hide_prompt():
        if state["prompt_open"]:
            prompt_frame.pack_forget()
            state["prompt_open"] = False
        prompt_var.set("")

    def answer_prompt(value):
        job = state["job"]
        hide_prompt()
        if job is not None and not job.finished():
            job.send(value)
            headline.configure(text=run_summary.PATIENT, foreground=COLORS["gold"])
            state["noted"] = time.time()
            if state["open"]:
                delta = job.drain_display() if hasattr(job, "drain_display") else ""
                if delta:
                    append_details(delta)

    prompt_send.configure(command=lambda: answer_prompt(prompt_var.get()))
    prompt_entry.bind("<Return>", lambda _e: answer_prompt(prompt_var.get()))

    def fit_prompt_ctx(_event=None):
        """Size the context area to its text, at most PROMPT_CTX_LINES display lines; longer text scrolls."""
        if not prompt_ctx_box.winfo_manager():
            return
        root.update_idletasks()
        try:
            shown = int(prompt_ctx.count("1.0", "end", "displaylines")[0])
        except (tk.TclError, TypeError, IndexError):
            shown = len(prompt_ctx.get("1.0", "end-1c").splitlines())
        lines = max(1, min(PROMPT_CTX_LINES, shown))
        if int(prompt_ctx.cget("height")) != lines:
            prompt_ctx.configure(height=lines)
            root.update_idletasks()
            try:
                shown = int(prompt_ctx.count("1.0", "end", "displaylines")[0])
            except (tk.TclError, TypeError, IndexError):
                pass
        if shown > PROMPT_CTX_LINES:
            prompt_ctx_bar.pack(side="right", fill="y")
        else:
            prompt_ctx_bar.pack_forget()
            prompt_ctx.yview_moveto(0)

    prompt_ctx.bind("<Configure>", fit_prompt_ctx, add="+")

    def show_prompt(info):
        for w in choice_inner.winfo_children():       # the choice buttons only; the canvas and bar stay
            w.destroy()
        prompt_ctx_box.pack_forget()
        prompt_q.pack_forget()
        prompt_choices.pack_forget()
        prompt_input_row.pack_forget()

        if info["context"]:
            prompt_ctx.configure(state="normal")
            prompt_ctx.delete("1.0", "end")
            prompt_ctx.insert("1.0", "\n".join(info["context"]))
            prompt_ctx.configure(state="disabled")
            prompt_ctx_box.pack(fill="x", padx=8, pady=(6, 0))
            fit_prompt_ctx()
        prompt_q.configure(text=info["question"])
        prompt_q.pack(fill="x", padx=8, pady=(6 if not info["context"] else 2, 6))

        del choice_buttons[:]
        laying_out["done"] = None
        if info["choices"]:
            # gold marks the tool's own default (what Enter gives), never simply the first choice: a gold Yes on
            # a [y/N] question, or a gold first mod, would push the riskier answer
            default = prompt_bridge.default_choice(info["question"])
            for lbl, val in info["choices"]:
                is_def = default is not None and str(val).lower() == default
                choice_buttons.append(tk.Button(          # tk.Button: ttk.Button cannot wrap a long label
                    choice_inner,
                    text=lbl + (" (default)" if is_def else ""),
                    command=lambda v=val: answer_prompt(v),
                    background=COLORS["gold"] if is_def else COLORS["surface_alt"],
                    foreground=COLORS["on_gold"] if is_def else COLORS["text"],
                    activebackground=COLORS["gold_hi"] if is_def else COLORS["raised"],
                    activeforeground=COLORS["on_gold"] if is_def else COLORS["text_strong"],
                    relief="flat", borderwidth=1, padx=10, pady=3, cursor="hand2", justify="left",
                    highlightthickness=1, highlightbackground=COLORS["border"],
                ))
            prompt_choices.pack(fill="x", padx=8, pady=(0, 4))
            layout_choices()

        prompt_var.set("")
        prompt_input_row.pack(fill="x", padx=8, pady=(0, 8))
        prompt_frame.pack(fill="x", padx=8, pady=(2, 6), before=buttons)
        state["prompt_open"] = True
        headline.configure(text="Waiting for your answer...", foreground=COLORS["amber"])
        prompt_entry.focus_set()

    def show_result(head, lines, level, text, plans=(), next_action=None):
        full = [head, ""] + list(lines)
        shown = cap_summary(lines)
        full_btn.pack_forget()
        if len(shown) < len(lines):
            full_btn.configure(command=lambda: show_text(root, result_title(), "\n".join(full), ico))
            full_btn.pack(side="left", padx=6)
        lines = shown
        hide_prompt()
        state["text"], state["plans"] = text, list(plans)
        stop_btn.pack_forget()
        headline.configure(text=head, foreground=level_color[level])
        set_summary("\n".join(lines))
        plan_btn.pack_forget()
        next_btn.pack_forget()
        if state["plans"]:
            plan_btn.pack(side="left", padx=6)
        if next_action:
            next_btn.configure(text=next_action[0], command=next_action[1])
            next_btn.pack(side="left", padx=6)
        details_btn.configure(state="normal")
        if state["open"]:
            set_details(text)
        results.configure(text=result_title())
        state["result_shown"] = True
        if details_frame.winfo_manager() == "pack":   # keep the details below the result
            results.pack(side="bottom", fill="x", padx=6, pady=(0, 4), before=details_frame)
        else:
            results.pack(side="bottom", fill="x", padx=6, pady=(0, 4), after=footer)
        fit_details()

    def show_busy(text):
        hide_prompt()
        state["text"] = ""
        headline.configure(text=text, foreground=COLORS["gold"])
        set_summary("")
        plan_btn.pack_forget()
        next_btn.pack_forget()
        full_btn.pack_forget()
        details_btn.configure(state="normal")
        stop_btn.pack(side="left", padx=6)
        results.configure(text=result_title())
        state["result_shown"] = True
        if details_frame.winfo_manager() == "pack":   # keep the details below the result
            results.pack(side="bottom", fill="x", padx=6, pady=(0, 4), before=details_frame)
        else:
            results.pack(side="bottom", fill="x", padx=6, pady=(0, 4), after=footer)
        fit_details()

    def real_plans(before):
        """The plans written since 'before' that hold something to read."""
        out = []
        for p in new_plans(before, plan_files()):
            try:
                with open(p, encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError:
                continue
            if any(ln.strip() and not ln.lstrip().startswith("#") for ln in text.splitlines()):
                out.append(p)
        return out

    def read_plan():
        for p in state["plans"]:
            show_plan(p)

    plan_btn.configure(command=read_plan)

    # ---- running: all runs execute inside the window with inline prompts for interactive tools -------------------
    def busy():
        """One job at a time: runs share the plan files (and the tools' run lock)."""
        job = state["job"]
        if job is not None and not job.finished():
            messagebox.showinfo("Still working", "Wait for the run in progress to finish (or press Stop).")
            return True
        return False

    def request_stop(job=None, preview=None):
        target = state["job"] if job is None else job
        is_prev = state["preview"] if preview is None else preview
        if target is None or target.finished():
            return True
        if confirm_stop_job(target, is_prev, messagebox.askyesno):
            hide_prompt()
            return True
        return False

    def on_close():
        if request_stop():
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    def start_job(tool, script, args, next_line=None, preview=True, action=None, label=None, cwd=None,
                  saves_confirmed=False, after_saves=None):
        """after_saves: what to do when the run changed plugins without --preserve-saves - "update" (the user chose
        to update saved games after fixing), "skip" (a new game), or None (ask)."""
        if busy():
            return
        state["action_label"] = label or action_label_for(tool, args, preview)
        args = normalize_location_args(tool, args, game["dir"] or run_cwd())
        before = plan_files()
        if cwd is None:                          # the folder this run really targets (CT101-USE-01)
            cwd = resolve_effective_target(tool, args, game["dir"] or run_cwd())["cwd"]
        state["job_target"] = cwd
        try:
            job = Job(script, args, interactive=not preview, cwd=cwd, saves_confirmed=saves_confirmed)
        except OSError as e:
            show_result("This could not start.", [str(e)], "problem", str(e))
            return
        state["job"] = job
        state["preview"] = preview
        state["noted"] = time.time()
        state["prompt_end"] = -1
        stop_btn.configure(command=lambda j=job, p=preview: request_stop(j, p))
        show_busy(run_summary.PATIENT)
        if state["open"]:
            set_details(format_details_text("", None, ver))
        act = action or run_summary.infer_action(tool, args, preview)
        poll(job, tool, before, preview, next_line, act, after_saves)

    def poll(job, tool, before, preview, next_line=None, action=None, after_saves=None):
        if job.finished():
            hide_prompt()
            if hasattr(job, "close"):
                job.close()
            text = job.text()
            cancelled = bool(getattr(job, "cancelled", False))
            gui_res = job.gui_result() if hasattr(job, "gui_result") else None
            job_args = getattr(job, "args", ())
            head, lines, level = run_summary.summarize(
                tool,
                preview,
                job.rc,
                text,
                action=action,
                args=job_args,
                cancelled=cancelled,
                gui_result=gui_res,
            )
            if next_line and not cancelled and level == "ok":      # the preset's own next step on clean completion
                lines = [next_line if ln.startswith("Next:") else ln for ln in lines]
            plans_found = real_plans(before)
            act_done = action or run_summary.infer_action(tool, job_args, preview)
            next_action = None
            standard = preview_is_standard(tool, job_args, game["dir"])
            if not cancelled:
                if act_done == "pack_report" and level == "ok":
                    zip_path = report_zip_path(text)
                    next_action = ("Open reports folder",
                                   (lambda z=zip_path: open_path(os.path.dirname(z))) if zip_path else open_reports)
                elif preview and tool == "mwdialog_check" and level == "attention" and standard:
                    next_action = (PRESET_LABELS["repair_apply"], lambda: trigger_preset("repair_apply"))
                elif preview and tool == "vortex_tidy" and vortex_found and (plans_found or level == "attention") \
                        and standard:
                    next_action = (PRESET_LABELS["vortex_apply"], lambda: trigger_preset("vortex_apply"))
                elif not preview and tool == "mwdialog_check" and level == "ok" and act_done in ("full", "fix"):
                    next_action = (PRESET_LABELS["play"], lambda: trigger_preset("play"))
            details_txt = format_details_text(text, job.display_cmd, ver)
            show_result(head, lines, level, details_txt, plans_found, next_action=next_action)
            state["job"] = None
            target_dir = getattr(job, "cwd", None) or state.get("job_target") or active_game_dir()
            if after_saves != "skip" and should_prompt_update_saves(
                    tool, job_args, job.rc, saves_state(target_dir), gui_result=gui_res, cancelled=cancelled,
                    preview=preview, summary_level=level) \
                    and (after_saves == "update" or messagebox.askyesno(UPDATE_SAVES_TITLE, UPDATE_SAVES_QUESTION)):
                start_job("mwdialog_check", "mwdialog_check.py", update_saves_args(job_args), preview=False,
                          label="Update saves", cwd=target_dir)
            return
        prompt = job.pending_prompt()
        if prompt is not None and prompt["end"] != state["prompt_end"]:
            state["prompt_end"] = prompt["end"]
            show_prompt(prompt)
        now = time.time()
        if not state["prompt_open"] and now - state["noted"] >= 20:     # every 20 s: how far along, when the tool says
            state["noted"] = now
            got = job.progress() if hasattr(job, "progress") else run_summary.find_progress(job.text())
            if got:
                headline.configure(text=f"Working... {got[0]:,} of {got[1]:,}")
        if state["open"]:
            if hasattr(job, "drain_display"):
                delta = job.drain_display()
                if delta:
                    append_details(delta)
            else:
                set_details(job.text())
        root.after(100, poll, job, tool, before, preview, next_line, action, after_saves)

    def confirm(what, does, tool, args, label=None, saves_choice=None):
        """True when the user goes ahead. A --full whose saved games the confirmation names is then not asked about
        them again by the tool (start_job's saves_confirmed)."""
        args = normalize_location_args(tool, args, game["dir"] or run_cwd())
        target = resolve_effective_target(tool, args, game["dir"])
        found = count_saves(target["game_dir"]) if asks_about_saves(tool, args) else 0
        title, body, go = build_confirmation_summary(what, does, tool, args, target["game_dir"], label,
                                                     target=target, saves_choice=saves_choice, saves_found=found)
        return ask_live_confirm(root, title, body, go, ico)

    game = {"dir": startup_game_dir()}
    vortex_staging = detect_vortex_staging()
    vortex_found = bool(vortex_staging)
    init_saves_state = saves_state(game["dir"]) if game["dir"] else "unknown"
    saves = tk.StringVar(value=default_saves_choice(init_saves_state))
    max_prot = tk.BooleanVar(value=False)

    def show_cancelled(label):
        state["action_label"] = label
        show_result("Cancelled — nothing was changed.", ["You cancelled before anything ran."],
                    "attention", format_details_text("Cancelled before running.", None, ver))

    def run_preset(key, label, tool, switches, does):
        if key not in NO_GAME_OK and not game["dir"]:
            messagebox.showinfo(FOLDER_DIALOG_TITLE, NO_GAME_TEXT)
            return
        a = preset_args(switches, saves.get(), max_prot.get())
        preview_run = is_preview(tool, a)
        action = run_summary.infer_action(tool, a, preview_run)
        if preview_run:
            start_job(tool, tool + ".py", a, NEXT.get(key), preview=True, action=action, label=label)
        elif key in NO_QUESTION:
            start_job(tool, tool + ".py", a, NEXT.get(key), preview=False, action=action, label=label)
        elif not busy():
            choice = saves.get() if SAVES in switches else None
            if confirm(label.rstrip("."), does, tool, a, saves_choice=choice):
                after = {"update": "update", "": "skip"}.get(choice) if choice is not None else None
                start_job(tool, tool + ".py", a, NEXT.get(key), preview=False, action=action, label=label,
                          saves_confirmed=asks_about_saves(tool, a), after_saves=after)
            else:
                show_cancelled(label)

    def trigger_preset(key):
        for p in PRESETS:
            if p[0] == key:
                run_preset(p[0], p[2], p[3], p[4], p[5])
                return

    # ---- the simple view: the presets, in the Quick Start's order ---------------------------------------------------
    sections = {}
    preset_buttons = []                                  # [(key, button)]
    saves_radios = []
    max_widgets = []
    saves_note = None
    sync_saves_controls = lambda *_: None
    for key, section, label, tool, switches, does in PRESETS:
        if section not in sections:
            # every section scrolls: pinning Undo and Help hid Fix and Play once a result was shown
            sections[section] = ttk.LabelFrame(simple_inner, text=section)
            sections[section].pack(fill="x", padx=8, pady=1)
            if section == SECTION_VORTEX:
                v_note = ttk.Label(sections[section],
                                   text=("Vortex staging folder: " + vortex_staging) if vortex_found
                                   else VORTEX_NOT_FOUND_NOTE,
                                   style="Muted.TLabel", wraplength=860, justify="left")
                v_note.pack(fill="x", padx=6, pady=(1, 0), anchor="w")
                autowrap(v_note)
            if section == SECTION_REPAIR:                # the saved-games choice goes with the repairs (USE-03)
                ttk.Label(sections[section], text=SAVES_QUESTION, font="TkHeadingFont").pack(
                    fill="x", padx=6, pady=(2, 1), anchor="w")
                # each answer, then its one-line note under it; Maximum protection sits under "protect" (UX 5, 8)
                for text, value in SAVES_CHOICES:
                    choice = ttk.Frame(sections[section])
                    choice.pack(fill="x", padx=6, anchor="w")
                    rb = ttk.Radiobutton(choice, text=text, variable=saves, value=value)   # no fixed width: no clipping
                    rb.pack(side="left", anchor="n")
                    saves_radios.append(rb)
                    if value == "preserve":          # Maximum protection only applies when protecting saves
                        box = ttk.Checkbutton(choice, text=MAX_PROTECTION_LABEL, variable=max_prot)
                        box.pack(side="left", anchor="n", padx=(16, 0))
                        note = ttk.Label(choice, text=MAX_PROTECTION_NOTE, style="Muted.TLabel", justify="left")
                        note.pack(side="left", fill="x", expand=True, padx=(8, 0))
                        autowrap(note)
                        max_widgets += [box, note]
                    tr_lbl = ttk.Label(sections[section], text=SAVES_TRADEOFFS[value], style="Muted.TLabel",
                                       justify="left")
                    tr_lbl.pack(fill="x", padx=(30, 6), anchor="w")
                    autowrap(tr_lbl)

                def sync_max_protection(*_):
                    has_game = bool(game["dir"])
                    for r in saves_radios:
                        r.state(["!disabled"] if has_game else ["disabled"])
                    on = has_game and saves.get() == "preserve"
                    for w in max_widgets:
                        w.state(["!disabled"] if on else ["disabled"])

                sync_saves_controls = sync_max_protection
                saves.trace_add("write", sync_max_protection)
                sync_max_protection()
                saves_note = ttk.Label(sections[section], text=SAVES_NOTES[init_saves_state], style="Muted.TLabel",
                                       wraplength=860, justify="left")
                saves_note.pack(fill="x", padx=6, pady=(1, 2))
                autowrap(saves_note)
        row = ttk.Frame(sections[section])
        row.pack(fill="x", padx=6, pady=1)
        btn = ttk.Button(row, text=label, width=PRESET_BUTTON_WIDTH, style="Primary.TButton" if key in PRIMARY else "TButton",
                         command=lambda a=(key, label, tool, switches, does): run_preset(*a))
        btn.pack(side="left", anchor="n")
        preset_buttons.append((key, btn))
        desc_lbl = ttk.Label(row, text=does, style="Muted.TLabel", wraplength=580, justify="left")
        desc_lbl.pack(side="left", fill="x", expand=True, padx=10)
        autowrap(desc_lbl)

    tabbar.pack(fill="x", padx=6, pady=(6, 0))
    tab = tk.IntVar(value=0)
    book.pack(fill="both", expand=True, padx=6, pady=(0, 6))
    pages = []

    def page(name, script, parser, includes, start):
        frame = ttk.Frame(book)
        book.add(frame, text=name)
        tab_cell = ttk.Frame(tabbar)
        tab_cell.pack(side="left", padx=(0, 6))
        ttk.Radiobutton(tab_cell, text=TAB_TITLES.get(name, name), variable=tab, value=len(pages),
                        style="Tab.Toolbutton", command=lambda: book.select(tab.get())).pack()
        groups = fields(parser)
        top = ttk.Frame(frame)
        top.pack(fill="x", padx=4, pady=4)
        ttk.Label(top, text="Search options:").pack(side="left")
        find = tk.StringVar()
        ttk.Entry(top, textvariable=find, width=40).pack(side="left", padx=4)
        canvas = tk.Canvas(frame, highlightthickness=0)
        bar = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)
        adv_helps = []
        inner_win = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

        def _on_adv_configure(e, c=canvas, win=inner_win, helps=adv_helps):
            c.itemconfigure(win, width=e.width)
            w = max(240, e.width - 56)
            for h_lbl in helps:
                h_lbl.configure(wraplength=w)

        canvas.bind("<Configure>", _on_adv_configure)
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        scroll_areas.append((frame, canvas))

        vars_, widgets, rows_of, own = {}, {}, [], {}
        exclusive = {}
        basic = ttk.Frame(inner)                              # the easy switches: always shown
        basic.pack(fill="x")
        count = {g: sum(1 for _t, rows in groups for f in rows
                        if grades.grade_of(name, f["flag"] or f["dest"]) == g) for g in grades.ORDER}
        n_adv, n_dev = count[grades.ADVANCED] + count[grades.DEV], count[grades.DEV]
        open_adv, open_dev = tk.BooleanVar(value=False), tk.BooleanVar(value=False)
        toggle = ttk.Button(inner, style="Toolbar.TButton",
                            command=lambda: (open_adv.set(not open_adv.get()), filt()))
        if n_adv:
            toggle.pack(anchor="w", padx=4, pady=(8, 4))
        adv = ttk.Frame(inner)                                # the Advanced fold: shut until opened or searched
        adv_rows = ttk.Frame(adv)
        adv_rows.pack(fill="x")
        dev_toggle = ttk.Button(adv, style="Toolbar.TButton",
                                command=lambda: (open_dev.set(not open_dev.get()), filt()))
        if n_dev:
            dev_toggle.pack(anchor="w", padx=4, pady=(8, 4))
        dev = ttk.Frame(adv)                                  # the Dev-only fold, inside the Advanced one
        boxes = {}

        def box_for(area, grade):
            if (area, grade) not in boxes:
                boxes[area, grade] = ttk.LabelFrame(area, text=grades.TITLES[grade])
                boxes[area, grade].pack(fill="x", padx=4, pady=4, anchor="w")
            return boxes[area, grade]

        for f in graded_rows(name, groups):
            key = f["flag"] or f["dest"]
            grade = grades.grade_of(name, key)
            box = box_for({grades.EASY: basic, grades.ADVANCED: adv_rows, grades.DEV: dev}[grade], grade)
            row = ttk.Frame(box)
            row.pack(fill="x", padx=4, pady=1, anchor="w")
            label = key if f["flag"] else f"{f['dest']} (folder or file)"
            if f["kind"] == "check":
                v = tk.BooleanVar(value=key in start)
                w = ttk.Checkbutton(row, text=label, variable=v, command=lambda k=key: changed(k))
                w.pack(side="left")
            else:
                ttk.Label(row, text=label, width=24).pack(side="left")
                v = tk.StringVar(value=f["default"] if f["kind"] == "choice" else "")
                if f["kind"] == "choice":
                    w = ttk.Combobox(row, textvariable=v, values=f["choices"], state="readonly", width=20)
                else:
                    w = ttk.Entry(row, textvariable=v, width=50)
                w.pack(side="left")
                if not f["flag"]:
                    ttk.Button(row, text="Browse...", command=lambda var=v: var.set(
                        filedialog.askdirectory() or var.get())).pack(side="left", padx=4)
                v.trace_add("write", lambda *_: preview())
            if key in NO_DETAILS.get(name, ()):
                f = dict(f, help=PLAIN[name][key])  # neither shown nor searched
            plain = PLAIN.get(name, {}).get(key, f["help"])
            short = plain + ("   ▸ details" if plain != f["help"] else "")
            help_ = ttk.Label(box, text=short, style="Muted.TLabel", wraplength=880, justify="left")
            help_.pack(fill="x", padx=28, anchor="w")
            adv_helps.append(help_)
            if plain != f["help"]:                # a click swaps in the tool's own full text, and back
                help_.configure(cursor="hand2")
                help_.bind("<Button-1>", lambda e, w=help_, a=short, b=f["help"] + "   ▴ less":
                           w.configure(text=b if w.cget("text") == a else a))
            f = dict(f, plain=plain)
            vars_[key], widgets[key] = v, w
            rows_of.append((f, row, help_, box))
            if f["group"] is not None:
                exclusive.setdefault(f["group"], []).append(key)

        def values():
            return {k: v.get() for k, v in vars_.items()}

        def changed(key):
            for keys in exclusive.values():          # mutually exclusive: ticking one unticks the others
                if key in keys and vars_[key].get():
                    for other in keys:
                        if other != key and isinstance(vars_[other], tk.BooleanVar):
                            vars_[other].set(False)
            lock = locked(values(), includes)
            for kids in includes.values():
                for k in kids:
                    if k not in vars_:
                        continue
                    if k in lock:
                        if str(widgets[k].cget("state")) != "disabled":
                            own[k] = vars_[k].get()
                        vars_[k].set(True)
                        widgets[k].configure(state="disabled")
                    elif str(widgets[k].cget("state")) == "disabled":
                        widgets[k].configure(state="normal")
                        vars_[k].set(own.pop(k, False))
            preview()

        def filt(*_):
            text = find.get().strip().lower()
            for box in boxes.values():
                box.pack_forget()
            shown = set()
            for f, row, help_, box in rows_of:
                row.pack_forget()
                help_.pack_forget()
            hits = {adv_rows: 0, dev: 0}
            for f, row, help_, box in rows_of:
                if not text or text in " ".join((f["flag"], f["dest"], f["plain"], f["help"])).lower():
                    if box.master in hits:
                        if not (open_adv.get() or text) or (box.master is dev and not (open_dev.get() or text)):
                            continue                      # inside a fold that is shut (a search looks inside)
                        hits[box.master] += 1
                    if box not in shown:
                        box.pack(fill="x", padx=4, pady=4, anchor="w")
                        shown.add(box)
                    row.pack(fill="x", padx=4, pady=1, anchor="w")
                    help_.pack(fill="x", padx=28, anchor="w")
            show = bool(open_adv.get() or (text and (hits[adv_rows] or hits[dev])))
            show_dev = bool(open_dev.get() or (text and hits[dev]))
            toggle.configure(text=("▼" if show else "▶") + f" Advanced ({n_adv} switches)")
            dev_toggle.configure(text=("▼" if show_dev else "▶") + f" Dev-only ({n_dev} switches)")
            dev.pack_forget()
            if show_dev:
                dev.pack(fill="x", after=dev_toggle)
            if show:
                adv.pack(fill="x", after=toggle)
            else:
                adv.pack_forget()
            canvas.yview_moveto(0)

        find.trace_add("write", filt)
        filt()

        def args():
            return argv_for(groups, values(), includes)

        pages.append((script, args, changed, name, vars_))

    cmd = tk.StringVar()

    def current():
        return pages[book.index(book.select())]

    def set_input_valid(error):
        """Show or clear the inline input error, and disable or enable Run and Copy (CT101-USE-03)."""
        state["input_error"] = error
        if error:
            cmd_error.configure(text=error)
            if not cmd_error.winfo_manager():
                cmd_error.pack(side="bottom", fill="x", padx=6, before=bottom)
        else:
            cmd_error.pack_forget()
        for b in (state.get("go"), state.get("copy")):
            if b is not None:
                b.configure(state="disabled" if error else "normal")

    def preview(*_):
        if pages:
            script, args, _c, name = current()[:4]
            try:
                a = args()
            except ValueError as e:              # an unclosed quote: keep the field editable, say what to fix
                set_input_valid(str(e))
                return
            set_input_valid(None)
            a = normalize_location_args(name, a, game["dir"] or run_cwd())
            cwd = resolve_effective_target(name, a, game["dir"] or run_cwd())["cwd"]
            cmd.set(display_command(script, a))          # the tool command itself, readable in the bar
            state["copy_cmd"] = display_command(script, a, cwd=cwd)    # Copy adds the cd to the game folder
            if "go" in state:
                state["go"].configure(text="Preview (changes nothing)" if is_preview(name, a) else "Make changes...")

    for t in tools():
        page(*t)
    for _s, _a, changed, _n, _v in pages:
        changed("")                                  # lock what the ticked-at-start switches include
    book.bind("<<NotebookTabChanged>>", preview)

    bottom = ttk.Frame(adv_view)
    bottom.pack(side="bottom", fill="x", padx=6, pady=6, before=tabbar)
    ttk.Label(bottom, text="Command:").pack(side="left")
    ttk.Entry(bottom, textvariable=cmd, state="readonly").pack(side="left", fill="x", expand=True, padx=4)

    def copy():
        if state.get("input_error"):
            return
        root.clipboard_clear()
        root.clipboard_append(state.get("copy_cmd") or cmd.get())

    def show_plan(path):
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            return
        if all(not ln.strip() or ln.lstrip().startswith("#") for ln in text.splitlines()):
            return                               # blank, or only the "# applied" note an --apply leaves
        win = tk.Toplevel(root)
        win.title(os.path.basename(path))
        if ico:
            try:
                win.iconbitmap(ico)
            except tk.TclError:
                pass
        win.geometry("900x640")
        bar = ttk.Scrollbar(win, orient="vertical")
        box = tk.Text(win, wrap="none", font="TkFixedFont", yscrollcommand=bar.set)
        bar.configure(command=box.yview)
        bar.pack(side="right", fill="y")
        box.pack(fill="both", expand=True)
        box.insert("1.0", text)
        box.configure(state="disabled")

    def run():
        script, args, _c, name = current()[:4]
        try:
            a = args()                           # defense in depth: never run on input that does not parse
        except ValueError as e:
            set_input_valid(str(e))
            return
        a = normalize_location_args(name, a, game["dir"] or run_cwd())
        target = resolve_effective_target(name, a, game["dir"])
        if is_preview(name, a) and (game["dir"] or target["overridden"] or "--pack-report" in a):
            start_job(name, script, a, preview=True)
        elif not game["dir"] and not target["overridden"]:
            messagebox.showinfo(FOLDER_DIALOG_TITLE, NO_GAME_TEXT)
        elif not busy():
            if confirm(TAB_TITLES.get(name, name), "", name, a):
                start_job(name, script, a, preview=False, saves_confirmed=asks_about_saves(name, a))
            else:
                show_cancelled(TAB_TITLES.get(name, name))

    state["copy"] = ttk.Button(bottom, text="Copy", command=copy)
    state["copy"].pack(side="left")
    state["go"] = ttk.Button(bottom, text="Preview (changes nothing)", command=run, style="Primary.TButton")
    state["go"].pack(side="left", padx=4)

    # ---- the view switch and the footer -------------------------------------------------------------------------
    def show_view(advanced):
        (simple if advanced else adv_view).pack_forget()
        (adv_view if advanced else simple).pack(fill="both", expand=True)
        view_btn.configure(text="Back to the simple view" if advanced else "Advanced options",
                           command=lambda: show_view(not advanced))

    def open_path(path):
        try:
            os.makedirs(path, exist_ok=True)
            os.startfile(path)                           # Explorer
        except OSError as e:                             # a read-only tools folder, say: say so, no error log
            messagebox.showwarning("Open reports folder", f"Could not open {path}:\n{e.strerror or e}")

    def open_reports():
        open_path(reports_folder(game["dir"]))

    ttk.Button(footer, text="Open reports folder", command=open_reports).pack(side="left")
    guide = os.path.join(TOOLS, "docs", "QUICK_START.md")
    if os.path.isfile(guide):
        ttk.Button(footer, text="Quick Start guide",
                   command=lambda: show_quick_start(root, guide, ico)).pack(side="left", padx=6)
    # ---- the Morrowind folder: header, enabled actions, save state (USE-01) ------------------------------------
    def clear_results():
        """Forget the last result, so a result from another Morrowind folder is never shown."""
        if state["job"] is not None and not state["job"].finished():
            return
        hide_prompt()
        state["text"], state["plans"], state["action_label"] = "", [], None
        state["result_shown"] = False
        plan_btn.pack_forget()
        next_btn.pack_forget()
        full_btn.pack_forget()
        set_details_open(False)
        results.pack_forget()

    def refresh_game(reset_saves):
        gdir = game["dir"]
        folder_label.configure(text=game_folder_text(gdir))
        folder_btn.configure(text="Change folder" if gdir else "Find Morrowind")
        for key, btn in preset_buttons:
            if key == "vortex_undo":                 # an earlier tidy can be undone without Vortex found
                btn.configure(state="normal" if gdir and (vortex_found or tidy_to_undo(gdir)) else "disabled")
            elif key in VORTEX_KEYS:
                btn.configure(state="normal" if (gdir and vortex_found) else "disabled")
            else:
                btn.configure(state="normal" if gdir or key in NO_GAME_OK else "disabled")
        st = saves_state(gdir) if gdir else "unknown"
        saves_note.configure(text=SAVES_NOTES[st] if gdir else
                             "No verified Morrowind folder is selected, so updating saved games after fixing is selected.")
        if reset_saves:
            saves.set(default_saves_choice(st))
        sync_saves_controls()
        preview()

    def reset_game_fields():
        """Clear the Advanced fields that name one install (data_dir, --ini, --plugins) on every tool tab, so a
        path typed for the previous Morrowind folder never silently targets it after a folder switch."""
        for _script, _args, _changed, name, vars_ in pages:
            for key in GAME_SPECIFIC_FIELDS:
                if key in vars_:
                    vars_[key].set("")

    def choose_folder():
        if busy():
            return
        picked = filedialog.askdirectory(title="Choose your Morrowind folder", parent=root, mustexist=True)
        if not picked:
            return
        folder = chosen_game_dir(picked)
        if not validate_game_dir(folder):
            messagebox.showwarning(FOLDER_DIALOG_TITLE, NOT_GAME_TEXT)
            return
        if os.path.normcase(folder) == os.path.normcase(game["dir"] or ""):
            return
        set_game_dir(folder)
        save_game_dir(folder)
        game["dir"] = active_game_dir()
        reset_game_fields()                       # stale Advanced paths of the previous install go (CT101-USE-01)
        clear_results()
        refresh_game(True)
        simple_canvas.yview_moveto(0)

    folder_btn.configure(command=choose_folder)

    show_view(False)
    refresh_game(False)
    root.mainloop()
    return 0


if __name__ == "__main__":
    ensure_stdio_streams()
    try:
        sys.exit(gui())
    except Exception:
        report_gui_error(*sys.exc_info())
        sys.exit(1)
