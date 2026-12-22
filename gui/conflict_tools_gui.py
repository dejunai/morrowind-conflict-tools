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
SAVES_CHOICES = [("Starting a new game", ""),
                 ("Mid-playthrough", "--preserve-saves"),
                 ("Mid-playthrough, most careful", "--preserve-saves=strict")]

# The simple view, in the Quick Start's order: (section, button, tool, switches, what it does). A preset that only
# previews runs at one click; one that changes anything asks first (except Play Morrowind), and all run inside
# the GUI window with inline prompts when the tool asks a question.
PRESETS = [
    ("1. Look", "Check my game", "mwdialog_check", ["--dry-run"],
     "Scans your plugins and lists their problems. Changes nothing."),
    ("2. Tidy your mods (Vortex users only)", "Plan the tidy", "vortex_tidy", [],
     "Makes a plan for tidying the mods in Vortex's staging folder. Changes nothing."),
    ("2. Tidy your mods (Vortex users only)", "Apply the tidy", "vortex_tidy", ["--apply"],
     "Does exactly what the plan says. Deploy in Vortex afterwards."),
    ("3. Fix everything", "Preview the fixes", "mwdialog_check", ["--full", "--dry-run", SAVES],
     "Shows what Fix everything would do. Changes nothing."),
    ("3. Fix everything", "Fix everything", "mwdialog_check", ["--full", SAVES],
     "Cleans, fixes, sorts, merges and patches your plugins, with backups first. It may ask you which mod "
     "should win a conflict, and remembers your answers."),
    ("4. Play", "Play Morrowind", "mwdialog_check", ["--play"],
     "Checks the load order, then starts the game without the launcher."),
    ("Undo", "Undo the tidy", "vortex_tidy", ["--undo"],
     "Puts back everything the last tidy changed. Deploy in Vortex afterwards."),
    ("Undo", "Undo all fixes", "mwdialog_check", ["--undo-all"],
     "Puts every changed plugin back and turns back on the plugins that were turned off."),
    ("Something went wrong?", "Make a bug report", "vortex_tidy", ["--pack-report"],
     "Packs the report and logs into one zip, with your folder and Windows user names removed. Changes nothing."),
]
NO_QUESTION = {"Play Morrowind"}    # writes only Morrowind.ini and the Lua tools, as every start of the game does
NEXT = {"Make a bug report": "Next: open the reports folder and attach the new zip to an issue on the GitHub page."}


def preset_args(switches, saves):
    """A preset's switches with the Saved games choice filled in."""
    return [saves if s == SAVES else s for s in switches if s != SAVES or saves]


UNKNOWN_SAVES_NOTE = "Could not check your Saves folder, so saved-game protection is on by default."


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


def default_saves_choice(state=None):
    """Default Saved games switch: only confirmed_empty omits --preserve-saves; found and unknown preserve saves."""
    if state is None:
        state = saves_state()
    return SAVES_CHOICES[0 if state == "confirmed_empty" else 1][1]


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
UPDATE_SAVES_QUESTION = ("This run made changes without --preserve-saves, so existing saved games may need updating "
                         "to match your load order.\n\nUpdate saves now?")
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
        return status in _DONE_STATUSES and gui_result.get("changes_applied") is not False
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
    for d in {MP.PLANS_DIR, MP.GENERATED_DIR, game_dir()}:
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
            parts = shlex.split(v, posix=False) if f["many"] else [v]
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


def display_command(script, args, frozen=None):
    """The command line shown in the Copy command bar and at the top of Show details."""
    if frozen is None:
        frozen = is_frozen()
    if frozen:
        return subprocess.list2cmdline([CLI_EXE] + _subcommand_for(script) + list(args))
    return subprocess.list2cmdline(["py", "-3", script] + list(args))


def _close_stream(stream):
    if stream is not None:
        try:
            stream.close()
        except (BrokenPipeError, OSError, ValueError):
            pass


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


class Job:
    """A tool run inside the GUI window (no console black box): stdout and stderr are captured together for the
    summary and "Show details", and interactive runs bridge prompts via stdin/stdout."""

    def __init__(self, script, args, interactive=False):
        self.script = script
        self.args = list(args)
        self.interactive = bool(interactive)
        self.cancelled = False
        self.argv = cli_argv(script, self.args)
        self.display_cmd = display_command(script, self.args)
        env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1", CONFLICT_TOOLS_GUI="1")
        stdin_mode = subprocess.PIPE if self.interactive else subprocess.DEVNULL
        self._stream = prompt_bridge.IncrementalOutputStream()
        self._lock = threading.Lock()
        self._stdin_lock = threading.Lock()
        self._last_read = time.monotonic()
        self.rc = None
        self.proc = subprocess.Popen(
            self.argv,
            cwd=game_dir(),
            env=env,
            stdin=stdin_mode,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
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
            with self._lock:
                self._stream.finish()
                self.rc = rc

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

    def stop(self):
        self.cancelled = True
        self._close_stdin()
        try:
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


def error_log_path():
    import mwdialog_paths as MP
    return os.path.join(MP.TOOL_DIR, "reports", "gui-errors.log")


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


def gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    from mwmanager_theme import COLORS, apply_theme    # a copy of MWManager's, kept unchanged
    from plain_help import NO_DETAILS, PLAIN

    root = tk.Tk()
    root.report_callback_exception = report_gui_error    # Tk's default prints to stderr, unseen under pythonw
    root.title("Morrowind Conflict Tools")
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
    header.pack(side="top", fill="x", padx=10, pady=(8, 2))
    ttk.Label(header, text="Morrowind Conflict Tools", font="TkHeadingFont").pack(side="left")
    view_btn = ttk.Button(header, style="Toolbar.TButton")
    view_btn.pack(side="right")
    ttk.Label(root, text="Game folder: " + game_dir(), style="Muted.TLabel").pack(side="top", fill="x", padx=10)
    footer = ttk.Frame(root)
    footer.pack(side="bottom", fill="x", padx=6, pady=6)
    body = ttk.Frame(root)
    body.pack(side="top", fill="both", expand=True)
    simple = ttk.Frame(body)
    adv_view = ttk.Frame(body)

    # ---- the result of a run: a plain summary, inline prompts, and full output behind "Show details" ------------
    tabbar = ttk.Frame(adv_view)
    book = ttk.Notebook(adv_view, style="Bare.TNotebook")
    results = ttk.LabelFrame(root, text="Result")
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
    prompt_ctx = tk.Label(
        prompt_frame,
        text="",
        background=COLORS["surface_alt"],
        foreground=COLORS["muted"],
        justify="left",
        anchor="w",
        wraplength=860,
    )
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
    prompt_input_row = tk.Frame(prompt_frame, background=COLORS["surface_alt"])
    prompt_var = tk.StringVar()
    prompt_entry = ttk.Entry(prompt_input_row, textvariable=prompt_var, width=42)
    prompt_send = ttk.Button(prompt_input_row, text="Send", style="Primary.TButton")
    prompt_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
    prompt_send.pack(side="left")

    results.bind(
        "<Configure>",
        lambda e: [w.configure(wraplength=max(300, e.width - 36)) for w in (headline, summary, prompt_ctx, prompt_q)],
    )
    buttons = ttk.Frame(results)
    details_btn = ttk.Button(buttons, text="Show details")
    plan_btn = ttk.Button(buttons, text="Read the plan")
    stop_btn = ttk.Button(buttons, text="Stop")
    details = ttk.Frame(results)
    details_bar = ttk.Scrollbar(details, orient="vertical")
    details_box = tk.Text(details, wrap="none", height=12, font="TkFixedFont", background=COLORS["field"],
                          foreground=COLORS["text"], yscrollcommand=details_bar.set)
    details_bar.configure(command=details_box.yview)
    headline.pack(fill="x", padx=8, pady=(6, 0))
    summary.pack(fill="x", padx=8, pady=(2, 4))
    buttons.pack(fill="x", padx=8, pady=(0, 6))
    details_btn.pack(side="left")
    details_bar.pack(side="right", fill="y")
    details_box.pack(fill="both", expand=True)
    state = {"job": None, "preview": True, "text": "", "plans": [], "open": False, "noted": 0.0,
             "prompt_open": False, "prompt_end": -1}
    level_color = {"ok": COLORS["teal"], "attention": COLORS["gold"], "problem": COLORS["red"]}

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

    def toggle_details():
        state["open"] = not state["open"]
        if state["open"]:
            job = state["job"]
            if job is not None:
                text = job.snapshot_display() if hasattr(job, "snapshot_display") else job.text()
            else:
                text = state["text"]
            set_details(text)
            details.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        else:
            details.pack_forget()
        details_btn.configure(text="Hide details" if state["open"] else "Show details")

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

    def show_prompt(info):
        for w in prompt_choices.winfo_children():
            w.destroy()
        prompt_ctx.pack_forget()
        prompt_q.pack_forget()
        prompt_choices.pack_forget()
        prompt_input_row.pack_forget()

        if info["context"]:
            prompt_ctx.configure(text="\n".join(info["context"]))
            prompt_ctx.pack(fill="x", padx=8, pady=(6, 0))
        prompt_q.configure(text=info["question"])
        prompt_q.pack(fill="x", padx=8, pady=(6 if not info["context"] else 2, 6))

        if info["choices"]:
            for idx, (lbl, val) in enumerate(info["choices"]):
                ttk.Button(
                    prompt_choices,
                    text=lbl,
                    style="Primary.TButton" if idx == 0 else "TButton",
                    command=lambda v=val: answer_prompt(v),
                ).pack(side="left", padx=(0, 6), pady=(0, 4))
            prompt_choices.pack(fill="x", padx=8, pady=(0, 4))

        prompt_var.set("")
        prompt_input_row.pack(fill="x", padx=8, pady=(0, 8))
        prompt_frame.pack(fill="x", padx=8, pady=(2, 6), before=buttons)
        state["prompt_open"] = True
        headline.configure(text="Waiting for your answer...", foreground=COLORS["amber"])
        prompt_entry.focus_set()

    def show_result(head, lines, level, text, plans=()):
        hide_prompt()
        state["text"], state["plans"] = text, list(plans)
        stop_btn.pack_forget()
        headline.configure(text=head, foreground=level_color[level])
        summary.configure(text="\n".join(lines))
        plan_btn.pack_forget()
        if state["plans"]:
            plan_btn.pack(side="left", padx=6)
        details_btn.configure(state="normal")
        if state["open"]:
            set_details(text)
        results.pack(side="bottom", fill="x", padx=6, pady=(0, 4), after=footer)

    def show_busy(text):
        hide_prompt()
        state["text"] = ""
        headline.configure(text=text, foreground=COLORS["gold"])
        summary.configure(text="")
        plan_btn.pack_forget()
        details_btn.configure(state="normal")
        stop_btn.pack(side="left", padx=6)
        results.pack(side="bottom", fill="x", padx=6, pady=(0, 4), after=footer)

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

    def start_job(tool, script, args, next_line=None, preview=True, action=None):
        if busy():
            return
        before = plan_files()
        try:
            job = Job(script, args, interactive=not preview)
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
            set_details("")
        act = action or run_summary.infer_action(tool, args, preview)
        poll(job, tool, before, preview, next_line, act)

    def poll(job, tool, before, preview, next_line=None, action=None):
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
            show_result(head, lines, level, job.display_cmd + "\n\n" + text, real_plans(before))
            state["job"] = None
            if should_prompt_update_saves(tool, job_args, job.rc, saves_state(), gui_result=gui_res,
                                          cancelled=cancelled, preview=preview, summary_level=level) \
                    and messagebox.askyesno(UPDATE_SAVES_TITLE, UPDATE_SAVES_QUESTION):
                start_job("mwdialog_check", "mwdialog_check.py", update_saves_args(job_args), preview=False)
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
        root.after(100, poll, job, tool, before, preview, next_line, action)

    def confirm(what, does):
        return messagebox.askokcancel(
            what,
            f"{what}: {does}\n\nThis changes your game files. If the tool has questions, they will appear right in "
            "this window. It keeps backups where it can.\n\nContinue?",
            icon="warning",
            default="cancel",
        )

    init_saves_state = saves_state()
    saves = tk.StringVar(value=default_saves_choice(init_saves_state))

    def run_preset(label, tool, switches, does):
        a = preset_args(switches, saves.get())
        preview_run = is_preview(tool, a)
        action = run_summary.infer_action(tool, a, preview_run)
        if preview_run:
            start_job(tool, tool + ".py", a, NEXT.get(label), preview=True, action=action)
        elif label in NO_QUESTION:
            start_job(tool, tool + ".py", a, NEXT.get(label), preview=False, action=action)
        elif not busy() and confirm(label, does):
            start_job(tool, tool + ".py", a, NEXT.get(label), preview=False, action=action)

    # ---- the simple view: the presets, in the Quick Start's order ---------------------------------------------------
    sections = {}
    for section, label, tool, switches, does in PRESETS:
        if section not in sections:
            sections[section] = ttk.LabelFrame(simple, text=section)
            sections[section].pack(fill="x", padx=8, pady=4)
            if section.startswith("3."):                     # the Saved games choice goes with the fixes
                row = ttk.Frame(sections[section])
                row.pack(fill="x", padx=6, pady=(4, 2))
                ttk.Label(row, text="Saved games:").pack(side="left", padx=(0, 6))
                for text, value in SAVES_CHOICES:
                    ttk.Radiobutton(row, text=text, variable=saves, value=value).pack(side="left", padx=(0, 10))
                if init_saves_state == "unknown":
                    ttk.Label(
                        sections[section],
                        text=UNKNOWN_SAVES_NOTE,
                        style="Muted.TLabel",
                        wraplength=760,
                        justify="left",
                    ).pack(fill="x", padx=6, pady=(0, 4))
        row = ttk.Frame(sections[section])
        row.pack(fill="x", padx=6, pady=3)
        primary = label in ("Check my game", "Fix everything", "Play Morrowind")
        ttk.Button(row, text=label, width=20, style="Primary.TButton" if primary else "TButton",
                   command=lambda a=(label, tool, switches, does): run_preset(*a)).pack(side="left", anchor="n")
        ttk.Label(row, text=does, style="Muted.TLabel", wraplength=620, justify="left").pack(
            side="left", fill="x", padx=10)
    ttk.Label(simple, text="Buttons that change your game ask first (Play Morrowind starts at once). "
                           "For every switch of every tool, use "
                           "Advanced options at the top right.", style="Muted.TLabel").pack(fill="x", padx=10, pady=4)

    tabbar.pack(fill="x", padx=6, pady=(6, 0))
    tab = tk.IntVar(value=0)
    book.pack(fill="both", expand=True, padx=6, pady=(0, 6))
    pages = []

    def page(name, script, parser, includes, start):
        frame = ttk.Frame(book)
        book.add(frame, text=name)
        ttk.Radiobutton(tabbar, text=name, variable=tab, value=len(pages), style="Tab.Toolbutton",
                        command=lambda: book.select(tab.get())).pack(
            side="right" if name == "mwdialog_luafix" else "left", padx=(0, 2))
        groups = fields(parser)
        top = ttk.Frame(frame)
        top.pack(fill="x", padx=4, pady=4)
        ttk.Label(top, text="Search options:").pack(side="left")
        find = tk.StringVar()
        ttk.Entry(top, textvariable=find, width=40).pack(side="left", padx=4)
        canvas = tk.Canvas(frame, highlightthickness=0)
        bar = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        canvas.bind("<Enter>", lambda e: canvas.bind_all(
            "<MouseWheel>", lambda ev: canvas.yview_scroll(int(-ev.delta / 120), "units")))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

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

        pages.append((script, args, changed, name))

    cmd = tk.StringVar()

    def current():
        return pages[book.index(book.select())]

    def preview(*_):
        if pages:
            script, args, _c, name = current()
            a = args()
            cmd.set(display_command(script, a))
            if "go" in state:
                state["go"].configure(text="Preview (changes nothing)" if is_preview(name, a) else "Make changes...")

    for t in tools():
        page(*t)
    for _s, _a, changed, _n in pages:
        changed("")                                  # lock what the ticked-at-start switches include
    book.bind("<<NotebookTabChanged>>", preview)

    bottom = ttk.Frame(adv_view)
    bottom.pack(side="bottom", fill="x", padx=6, pady=6, before=tabbar)
    ttk.Label(bottom, text="Command:").pack(side="left")
    ttk.Entry(bottom, textvariable=cmd, state="readonly").pack(side="left", fill="x", expand=True, padx=4)

    def copy():
        root.clipboard_clear()
        root.clipboard_append(cmd.get())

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
        script, args, _c, name = current()
        a = args()
        if is_preview(name, a):
            start_job(name, script, a, preview=True)
        elif not busy() and confirm("This run", cmd.get()):
            start_job(name, script, a, preview=False)

    ttk.Button(bottom, text="Copy", command=copy).pack(side="left")
    state["go"] = ttk.Button(bottom, text="Preview (changes nothing)", command=run, style="Primary.TButton")
    state["go"].pack(side="left", padx=4)

    # ---- the view switch and the footer -------------------------------------------------------------------------
    def show_view(advanced):
        (simple if advanced else adv_view).pack_forget()
        (adv_view if advanced else simple).pack(fill="both", expand=True)
        view_btn.configure(text="Back to the simple view" if advanced else "Advanced options",
                           command=lambda: show_view(not advanced))

    def open_path(path):
        os.makedirs(path, exist_ok=True)
        os.startfile(path)                               # Explorer

    import mwdialog_paths as MP
    ttk.Button(footer, text="Open the reports folder",
               command=lambda: open_path(os.path.join(MP.TOOL_DIR, "reports"))).pack(side="left")
    guide = os.path.join(TOOLS, "docs", "QUICK_START.md")
    if os.path.isfile(guide):
        ttk.Button(footer, text="Quick Start guide", command=lambda: os.startfile(guide)).pack(side="left", padx=6)
    show_view(False)
    preview()
    root.mainloop()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(gui())
    except Exception:
        report_gui_error(*sys.exc_info())
        sys.exit(1)
