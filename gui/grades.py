r"""grades.py - how easy each switch is to use, from easy to dev-only: the one table the GUI sorts and folds by.

  easy       what most people reach for; always shown, at the top of its tab
  advanced   rarely needed, or easy to get wrong; folded away until you open the Advanced fold
  dev-only   the very advanced ones (debugging, tool internals, hand-editing); in their own fold inside Advanced

A tab lists its switches by grade, then by name. A switch is named by its current name only (the tools' older
names for it are hidden, see conflict_tools_gui.fields). A switch a tool adds later and this table does not name
yet is treated as advanced, and a test fails until it is graded here.
"""
EASY, ADVANCED, DEV = "easy", "advanced", "dev-only"
ORDER = (EASY, ADVANCED, DEV)
TITLES = {EASY: "Common options", ADVANCED: "Advanced", DEV: "Dev-only"}

GRADES = {
    "vortex_tidy": {
        EASY: (
            "--apply", "--lua-only", "--no-assets", "--no-lua", "--only", "--pack-report", "--skip", "--undo",
            "--yes",
        ),
        ADVANCED: (
            "--force", "--lua-level", "--lua-log", "--no-coins", "--no-reduce-splash", "--no-reduce-textures",
            "--staging",
        ),
        DEV: (
            "--after-mwse-update", "--luajit", "--mwse-version-before",
        ),
    },
    "mwdialog_check": {
        EASY: (
            "--add-all-esp", "--all", "--asset-check", "--auto-merge", "--cell-conflicts", "--clean", "data_dir", "--dry-run",
            "--fix", "--full", "--min-severity", "--multipatch", "--only", "--play", "--redundant",
            "--restore-dates", "--scriptfix", "--sort", "--undo-all", "--unmerge", "--yes",
        ),
        ADVANCED: (
            "--clean-up", "--clean-up-undo", "--cross-cell", "--cross-cell-moves", "--csv",
            "--disable-mismatched", "--header", "--longpaths-undo", "--merge-plan", "--no-copy-dedupe",
            "--no-doubled", "--no-follow-up", "--no-placeholders", "--no-reduce-splash", "--no-reduce-textures",
            "--no-redundant", "--no-scriptfix", "--no-sounds", "--no-voice-carry", "--no-vortex",
            "--preserve-saves",
            "--redundant-undo", "--reenable", "--remove-unused-masters", "--remove-generated", "--repair-sounds", "--restore",
            "--restore-all", "--restore-textures", "--restore-unused", "--scriptfix-report", "--scriptfix-undo",
            "--update-saves", "--update-saves-undo", "--vortex-dir", "--vortex-downloads",
        ),
        DEV: (
            "--bug-reports", "--capture-logs", "--collide-radius", "--conflict-all", "--conflict-all-places",
            "--conflict-min", "--conflict-top", "--cross-cell-unmove", "--defer-pathgrids",
            "--discard-fix-answers", "--encoding", "--exe", "--fix-log", "--fresh-answers", "--ini", "--merge",
            "--merge-all", "--merge-name", "--merge-with", "--mismatch-threshold", "--mwrecompile",
            "--no-add-masters", "--no-archive-lookup", "--no-beast-skeleton", "--no-bug-reports",
            "--no-content-order", "--no-interactive", "--no-master-guard", "--no-merge-objects",
            "--no-mlox-rules", "--only-incompatible", "--only-new", "--plan-size", "--play-anyway",
            "--play-force", "--plugins", "--rebaseline-hashes", "--redundant-auto", "--scriptfix-loop-mode",
            "--set-author", "--set-description", "--steam-appid", "--sync-master-sizes", "--trace",
            "--update-rules", "--use-answers",
        ),
    },
    "mwdialog_luafix": {
        EASY: (
            "--all", "--apply", "--diff", "paths", "--undo", "--yes",
        ),
        ADVANCED: (
            "--force", "--include-own", "--level", "--lua-log", "--staging",
        ),
        DEV: (
            "--core-only", "--dry-run", "--json", "--log-shim-always", "--luajit", "--no-cache",
            "--no-syntax-check",
        ),
    },
}


def grade_of(tool, key):
    """The grade of a switch (its flag, or its name for a folder box); advanced when not listed."""
    for grade, keys in GRADES.get(tool, {}).items():
        if key in keys:
            return grade
    return ADVANCED


def sort_key(tool, key):
    """Easy before advanced before dev-only, then by name (dashes ignored)."""
    return ORDER.index(grade_of(tool, key)), key.lstrip("-").lower()
