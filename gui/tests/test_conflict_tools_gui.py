"""conflict_tools_gui: the switches come from the tools' parsers, a layered switch's included switches are not
passed again, and mwdialog_check.INCLUDES matches what --all and --full really run."""
import inspect
import os
import re
import struct
import sys
import tempfile
import time
import unittest
from unittest import mock

GUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [GUI, os.path.dirname(GUI)]              # gui/ and the tools beside it

import tkinter as _tk
_tk_init = _tk.Tk.__init__


def _hidden_init(self, *a, **k):          # automated tests never show a window on the desktop
    _tk_init(self, *a, **k)
    self.withdraw()


_tk.Tk.__init__ = _hidden_init

_tk_toplevel_init = _tk.Toplevel.__init__


def _hidden_toplevel_init(self, *a, **k):
    _tk_toplevel_init(self, *a, **k)
    self.withdraw()


# Toplevels stay unmapped while their withdrawn parent is withdrawn

import conflict_tools_gui as G
import grades as GR
import mwdialog_check as C
import prompt_bridge as PB
import run_summary as RS


FAKE_MW = tempfile.mkdtemp(prefix="ctg_fake_mw_")
os.makedirs(os.path.join(FAKE_MW, "Data Files"))
os.makedirs(os.path.join(FAKE_MW, "Saves"))
with open(os.path.join(FAKE_MW, "Morrowind.ini"), "w") as _fh:
    _fh.write("[General]\n")
with open(os.path.join(FAKE_MW, "Saves", "quicksave.ess"), "wb") as _fh:
    _fh.write(b"x")
G.set_game_dir(FAKE_MW)                   # window tests run with a verified Morrowind folder that has a saved game


def make_mw(root, ini=True, exe=False, data=True):
    os.makedirs(root, exist_ok=True)
    if ini:
        open(os.path.join(root, "Morrowind.ini"), "w").close()
    if exe:
        open(os.path.join(root, "Morrowind.exe"), "wb").close()
    if data:
        os.makedirs(os.path.join(root, "Data Files"), exist_ok=True)
    return root


def values_of(groups, **over):
    return {f["flag"] or f["dest"]: over.get(f["flag"] or f["dest"], False if f["kind"] == "check" else "")
            for _t, rows in groups for f in rows}


class ToolsGui(unittest.TestCase):
    def setUp(self):
        self.tools = G.tools()
        self.check = G.fields(dict((t[0], t[2]) for t in self.tools)["mwdialog_check"])

    def test_tidy_first_hidden_switch_and_plain_defaults(self):
        self.assertEqual(self.tools[0][0], "vortex_tidy")
        tidy = [f for _t, rows in G.fields(self.tools[0][2]) for f in rows]
        for hidden in ("--convert-omwscripts", "--no-convert-omwscripts"):
            self.assertNotIn(hidden, [f["flag"] for f in tidy])
        for hidden in ("--openmw-cfg", "--patch-esm"):
            self.assertNotIn(hidden, [f["flag"] for _t, rows in self.check for f in rows])
        for f in tidy:                           # no sentinel shown as "<object object at 0x...>"
            self.assertNotIn("object at", f["default"], f["flag"])

    def test_presets_parse_with_every_saves_choice(self):
        checks = {"mwdialog_check": C.parse_check_argv, "vortex_tidy": lambda a: G.tools()[0][2].parse_args(a)}
        for _key, _section, label, tool, switches, _does in G.PRESETS:
            self.assertTrue(os.path.isfile(os.path.join(G.TOOLS, tool + ".py")), label)
            for _text, value in G.SAVES_CHOICES:
                checks[tool](G.preset_args(switches, value))       # the switches parse

    def test_plain_help_names_real_switches(self):
        from plain_help import NO_DETAILS as G_NO_DETAILS, PLAIN
        for name, _script, parser, _inc, _start in self.tools:
            keys = {f["flag"] or f["dest"] for _t, rows in G.fields(parser) for f in rows}
            self.assertLessEqual(set(PLAIN[name]), keys, name)    # a renamed or hidden switch leaves a stale line
            self.assertEqual(set(PLAIN[name]), keys, name)        # a new switch needs a plain help line
            for key, text in PLAIN[name].items():
                self.assertTrue(text.strip() and len(text) < 300, key)
                self.assertNotRegex(text, r"(?i)openmw|omw2mwse", key)     # the GUI doesn't mention conversion
            shown = {f["flag"] or f["dest"]: f["help"] for _t, rows in G.fields(parser) for f in rows}
            for key, full in shown.items():
                if re.search(r"(?i)openmw|omw2mwse", full):
                    self.assertIn(key, G_NO_DETAILS.get(name, ()), f"{name} {key}: its details mention conversion")

    def test_new_plans(self):
        self.assertEqual(G.new_plans({"a": 1, "b": 2}, {"a": 1, "b": 3, "c": 4}), ["b", "c"])

    def test_every_tool_gives_switches(self):
        for name, _script, parser, _inc, _start in self.tools:
            flags = [f["flag"] for _t, rows in G.fields(parser) for f in rows]
            self.assertGreater(len(flags), 10, name)
            self.assertNotIn("--version", flags, name)
            self.assertNotIn("--help", flags, name)

    def test_layered_switch_passes_only_itself(self):
        v = values_of(self.check, **{"--full": True, "--fix": True, "--sort": True, "--dry-run": True})
        self.assertEqual(G.argv_for(self.check, v, C.INCLUDES), ["--dry-run", "--full"])
        v = values_of(self.check, **{"--all": True, "--fix": True, "--asset-check": True})
        self.assertEqual(G.argv_for(self.check, v, C.INCLUDES), ["--all", "--asset-check"])

    def test_text_choice_and_positional(self):
        v = values_of(self.check, data_dir=r'"C:\Games\Morrowind\Data Files"', **{
            "--only": 'a.esp "b c.esp"', "--min-severity": "INFO", "--preserve-saves": "strict"})
        got = G.argv_for(self.check, v, C.INCLUDES)
        self.assertEqual(got[0], r"C:\Games\Morrowind\Data Files")
        i = got.index("--only")
        self.assertEqual(got[i + 1:i + 3], ["a.esp", "b c.esp"])
        self.assertIn("--preserve-saves", got)
        # a choice left at its default is not passed
        v = values_of(self.check, **{"--min-severity": "WARN"})
        self.assertEqual(G.argv_for(self.check, v, C.INCLUDES), [])
        # what the GUI builds parses
        C.parse_check_argv(got)

    def test_includes_are_real_switches(self):
        flags = {f["flag"] for _t, rows in self.check for f in rows}
        for parent, kids in C.INCLUDES.items():
            self.assertIn(parent, flags)
            self.assertLessEqual(set(kids), flags, parent)

    def test_full_includes_match_its_steps(self):
        # run_full runs exactly full_steps' lists; its own --play call (with --capture-logs) is not a step
        src = "".join(inspect.getsource(f) for f in (C.full_steps, C.full_redundant_step, C.full_conflict_step))
        lists = re.findall(r'\[((?:\s*"--[a-z-]+",?)+)\s*\]', src)
        steps = {flag for l in lists for flag in re.findall(r'"(--[a-z-]+)"', l)}
        modifiers = {"--no-follow-up", "--no-interactive", "--only-incompatible", "--use-answers", "--only-new",
                     "--redundant-auto", "--add-all-esp", "--play", "--play-anyway", "--play-force", "--ini",
                     "--yes", "--preserve-saves", "--collide-radius", "--vortex-dir", "--fix-log", "--encoding"}
        self.assertEqual(steps - modifiers, set(C.INCLUDES["--full"]))
        self.assertNotIn("--capture-logs", steps)
        self.assertNotIn("--capture-logs", C.INCLUDES["--full"])


def visible_keys(parser):
    return [f["flag"] or f["dest"] for _t, rows in G.fields(parser) for f in rows]


class Aliases(unittest.TestCase):
    """Only a switch's current name is shown: the tools' older names stay on the command line only."""

    def setUp(self):
        self.tools = G.tools()

    def test_older_names_are_never_shown(self):
        for name, _script, parser, _inc, _start in self.tools:
            aliases = G.alias_map(parser)
            groups = G.fields(parser)
            texts = [f["help"] for _t, rows in groups for f in rows]
            from plain_help import PLAIN
            texts += list(PLAIN.get(name, {}).values())
            for old in aliases:
                self.assertNotIn(old, visible_keys(parser), name)
                for text in texts:
                    self.assertIsNone(re.search(r"(?<![\w-])" + re.escape(old) + r"(?![\w-])", text), (name, old))
            for key in PLAIN.get(name, {}):
                self.assertNotIn(key, aliases, name)             # help is filed under the current name

    def test_known_renames_show_the_current_name(self):
        check = dict((t[0], t[2]) for t in self.tools)["mwdialog_check"]
        keys, aliases = visible_keys(check), G.alias_map(check)
        self.assertEqual(aliases["--soundfix"], "--scriptfix")
        for new, old in (("--scriptfix", "--soundfix"), ("--scriptfix-report", "--soundfix-report"),
                         ("--no-scriptfix", "--no-soundfix"), ("--vortex-dir", "--staging"),
                         ("--vortex-downloads", "--downloads"), ("--no-follow-up", "--no-follow-fix")):
            self.assertIn(new, keys)
            self.assertNotIn(old, keys)
            self.assertEqual(aliases[old], new)

    def test_hidden_alias_only_switch_maps_to_the_shown_name(self):
        check = dict((t[0], t[2]) for t in self.tools)["mwdialog_check"]
        aliases = G.alias_map(check)
        for old in ("--unscrew-saves", "--unfuq-saves"):
            self.assertNotIn(old, visible_keys(check))
            self.assertEqual(aliases[old], "--update-saves")
        for name, _s, parser, _i, _st in self.tools:     # every alias points at a name the GUI shows
            self.assertLessEqual(set(G.alias_map(parser).values()) - G.HIDDEN, set(visible_keys(parser)), name)

    def test_plain_text_drops_was_notes_and_renames(self):
        al = {"--soundfix": "--scriptfix", "--soundfix-report": "--scriptfix-report"}
        self.assertEqual(G.plain_text("(was --soundfix) rewrite the scripts", al), "rewrite the scripts")
        self.assertEqual(G.plain_text("like --soundfix-report and --soundfix.", al),
                         "like --scriptfix-report and --scriptfix.")
        self.assertEqual(G.plain_text("--no-soundfix stays", al), "--no-soundfix stays")


class Grades(unittest.TestCase):
    def setUp(self):
        self.tools = G.tools()

    def test_every_visible_switch_has_one_grade_and_none_is_stale(self):
        for name, _script, parser, _inc, _start in self.tools:
            keys = visible_keys(parser)
            listed = [k for ks in GR.GRADES[name].values() for k in ks]
            self.assertEqual(len(listed), len(set(listed)), f"{name}: a switch has two grades")
            self.assertEqual(set(listed), set(keys), name)          # new switch: grade it; renamed: fix the table
            self.assertEqual(set(GR.GRADES[name]), set(GR.ORDER), name)

    def test_grades_are_easy_advanced_dev_only(self):
        self.assertEqual(GR.ORDER, ("easy", "advanced", "dev-only"))
        for name, _script, parser, _inc, _start in self.tools:
            for grade in GR.ORDER:
                self.assertTrue(GR.GRADES[name][grade], f"{name} has no {grade} switch")
            self.assertLess(len(GR.GRADES[name]["easy"]), len(visible_keys(parser)) * 0.6, name)

    def test_unlisted_switch_is_advanced(self):
        self.assertEqual(GR.grade_of("mwdialog_check", "--made-up"), "advanced")
        self.assertEqual(GR.grade_of("no_such_tool", "--x"), "advanced")

    def test_core_switches_are_easy_and_internals_are_dev_only(self):
        check = GR.GRADES["mwdialog_check"]
        for k in ("--add-all-esp", "--dry-run", "--fix", "--all", "--full", "--undo-all", "--play"):
            self.assertIn(k, check["easy"])
        for k in ("--no-copy-dedupe", "--no-voice-carry"):
            self.assertIn(k, check["advanced"])
        for k in ("--trace", "--exe", "--steam-appid", "--plugins"):
            self.assertIn(k, check["dev-only"])
        self.assertIn("--apply", GR.GRADES["vortex_tidy"]["easy"])
        self.assertIn("--apply", GR.GRADES["mwdialog_luafix"]["easy"])

    def test_tabs_sort_by_grade_then_name(self):
        for name, _script, parser, _inc, _start in self.tools:
            rows = G.graded_rows(name, G.fields(parser))
            keys = [f["flag"] or f["dest"] for f in rows]
            self.assertEqual(sorted(keys), sorted(visible_keys(parser)))
            marks = [(GR.ORDER.index(GR.grade_of(name, k)), k.lstrip("-").lower()) for k in keys]
            self.assertEqual(marks, sorted(marks), name)
            grades_seen = [m[0] for m in marks]
            self.assertEqual(grades_seen, sorted(grades_seen))
        self.assertLess(GR.sort_key("mwdialog_check", "--sort"), GR.sort_key("mwdialog_check", "--clean-up"))
        self.assertLess(GR.sort_key("mwdialog_check", "--clean-up"), GR.sort_key("mwdialog_check", "--trace"))
        self.assertLess(GR.sort_key("mwdialog_check", "--all"), GR.sort_key("mwdialog_check", "--clean"))


class Macros(unittest.TestCase):
    def test_previews_run_free_and_changes_ask(self):
        pre = [p for p in G.PRESETS if G.is_preview(p[3], G.preset_args(p[4], ""))]
        live = {p[0] for p in G.PRESETS} - {p[0] for p in pre}
        for _k, _s, label, _tool, sw, _d in pre:        # a one-click preset never carries a changing switch
            self.assertFalse({"--apply", "--fix", "--play", "--undo", "--undo-all"} & set(sw), label)
            self.assertTrue("--dry-run" in sw or _tool == "vortex_tidy", label)
        self.assertEqual({p[0] for p in pre}, {"check", "vortex_preview", "repair_preview", "support_report"})
        self.assertEqual(G.NO_QUESTION, {"play"})
        self.assertLessEqual(G.NO_QUESTION | set(G.NEXT), live | {p[0] for p in pre})

    def test_saves_choice_fills_the_fix_presets(self):
        full = G.preset_switches("repair_apply")
        self.assertEqual(G.preset_args(full, ""), ["--full"])
        self.assertEqual(G.preset_args(full, "--preserve-saves=strict"), ["--full", "--preserve-saves=strict"])
        self.assertEqual(G.preset_args(["--dry-run"], "--preserve-saves"), ["--dry-run"])   # only where asked for

    def test_has_saves(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(G, "game_dir", return_value=d):
            self.assertFalse(G.has_saves())
            os.makedirs(os.path.join(d, "Saves"))
            self.assertFalse(G.has_saves())
            open(os.path.join(d, "Saves", "quiksave.ess"), "wb").close()
            self.assertTrue(G.has_saves())

    def test_is_preview(self):
        P = G.is_preview
        self.assertTrue(P("mwdialog_check", ["--all", "--dry-run"]))
        self.assertFalse(P("mwdialog_check", ["--all"]))
        self.assertFalse(P("mwdialog_check", []))
        self.assertFalse(P("mwdialog_check", ["--play", "--dry-run"]))
        self.assertFalse(P("mwdialog_check", ["--full"]))
        self.assertTrue(P("vortex_tidy", []))
        self.assertTrue(P("vortex_tidy", ["--only", "A*"]))
        for sw in ("--apply", "--undo", "--after-mwse-update"):
            self.assertFalse(P("vortex_tidy", [sw]))
        self.assertFalse(P("mwdialog_luafix", ["--apply"]))
        self.assertFalse(P("mwdialog_luafix", ["--core-only"]))
        self.assertTrue(P("mwdialog_luafix", ["--core-only", "--dry-run"]))
        self.assertTrue(P("mwdialog_luafix", ["--diff"]))

    def test_changing_switches_are_real(self):
        by = {t[0]: {f["flag"] for _g, rows in G.fields(t[2]) for f in rows} for t in G.tools()}
        by["mwdialog_check"] |= {"--rebaseline-hashes"}
        for tool, switches in G.CHANGES.items():
            self.assertLessEqual(switches, by[tool], tool)


class Results(unittest.TestCase):
    CHECK = ("=== Alpha.esp ===\n  [topic]\n    ERROR  info 1: bad link at C:\\Games\\Alpha.esp\n    ERROR  info 2: x\n"
             "=== Beta.esp ===\n    WARN  y\n\nLoaded 2 plugin(s).\nFound 2 ERROR, 1 WARN, 0 INFO.\n")
    TIDY = "\nvortex_tidy summary (plan):\n  Files to move:     12\n  Assets to repair:   0\n  Lua scripts to patch: 3\n" \
           "\nFull plan: C:\\Games\\Morrowind\\vortex_tidy_plan.txt\n"

    def joined(self, *a):
        head, lines, level = RS.summarize(*a)
        return head + "\n" + "\n".join(lines), level

    def test_check_preview_gives_counts_and_next_step(self):
        text, level = self.joined("mwdialog_check", True, 1, self.CHECK)
        self.assertIn("Nothing was changed", text)
        self.assertIn("2 errors, 1 warning found", text)
        self.assertIn("Alpha.esp: 2 errors", text)
        self.assertIn("Apply recommended repairs...", text)
        self.assertEqual(level, "attention")
        self.assertNotIn("C:\\", text)
        self.assertNotIn("bad link", text)

    def test_clean_check_says_nothing_to_fix(self):
        text, level = self.joined("mwdialog_check", True, 0, "Found 0 ERROR, 0 WARN, 0 INFO.\n")
        self.assertIn("Nothing needs fixing", text)
        self.assertEqual(level, "ok")

    def test_tidy_plan_rows_and_next_step(self):
        text, _l = self.joined("vortex_tidy", True, 0, self.TIDY)
        self.assertIn("Files to move: 12", text)
        self.assertIn("Lua scripts to patch: 3", text)
        self.assertNotIn("Assets to repair", text)               # zero rows are left out
        self.assertIn("Apply Vortex changes", text)
        self.assertNotIn("Morrowind", text)
        text, _l = self.joined("vortex_tidy", True, 0, "\nvortex_tidy summary (plan):\n  Files to move: 0\n")
        self.assertIn("Nothing to tidy", text)

    def test_failure_is_plain_and_points_to_details(self):
        raw = "REFUSED: the plan was made by an older tool.\nTraceback (most recent call last):\n  File \"x.py\", line 3\n"
        text, level = self.joined("vortex_tidy", False, 2, raw)
        self.assertIn("stopped before it finished", text)
        self.assertIn("REFUSED: the plan was made by an older tool.", text)
        self.assertIn("Show technical details", text)
        self.assertNotIn("Traceback", text)
        self.assertEqual(level, "problem")

    def test_no_raw_text_in_the_main_view(self):
        junk = "ERROR: patched C:\\a\\b.lua\nWARNING: id 0xDEADBEEF\nERROR: " + "x" * 200 + "\n@@ -1 +1 @@\nERROR: fine one\n"
        text, _l = self.joined("mwdialog_luafix", True, 1, junk)
        self.assertIn("ERROR: fine one", text)
        for bad in ("C:\\", "0xDEADBEEF", "@@", "xxxx"):
            self.assertNotIn(bad, text)

    def test_finished_live_run(self):
        done = "\nvortex_tidy summary (done):\n  Files moved: 3\n"
        text, level = self.joined("vortex_tidy", False, 0, done)
        self.assertIn("Deploy in Vortex", text)
        self.assertEqual(level, "ok")
        # Empty / uncertain output without [[GUI_RESULT]] must not assert Deploy in Vortex
        uncertain, _l = self.joined("vortex_tidy", False, 0, "")
        self.assertNotIn("Deploy in Vortex", uncertain)

    def test_progress_counter(self):
        self.assertEqual(RS.find_progress("  Pathgrids: checking 12/340 outdoor cells\r  Pathgrids: checking 13/340 outdoor"),
                         (13, 340))
        self.assertEqual(RS.find_progress("--- undo-all 2/5: x"), (2, 5))
        self.assertEqual(RS.find_progress("[3/1,200] reading a.esp"), (3, 1200))
        self.assertEqual(RS.find_progress("step 4 of 9: sorting"), (4, 9))
        self.assertIsNone(RS.find_progress("on 1/2/2026 nothing"))
        self.assertIsNone(RS.find_progress("9 of 3"))
        self.assertIsNone(RS.find_progress("no counter here"))


class IconAsset(unittest.TestCase):
    def test_ico_exists_and_has_valid_multi_size_header(self):
        ico = os.path.join(GUI, "conflict_tools.ico")
        self.assertTrue(os.path.isfile(ico))
        with open(ico, "rb") as f:
            data = f.read()
        reserved, typ, count = struct.unpack_from("<HHH", data, 0)
        self.assertEqual((reserved, typ), (0, 1))
        self.assertGreaterEqual(count, 4)
        sizes = []
        for i in range(count):
            w, h, _cc, _res, _planes, _bpp, sz, off = struct.unpack_from("<BBBBHHII", data, 6 + i * 16)
            sizes.append((w or 256, h or 256))
            self.assertGreater(sz, 0)
            self.assertLessEqual(off + sz, len(data))
        for want in (16, 24, 32, 48, 64, 256):
            self.assertIn((want, want), sizes)

    def test_icon_path_finds_source_and_meipass(self):
        self.assertEqual(os.path.abspath(G.icon_path()), os.path.abspath(os.path.join(GUI, "conflict_tools.ico")))
        with tempfile.TemporaryDirectory() as d:
            fake_ico = os.path.join(d, "conflict_tools.ico")
            open(fake_ico, "wb").close()
            with mock.patch.object(sys, "_MEIPASS", d, create=True):
                self.assertEqual(G.icon_path(), fake_ico)


class FrozenMode(unittest.TestCase):
    def test_frozen_detection_and_tools_dir_resolution(self):
        self.assertFalse(G.is_frozen())
        fake_exe = os.path.join("C:\\Games\\Morrowind\\conflict-tools", "ConflictToolsGUI.exe")
        with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(sys, "executable", fake_exe):
            self.assertTrue(G.is_frozen())
            self.assertEqual(G.resolve_tools_dir(), os.path.dirname(os.path.abspath(fake_exe)))

    def test_cli_argv_and_display_command_in_frozen_and_source_modes(self):
        tdir = os.path.join("C:\\Games\\Morrowind", "conflict-tools")
        exe = os.path.join(tdir, "conflict-tools.exe")

        self.assertEqual(G.cli_argv("mwdialog_check.py", ["--full", "--dry-run"], frozen=True, tools_dir=tdir),
                         [exe, "--full", "--dry-run"])
        self.assertEqual(G.cli_argv("vortex_tidy.py", ["--apply"], frozen=True, tools_dir=tdir),
                         [exe, "tidy", "--apply"])
        self.assertEqual(G.cli_argv("mwdialog_luafix.py", ["--diff"], frozen=True, tools_dir=tdir),
                         [exe, "luafix", "--diff"])

        self.assertEqual(G.display_command("mwdialog_check.py", ["--dry-run"], frozen=True, tools_dir=tdir),
                         '"' + exe + '" --dry-run')
        self.assertEqual(G.display_command("vortex_tidy.py", ["--apply"], frozen=True, tools_dir=tdir),
                         '"' + exe + '" tidy --apply')
        self.assertEqual(G.display_command("mwdialog_luafix.py", ["--diff"], frozen=True, tools_dir=tdir),
                         '"' + exe + '" luafix --diff')

        src_argv = G.cli_argv("vortex_tidy.py", ["--apply"], frozen=False, tools_dir=tdir)
        self.assertEqual(src_argv[1:], [os.path.join(tdir, "vortex_tidy.py"), "--apply"])
        self.assertEqual(G.display_command("vortex_tidy.py", ["--apply"], frozen=False, tools_dir=tdir),
                          '"' + G.console_python() + '" "' + os.path.join(tdir, "vortex_tidy.py")
                         + '" --apply')


class NoConsoleWindow(unittest.TestCase):
    def test_no_create_new_console_in_gui_code(self):
        with open(os.path.join(GUI, "conflict_tools_gui.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertNotIn("CREATE_NEW_CONSOLE", src)
        self.assertNotIn("run_in_console", src)


class PromptBridge(unittest.TestCase):
    def test_marker_detection_and_stripping(self):
        raw = "Checking 3 files...\n[[GUI_PROMPT]] Apply 3 moves? [y/N] "
        info = PB.detect_prompt(raw, 0, idle_seconds=0.0, finished=False)
        self.assertIsNotNone(info)
        self.assertEqual(info["kind"], "marker")
        self.assertEqual(info["question"], "Apply 3 moves? [y/N]")
        self.assertEqual(info["choices"], [("Yes", "y"), ("No", "n")])
        self.assertEqual(info["context"], ["Checking 3 files..."])
        self.assertEqual(PB.strip_prompt_markers(raw), "Checking 3 files...\nApply 3 moves? [y/N] ")

        # Also works when marker line ends with a newline
        raw_nl = "Conflict between ModA and ModB\n[[GUI_PROMPT]] Choose winner [a] ModA [b] ModB\n"
        info2 = PB.detect_prompt(raw_nl, 0, idle_seconds=0.0, finished=False)
        self.assertIsNotNone(info2)
        self.assertEqual(info2["choices"], [("[a] ModA", "a"), ("[b] ModB", "b")])

        # Cursor past the prompt does not re-trigger
        self.assertIsNone(PB.detect_prompt(raw, len(raw), idle_seconds=1.0, finished=False))

    def test_fallback_prompt_detection_and_noise_filtering(self):
        raw = "C:\\Games\\Morrowind\\Data Files\\foo.esp\nReady to continue.\nApply changes? [Y/n] "
        self.assertIsNone(PB.detect_prompt(raw, 0, idle_seconds=0.05, finished=False))
        info = PB.detect_prompt(raw, 0, idle_seconds=0.35, finished=False)
        self.assertIsNotNone(info)
        self.assertEqual(info["kind"], "fallback")
        self.assertEqual(info["choices"], [("Yes", "y"), ("No", "n")])
        # Raw path line was filtered out of context; plain line stayed
        self.assertEqual(info["context"], ["Ready to continue."])

        # Progress line does not trigger fallback
        prog = "Pathgrids: checking 12/340 outdoor cells"
        self.assertIsNone(PB.detect_prompt(prog, 0, idle_seconds=5.0, finished=False))

        # Type yes: and > prompts trigger fallback
        self.assertTrue(PB.looks_like_prompt("Type yes: "))
        self.assertTrue(PB.looks_like_prompt("Choice> "))

    def test_choice_extraction_patterns(self):
        self.assertEqual(PB.parse_choices("Proceed? [y/N]"), [("Yes", "y"), ("No", "n")])
        self.assertEqual(PB.parse_choices("Proceed? [Y/n]"), [("Yes", "y"), ("No", "n")])
        self.assertEqual(PB.parse_choices("Proceed? [y/n]"), [("Yes", "y"), ("No", "n")])
        self.assertEqual(
            PB.parse_choices("[o] open plan  [d] delete  [k] keep"),
            [("[o] open plan", "o"), ("[d] delete", "d"), ("[k] keep", "k")],
        )
        # Choices listed in preceding context lines
        ctx = ["  [o] open in editor", "  [d] delete duplicate", "  [k] keep both"]
        self.assertEqual(
            PB.parse_choices("Your choice:", ctx),
            [("[o] open in editor", "o"), ("[d] delete duplicate", "d"), ("[k] keep both", "k")],
        )


class JobRuns(unittest.TestCase):
    def test_job_captures_output_and_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            script = os.path.join(d, "fake_tool.py")
            with open(script, "w", encoding="utf-8") as fh:
                fh.write("import sys\nprint('Found 1 ERROR, 0 WARN, 0 INFO.')\nsys.stdout.write('step 2/7\\r')\n"
                         "print('caf\\u00e9')\nsys.exit(1)\n")
            old = G.TOOLS
            G.TOOLS = d
            try:
                job = G.Job("fake_tool.py", [])
            finally:
                G.TOOLS = old
            for _ in range(100):
                if job.finished():
                    break
                time.sleep(0.1)
        self.assertTrue(job.finished())
        self.assertEqual(job.rc, 1)
        self.assertIn("Found 1 ERROR", job.text())
        self.assertIn("caf\u00e9", job.text())
        self.assertEqual(RS.find_progress(job.text()), (2, 7))

    def test_interactive_job_prompt_bridge_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            script = os.path.join(d, "ask_tool.py")
            with open(script, "w", encoding="utf-8") as fh:
                fh.write(
                    "import os, sys\n"
                    "assert os.environ.get('CONFLICT_TOOLS_GUI') == '1'\n"
                    "print('Ready to apply 3 moves.', flush=True)\n"
                    "sys.stdout.write('[[GUI_PROMPT]] Apply 3 moves? [y/N] ')\n"
                    "sys.stdout.flush()\n"
                    "ans = sys.stdin.readline().strip()\n"
                    "print(f'USER_SAID={ans}', flush=True)\n"
                )
            old = G.TOOLS
            G.TOOLS = d
            try:
                job = G.Job("ask_tool.py", [], interactive=True)
            finally:
                G.TOOLS = old
            prompt = None
            for _ in range(100):
                prompt = job.pending_prompt()
                if prompt is not None:
                    break
                time.sleep(0.05)
            self.assertIsNotNone(prompt)
            self.assertEqual(prompt["kind"], "marker")
            self.assertEqual(prompt["question"], "Apply 3 moves? [y/N]")
            self.assertEqual(prompt["choices"], [("Yes", "y"), ("No", "n")])
            job.send("y")
            for _ in range(100):
                if job.finished():
                    break
                time.sleep(0.05)
        self.assertTrue(job.finished())
        self.assertEqual(job.rc, 0)
        out = job.text()
        self.assertNotIn("[[GUI_PROMPT]]", out)
        self.assertIn("Apply 3 moves? [y/N]", out)
        self.assertIn("USER_SAID=y", out)

    def test_interactive_job_stop_terminates_cleanly(self):
        with tempfile.TemporaryDirectory() as d:
            script = os.path.join(d, "wait_tool.py")
            with open(script, "w", encoding="utf-8") as fh:
                fh.write("import sys\nsys.stdout.write('[[GUI_PROMPT]] Continue? [y/N] ')\nsys.stdout.flush()\nsys.stdin.readline()\n")
            old = G.TOOLS
            G.TOOLS = d
            try:
                job = G.Job("wait_tool.py", [], interactive=True)
            finally:
                G.TOOLS = old
            for _ in range(100):
                if job.pending_prompt() is not None:
                    break
                time.sleep(0.05)
            job.stop()
            for _ in range(100):
                if job.finished():
                    break
                time.sleep(0.05)
        self.assertTrue(job.finished())


class WindowBuilds(unittest.TestCase):
    def test_window_builds_with_folds_and_toolbar(self):
        try:
            import tkinter as tk
            tk.Tk().destroy()
        except Exception as e:                                   # no display: nothing to build
            self.skipTest(str(e))
        old = tk.Tk.mainloop
        seen = {}

        def fake(self, n=0):
            def walk(w):
                for c in w.winfo_children():
                    yield c
                    yield from walk(c)
            seen["text"] = [str(c.cget("text")) for c in walk(self) if "text" in c.keys()]
            self.destroy()
        tk.Tk.mainloop = fake
        try:
            self.assertEqual(G.gui(), 0)
        finally:
            tk.Tk.mainloop = old
        text = seen["text"]
        for _key, section, label, _tool, _sw, does in G.PRESETS:
            for want in (section, label, does):
                self.assertIn(want, text)
        for want, _value in G.SAVES_CHOICES:
            self.assertIn(want, text)
        self.assertTrue(any(t.startswith("▶ Advanced (") for t in text))
        self.assertTrue(any(t.startswith("▶ Dev-only (") for t in text))
        self.assertIn("Advanced options", text)
        self.assertNotIn("--soundfix", " ".join(text))


class OneJobAtATime(unittest.TestCase):
    """Only one job runs at a time (live runs and previews share the plan files and run lock)."""

    def drive(self, job_factory):
        try:
            import tkinter as tk
            from tkinter import messagebox
            tk.Tk().destroy()
        except Exception as e:                                   # no display
            self.skipTest(str(e))
        seen = {"info": 0, "jobs": 0, "interactive": []}

        def make_job(script, args, interactive=False, cwd=None, **_kw):
            seen["jobs"] += 1
            seen["interactive"].append(interactive)
            return job_factory(script, args, interactive)

        def fake_loop(root, n=0):
            def walk(w):
                for c in w.winfo_children():
                    yield c
                    yield from walk(c)
            def button(text):
                return next(c for c in walk(root) if "text" in c.keys() and str(c.cget("text")) == text)
            button("Apply recommended repairs...").invoke()      # a live interactive run
            button("Check my game").invoke()                     # then a preview
            root.destroy()

        saved = (tk.Tk.mainloop, G.Job, G.ask_live_confirm, messagebox.showinfo)
        tk.Tk.mainloop = fake_loop
        G.Job = make_job
        G.ask_live_confirm = lambda *a, **k: True
        messagebox.showinfo = lambda *a, **k: seen.__setitem__("info", seen["info"] + 1)
        try:
            G.gui()
        finally:
            tk.Tk.mainloop, G.Job, G.ask_live_confirm, messagebox.showinfo = saved
        return seen

    def test_a_preview_waits_for_a_live_run(self):
        class RunningJob:
            argv = ["py"]
            display_cmd = "py -3 mwdialog_check.py --full"
            rc = None

            def finished(self):
                return False

            def pending_prompt(self):
                return None

            def text(self):
                return ""

            def stop(self):
                pass

        seen = self.drive(lambda script, args, interactive: RunningJob())
        self.assertEqual((seen["info"], seen["jobs"]), (1, 1))
        self.assertEqual(seen["interactive"], [True])

    def test_a_failed_launch_frees_the_slot(self):
        class FakeJob:
            argv = ["py"]
            display_cmd = "py -3 mwdialog_check.py --dry-run"
            rc = None

            def finished(self):
                return False

            def pending_prompt(self):
                return None

            def text(self):
                return ""

            def stop(self):
                pass

        calls = {"n": 0}

        def fail_first(script, args, interactive):
            calls["n"] += 1
            if calls["n"] == 1:
                raise OSError("cannot launch")
            return FakeJob()

        seen = self.drive(fail_first)
        self.assertEqual((seen["info"], seen["jobs"]), (0, 2))
        self.assertEqual(seen["interactive"], [True, False])


class GuiErrorReport(unittest.TestCase):
    """Under pythonw or windowed EXE a failed callback writes its trace to a log and names it in a dialog."""

    def test_a_callback_failure_is_logged_and_shown(self):
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "reports", "gui-errors.log")
            shown = []
            with mock.patch.object(G, "error_log_path", return_value=log), \
                    mock.patch("tkinter.messagebox.showerror", side_effect=lambda t, m: shown.append(m)):
                try:
                    raise ValueError("button broke")
                except ValueError:
                    self.assertEqual(G.report_gui_error(*sys.exc_info()), log)
            with open(log, encoding="utf-8") as f:
                text = f.read()
            self.assertIn("ValueError: button broke", text)
            self.assertIn("Traceback", text)
            self.assertTrue(shown and "button broke" in shown[0] and log in shown[0])

    def test_the_handler_is_installed_on_the_root(self):
        src = inspect.getsource(G.gui)
        self.assertIn("root.report_callback_exception = report_gui_error", src)



class AuditRegressions(unittest.TestCase):
    """Regression tests for GUI-01 through GUI-08 audit findings."""

    def joined(self, *a, **kw):
        head, lines, level = RS.summarize(*a, **kw)
        return head + "\n" + "\n".join(lines), level

    # ---- GUI-01 + GUI-04: [[GUI_RESULT]] JSON protocol + conservative fallbacks ----
    def test_gui_result_all_six_statuses(self):
        # 1. blocked (run_lock)
        raw = '[[GUI_RESULT]] {"tool": "vortex_tidy", "status": "blocked", "reason": "run_lock"}\n'
        text, level = self.joined("vortex_tidy", True, 1, raw)
        self.assertEqual(level, "problem")
        self.assertIn("already in progress", text)
        self.assertNotIn("Nothing to tidy", text)
        self.assertNotIn("Deploy in Vortex", text)

        # 2. cancelled
        raw = '[[GUI_RESULT]] {"tool": "vortex_tidy", "status": "cancelled", "changes_applied": false}\n'
        text, level = self.joined("vortex_tidy", False, 1, raw)
        self.assertEqual(level, "problem")
        self.assertIn("Stopped before finishing", text)
        self.assertNotIn("Deploy in Vortex", text)

        # 3. incomplete (interrupted_recovery)
        raw = '[[GUI_RESULT]] {"tool": "vortex_tidy", "status": "incomplete", "reason": "interrupted_recovery", "deployment_required": false}\n'
        text, level = self.joined("vortex_tidy", False, 1, raw)
        self.assertEqual(level, "problem")
        self.assertIn("Preview Vortex changes", text)
        self.assertNotIn("Deploy in Vortex", text)

        # 4. failed
        raw = '[[GUI_RESULT]] {"tool": "mwdialog_check", "status": "failed", "message": "Master plugin is missing."}\n'
        text, level = self.joined("mwdialog_check", False, 2, raw)
        self.assertEqual(level, "problem")
        self.assertIn("Master plugin is missing.", text)
        self.assertNotIn("Play Morrowind", text)

        # 5. completed_with_findings
        raw = ('[[GUI_RESULT]] {"tool": "mwdialog_check", "status": "completed_with_findings", '
               '"findings": {"errors": 2, "warnings": 3, "info": 1}}\n')
        text, level = self.joined("mwdialog_check", True, 1, raw)
        self.assertEqual(level, "attention")
        self.assertIn("2 errors, 3 warnings found", text)
        self.assertIn("Apply recommended repairs...", text)

        # 6. completed_ok (with deployment_required=true and false)
        raw_dep = '[[GUI_RESULT]] {"tool": "vortex_tidy", "status": "completed_ok", "changes_applied": true, "deployment_required": true}\n'
        text, level = self.joined("vortex_tidy", False, 0, raw_dep)
        self.assertEqual(level, "ok")
        self.assertIn("Deploy in Vortex", text)

        raw_nodep = '[[GUI_RESULT]] {"tool": "vortex_tidy", "status": "completed_ok", "changes_applied": false, "deployment_required": false}\n'
        text, level = self.joined("vortex_tidy", False, 0, raw_nodep)
        self.assertEqual(level, "ok")
        self.assertNotIn("Deploy in Vortex", text)

    def test_gui_result_last_valid_wins_and_malformed_ignored(self):
        raw = (
            '[[GUI_RESULT]] {"status": "failed"}\n'
            '[[GUI_RESULT]] {"status": "completed_ok", "deployment_required": true}\n'
            '[[GUI_RESULT]] {not valid json\n'
            '[[GUI_RESULT]] {"status": "bogus_status"}\n'
        )
        rec = RS.parse_gui_result(raw)
        self.assertIsNotNone(rec)
        self.assertEqual(rec["status"], "completed_ok")
        self.assertTrue(rec["deployment_required"])
        self.assertEqual(RS.strip_gui_result_lines(raw).strip(), "")

    def test_fallback_lock_refusal_preview_and_apply(self):
        lock_msg = ("Another Morrowind tool or MWManager is still working on this "
                    "game. Let it finish, then run this again.\n")
        for preview in (True, False):
            text, level = self.joined("vortex_tidy", preview, 1, lock_msg)
            self.assertEqual(level, "problem")
            self.assertIn("already in progress", text)
            self.assertNotIn("Nothing to tidy", text)
            self.assertNotIn("Deploy in Vortex", text)

    def test_fallback_interrupted_recovery(self):
        recovery_msg = "Nothing else was done this run: run vortex_tidy again to plan, review, then --apply.\n"
        text, level = self.joined("vortex_tidy", False, 1, recovery_msg)
        self.assertEqual(level, "problem")
        self.assertIn("Preview Vortex changes", text)
        self.assertNotIn("Deploy in Vortex", text)

    def test_fallback_uncertain_outcomes_never_claim_success(self):
        # Empty tidy preview without summary must not say "Nothing to tidy."
        text, level = self.joined("vortex_tidy", True, 0, "")
        self.assertNotIn("Nothing to tidy", text)
        # Confirmed empty tidy plan DOES say "Nothing to tidy."
        text, level = self.joined("vortex_tidy", True, 0, "\nNothing to fix.\n")
        self.assertIn("Nothing to tidy", text)
        # rc=1 without scan counts on mwdialog_check is failed, not completed
        text, level = self.joined("mwdialog_check", True, 1, "Something went wrong.\n")
        self.assertEqual(level, "problem")
        self.assertNotIn("Nothing needs fixing", text)
        # rc=1 WITH scan counts on mwdialog_check IS completed_with_findings (not fatal)
        text, level = self.joined("mwdialog_check", True, 1, "Found 3 ERROR, 0 WARN, 0 INFO.\n")
        self.assertEqual(level, "attention")
        self.assertIn("3 errors, 0 warnings found", text)

    def test_job_captures_gui_result_and_strips_from_details(self):
        with tempfile.TemporaryDirectory() as d:
            script = os.path.join(d, "res_tool.py")
            with open(script, "w", encoding="utf-8") as fh:
                fh.write(
                    "import json\n"
                    "print('Working on mods...')\n"
                    "print('[[GUI_RESULT]] ' + json.dumps({'tool': 'vortex_tidy', 'status': 'completed_ok', "
                    "'changes_applied': True, 'deployment_required': True}))\n"
                )
            old = G.TOOLS
            G.TOOLS = d
            try:
                job = G.Job("res_tool.py", [])
            finally:
                G.TOOLS = old
            for _ in range(100):
                if job.finished():
                    break
                time.sleep(0.05)
            job.close()
        self.assertTrue(job.finished())
        self.assertIsNotNone(job.gui_result())
        self.assertEqual(job.gui_result()["status"], "completed_ok")
        self.assertTrue(job.gui_result()["deployment_required"])
        self.assertNotIn("[[GUI_RESULT]]", job.text())
        self.assertIn("Working on mods...", job.text())

    # ---- GUI-02: Stop confirmation & WM_DELETE_WINDOW policy ----
    def test_confirm_stop_job_policy(self):
        class StubJob:
            def __init__(self):
                self.stopped = False

            def finished(self):
                return False

            def stop(self):
                self.stopped = True

        asks = []

        def fake_ask(title, msg, **kw):
            asks.append((title, kw))
            return False

        # Read-only preview stops immediately without asking
        prev_job = StubJob()
        self.assertTrue(G.confirm_stop_job(prev_job, True, fake_ask))
        self.assertTrue(prev_job.stopped)
        self.assertEqual(asks, [])

        # Live/mutating job warns and respects "No"
        live_job = StubJob()
        self.assertFalse(G.confirm_stop_job(live_job, False, fake_ask))
        self.assertFalse(live_job.stopped)
        self.assertEqual(len(asks), 1)
        self.assertEqual(asks[0][1].get("icon"), "warning")

        # Live/mutating job stops when user confirms "Yes"
        self.assertTrue(G.confirm_stop_job(live_job, False, lambda *a, **k: True))
        self.assertTrue(live_job.stopped)

    def test_cancelled_run_always_summarizes_as_cancelled(self):
        # Even if rc=0 and text looks clean, cancelled=True never claims normal completion
        text, level = self.joined(
            "vortex_tidy", False, 0,
            "\nvortex_tidy summary (done):\n  Files moved: 3\n",
            cancelled=True,
        )
        self.assertEqual(level, "problem")
        self.assertIn("Stopped before finishing", text)
        self.assertNotIn("Deploy in Vortex", text)

        text_p, level_p = self.joined(
            "vortex_tidy", True, 0, "\nNothing to fix.\n", cancelled=True,
        )
        self.assertEqual(level_p, "attention")
        self.assertIn("Stopped before finishing", text_p)
        self.assertNotIn("Nothing to tidy", text_p)

    def test_wm_delete_window_policy(self):
        try:
            import tkinter as tk
            from tkinter import messagebox
            tk.Tk().destroy()
        except Exception as e:
            self.skipTest(str(e))

        class RunningJob:
            argv = ["py"]
            args = ["--full"]
            display_cmd = "py -3 mwdialog_check.py --full"
            rc = None
            cancelled = False

            def __init__(self):
                self.stopped = False

            def finished(self):
                return False

            def pending_prompt(self):
                return None

            def drain_display(self):
                return ""

            def text(self):
                return ""

            def stop(self):
                self.stopped = True
                self.cancelled = True

        created = []
        ask_results = iter([False, True])
        destroyed = {"after_no": None, "after_yes": None}

        def fake_loop(root, n=0):
            def walk(w):
                for c in w.winfo_children():
                    yield c
                    yield from walk(c)
            btn = next(c for c in walk(root) if "text" in c.keys()
                       and str(c.cget("text")) == "Apply recommended repairs...")
            btn.invoke()
            close_cmd = root.protocol("WM_DELETE_WINDOW")
            self.assertTrue(close_cmd)
            def still_open():
                try:
                    return bool(root.winfo_exists())
                except tk.TclError:
                    return False
            # First close attempt: user says No -> window stays open, job not stopped
            root.tk.call(close_cmd)
            destroyed["after_no"] = still_open()
            # Second close attempt: user says Yes -> job stopped, window destroyed
            root.tk.call(close_cmd)
            destroyed["after_yes"] = still_open()

        saved = (tk.Tk.mainloop, G.Job, G.ask_live_confirm, messagebox.askyesno)
        tk.Tk.mainloop = fake_loop
        G.Job = lambda s, a, interactive=False, cwd=None, **_kw: (created.append(RunningJob()) or created[-1])
        G.ask_live_confirm = lambda *a, **k: True
        messagebox.askyesno = lambda *a, **k: next(ask_results)
        try:
            G.gui()
        finally:
            tk.Tk.mainloop, G.Job, G.ask_live_confirm, messagebox.askyesno = saved

        self.assertEqual(len(created), 1)
        self.assertTrue(destroyed["after_no"])
        self.assertFalse(destroyed["after_yes"])
        self.assertTrue(created[0].stopped)

    # ---- GUI-03: saves_state() tri-state & fail-safe default ----
    def test_saves_state_tristate_and_failsafe_default(self):
        with tempfile.TemporaryDirectory() as d:
            # Missing Saves/ -> unknown
            self.assertEqual(G.saves_state(d), "unknown")
            self.assertEqual(G.default_saves_choice("unknown"), "update")

            # Empty Saves/ WITHOUT Morrowind.exe/Morrowind.ini -> still unknown (unverified game dir)
            os.makedirs(os.path.join(d, "Saves"))
            self.assertEqual(G.saves_state(d), "unknown")

            # Empty Saves/ WITH Morrowind.exe -> confirmed_empty -> omits --preserve-saves
            open(os.path.join(d, "Morrowind.exe"), "wb").close()
            self.assertEqual(G.saves_state(d), "confirmed_empty")
            self.assertEqual(G.default_saves_choice("confirmed_empty"), "")

            # Saves/ with an .ess file -> found -> update saves after fixing (recommended)
            open(os.path.join(d, "Saves", "save01.ess"), "wb").close()
            self.assertEqual(G.saves_state(d), "found")
            self.assertEqual(G.default_saves_choice("found"), "update")

        # Missing folder or OSError -> unknown
        self.assertEqual(G.saves_state(os.path.join(tempfile.gettempdir(), "no_such_mw_dir_xyz")), "unknown")
        with mock.patch("os.listdir", side_effect=OSError("permission denied")), \
                mock.patch("os.path.isdir", return_value=True):
            self.assertEqual(G.saves_state("dummy"), "unknown")

    def test_unknown_saves_shows_explanation_in_window(self):
        try:
            import tkinter as tk
            tk.Tk().destroy()
        except Exception as e:
            self.skipTest(str(e))
        old = tk.Tk.mainloop
        seen = {}

        def fake(self, n=0):
            def walk(w):
                for c in w.winfo_children():
                    yield c
                    yield from walk(c)
            seen["text"] = [str(c.cget("text")) for c in walk(self) if "text" in c.keys()]
            self.destroy()

        tk.Tk.mainloop = fake
        try:
            with mock.patch.object(G, "saves_state", return_value="unknown"), \
                    mock.patch.object(G, "active_game_dir", return_value=FAKE_MW):
                G.gui()
        finally:
            tk.Tk.mainloop = old
        self.assertIn(G.UNKNOWN_SAVES_NOTE, seen["text"])
        self.assertEqual(G.UNKNOWN_SAVES_NOTE, G.SAVES_NOTES["unknown"])

    # ---- GUI-05: Incremental output parsing & append-only delta draining ----
    def test_incremental_output_stream_deltas_and_split_markers(self):
        stream = PB.IncrementalOutputStream()
        stream.feed("Line 1\nstep 2/10\rstep 3/10")
        self.assertEqual(stream.progress, (3, 10))
        self.assertEqual(stream.drain_display(), "Line 1\n")
        self.assertEqual(stream.drain_display(), "")             # nothing new since last drain

        # Marker split across two chunks
        stream.feed("\n[[GUI_PROM")
        self.assertIsNone(stream.pending_prompt(0.0))
        stream.feed("PT]] Apply 3 moves? [y/N] ")
        p = stream.pending_prompt(0.0)
        self.assertIsNotNone(p)
        self.assertEqual(p["kind"], "marker")
        self.assertEqual(p["question"], "Apply 3 moves? [y/N]")
        self.assertEqual(p["choices"], [("Yes", "y"), ("No", "n")])

        stream.record_answer("y")
        self.assertIsNone(stream.pending_prompt(1.0))
        delta = stream.drain_display()
        self.assertIn("Apply 3 moves? [y/N] y\n", delta)
        self.assertNotIn("[[GUI_PROMPT]]", delta)

        # [[GUI_RESULT]] split across chunks is captured and excluded from display deltas
        stream.feed('[[GUI_RESULT]] {"status": "comp')
        stream.feed('leted_ok", "deployment_required": true}\n')
        self.assertEqual(stream.drain_display(), "")
        self.assertIsNotNone(stream.gui_result)
        self.assertEqual(stream.gui_result["status"], "completed_ok")
        stream.finish()
        self.assertNotIn("[[GUI_RESULT]]", stream.full_text())

    # ---- GUI-06: Fail-closed preview classification + exhaustive switch coverage ----
    def test_is_preview_fails_closed_on_unknown_tool_or_flag(self):
        self.assertFalse(G.is_preview("unknown_tool", []))
        self.assertFalse(G.is_preview("vortex_tidy", ["--never-seen-flag"]))
        self.assertFalse(G.is_preview("mwdialog_check", ["--dry-run", "--never-seen-flag"]))
        self.assertFalse(G.is_preview("mwdialog_luafix", ["--never-seen-flag"]))

    def test_every_exposed_switch_is_classified(self):
        valid = {"read_only", "mutating_with_dry_run", "mutating"}
        for name, _script, parser, _inc, _start in G.tools():
            self.assertIn(name, G.TOOL_FLAGS, f"Missing TOOL_FLAGS entry for {name}")
            exposed = {f["flag"] or f["dest"] for _t, rows in G.fields(parser) for f in rows}
            classified = set(G.TOOL_FLAGS[name])
            missing = exposed - classified
            self.assertEqual(missing, set(), f"Unclassified switches on {name}: {sorted(missing)}")
            for flag, mode in G.TOOL_FLAGS[name].items():
                self.assertIn(mode, valid, f"Invalid classification for {name} {flag}: {mode}")

    # ---- GUI-07: Deterministic stream closure on exit, stop, and broken pipe ----
    def test_job_closes_streams_on_exit_stop_and_broken_pipe(self):
        with tempfile.TemporaryDirectory() as d:
            fast = os.path.join(d, "fast.py")
            with open(fast, "w", encoding="utf-8") as fh:
                fh.write("print('done')\n")
            wait = os.path.join(d, "wait.py")
            with open(wait, "w", encoding="utf-8") as fh:
                fh.write("import sys\nsys.stdout.write('[[GUI_PROMPT]] Wait? [y/N] ')\nsys.stdout.flush()\nsys.stdin.readline()\n")
            old = G.TOOLS
            G.TOOLS = d
            try:
                j1 = G.Job("fast.py", [], interactive=True)
                for _ in range(100):
                    if j1.finished():
                        break
                    time.sleep(0.05)
                # Broken pipe write after exit must not raise and keeps stdin closed
                j1.send("y")
                j1.close()
                self.assertTrue(j1.proc.stdout.closed)
                self.assertTrue(j1.proc.stdin.closed)

                j2 = G.Job("wait.py", [], interactive=True)
                for _ in range(100):
                    if j2.pending_prompt() is not None:
                        break
                    time.sleep(0.05)
                j2.stop()
                self.assertTrue(j2.cancelled)
                self.assertTrue(j2.proc.stdout.closed)
                self.assertTrue(j2.proc.stdin.closed)
            finally:
                G.TOOLS = old

    # ---- GUI-08: Bat comments updated & action-aware summaries ----
    def test_bat_comments_reflect_inline_execution(self):
        bat_path = os.path.join(GUI, "Conflict Tools GUI.bat")
        with open(bat_path, encoding="utf-8") as fh:
            bat = fh.read()
        self.assertNotIn("Run in a console", bat)
        self.assertNotIn("its own console window", bat)
        self.assertIn("inside the GUI window", bat)

    def test_action_aware_summaries_for_play_undo_and_report(self):
        # Play Morrowind never recommends Play Morrowind or claims Nothing needs fixing
        text, level = self.joined("mwdialog_check", False, 0, "", args=["--play"])
        self.assertEqual(level, "ok")
        self.assertNotIn("Play Morrowind", text)
        self.assertNotIn("Nothing needs fixing", text)

        # Undo all fixes never recommends Play Morrowind or claims Nothing needs fixing
        text, level = self.joined("mwdialog_check", False, 0, "", args=["--undo-all"])
        self.assertEqual(level, "ok")
        self.assertNotIn("Play Morrowind", text)
        self.assertNotIn("Nothing needs fixing", text)

        # Undo tidy recommends Deploy only when restored/deployment_required
        text, level = self.joined("vortex_tidy", False, 0, "Restored 4 files.\n", args=["--undo"])
        self.assertEqual(level, "ok")
        self.assertIn("Deploy in Vortex", text)
        self.assertNotIn("Nothing to tidy", text)

        # Bug report gives report next step, never Nothing to tidy or Nothing needs fixing
        text, level = self.joined("vortex_tidy", True, 0, "", args=["--pack-report"])
        self.assertEqual(level, "ok")
        self.assertIn("reports folder", text)
        self.assertNotIn("Nothing to tidy", text)
        self.assertNotIn("Nothing needs fixing", text)


class UpdateSavesPrompt(unittest.TestCase):
    OK = {"status": "completed_ok", "changes_applied": True}

    def ask(self, args, tool="mwdialog_check", rc=0, saves="found", **kw):
        return G.should_prompt_update_saves(tool, args, rc, saves, **kw)

    def test_save_affecting_runs_without_preserve_saves_prompt(self):
        for flag in ("--full", "--fix", "--auto-merge", "--sort", "--clean", "--merge", "Out.esp", "--unmerge",
                     "--redundant", "--redundant-auto", "--redundant-undo", "--remove-unused-masters",
                     "--disable-mismatched", "--reenable", "--restore", "a.esp", "--restore-all", "--restore-dates",
                     "--undo-all", "--scriptfix", "--scriptfix-undo", "--multipatch", "--add-all-esp",
                     "--cross-cell-moves", "--all", "--longpaths-undo"):
            args = [flag] if flag.startswith("--") else ["--merge", "Out.esp", "in.esp"]
            if flag == "a.esp":
                args = ["--restore", "a.esp"]
            self.assertTrue(self.ask(args, gui_result=self.OK), args)
            self.assertTrue(self.ask(args, rc=0, summary_level="ok"), args)
            self.assertTrue(self.ask(args, rc=1, summary_level="attention"), args)

    def test_preserve_saves_never_prompts(self):
        for keep in (["--preserve-saves"], ["--preserve-saves=strict"], ["--preserve-saves=basic"],
                     ["--preserve-saves", "strict"], ["--preserve"]):
            for run in ("--full", "--fix", "--sort"):
                self.assertFalse(self.ask([run] + keep, gui_result=self.OK), [run] + keep)
                self.assertFalse(self.ask([run] + keep, summary_level="ok"), [run] + keep)

    def test_preview_dry_run_and_read_only_never_prompt(self):
        self.assertFalse(self.ask(["--full"], preview=True, gui_result=self.OK))
        self.assertFalse(self.ask(["--full", "--dry-run"], gui_result=self.OK))
        self.assertFalse(self.ask(["--fix", "--dry-run"], summary_level="ok"))
        for args in ([], ["--asset-check"], ["--merge-plan"], ["--cell-conflicts"], ["--bug-reports"],
                     ["--clean-up"], ["--clean-up-undo"]):
            self.assertFalse(self.ask(args, gui_result=self.OK), args)

    def test_cancelled_and_unfinished_results_never_prompt(self):
        self.assertFalse(self.ask(["--full"], cancelled=True, gui_result=self.OK))
        for status in ("blocked", "cancelled", "incomplete", "failed"):
            self.assertFalse(self.ask(["--full"], gui_result={"status": status, "changes_applied": True}), status)
        self.assertFalse(self.ask(["--full"], gui_result={"status": "completed_ok", "changes_applied": False}))
        self.assertFalse(self.ask(["--full"], gui_result={"status": "completed_with_findings"}))
        self.assertTrue(self.ask(["--full"], gui_result={"status": "completed_with_findings", "changes_applied": True}))

    def test_fallback_without_result_record(self):
        for level in ("problem", "blocked", "cancelled", "incomplete"):
            self.assertFalse(self.ask(["--full"], rc=0, summary_level=level), level)
        for rc in (2, 3, 6, None):
            self.assertFalse(self.ask(["--full"], rc=rc, summary_level="ok"), rc)
        head, lines, level = RS.summarize("mwdialog_check", False, 2,
                                          "Another Morrowind tool or MWManager is still working on this game.",
                                          args=["--full"])
        self.assertFalse(self.ask(["--full"], rc=2, summary_level=level))

    def test_save_tools_and_play_never_prompt(self):
        for args in (["--update-saves"], ["--update-saves", "all"], ["--unscrew-saves"], ["--update-saves-undo"],
                     ["--play"], ["--play-anyway"], ["--play-force"], ["--rebaseline-hashes"],
                     ["--sort", "--play"], ["--full", "--play"]):
            self.assertFalse(self.ask(args, gui_result=self.OK), args)

    def test_other_tools_never_prompt(self):
        self.assertFalse(self.ask(["--apply"], tool="vortex_tidy", gui_result=self.OK))
        self.assertFalse(self.ask(["--fix"], tool="mwdialog_luafix", gui_result=self.OK))

    def test_saves_state(self):
        self.assertFalse(self.ask(["--full"], saves="confirmed_empty", gui_result=self.OK))
        self.assertTrue(self.ask(["--full"], saves="found", gui_result=self.OK))
        self.assertTrue(self.ask(["--full"], saves="unknown", gui_result=self.OK))

    def test_update_saves_args_keep_the_target_location(self):
        orig = ["D:\\Games\\MW\\Data Files", "--full", "--ini", "D:\\Games\\MW\\Morrowind.ini", "--plugins",
                "a.esp", "b.esp", "--encoding", "cp1251", "--vortex-dir", "D:\\Vortex", "--yes"]
        got = G.update_saves_args(orig)
        self.assertEqual(got, ["D:\\Games\\MW\\Data Files", "--ini", "D:\\Games\\MW\\Morrowind.ini", "--plugins",
                               "a.esp", "b.esp", "--encoding", "cp1251", "--vortex-dir", "D:\\Vortex",
                               "--update-saves"])
        self.assertEqual(G.update_saves_args(["--sort"]), ["--update-saves"])
        self.assertEqual(G.update_saves_args(["--ini=x.ini", "--fix", "--preserve-saves", "strict"]),
                         ["--ini=x.ini", "--update-saves"])
        # values of other options are never mistaken for the Data Files folder
        self.assertEqual(G.update_saves_args(["--restore", "a.esp", "--only", "b.esp"]), ["--update-saves"])
        # --merge takes every following name, so a folder after its inputs is a merge input, not the Data Files
        self.assertEqual(G.update_saves_args(["--merge", "Out.esp", "In.esp", "Data Files"]), ["--update-saves"])
        self.assertEqual(G.update_saves_args(["Data Files", "--merge", "Out.esp", "In.esp"]), ["Data Files", "--update-saves"])

    def test_update_saves_args_parse_with_the_real_parser(self):
        for orig in (["--full"], ["D:\\Games\\MW\\Data Files", "--fix", "--ini", "m.ini", "--plugins", "a.esp"],
                     ["--sort", "--encoding", "cp1251", "--staging", "D:\\Vortex"], ["--auto-merge", "--yes"]):
            built = G.update_saves_args(orig)
            ns = C.parse_check_argv(built, C.check_parser())
            self.assertEqual(ns.update_saves, "15", built)
            self.assertFalse(ns.full or ns.fix or ns.sort or ns.auto_merge, built)
            self.assertFalse(ns.dry_run, built)
        ns = C.parse_check_argv(G.update_saves_args(["Some Dir", "--fix", "--plugins", "a.esp", "b.esp"]),
                                C.check_parser())
        self.assertEqual(ns.data_dir, "Some Dir")
        self.assertEqual(ns.plugins, ["a.esp", "b.esp"])


def walk_widgets(w):
    for c in w.winfo_children():
        yield c
        yield from walk_widgets(c)


def widgets_with_text(root, text):
    return [c for c in walk_widgets(root) if "text" in c.keys() and str(c.cget("text")) == text]


class UsabilityAudit(unittest.TestCase):
    """Regression tests for the usability audit USE-01..05, USE-07/08, USE-10 and USE-12."""

    def setUp(self):
        self.saved_dir = G.CHOSEN_GAME_DIR
        self._state_tmp = tempfile.TemporaryDirectory()
        self._prev_state_env = os.environ.get(G.STATE_DIR_ENV)
        os.environ[G.STATE_DIR_ENV] = self._state_tmp.name
        G.set_game_dir(FAKE_MW)

    def tearDown(self):
        G.set_game_dir(self.saved_dir)
        if self._prev_state_env is None:
            os.environ.pop(G.STATE_DIR_ENV, None)
        else:
            os.environ[G.STATE_DIR_ENV] = self._prev_state_env
        self._state_tmp.cleanup()

    def display(self):
        try:
            import tkinter as tk
            tk.Tk().destroy()
        except Exception as e:
            self.skipTest(str(e))

    def build(self, during, geometry=None):
        """Build the window hidden, run during(root) instead of mainloop, and return its result."""
        import tkinter as tk
        out = {}
        errors = []

        def fake(root, n=0):
            root.report_callback_exception = lambda *a: errors.append(a[1])
            if geometry:
                root.geometry(geometry)
            root.attributes("-alpha", 0.0)
            root.deiconify()       # mapped for geometry checks, invisible on the desktop
            root.update()
            try:
                out["value"] = during(root)
            finally:
                root.withdraw()
                root.destroy()

        old = tk.Tk.mainloop
        tk.Tk.mainloop = fake
        try:
            G.gui()
        finally:
            tk.Tk.mainloop = old
        out["errors"] = errors
        return out

    # ---- USE-01 ----
    def test_validate_game_dir(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(G.validate_game_dir(d))                       # empty folder
            make_mw(os.path.join(d, "tools"), ini=False, data=False)
            self.assertFalse(G.validate_game_dir(os.path.join(d, "tools")))
            self.assertFalse(G.validate_game_dir(make_mw(os.path.join(d, "ini_only"), data=False)))
            self.assertFalse(G.validate_game_dir(make_mw(os.path.join(d, "data_only"), ini=False)))
            self.assertTrue(G.validate_game_dir(make_mw(os.path.join(d, "ini"))))
            self.assertFalse(G.validate_game_dir(make_mw(os.path.join(d, "exe"), ini=False, exe=True)))   # Freebuff H1: Morrowind.exe alone is not enough
            self.assertFalse(G.validate_game_dir(os.path.join(d, "ini", "Data Files")))
            self.assertEqual(G.chosen_game_dir(os.path.join(d, "ini", "Data Files")), os.path.join(d, "ini"))
            self.assertFalse(G.validate_game_dir(None))
            self.assertFalse(G.validate_game_dir(os.path.join(d, "missing")))
        self.assertFalse(G.validate_game_dir(G.TOOLS) and not os.path.isdir(os.path.join(G.TOOLS, "Data Files")))

    def test_active_game_dir_and_run_cwd_follow_the_choice(self):
        with tempfile.TemporaryDirectory() as d:
            other = make_mw(os.path.join(d, "Other MW"))
            G.set_game_dir(other)
            self.assertEqual(G.active_game_dir(), other)
            self.assertEqual(G.run_cwd(), other)
            bad = os.path.join(d, "not mw")
            os.makedirs(bad)
            G.set_game_dir(bad)
            self.assertIsNone(G.active_game_dir())
            self.assertEqual(G.run_cwd(), G.game_dir())
        self.assertIn(other, G.game_folder_text(other))
        self.assertEqual(G.game_folder_text(None), G.NO_GAME_TEXT)

    def test_job_runs_in_the_verified_folder(self):
        with tempfile.TemporaryDirectory() as d:
            other = make_mw(os.path.join(d, "Other MW"))
            G.set_game_dir(other)
            script = os.path.join(d, "cwd_tool.py")
            with open(script, "w", encoding="utf-8") as fh:
                fh.write("import os\nprint(os.getcwd())\n")
            old = G.TOOLS
            G.TOOLS = d
            try:
                job = G.Job("cwd_tool.py", [])
                for _ in range(200):
                    if job.finished():
                        break
                    time.sleep(0.05)
                job.close()
            finally:
                G.TOOLS = old
            self.assertEqual(os.path.normcase(os.path.realpath(job.text().strip())),
                             os.path.normcase(os.path.realpath(other)))

    def test_header_buttons_and_disabled_actions_without_a_verified_folder(self):
        self.display()
        G.set_game_dir(None)
        with mock.patch.object(G, "game_dir", return_value=os.path.join(tempfile.gettempdir(), "no_mw_here_ctg7")):
            def check(root):
                texts = [str(c.cget("text")) for c in walk_widgets(root) if "text" in c.keys()]
                states = {p[2]: str(widgets_with_text(root, p[2])[0].cget("state")) for p in G.PRESETS}
                return texts, states
            out = self.build(check)
        texts, states = out["value"]
        self.assertIn(G.NO_GAME_TEXT, texts)
        self.assertIn("Find Morrowind", texts)
        self.assertNotIn("Change folder", texts)
        for label, st in states.items():
            if label == "Create a support report":             # usable even when folder detection fails
                self.assertEqual(st, "normal", label)
                continue
            self.assertEqual(st, "disabled", label)
        self.assertIn("Open reports folder", texts)
        self.assertEqual(out["errors"], [])

    def test_switching_folder_refreshes_saves_and_clears_results(self):
        self.display()
        from tkinter import filedialog, messagebox
        with tempfile.TemporaryDirectory() as d:
            empty = make_mw(os.path.join(d, "Fresh MW"))
            os.makedirs(os.path.join(empty, "Saves"))

            def check(root):
                info = {}
                info["before_btn"] = bool(widgets_with_text(root, "Change folder"))
                info["before_folder"] = any(FAKE_MW in str(c.cget("text")) for c in walk_widgets(root)
                                            if "text" in c.keys())
                with mock.patch.object(filedialog, "askdirectory", return_value=os.path.join(d, "nope")), \
                        mock.patch.object(messagebox, "showwarning") as warn:
                    os.makedirs(os.path.join(d, "nope"))
                    widgets_with_text(root, "Change folder")[0].invoke()
                    info["warned"] = warn.called
                info["after_bad"] = G.active_game_dir()
                with mock.patch.object(filedialog, "askdirectory", return_value=empty):
                    widgets_with_text(root, "Change folder")[0].invoke()
                root.update()
                info["after"] = G.active_game_dir()
                info["header"] = any(empty in str(c.cget("text")) for c in walk_widgets(root) if "text" in c.keys())
                info["note"] = G.SAVES_NOTES["confirmed_empty"] in [str(c.cget("text")) for c in walk_widgets(root)
                                                                     if "text" in c.keys()]
                radios = [c for c in walk_widgets(root) if c.winfo_class() == "TRadiobutton"
                          and str(c.cget("text")) == "No, I'm starting a new game"]
                info["new_game_selected"] = bool(radios) and str(radios[0].cget("text")) != "" and \
                    root.tk.globalgetvar(radios[0].cget("variable")) == ""
                return info

            out = self.build(check)
        info = out["value"]
        self.assertTrue(info["before_btn"])
        self.assertTrue(info["before_folder"])
        self.assertTrue(info["warned"])
        self.assertEqual(info["after_bad"], FAKE_MW)
        self.assertEqual(info["after"], empty)
        self.assertTrue(info["header"])
        self.assertTrue(info["note"])
        self.assertTrue(info["new_game_selected"])
        self.assertEqual(out["errors"], [])

    # ---- USE-02 ----
    def test_simple_view_scrolls_and_controls_stay_visible(self):
        self.display()
        import tkinter as tk

        def check(root):
            res = {}
            res["canvas"] = any(isinstance(c, tk.Canvas) for c in walk_widgets(root))
            for geom in ("940x800", "720x560"):
                root.geometry(geom)
                root.update()
                widgets_with_text(root, "Check my game")[0].invoke()
                end = time.time() + 120
                while time.time() < end:
                    root.update()
                    time.sleep(0.05)
                    stop = widgets_with_text(root, "Stop")
                    if stop and not stop[0].winfo_ismapped():
                        break
                show = widgets_with_text(root, "Show technical details")
                if show and str(show[0].cget("text")) == "Show technical details":
                    show[0].invoke()
                root.update()
                # the result's buttons and the footer always fit; the presets (Undo and Help too) scroll
                for name in ("Hide technical details", "Open reports folder"):
                    w = widgets_with_text(root, name)[0]
                    top = w.winfo_rooty() - root.winfo_rooty()
                    res[geom, name] = w.winfo_ismapped() and top >= 0 and top + w.winfo_height() <= root.winfo_height()
                canvas = [c for c in walk_widgets(root) if c.winfo_class() == "Canvas" and c.winfo_ismapped()][0]
                res[geom, "scrolls to Undo"] = widgets_with_text(root, "Undo Vortex changes")[0].winfo_toplevel() is root \
                    and float(canvas.yview()[1]) < 1.0
                if geom == "940x800":
                    root.geometry("940x800")
            # details open before any result must not raise (results is not packed yet)
            return res

        out = self.build(check)
        self.assertTrue(out["value"]["canvas"])
        for key, ok in out["value"].items():
            if isinstance(key, tuple):
                self.assertTrue(ok, key)
        self.assertEqual(out["errors"], [])

    def test_details_toggle_before_any_result_is_safe(self):
        self.display()

        def check(root):
            widgets_with_text(root, "Show technical details")[0].invoke()
            root.update()
            widgets_with_text(root, "Hide technical details")[0].invoke() if widgets_with_text(
                root, "Hide technical details") else None
            return True

        out = self.build(check)
        self.assertEqual(out["errors"], [])

    def test_play_button_is_visible_at_default_size(self):
        self.display()

        def check(root):
            canvas = [c for c in walk_widgets(root) if c.winfo_class() == "Canvas" and c.winfo_ismapped()][0]
            play = widgets_with_text(root, "Play Morrowind")[0]
            return (play.winfo_ismapped() and play.winfo_rooty() >= canvas.winfo_rooty()
                    and play.winfo_rooty() + play.winfo_height() <= canvas.winfo_rooty() + canvas.winfo_height())

        out = self.build(check, geometry="940x800")
        self.assertTrue(out["value"])

    def test_preset_buttons_are_wide_enough_for_their_labels(self):
        self.assertGreaterEqual(G.PRESET_BUTTON_WIDTH, max(len(p[2]) for p in G.PRESETS))
        self.display()

        def check(root):
            return [(p[2], int(widgets_with_text(root, p[2])[0].cget("width"))) for p in G.PRESETS]

        for label, width in self.build(check)["value"]:
            self.assertGreaterEqual(width, len(label), label)

    # ---- USE-03 ----
    def test_save_mode_wording(self):
        self.assertEqual(G.SAVES_QUESTION, "Are you continuing an existing character?")
        self.assertEqual([c[0] for c in G.SAVES_CHOICES],
                         ["Yes, update my saves after fixing (Recommended)", "Yes, protect my saved games",
                          "No, I'm starting a new game"])
        self.assertEqual([c[1] for c in G.SAVES_CHOICES], ["update", "preserve", ""])
        self.assertEqual(set(G.SAVES_TRADEOFFS), {"update", "preserve", ""})
        self.assertEqual(G.MAX_PROTECTION_LABEL, "Maximum protection")
        self.assertEqual(set(G.SAVES_NOTES), {"found", "confirmed_empty", "unknown"})
        self.assertIn("Could not check", G.SAVES_NOTES["unknown"])
        self.assertNotIn("no saved games", G.SAVES_NOTES["unknown"].lower())

    def test_save_mode_choices_are_stacked_in_the_window(self):
        self.display()

        def check(root):
            texts = [str(c.cget("text")) for c in walk_widgets(root) if "text" in c.keys()]
            ys = [widgets_with_text(root, c[0])[0].winfo_rooty() for c in G.SAVES_CHOICES]
            return texts, ys

        out = self.build(check, geometry="940x800")
        texts, ys = out["value"]
        self.assertIn(G.SAVES_QUESTION, texts)
        for t in G.SAVES_TRADEOFFS.values():
            self.assertIn(t, texts)
        self.assertIn(G.SAVES_NOTES["found"], texts)
        self.assertNotIn("Saved games:", texts)
        self.assertLess(ys[0], ys[1])
        self.assertLess(ys[1], ys[2])

    # ---- USE-04 ----
    def test_confirmation_summary(self):
        title, body, go = G.build_confirmation_summary("Apply recommended repairs", "Cleans.", "mwdialog_check",
                                                       ["--full", "--preserve-saves"], "D:\\MW")
        self.assertIn("Apply recommended repairs", title)
        self.assertIn("Morrowind folder: D:\\MW", body)
        self.assertNotIn("--preserve-saves", body)
        self.assertIn("Protect saved games", body)
        self.assertIn("Cleans.", body)
        self.assertEqual(go, "Apply repairs")
        _t, body, go = G.build_confirmation_summary("Apply recommended repairs", "", "mwdialog_check", ["--full"])
        self.assertIn("none verified", body)
        self.assertIn("update saved games after fixing", body)
        _t, body, _g = G.build_confirmation_summary("x", "", "mwdialog_check", ["--full", "--preserve-saves=strict"])
        self.assertIn("maximum protection", body)
        self.assertNotIn("--preserve-saves", body)
        _t, body, _g = G.build_confirmation_summary("x", "", "mwdialog_check", ["--full", "--preserve-saves", "strict"])
        self.assertIn("maximum protection", body)
        _t, body, go = G.build_confirmation_summary("Apply Vortex changes", "", "vortex_tidy", ["--apply"])
        self.assertEqual(go, "Apply Vortex changes")
        self.assertNotIn("Saved games:", body)
        self.assertEqual(G.build_confirmation_summary("u", "", "vortex_tidy", ["--undo"])[2], "Undo Vortex changes")
        self.assertEqual(G.build_confirmation_summary("r", "", "mwdialog_check", ["--undo-all"])[2], "Restore files")
        self.assertEqual(G.build_confirmation_summary("s", "", "mwdialog_check", ["--update-saves"])[2], "Update saves")
        self.assertEqual(G.saves_mode_of("vortex_tidy", []), None)

    def test_confirmation_dialog_defaults_to_cancel(self):
        self.display()
        import tkinter as tk
        from tkinter import ttk
        root = tk.Tk()
        root.attributes('-alpha', 0.0); root.deiconify()   # invisible, lets the transient dialog map
        try:
            seen = {}

            def inspect_and_cancel():
                dlg = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)][0]
                btns = {str(b.cget("text")): b for b in walk_widgets(dlg) if isinstance(b, ttk.Button)}
                seen["buttons"] = sorted(btns)
                foc = dlg.tk.call("focus", "-lastfor", str(dlg))   # works while the window is not OS-foreground
                w = dlg.nametowidget(foc) if foc else None
                seen["focus"] = str(w.cget("text")) if w is not None and "text" in w.keys() else str(foc)
                btns["Cancel"].invoke()

            root.after(200, inspect_and_cancel)
            ok = G.ask_live_confirm(root, "Confirm", "Body", "Apply repairs")
            self.assertFalse(ok)
            self.assertEqual(seen["buttons"], ["Apply repairs", "Cancel"])
            self.assertEqual(seen["focus"], "Cancel")

            def press_escape():
                dlg = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)][0]
                # event_generate needs OS focus, which a hidden test window lacks: call the Escape binding itself
                binding = dlg.bind("<Escape>")
                seen["escape_bound"] = bool(binding)
                if binding:
                    dlg.tk.eval(binding.replace("%W", str(dlg)))
                if dlg.winfo_exists():
                    dlg.destroy()                       # safety net: never leave wait_window blocked

            root.after(200, press_escape)
            self.assertFalse(G.ask_live_confirm(root, "Confirm", "Body", "Apply repairs"))
            self.assertTrue(seen["escape_bound"])

            def press_apply():
                dlg = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)][0]
                [b for b in walk_widgets(dlg) if isinstance(b, ttk.Button) and str(b.cget("text")) == "Apply repairs"][0].invoke()

            root.after(200, press_apply)
            self.assertTrue(G.ask_live_confirm(root, "Confirm", "Body", "Apply repairs"))
        finally:
            root.destroy()

    # ---- USE-05 ----
    def test_failures_say_what_stopped_what_changed_and_what_next(self):
        cases = [
            ("vortex_tidy", False, 1, "Another Morrowind tool or MWManager is still working on this game.", {},
             "already"),
            ("mwdialog_check", False, 2, "boom", {}, "stopped"),
            ("mwdialog_check", True, 2, "boom", {}, "stopped"),
            ("vortex_tidy", False, 1, '[[GUI_RESULT]] {"status": "blocked", "reason": "game_running"}\n', {}, "running"),
            ("vortex_tidy", False, 1, '[[GUI_RESULT]] {"status": "failed", "reason": "missing_game_dir"}\n', {}, "folder"),
            ("mwdialog_check", False, 1, '[[GUI_RESULT]] {"status": "cancelled"}\n', {}, "Stopped"),
            ("mwdialog_check", False, 0, "", {"cancelled": True}, "Stopped"),
            ("vortex_tidy", False, 1, '[[GUI_RESULT]] {"status": "incomplete", "reason": "interrupted_recovery"}\n', {},
             "interrupted"),
        ]
        for tool, preview, rc, text, kw, word in cases:
            head, lines, level = RS.summarize(tool, preview, rc, text, **kw)
            joined = head + "\n" + "\n".join(lines)
            self.assertIn(word.lower(), joined.lower(), joined)
            self.assertTrue(any(s in joined for s in ("Nothing was changed", "Nothing else was changed",
                                                      "may have changed", "may be incomplete")), joined)
            self.assertTrue(any(ln.startswith("Next:") for ln in lines), joined)
            self.assertTrue(any("Show technical details" in ln for ln in lines), lines)
            if RS.NEXT_DETAILS in lines:
                self.assertNotIn(RS.DETAILS_HINT, lines)

    def test_changed_statement_follows_changes_applied(self):
        _h, lines, _l = RS.summarize("mwdialog_check", False, 2,
                                     '[[GUI_RESULT]] {"status": "failed", "changes_applied": false}\n')
        self.assertIn("Nothing was changed.", lines)
        _h, lines, _l = RS.summarize("mwdialog_check", False, 2,
                                     '[[GUI_RESULT]] {"status": "failed", "changes_applied": true}\n')
        self.assertTrue(any("may have changed" in ln for ln in lines))

    # ---- USE-07/08 ----
    def test_action_labels(self):
        labels = {p[0]: p[2] for p in G.PRESETS}
        self.assertEqual(labels["vortex_preview"], "Preview Vortex changes")
        self.assertEqual(labels["vortex_apply"], "Apply Vortex changes")
        self.assertEqual(labels["repair_preview"], "Preview repairs")
        self.assertEqual(labels["repair_apply"], "Apply recommended repairs...")
        self.assertEqual(labels["vortex_undo"], "Undo Vortex changes")
        self.assertEqual(labels["restore_files"], "Restore previous files...")
        self.assertEqual(labels["support_report"], "Create a support report")
        sections = {p[0]: p[1] for p in G.PRESETS}
        self.assertEqual(sections["vortex_preview"], "2. Prepare Vortex mods")
        self.assertEqual(G.VORTEX_NOTE, "Not using Vortex? Skip this section.")
        numbered = [s for s in dict.fromkeys(p[1] for p in G.PRESETS) if s[:1].isdigit()]
        self.assertEqual([s[0] for s in numbered], [str(i + 1) for i in range(len(numbered))])

    def test_dispatch_uses_stable_keys_not_labels(self):
        self.display()
        started = []

        class FakeJob:
            argv = ["py"]
            args = []
            display_cmd = "py"
            rc = 0
            cancelled = False

            def finished(self):
                return True

            def text(self):
                return ""

            def close(self):
                pass

        renamed = [tuple([p[0], p[1], "Renamed " + p[2]] + list(p[3:])) for p in G.PRESETS]

        def check(root):
            widgets_with_text(root, "Renamed Play Morrowind")[0].invoke()
            widgets_with_text(root, "Renamed Create a support report")[0].invoke()
            return list(started)

        with mock.patch.object(G, "PRESETS", renamed), \
                mock.patch.object(G, "Job", lambda s, a, interactive=False, cwd=None, **_kw: started.append(list(a)) or FakeJob()), \
                mock.patch.object(G, "ask_live_confirm", side_effect=AssertionError("Play must not ask")):
            out = self.build(check)
        self.assertEqual(out["value"], [["--play"], ["--pack-report"]])

    # ---- USE-10 ----
    def test_result_header_names_the_action(self):
        self.display()

        def check(root):
            widgets_with_text(root, "Check my game")[0].invoke()
            end = time.time() + 120
            while time.time() < end:
                root.update()
                time.sleep(0.05)
                stop = widgets_with_text(root, "Stop")
                if stop and not stop[0].winfo_ismapped():
                    break
            return [str(c.cget("text")) for c in walk_widgets(root) if c.winfo_class() == "TLabelframe"]

        out = self.build(check)
        self.assertIn("Last result: Check my game", out["value"])
        self.assertEqual(G.action_label_for("mwdialog_check", ["--dry-run"], True), "Check my game")
        self.assertEqual(G.action_label_for("vortex_tidy", ["--apply"], False), "Apply Vortex changes")
        self.assertEqual(G.action_label_for("mwdialog_check", ["--update-saves"], False), "Update saves")

    # ---- USE-12 ----
    def test_plain_tab_titles_and_common_options(self):
        self.assertEqual(GR.TITLES[GR.EASY], "Common options")
        self.assertEqual(GR.EASY, "easy")
        self.display()

        def check(root):
            return [str(c.cget("text")) for c in walk_widgets(root) if "text" in c.keys()]

        texts = self.build(check)["value"]
        for want in ("Vortex mods", "Plugin tools", "MWSE Lua", "Common options"):
            self.assertIn(want, texts)
        for raw_py in ("vortex_tidy.py", "mwdialog_check.py", "mwdialog_luafix.py"):
            self.assertNotIn(raw_py, texts)
        self.assertNotIn("Easy", texts)
        self.assertNotIn("--soundfix", " ".join(texts))


def _pid_alive(pid):
    """True while the Windows process pid is still running."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    h = k32.OpenProcess(0x1000, False, int(pid))          # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    try:
        code = wintypes.DWORD()
        if not k32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code)):
            return False
        return code.value == 259                           # STILL_ACTIVE
    finally:
        k32.CloseHandle(ctypes.c_void_p(h))


def _kill_pid(pid):
    try:
        os.kill(int(pid), 9)
    except OSError:
        pass


class AuditH3M1(unittest.TestCase):
    def _run_job(self, d, name, body, interactive, args=()):
        with open(os.path.join(d, name), "w", encoding="utf-8") as fh:
            fh.write(body)
        old = G.TOOLS
        G.TOOLS = d
        try:
            return G.Job(name, list(args), interactive=interactive)
        finally:
            G.TOOLS = old

    @staticmethod
    def _wait_finished(job, seconds=15):
        end = time.time() + seconds
        while time.time() < end and not job.finished():
            time.sleep(0.05)

    # ---- H3: GUI env signaling ----
    def test_h3_interactive_env_flag_follows_interactive(self):
        body = ("import os, sys\n"
                "print('GUI=' + os.environ.get('CONFLICT_TOOLS_GUI', ''))\n"
                "print('INTERACTIVE=' + os.environ.get('CONFLICT_TOOLS_GUI_INTERACTIVE', ''))\n")
        with tempfile.TemporaryDirectory() as d:
            for interactive, want in ((False, "0"), (True, "1")):
                job = self._run_job(d, "env_tool.py", body, interactive)
                self._wait_finished(job)
                job.close()
                lines = job.text().splitlines()
                self.assertTrue(job.finished())
                self.assertIn("GUI=1", lines)
                self.assertIn("INTERACTIVE=" + want, lines)
    def test_h3_start_job_passes_interactive_not_preview(self):
        with open(os.path.join(GUI, "conflict_tools_gui.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertIn("job = Job(script, args, interactive=not preview, cwd=cwd, saves_confirmed=saves_confirmed)", src)

    # ---- M1: stop kills the whole process tree on Windows ----
    TREE_TOOL = ("import subprocess, sys, time\n"
                 "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
                 "with open(sys.argv[1], 'w') as fh:\n"
                 "    fh.write(str(child.pid))\n"
                 "print('READY', flush=True)\n"
                 "time.sleep(120)\n")

    def _stop_tree_and_check(self, job, d, expect_job):
        pidfile = os.path.join(d, "grandchild.pid")
        grandchild = None
        try:
            end = time.time() + 20
            while time.time() < end and "READY" not in job.text():
                time.sleep(0.05)
            self.assertIn("READY", job.text())
            with open(pidfile, encoding="utf-8") as fh:
                grandchild = int(fh.read().strip())
            parent = job.proc.pid
            self.assertTrue(_pid_alive(parent))
            self.assertTrue(_pid_alive(grandchild))
            if expect_job:
                self.assertIsNotNone(job._win_job)
            else:
                self.assertIsNone(job._win_job)
            job.stop()
            end = time.time() + 10
            while time.time() < end and (_pid_alive(parent) or _pid_alive(grandchild)):
                time.sleep(0.05)
            self.assertFalse(_pid_alive(parent), "parent still running after stop")
            self.assertFalse(_pid_alive(grandchild), "grandchild orphaned after stop")
            self.assertTrue(job.cancelled)
            self.assertIsNone(job._win_job)
            self.assertTrue(job.proc.stdout.closed)
        finally:
            if job.proc.poll() is None:
                job.stop()
            if grandchild is not None and _pid_alive(grandchild):
                _kill_pid(grandchild)
            job.close()

    @unittest.skipUnless(os.name == "nt", "Windows process tree")
    def test_m1_stop_kills_child_process_tree(self):
        with tempfile.TemporaryDirectory() as d:
            job = self._run_job(d, "tree_tool.py", self.TREE_TOOL, False, [os.path.join(d, "grandchild.pid")])
            self._stop_tree_and_check(job, d, expect_job=True)

    @unittest.skipUnless(os.name == "nt", "Windows process tree")
    def test_m1_stop_falls_back_to_taskkill_without_job_object(self):
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(G, "_win_job_for", return_value=None):
                job = self._run_job(d, "tree_tool.py", self.TREE_TOOL, False, [os.path.join(d, "grandchild.pid")])
            self._stop_tree_and_check(job, d, expect_job=False)

    @unittest.skipUnless(os.name == "nt", "Windows process tree")
    def test_m1_normal_exit_closes_job_handle(self):
        with tempfile.TemporaryDirectory() as d:
            job = self._run_job(d, "fast_tool.py", "print('done')\n", False)
            self._wait_finished(job)
            job.close()
            self.assertTrue(job.finished())
            self.assertEqual(job.rc, 0)
            self.assertIsNone(job._win_job)
            self.assertIn("done", job.text())



class Audit101Usability(unittest.TestCase):
    """Regression tests for the 0.101-beta GUI usability audit CT101-USE-01..05."""

    setUp = UsabilityAudit.setUp
    tearDown = UsabilityAudit.tearDown
    display = UsabilityAudit.display
    build = UsabilityAudit.build

    @staticmethod
    def entries(root):
        """{label text: the Entry or Combobox beside it} for the Advanced tabs' text fields."""
        out = {}
        for c in walk_widgets(root):
            if c.winfo_class() != "TLabel" or "text" not in c.keys():
                continue
            text = str(c.cget("text"))
            if text in ("data_dir (folder or file)", "--ini", "--plugins", "--staging", "--vortex-dir"):
                for sib in c.master.winfo_children():
                    if sib.winfo_class() in ("TEntry", "TCombobox"):
                        out.setdefault(text, []).append(sib)
        return out

    @staticmethod
    def tab(root, title):
        radios = widgets_with_text(root, title)
        radios[0].invoke()
        root.update()

    @staticmethod
    def command_text(root):
        for c in walk_widgets(root):
            if c.winfo_class() == "TEntry" and str(c.cget("state")) == "readonly":
                return str(c.get())
        return None

    # ---- CT101-USE-01 ----
    def test_resolve_effective_target(self):
        with tempfile.TemporaryDirectory() as d:
            a = make_mw(os.path.join(d, "Install A"))
            b = make_mw(os.path.join(d, "Install B"))
            t = G.resolve_effective_target("mwdialog_check", ["--full"], a)
            self.assertEqual((t["game_dir"], t["overridden"], t["cwd"]), (a, False, a))
            t = G.resolve_effective_target("mwdialog_check", [os.path.join(b, "Data Files"), "--full"], a)
            self.assertEqual(os.path.normcase(t["game_dir"]), os.path.normcase(b))
            self.assertTrue(t["overridden"])
            self.assertEqual(os.path.normcase(t["cwd"]), os.path.normcase(b))
            t = G.resolve_effective_target("mwdialog_check", ["--full", "--ini", os.path.join(b, "Morrowind.ini")], a)
            self.assertEqual(os.path.normcase(t["game_dir"]), os.path.normcase(b))
            self.assertTrue(t["overridden"])
            t = G.resolve_effective_target("mwdialog_check", ["--full", "--ini=" + os.path.join(b, "Morrowind.ini")], a)
            self.assertEqual(os.path.normcase(t["game_dir"]), os.path.normcase(b))
            # a relative Data Files folder is read from the selected install
            t = G.resolve_effective_target("mwdialog_check", ["Data Files", "--full"], a)
            self.assertEqual(os.path.normcase(t["game_dir"]), os.path.normcase(a))
            self.assertFalse(t["overridden"])
            # the Morrowind folder itself as data_dir
            t = G.resolve_effective_target("mwdialog_check", [b, "--fix"], a)
            self.assertEqual(os.path.normcase(t["game_dir"]), os.path.normcase(b))
            # staging overrides are exposed for the Vortex tools
            t = G.resolve_effective_target("vortex_tidy", ["--apply", "--staging", "D:\\Vortex Mods"], a)
            self.assertEqual((t["game_dir"], t["staging"]), (a, "D:\\Vortex Mods"))
            t = G.resolve_effective_target("mwdialog_luafix", ["--staging=D:\\Stage"], a)
            self.assertEqual(t["staging"], "D:\\Stage")
            t = G.resolve_effective_target("mwdialog_check", ["--full", "--vortex-dir", "D:\\Stage"], a)
            self.assertEqual(t["staging"], "D:\\Stage")
            _title, body, _go = G.build_confirmation_summary("x", "", "vortex_tidy", ["--apply"], a, target=t)
            self.assertIn("Vortex staging folder: D:\\Stage", body)

    def test_two_installs_advanced_override_and_folder_switch(self):
        self.display()
        from tkinter import filedialog
        with tempfile.TemporaryDirectory() as d:
            a = make_mw(os.path.join(d, "Install A"))
            os.makedirs(os.path.join(a, "Saves"))
            b = make_mw(os.path.join(d, "Install B"))
            os.makedirs(os.path.join(b, "Saves"))
            with open(os.path.join(b, "Saves", "save.ess"), "wb") as fh:
                fh.write(b"x")
            self.assertEqual((G.saves_state(a), G.saves_state(b)), ("confirmed_empty", "found"))

            def check(root):
                info = {"confirms": [], "jobs": []}
                G.set_game_dir(a)
                widgets_with_text(root, "Advanced options")[0].invoke()
                root.update()
                self.tab(root, "Plugin tools")
                fields = self.entries(root)
                info["fields"] = sorted(fields)

                def fake_confirm(parent, title, body, label, ico=None):
                    info["confirms"].append(body)
                    return True

                class FakeJob:
                    argv = ["py"]
                    display_cmd = "py"
                    rc = 0
                    cancelled = False

                    def __init__(self, args, cwd):
                        self.args, self.cwd = list(args), cwd

                    def finished(self):
                        return True

                    def text(self):
                        return ""

                    def close(self):
                        pass

                    def gui_result(self):
                        return {"operation": "full", "status": "completed_ok", "reason": None,
                                "changes_applied": True, "deployment_required": False}

                def fake_job(script, args, interactive=False, cwd=None, **_kw):
                    info["jobs"].append((list(args), cwd))
                    return FakeJob(args, cwd)

                full = [c for c in walk_widgets(root) if c.winfo_class() == "TCheckbutton"
                        and str(c.cget("text")) == "--full"]
                info["full_boxes"] = len(full)

                with mock.patch.object(G, "ask_live_confirm", side_effect=fake_confirm), \
                        mock.patch.object(G, "Job", side_effect=fake_job), \
                        mock.patch("tkinter.messagebox.askyesno", side_effect=lambda *a, **k: info["asked"].append(a) or False), \
                        mock.patch("tkinter.messagebox.showinfo"):
                    info["asked"] = []
                    # explicit Advanced data_dir for Install B while the header shows Install A
                    fields["data_dir (folder or file)"][0].delete(0, "end")
                    fields["data_dir (folder or file)"][0].insert(0, os.path.join(b, "Data Files"))
                    if full and not full[0].instate(["selected"]):
                        full[0].invoke()
                    dry = [c for c in walk_widgets(root) if c.winfo_class() == "TCheckbutton"
                           and str(c.cget("text")) == "--dry-run"]
                    if dry and dry[0].instate(["selected"]):
                        dry[0].invoke()
                    root.update()
                    info["cmd_b"] = self.command_text(root)
                    widgets_with_text(root, "Make changes...")[0].invoke()
                    end = time.time() + 20
                    while time.time() < end and not info["asked"]:
                        root.update()
                        time.sleep(0.05)
                    info["jobs_b"] = list(info["jobs"])
                    info["asked_b"] = list(info["asked"])

                    # switch the header folder to Install B, then back: stale Advanced fields are cleared
                    fields["--ini"][0].delete(0, "end")
                    fields["--ini"][0].insert(0, os.path.join(a, "Morrowind.ini"))
                    fields["--plugins"][0].delete(0, "end")
                    fields["--plugins"][0].insert(0, "a.esp")
                    info["before_switch"] = [fields[k][0].get() for k in ("data_dir (folder or file)", "--ini", "--plugins")]
                    with mock.patch.object(filedialog, "askdirectory", return_value=b):
                        widgets_with_text(root, "Change folder")[0].invoke()
                    root.update()
                    info["after_switch"] = [fields[k][0].get() for k in ("data_dir (folder or file)", "--ini", "--plugins")]
                    info["active_after"] = G.active_game_dir()
                return info

            out = self.build(check)
        info = out["value"]
        self.assertEqual(out["errors"], [])
        self.assertIn("data_dir (folder or file)", info["fields"])
        self.assertTrue(info["confirms"], info)
        self.assertIn("Morrowind folder: " + b, info["confirms"][0])
        self.assertNotIn("Morrowind folder: " + a, info["confirms"][0])
        self.assertTrue(info["jobs_b"], info)
        self.assertEqual(os.path.normcase(info["jobs_b"][0][1]), os.path.normcase(b))
        self.assertTrue(info["asked_b"], "Update Saves Now? should evaluate Install B, which has saves")
        self.assertEqual(info["asked_b"][0][0], G.UPDATE_SAVES_TITLE)
        self.assertTrue(all(info["before_switch"]), info["before_switch"])
        self.assertEqual(info["after_switch"], ["", "", ""])
        self.assertEqual(os.path.normcase(info["active_after"]), os.path.normcase(b))

    def test_ini_override_names_install_b_in_confirmation(self):
        with tempfile.TemporaryDirectory() as d:
            a = make_mw(os.path.join(d, "Install A"))
            b = make_mw(os.path.join(d, "Install B"))
            t = G.resolve_effective_target("mwdialog_check", ["--full", "--ini", os.path.join(b, "Morrowind.ini")], a)
            _title, body, _go = G.build_confirmation_summary("x", "", "mwdialog_check", ["--full"], t["game_dir"],
                                                             target=t)
            self.assertIn("Morrowind folder: " + b, body)
            self.assertIn("Advanced option", body)

    # ---- CT101-USE-02 ----
    def test_prompt_choices_wrap_and_stay_reachable(self):
        self.display()
        long_names = ["[%d] Very Long Mod Name Number %d - Something Descriptive Edition.esp" % (i, i)
                      for i in range(1, 21)]

        def check(root):
            res = {}
            holder = {}

            class PromptJob:
                argv = ["py"]
                display_cmd = "py"
                rc = None
                cancelled = False
                asked = False

                def finished(self):
                    return self.asked

                def pending_prompt(self):
                    if self.asked:
                        return None
                    return {"question": "Which mod should win?", "context": [], "kind": "marker",
                            "choices": [(n, str(i)) for i, n in enumerate(holder["names"], 1)], "end": 1}

                def text(self):
                    return ""

                def stop(self):
                    self.asked = True

                def close(self):
                    pass

                def send(self, v):
                    pass

            for geom in ("940x800", "720x560"):
                for count in (2, 8, 20):
                    root.geometry(geom)
                    root.update()
                    holder["names"] = long_names[:count]
                    job = PromptJob()
                    with mock.patch.object(G, "Job", lambda *a, **k: job), \
                            mock.patch.object(G, "ask_live_confirm", return_value=True):
                        widgets_with_text(root, "Apply recommended repairs...").pop(0).invoke()
                    end = time.time() + 10
                    while time.time() < end and not widgets_with_text(root, long_names[0]):
                        root.update()
                        time.sleep(0.05)
                    root.update()
                    key = (geom, count)
                    btns = [widgets_with_text(root, n) for n in long_names[:count]]
                    res[key, "created"] = all(btns)
                    rows = {b[0].winfo_y() for b in btns if b}
                    res[key, "rows"] = len(rows)
                    W, H = root.winfo_width(), root.winfo_height()
                    for name in ("Send", "Stop"):
                        w = widgets_with_text(root, name)[0]
                        x, y = w.winfo_rootx() - root.winfo_rootx(), w.winfo_rooty() - root.winfo_rooty()
                        res[key, name] = (w.winfo_ismapped() and x >= 0 and y >= 0
                                          and x + w.winfo_width() <= W and y + w.winfo_height() <= H)
                    ents = [c for c in walk_widgets(root) if c.winfo_class() == "TEntry"
                            and c.master.winfo_class() == "Frame" and widgets_with_text(c.master, "Send")]
                    res[key, "entry"] = bool(ents) and ents[0].winfo_ismapped() and \
                        ents[0].winfo_rooty() + ents[0].winfo_height() - root.winfo_rooty() <= H
                    # every choice is reachable: inside the choice area, or reachable by scrolling it
                    canvas = btns[0][0].master.master
                    first, last = canvas.yview()
                    res[key, "scroll_ok"] = canvas.winfo_class() == "Canvas" and 0.0 <= first <= last <= 1.0
                    canvas.yview_moveto(1.0)
                    root.update()
                    lb = btns[-1][0]
                    res[key, "last_reachable"] = (lb.winfo_rooty() >= canvas.winfo_rooty() - 1 and
                                                 lb.winfo_rooty() + lb.winfo_height() <=
                                                 canvas.winfo_rooty() + canvas.winfo_height() + 1)
                    job.asked = True
                    job.rc = 0
                    end = time.time() + 10
                    while time.time() < end and widgets_with_text(root, long_names[0]):
                        root.update()
                        time.sleep(0.05)
            return res

        out = self.build(check)
        self.assertEqual(out["errors"], [])
        for key, ok in out["value"].items():
            if key[1] == "rows":
                if key[0][1] >= 8:
                    self.assertGreater(ok, 1, key)    # long choices wrap onto several rows
            else:
                self.assertTrue(ok, key)

    # ---- CT101-USE-03 ----
    def test_unclosed_quote_in_plugins_is_an_inline_error(self):
        self.display()

        def check(root):
            info = {}
            widgets_with_text(root, "Advanced options")[0].invoke()
            root.update()
            self.tab(root, "Plugin tools")
            plugins = self.entries(root)["--plugins"][0]
            run_btn = [c for c in walk_widgets(root) if c.winfo_class() == "TButton"
                       and str(c.cget("text")).startswith(("Preview (changes nothing)", "Make changes"))][0]
            copy_btn = widgets_with_text(root, "Copy")[0]

            def errors_shown():
                return [str(c.cget("text")) for c in walk_widgets(root)
                        if c.winfo_class() == "TLabel" and "open quote" in str(c.cget("text"))
                        and c.winfo_ismapped()]

            plugins.insert(0, '"Mod A.esp')
            root.update()
            info["error"] = errors_shown()
            info["disabled"] = (str(run_btn.cget("state")), str(copy_btn.cget("state")))
            info["editable"] = str(plugins.cget("state"))
            plugins.insert("end", '"')
            root.update()
            info["fixed_error"] = errors_shown()
            info["enabled"] = (str(run_btn.cget("state")), str(copy_btn.cget("state")))
            info["cmd"] = self.command_text(root)
            return info

        out = self.build(check)
        info = out["value"]
        self.assertEqual(out["errors"], [])
        self.assertTrue(info["error"], info)
        self.assertIn("--plugins", info["error"][0])
        self.assertEqual(info["disabled"], ("disabled", "disabled"))
        self.assertEqual(info["editable"], "normal")
        self.assertEqual(info["fixed_error"], [])
        self.assertEqual(info["enabled"], ("normal", "normal"))
        self.assertIn("--plugins", info["cmd"])

    def test_argv_for_reports_unclosed_quote(self):
        _n, _s, parser, includes, _start = [t for t in G.tools() if t[0] == "mwdialog_check"][0]
        groups = G.fields(parser)
        vals = values_of(groups, **{"--plugins": '"Mod A.esp'})
        with self.assertRaises(ValueError) as cm:
            G.argv_for(groups, vals, includes)
        self.assertIn('There is an open quote in --plugins. Add the closing " or remove it.', str(cm.exception))
        vals = values_of(groups, **{"--plugins": '"Mod A.esp"'})
        self.assertEqual(G.argv_for(groups, vals, includes), ["--plugins", "Mod A.esp"])

    # ---- CT101-USE-04 ----
    def test_play_button_fully_visible_with_margin_at_default_size(self):
        self.display()

        def check(root):
            canvas = [c for c in walk_widgets(root) if c.winfo_class() == "Canvas" and c.winfo_ismapped()][0]
            play = widgets_with_text(root, "Play Morrowind")[0]
            top = play.winfo_rooty() - canvas.winfo_rooty()
            bottom_gap = (canvas.winfo_rooty() + canvas.winfo_height()) - (play.winfo_rooty() + play.winfo_height())
            content = canvas.bbox("all")
            return top >= 0, bottom_gap, content[3] <= canvas.winfo_height()

        out = self.build(check, geometry="940x800")
        top_ok, gap, fits = out["value"]
        self.assertTrue(top_ok)
        self.assertGreaterEqual(gap, 0)
        self.assertTrue(fits, "the Simple view content should fit without scrolling at 940x800")

    # ---- CT101-USE-05 ----
    def test_copied_command_has_full_paths_and_working_folder(self):
        tdir = os.path.join("D:\\Games Folder", "Morrowind", "conflict-tools")
        game = os.path.join("D:\\Games Folder", "Morrowind")
        cd = "cd /d " if os.name == "nt" else "cd "
        got = G.display_command("mwdialog_check.py", ["--full"], frozen=True, cwd=game, tools_dir=tdir)
        self.assertEqual(got, cd + '"' + game + '" && "' + os.path.join(tdir, "conflict-tools.exe") + '" --full')
        got = G.display_command("vortex_tidy.py", ["--apply"], frozen=True, cwd=game, tools_dir=tdir)
        self.assertEqual(got, cd + '"' + game + '" && "' + os.path.join(tdir, "conflict-tools.exe") + '" tidy --apply')
        got = G.display_command("mwdialog_luafix.py", ["--diff"], frozen=False, cwd=game, tools_dir=tdir)
        self.assertEqual(got, cd + '"' + game + '" && "' + G.console_python() + '" "'
                         + os.path.join(tdir, "mwdialog_luafix.py") + '" --diff')
        self.assertNotIn("cd ", G.display_command("mwdialog_check.py", [], frozen=True, tools_dir=tdir))


class Audit101Blockers(unittest.TestCase):
    """Regression tests for the 0.101-beta GUI audit blockers: Freebuff B1/H4, Audit2 B3/H6, Audit2 B4/H5, H1."""

    # ---- Freebuff B1 + H4: programs left running by the tool survive normal job completion ----
    DETACHED_TOOL = ("import subprocess, sys\n"
                     "flags = getattr(subprocess, 'DETACHED_PROCESS', 0)\n"
                     "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'],\n"
                     "                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,\n"
                     "                         stderr=subprocess.DEVNULL, creationflags=flags, close_fds=True)\n"
                     "with open(sys.argv[1], 'w') as fh:\n"
                     "    fh.write(str(child.pid))\n"
                     "print('SPAWNED', flush=True)\n")

    @unittest.skipUnless(os.name == "nt", "Windows job objects")
    def test_b1_detached_child_survives_normal_exit_and_close(self):
        with tempfile.TemporaryDirectory() as d:
            pidfile = os.path.join(d, "detached.pid")
            child = None
            job = AuditH3M1._run_job(self, d, "detach_tool.py", self.DETACHED_TOOL, False, [pidfile])
            try:
                AuditH3M1._wait_finished(job)
                job.close()
                self.assertTrue(job.finished())
                self.assertEqual(job.rc, 0)
                self.assertIsNone(job._win_job)                 # the job handle was closed normally
                with open(pidfile, encoding="utf-8") as fh:
                    child = int(fh.read().strip())
                time.sleep(0.5)
                self.assertTrue(_pid_alive(child), "detached child was killed when the job closed normally")
            finally:
                if job.proc.poll() is None:
                    job.stop()
                job.close()
                if child is None and os.path.exists(pidfile):
                    with open(pidfile, encoding="utf-8") as fh:
                        child = int(fh.read().strip() or 0) or None
                if child is not None and _pid_alive(child):
                    _kill_pid(child)

    @unittest.skipUnless(os.name == "nt", "Windows job objects")
    def test_b1_stop_still_terminates_a_running_tree(self):
        with tempfile.TemporaryDirectory() as d:
            job = AuditH3M1._run_job(self, d, "tree_tool.py", AuditH3M1.TREE_TOOL, False,
                                     [os.path.join(d, "grandchild.pid")])
            AuditH3M1._stop_tree_and_check(self, job, d, expect_job=True)

    def test_b1_job_object_has_no_kill_on_close(self):
        with open(os.path.join(GUI, "conflict_tools_gui.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertNotIn("LimitFlags", src)
        self.assertIn("TerminateJobObject", src)

    def test_h4_play_summary_says_started(self):
        head = RS.summarize("mwdialog_check", False, 0, "Morrowind started.\n", args=["--play"])[0]
        self.assertEqual(head, "Morrowind started.")
        with open(os.path.join(GUI, "run_summary.py"), encoding="utf-8") as fh:
            self.assertNotIn("Morrowind closed.", fh.read())

    # ---- Audit2 B3 / Freebuff H6: DPI awareness ----
    def test_b3_dpi_awareness_prefers_per_monitor(self):
        shcore, user32 = mock.Mock(), mock.Mock()
        shcore.SetProcessDpiAwareness.return_value = 0
        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch("ctypes.windll", mock.Mock(shcore=shcore, user32=user32), create=True):
            self.assertEqual(G.enable_windows_dpi_awareness(), "per-monitor")
        shcore.SetProcessDpiAwareness.assert_called_once_with(2)
        user32.SetProcessDPIAware.assert_not_called()

    def test_b3_dpi_awareness_falls_back_on_error(self):
        for err in (AttributeError("no shcore"), OSError("shcore failed")):
            shcore, user32 = mock.Mock(), mock.Mock()
            shcore.SetProcessDpiAwareness.side_effect = err
            with mock.patch.object(sys, "platform", "win32"), \
                    mock.patch("ctypes.windll", mock.Mock(shcore=shcore, user32=user32), create=True):
                self.assertEqual(G.enable_windows_dpi_awareness(), "system")
            user32.SetProcessDPIAware.assert_called_once_with()
        shcore, user32 = mock.Mock(), mock.Mock()
        shcore.SetProcessDpiAwareness.return_value = -2147024891     # E_ACCESSDENIED: already set
        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch("ctypes.windll", mock.Mock(shcore=shcore, user32=user32), create=True):
            self.assertEqual(G.enable_windows_dpi_awareness(), "system")
        user32.SetProcessDPIAware.assert_called_once_with()

    def test_b3_dpi_awareness_is_quiet_when_unavailable_or_not_windows(self):
        shcore, user32 = mock.Mock(), mock.Mock()
        shcore.SetProcessDpiAwareness.side_effect = AttributeError()
        user32.SetProcessDPIAware.side_effect = AttributeError()
        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch("ctypes.windll", mock.Mock(shcore=shcore, user32=user32), create=True):
            self.assertIsNone(G.enable_windows_dpi_awareness())
        with mock.patch.object(sys, "platform", "linux"):
            self.assertIsNone(G.enable_windows_dpi_awareness())

    def test_b3_dpi_awareness_runs_before_the_tk_root(self):
        src = inspect.getsource(G.gui)
        self.assertLess(src.index("enable_windows_dpi_awareness()"), src.index("root = tk.Tk()"))
        self.assertLess(src.index("root = tk.Tk()"), src.index("apply_tk_scaling(root)"))

    # ---- Audit2 B4 / Freebuff H5: writable state root and stdio sink ----
    def test_b4_state_root_uses_env_override(self):
        with tempfile.TemporaryDirectory() as d:
            want = os.path.join(d, "state")
            with mock.patch.dict(os.environ, {"MWDIALOG_STATE_DIR": want}):
                self.assertEqual(os.path.normcase(G.gui_state_root()), os.path.normcase(os.path.abspath(want)))
                self.assertEqual(os.path.normcase(G.error_log_path()),
                                 os.path.normcase(os.path.join(os.path.abspath(want), "reports", "gui-errors.log")))

    def test_b4_state_root_falls_back_when_tools_is_read_only(self):
        with tempfile.TemporaryDirectory() as d:
            tools = os.path.join(d, "tools")
            local = os.path.join(d, "local")
            os.makedirs(tools)
            env = {k: v for k, v in os.environ.items() if k != "MWDIALOG_STATE_DIR"}
            env["LOCALAPPDATA"] = local
            with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(G, "TOOLS", tools):
                self.assertEqual(os.path.normcase(G.gui_state_root()), os.path.normcase(tools))   # writable
                real = G._folder_writable
                with mock.patch.object(G, "_folder_writable",
                                       side_effect=lambda f: False if os.path.normcase(f) == os.path.normcase(tools)
                                       else real(f)):
                    self.assertEqual(os.path.normcase(G.gui_state_root()),
                                     os.path.normcase(os.path.join(local, "MorrowindConflictTools")))
                    self.assertEqual(os.path.normcase(os.path.dirname(os.path.dirname(G.error_log_path()))),
                                     os.path.normcase(os.path.join(local, "MorrowindConflictTools")))
                with mock.patch.object(G, "_folder_writable",
                                       side_effect=lambda f: os.path.normcase(f) not in (
                                           os.path.normcase(tools),
                                           os.path.normcase(os.path.join(local, "MorrowindConflictTools")))):
                    self.assertEqual(os.path.normcase(G.gui_state_root()),
                                     os.path.normcase(os.path.join(tempfile.gettempdir(), "MorrowindConflictTools")))

    def test_b4_missing_stdio_goes_to_console_log(self):
        import io
        with tempfile.TemporaryDirectory() as d:
            old_out, old_err, old_sinks = sys.stdout, sys.stderr, list(G._STDIO_SINKS)
            try:
                with mock.patch.dict(os.environ, {"MWDIALOG_STATE_DIR": d}):
                    sys.stdout = None
                    sys.stderr = None
                    G.ensure_stdio_streams()
                    self.assertIsNotNone(sys.stdout)
                    self.assertIsNotNone(sys.stderr)
                    print("hello from a windowed exe")
                    sys.stderr.write("stderr line\n")
                    sinks = [s for s in G._STDIO_SINKS if s not in old_sinks]
            finally:
                sys.stdout, sys.stderr = old_out, old_err
                for s in G._STDIO_SINKS:
                    if s not in old_sinks:
                        s.close()
                G._STDIO_SINKS[:] = old_sinks
            self.assertTrue(sinks)
            self.assertTrue(all(isinstance(s, io.TextIOBase) or hasattr(s, "write") for s in sinks))
            with open(os.path.join(d, "reports", "gui-console.log"), encoding="utf-8") as fh:
                text = fh.read()
            self.assertIn("hello from a windowed exe", text)
            self.assertIn("stderr line", text)

    def test_b4_stdio_falls_back_when_log_cannot_be_written(self):
        old_out, old_err, old_sinks = sys.stdout, sys.stderr, list(G._STDIO_SINKS)
        try:
            with mock.patch.object(G, "gui_state_root", side_effect=OSError("no state root")):
                sys.stdout = None
                sys.stderr = None
                G.ensure_stdio_streams()
                print("still fine")
                sys.stderr.write("fine too\n")
        finally:
            sys.stdout, sys.stderr = old_out, old_err
            for s in G._STDIO_SINKS:
                if s not in old_sinks:
                    s.close()
            G._STDIO_SINKS[:] = old_sinks

    def test_b4_present_stdio_is_left_alone(self):
        out, err = sys.stdout, sys.stderr
        G.ensure_stdio_streams()
        self.assertIs(sys.stdout, out)
        self.assertIs(sys.stderr, err)

    # ---- Freebuff H1: folder validation needs Morrowind.ini and Data Files ----
    def test_h1_exe_without_ini_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(G.validate_game_dir(make_mw(os.path.join(d, "exe_data"), ini=False, exe=True)))
            self.assertTrue(G.validate_game_dir(make_mw(os.path.join(d, "ini_data"))))
            self.assertTrue(G.validate_game_dir(make_mw(os.path.join(d, "ini_exe_data"), exe=True)))
            self.assertFalse(G.validate_game_dir(make_mw(os.path.join(d, "ini_only"), data=False)))
        self.assertNotIn("Morrowind.exe", G.NOT_GAME_TEXT)


class UpdateSavesChoice(unittest.TestCase):
    """Dej's request: --update-saves is shown as the prioritized alternative to --preserve-saves; protecting saves
    is a radio choice with a Maximum protection checkbox."""

    setUp = UsabilityAudit.setUp
    tearDown = UsabilityAudit.tearDown
    display = UsabilityAudit.display
    build = UsabilityAudit.build

    def test_update_is_first_and_default_unless_no_saves(self):
        self.assertEqual(G.SAVES_CHOICES[0], ("Yes, update my saves after fixing (Recommended)", "update"))
        self.assertEqual(G.default_saves_choice("found"), "update")
        self.assertEqual(G.default_saves_choice("unknown"), "update")
        self.assertEqual(G.default_saves_choice("confirmed_empty"), "")
        for state in ("found", "unknown"):
            self.assertIn("updating saved games after fixing is selected automatically as the recommended option",
                          G.SAVES_NOTES[state])
            self.assertIn("protecting saves or starting a new game", G.SAVES_NOTES[state])

    def test_effective_saves_switch(self):
        self.assertEqual(G.effective_saves_switch("preserve", True), "--preserve-saves=strict")
        self.assertEqual(G.effective_saves_switch("preserve", False), "--preserve-saves")
        self.assertEqual(G.effective_saves_switch("preserve"), "--preserve-saves")
        self.assertEqual(G.effective_saves_switch("update", True), "")
        self.assertEqual(G.effective_saves_switch("", True), "")
        full = G.preset_switches("repair_apply")
        self.assertEqual(G.preset_args(full, "update"), ["--full"])
        self.assertEqual(G.preset_args(full, "preserve"), ["--full", "--preserve-saves"])
        self.assertEqual(G.preset_args(full, "preserve", True), ["--full", "--preserve-saves=strict"])
        self.assertEqual(G.preset_args(full, ""), ["--full"])

    def test_confirmation_describes_all_four_states(self):
        full = G.preset_switches("repair_apply")

        def line(args, choice):
            body = G.build_confirmation_summary("Apply recommended repairs", "", "mwdialog_check", args, "D:\\MW",
                                                saves_choice=choice)[1]
            return [x for x in body.split("\n") if x.startswith("Saved games:")][0]

        self.assertEqual(line(G.preset_args(full, "update"), "update"),
                         "Saved games: Full repairs, then update saved games after fixing")
        self.assertEqual(line(G.preset_args(full, "preserve"), "preserve"),
                         "Saved games: Protect saved games")
        self.assertEqual(line(G.preset_args(full, "preserve", True), "preserve"),
                         "Saved games: Protect saved games \u2014 maximum protection")
        self.assertEqual(line(G.preset_args(full, ""), ""), "Saved games: New game (full repairs)")

    def window(self, steps):
        """Drive the Simple view: steps(root, helpers) inside the hidden window."""
        self.display()
        from tkinter import ttk

        def radios(root):
            labels = [c[0] for c in G.SAVES_CHOICES]
            return {str(r.cget("text")): r for r in walk_widgets(root)
                    if r.winfo_class() == "TRadiobutton" and str(r.cget("text")) in labels}

        def checkbox(root):
            return widgets_with_text(root, G.MAX_PROTECTION_LABEL)[0]

        def check(root):
            return steps(root, radios, checkbox)

        return self.build(check, geometry="940x800")

    def test_window_radios_default_and_maximum_protection_checkbox(self):
        def steps(root, radios, checkbox):
            rs = radios(root)
            box = checkbox(root)
            info = {"order": sorted(rs, key=lambda t: rs[t].winfo_rooty()),
                    "box_class": box.winfo_class(),
                    "selected": root.tk.globalgetvar(rs[G.SAVES_CHOICES[0][0]].cget("variable")),
                    "box_initial": str(box.cget("state")) if "state" in box.keys() else "",
                    "box_initial_disabled": box.instate(["disabled"])}
            rs["Yes, protect my saved games"].invoke()
            root.update()
            info["box_preserve_disabled"] = box.instate(["disabled"])
            box.invoke()
            info["ticked"] = bool(int(root.tk.globalgetvar(box.cget("variable"))))
            rs["Yes, update my saves after fixing (Recommended)"].invoke()
            root.update()
            info["box_update_disabled"] = box.instate(["disabled"])
            rs["Yes, protect my saved games"].invoke()
            rs["No, I'm starting a new game"].invoke()
            root.update()
            info["box_new_disabled"] = box.instate(["disabled"])
            info["clipped"] = [t for t, r in rs.items() if r.winfo_width() < r.winfo_reqwidth()]
            return info

        out = self.window(steps)
        info = out["value"]
        self.assertEqual(out["errors"], [])
        self.assertEqual(info["order"], [c[0] for c in G.SAVES_CHOICES])
        self.assertEqual(info["box_class"], "TCheckbutton")
        self.assertEqual(info["selected"], "update")            # FAKE_MW has a saved game
        self.assertTrue(info["box_initial_disabled"])
        self.assertFalse(info["box_preserve_disabled"])
        self.assertTrue(info["ticked"])
        self.assertTrue(info["box_update_disabled"])
        self.assertTrue(info["box_new_disabled"])
        self.assertEqual(info["clipped"], [])

    def test_preview_repairs_gets_the_effective_switch(self):
        def steps(root, radios, checkbox):
            rs = radios(root)
            box = checkbox(root)
            jobs = []

            class FakeJob:
                argv = ["py"]
                display_cmd = "py"
                rc = 0
                cancelled = False

                def __init__(self, script, args, interactive=False, cwd=None, **_kw):
                    jobs.append(list(args))

                def finished(self):
                    return True

                def text(self):
                    return ""

                def close(self):
                    pass

                def gui_result(self):
                    return {"operation": "full", "status": "completed_ok", "reason": None,
                            "changes_applied": False, "deployment_required": False}

            def preview():
                del jobs[:]
                widgets_with_text(root, "Preview repairs")[0].invoke()
                end = time.time() + 20
                while time.time() < end and not jobs:
                    root.update()
                    time.sleep(0.05)
                while time.time() < end:
                    root.update()
                    stop = widgets_with_text(root, "Stop")
                    if not stop or not stop[0].winfo_ismapped():
                        break
                    time.sleep(0.05)
                return list(jobs[0]) if jobs else None

            got = {}
            with mock.patch.object(G, "Job", side_effect=FakeJob):
                got["update"] = preview()
                rs["Yes, protect my saved games"].invoke()
                root.update()
                got["preserve"] = preview()
                box.invoke()
                got["strict"] = preview()
                rs["Yes, update my saves after fixing (Recommended)"].invoke()
                root.update()
                got["back_to_update"] = preview()
                rs["No, I'm starting a new game"].invoke()
                root.update()
                got["new"] = preview()
            return got

        out = self.window(steps)
        got = out["value"]
        self.assertEqual(out["errors"], [])
        for key in ("update", "back_to_update", "new"):
            self.assertIsNotNone(got[key], key)
            self.assertFalse([a for a in got[key] if a.startswith("--preserve-saves")], (key, got[key]))
        self.assertIn("--preserve-saves", got["preserve"])
        self.assertNotIn("--preserve-saves=strict", got["preserve"])
        self.assertIn("--preserve-saves=strict", got["strict"])

    def test_simple_view_confirmation_follows_the_choice(self):
        def steps(root, radios, checkbox):
            rs = radios(root)
            box = checkbox(root)
            bodies = []

            def fake_confirm(parent, title, body, *a, **k):
                bodies.append(body)
                return False                                   # cancel: nothing runs

            got = {}
            with mock.patch.object(G, "ask_live_confirm", side_effect=fake_confirm):
                for key, pick in (("update", "Yes, update my saves after fixing (Recommended)"),
                                  ("preserve", "Yes, protect my saved games"),
                                  ("strict", None),
                                  ("new", "No, I'm starting a new game")):
                    if pick:
                        rs[pick].invoke()
                    else:
                        box.invoke()
                    root.update()
                    del bodies[:]
                    widgets_with_text(root, "Apply recommended repairs...")[0].invoke()
                    root.update()
                    got[key] = bodies[0] if bodies else ""
            return got

        out = self.window(steps)
        got = out["value"]
        self.assertEqual(out["errors"], [])
        self.assertIn("Saved games: Full repairs, then update saved games after fixing", got["update"])
        self.assertIn("Saved games: Protect saved games", got["preserve"])
        self.assertIn("Saved games: Protect saved games \u2014 maximum protection",
                      got["strict"])
        self.assertIn("Saved games: New game (full repairs)", got["new"])




class SavesFlowAndPrompts(unittest.TestCase):
    """Blockers of the 2026-12-22 audit: the saved-games choice answers --full's own question and decides what happens
    after; the gold answer is the tool's default; the result never grows without bound; reports open where the zip is."""

    def setUp(self):
        self.saved_dir = G.CHOSEN_GAME_DIR
        self._tmp = tempfile.TemporaryDirectory()
        self.game = os.path.join(self._tmp.name, "Morrowind")
        os.makedirs(os.path.join(self.game, "Data Files"))
        os.makedirs(os.path.join(self.game, "Saves"))
        open(os.path.join(self.game, "Morrowind.ini"), "w").close()
        open(os.path.join(self.game, "Saves", "quiksave.ess"), "wb").close()
        self._prev_state_env = os.environ.get(G.STATE_DIR_ENV)
        os.environ[G.STATE_DIR_ENV] = os.path.join(self._tmp.name, "state")
        G.set_game_dir(self.game)

    def tearDown(self):
        G.set_game_dir(self.saved_dir)
        if self._prev_state_env is None:
            os.environ.pop(G.STATE_DIR_ENV, None)
        else:
            os.environ[G.STATE_DIR_ENV] = self._prev_state_env
        self._tmp.cleanup()

    display = UsabilityAudit.display
    build = UsabilityAudit.build

    def test_saves_helpers(self):
        self.assertEqual(G.count_saves(self.game), 1)
        self.assertEqual(G.count_saves(os.path.join(self._tmp.name, "nope")), 0)
        self.assertTrue(G.asks_about_saves("mwdialog_check", ["--full"]))
        for args in (["--full", "--dry-run"], ["--full", "--preserve-saves"], ["--fix"]):
            self.assertFalse(G.asks_about_saves("mwdialog_check", args), args)
        self.assertFalse(G.asks_about_saves("vortex_tidy", ["--full"]))
        self.assertIn("updated to match", G.saves_warning(1, "update")[0])
        self.assertIn("not updated", G.saves_warning(3, "")[0])
        self.assertIn("asked afterwards", G.saves_warning(3, None)[0])

    def run_repair(self, pick):
        """Pick a Saved games answer, press Apply recommended repairs; [(args, saves_confirmed)] of every run."""
        self.display()
        runs, bodies = [], []

        class DoneJob:
            display_cmd, cancelled, rc = "x", False, 0

            def __init__(self, args, cwd):
                self.args, self.cwd = list(args), cwd

            def finished(self):
                return True

            def text(self):
                return ""

            def close(self):
                pass

            def gui_result(self):
                return {"status": "completed_ok", "changes_applied": True}

        def fake_job(script, args, interactive=False, cwd=None, saves_confirmed=False, **_kw):
            runs.append((list(args), saves_confirmed))
            return DoneJob(args, cwd)

        def check(root):
            widgets_with_text(root, pick)[0].invoke()
            root.update()
            widgets_with_text(root, "Apply recommended repairs...")[0].invoke()
            end = time.time() + 5
            while time.time() < end and len(runs) < 2:
                root.update()
                time.sleep(0.05)
            root.update()

        def confirm(parent, title, body, *a, **k):
            bodies.append(body)
            return True

        with mock.patch.object(G, "Job", side_effect=fake_job), \
                mock.patch.object(G, "ask_live_confirm", side_effect=confirm), \
                mock.patch("tkinter.messagebox.askyesno", side_effect=AssertionError("must not ask again")):
            out = self.build(check)
        self.assertEqual(out["errors"], [])
        return runs, bodies

    def test_update_choice_answers_full_and_updates_saves_without_asking(self):
        runs, bodies = self.run_repair("Yes, update my saves after fixing (Recommended)")
        self.assertEqual(runs[0], (["--full"], True))
        self.assertIn("--update-saves", runs[1][0])
        self.assertIn("1 saved game was found.", bodies[0])

    def test_new_game_choice_answers_full_and_leaves_saves_alone(self):
        runs, _bodies = self.run_repair("No, I'm starting a new game")
        self.assertEqual(runs, [(["--full"], True)])

    def test_protect_choice_needs_no_answer(self):
        runs, bodies = self.run_repair("Yes, protect my saved games")
        self.assertEqual(runs, [(["--full", "--preserve-saves"], False)])
        self.assertNotIn("saved game was found", bodies[0])

    def test_default_choice_is_the_capital_letter(self):
        D = PB.default_choice
        self.assertEqual(D("Continue with --full? [y/N] "), "n")
        self.assertEqual(D("Apply 3 moves? [Y/n]"), "y")
        self.assertEqual(D("Keep, skip or quit [k/S/q]?"), "s")
        for q in ("Go on? [y/n]", "Sure? [Y/N]", "Which wins? [1] A.esp [2] B.esp", "Name:", ""):
            self.assertIsNone(D(q), q)

    def test_summary_is_capped_but_keeps_next_and_hint(self):
        lines = [f"Plugin{i}.esp: 1 error" for i in range(20)] + ["Next: press X.", G.run_summary.DETAILS_HINT]
        out = G.cap_summary(lines)
        self.assertEqual(len(out), G.SUMMARY_MAX + 2)
        self.assertIn("14 more lines: press Show full report.", out[G.SUMMARY_MAX - 1])
        self.assertEqual(out[-2:], ["Next: press X.", G.run_summary.DETAILS_HINT])
        self.assertEqual(G.cap_summary(["a", "Next: b"]), ["a", "Next: b"])

    def test_full_report_button_only_for_a_cut_summary(self):
        """Show full report appears only when the summary was cut, and opens every line."""
        self.display()
        many = "\n".join(f"Plugin{i}.esp: 1 error" for i in range(12))
        outputs = iter(["Plugin0.esp: 1 error\n", many + "\n"])
        opened = []

        class DoneJob:
            display_cmd, cancelled, rc, args = "x", False, 0, ["--dry-run"]

            def __init__(self):
                self.out = next(outputs)

            def finished(self):
                return True

            def text(self):
                return self.out

            def close(self):
                pass

            def gui_result(self):
                return None

        def run_and_look(root):
            widgets_with_text(root, "Check my game")[0].invoke()
            for _ in range(20):
                root.update()
                time.sleep(0.05)
            btn = widgets_with_text(root, "Show full report")
            return bool(btn) and btn[0].winfo_ismapped()

        def check(root):
            short = run_and_look(root)
            long_ = run_and_look(root)
            widgets_with_text(root, "Show full report")[0].invoke()
            return short, long_

        with mock.patch.object(G, "Job", lambda *a, **k: DoneJob()), \
                mock.patch.object(G.run_summary, "summarize", lambda tool, preview, rc, text, **k:
                                  ("Done.", text.splitlines(), "ok")), \
                mock.patch.object(G, "show_text", lambda parent, title, content, ico=None: opened.append(content)):
            out = self.build(check)
        self.assertEqual(out["errors"], [])
        short, long_ = out["value"]
        self.assertFalse(short)
        self.assertTrue(long_)
        self.assertIn("Plugin11.esp: 1 error", opened[0])

    def test_reports_open_where_the_zip_was_saved(self):
        reports = os.path.join(self.game, "conflict-tools", "reports")
        os.makedirs(reports)
        zip_path = os.path.join(reports, "report-1.zip")
        open(zip_path, "wb").close()
        self.assertEqual(G.report_zip_path("Packing...\n" + zip_path + "\n"), zip_path)
        self.assertIsNone(G.report_zip_path("no zip here\n"))
        self.assertEqual(G.reports_folder(self.game), reports)


class UxPolish(unittest.TestCase):
    """UX items of the 2026-12-22 audit that have a rule to check outside the window."""

    def test_tidy_to_undo_reads_the_journal_without_vortex(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(G.tidy_to_undo(d))
            self.assertFalse(G.tidy_to_undo(None))
            os.makedirs(os.path.join(d, "conflict-tools", "generated"))
            open(os.path.join(d, "conflict-tools", "generated", "vortex_tidy_journal.jsonl"), "w").close()
            self.assertTrue(G.tidy_to_undo(d))

    def test_command_bar_shows_the_tool_and_copy_adds_the_folder(self):
        src = inspect.getsource(G.gui)
        self.assertIn("cmd.set(display_command(script, a))", src)
        self.assertIn('root.clipboard_append(state.get("copy_cmd") or cmd.get())', src)

    def test_play_says_it_starts_at_once(self):
        play = next(p for p in G.PRESETS if p[0] == "play")
        self.assertIn("without asking", play[5])


class AuditCapyFreebuffUX(unittest.TestCase):
    """Regression tests for Capy GUI walkthrough (F1-F13) and Freebuff GUI UX audit (U1-U15)."""

    setUp = UsabilityAudit.setUp
    tearDown = UsabilityAudit.tearDown
    display = UsabilityAudit.display
    build = UsabilityAudit.build

    # ---- Group 1: Layout & visibility ----
    def test_primary_actions_visible_at_the_default_size(self):
        self.display()

        def check(root):
            canvas = [c for c in walk_widgets(root) if c.winfo_class() == "Canvas" and c.winfo_ismapped()][0]
            vis = {}
            for name in ("Preview repairs", "Apply recommended repairs...", "Play Morrowind"):
                w = widgets_with_text(root, name)[0]
                vis[name] = (w.winfo_ismapped() and w.winfo_rooty() >= canvas.winfo_rooty()
                             and w.winfo_rooty() + w.winfo_height() <= canvas.winfo_rooty() + canvas.winfo_height())
            return vis

        out = self.build(check, geometry="940x800")
        self.assertEqual(out["errors"], [])
        for name, ok in out["value"].items():
            self.assertTrue(ok, f"{name} clipped at 940x800")

    def test_details_order_version_top_command_last_and_stays_open_on_resize(self):
        txt = G.format_details_text("line 1\nline 2", 'cd /d "D:\\MW" && "py" "mwdialog_check.py"', ver="0.101-beta")
        self.assertTrue(txt.startswith("Morrowind Conflict Tools v0.101-beta"))
        self.assertLess(txt.index("line 1"), txt.index("Command:"))
        self.assertTrue(txt.endswith('cd /d "D:\\MW" && "py" "mwdialog_check.py"'))

        self.display()

        def check(root):
            widgets_with_text(root, "Show technical details")[0].invoke()
            root.update()
            root.geometry("720x560")
            root.update()
            hide_btns = widgets_with_text(root, "Hide technical details")
            dbox = [c for c in walk_widgets(root) if c.winfo_class() == "Text" and c.winfo_ismapped()]
            res_frame = [c for c in walk_widgets(root) if c.winfo_class() == "TLabelframe"
                         and str(c.cget("text")) == "Technical details" and c.winfo_ismapped()]
            return bool(hide_btns), bool(dbox), (res_frame[0].winfo_height() if res_frame else 0), root.winfo_height()

        out = self.build(check, geometry="940x800")
        self.assertEqual(out["errors"], [])
        has_hide, has_box, det_h, win_h = out["value"]
        self.assertTrue(has_hide, "Technical details silently closed on resize")
        self.assertTrue(has_box)
        self.assertLessEqual(det_h, int(win_h * 0.45))

    def test_wraplength_updates_on_resize(self):
        self.display()

        def check(root):
            desc = widgets_with_text(root, "Scans your plugins and lists their problems. Changes nothing.")[0]
            w_940 = int(desc.cget("wraplength"))
            root.geometry("720x560")
            root.update()
            w_720 = int(desc.cget("wraplength"))
            return w_940, w_720

        out = self.build(check, geometry="940x800")
        self.assertEqual(out["errors"], [])
        w_940, w_720 = out["value"]
        self.assertGreater(w_940, w_720)

    def test_contextual_next_step_button_after_support_report_and_findings(self):
        self.display()

        class FakeJob:
            def __init__(self, script, args, interactive=False, cwd=None, **_kw):
                self.script, self.args, self.cwd = script, list(args), cwd
                self.display_cmd = G.display_command(script, args, cwd=cwd)
                self.rc = 0
                self.cancelled = False
                if "--pack-report" in args:
                    self._text = (
                        "C:\\tools\\reports\\conflict-tools-report-2026-12-22.zip\n"
                        '[[GUI_RESULT]] {"tool": "vortex_tidy", "operation": "pack_report", '
                        '"status": "completed_ok", "changes_applied": false}\n'
                    )
                else:
                    self._text = (
                        "Found 2 ERROR, 0 WARN.\n"
                        '[[GUI_RESULT]] {"tool": "mwdialog_check", "operation": "check", '
                        '"status": "completed_with_findings", "findings": {"errors": 2, "warnings": 0}}\n'
                    )

            def finished(self): return True
            def close(self): pass
            def text(self): return self._text
            def gui_result(self): return RS.parse_gui_result(self._text)
            def pending_prompt(self): return None

        def check(root):
            with mock.patch.object(G, "Job", FakeJob):
                widgets_with_text(root, "Create a support report")[0].invoke()
                root.update()
                res_btns = [c for c in walk_widgets(root) if c.winfo_class() == "TButton"
                            and str(c.cget("text")) == "Open reports folder" and c.winfo_ismapped()]
                has_report_btn = len(res_btns) >= 2   # footer + Result pane
                widgets_with_text(root, "Check my game")[0].invoke()
                root.update()
                apply_btns = [c for c in walk_widgets(root) if c.winfo_class() == "TButton"
                              and str(c.cget("text")) == "Apply recommended repairs..." and c.winfo_ismapped()]
                has_apply_btn = len(apply_btns) >= 2  # Simple view + Result pane
            return has_report_btn, has_apply_btn

        out = self.build(check)
        self.assertEqual(out["errors"], [])
        self.assertEqual(out["value"], (True, True))

    # ---- Group 2: Plain-language summaries & errors ----
    def test_no_plugins_missing_exe_and_concrete_error_fallback(self):
        # No plugins
        head, lines, lvl = RS.summarize("mwdialog_check", True, 2, "No plugins found.\n")
        self.assertEqual(lvl, "problem")
        self.assertIn("No plugins were found in this Morrowind folder.", lines)
        self.assertEqual(sum("Show technical details" in ln for ln in lines), 1)

        # Missing Morrowind.exe in a verified folder (even when reason is missing_game_dir)
        raw_exe = (
            "--play: D:\\MW\\Morrowind.exe not found\n"
            '[[GUI_RESULT]] {"status": "blocked", "reason": "missing_game_dir", '
            '"changes_applied": false, "message": "Morrowind.exe was not found."}\n'
        )
        head, lines, lvl = RS.summarize("mwdialog_check", False, 2, raw_exe, args=["--play"])
        joined = "\n".join(lines)
        self.assertNotIn("The Morrowind folder could not be found.", joined)
        self.assertIn("Morrowind.exe was not found in this Morrowind folder.", joined)
        self.assertIn("Change folder", joined)

        # Generic failure quotes first concrete error line (e.g., missing master)
        raw_master = (
            "--play: NOT starting the game. The load order has problems:\n"
            "  Missing masters / plugins (1):\n"
            "    MissingMasterMod.esp needs MissingMaster.esm (not in Data Files)\n"
            '[[GUI_RESULT]] {"status": "blocked", "reason": "play_refused", "changes_applied": false}\n'
        )
        head, lines, lvl = RS.summarize("mwdialog_check", False, 3, raw_master, args=["--play"])
        self.assertIn("MissingMasterMod.esp needs MissingMaster.esm (not in Data Files)", "\n".join(lines))
        self.assertNotIn("The tool stopped with an error.", lines)
        self.assertEqual(sum("Show technical details" in ln for ln in lines), 1)

    def test_support_report_headline_and_zip_summary(self):
        raw = (
            "C:\\tools\\reports\\conflict-tools-report-2026-12-22.zip\n"
            '[[GUI_RESULT]] {"tool": "vortex_tidy", "operation": "pack_report", '
            '"status": "completed_ok", "changes_applied": false}\n'
        )
        head, lines, lvl = RS.summarize("vortex_tidy", True, 0, raw, args=["--pack-report"])
        self.assertEqual(head, "Support report ready.")
        self.assertEqual(lvl, "ok")
        self.assertIn("Saved conflict-tools-report-2026-12-22.zip in the reports folder.", lines)

    def test_cancelled_confirmation_shows_message_in_result_panel(self):
        self.display()

        def check(root):
            with mock.patch.object(G, "ask_live_confirm", return_value=False):
                widgets_with_text(root, "Apply recommended repairs...")[0].invoke()
                root.update()
            return [str(c.cget("text")) for c in walk_widgets(root)
                    if c.winfo_class() == "TLabel" and c.winfo_ismapped()]

        out = self.build(check)
        self.assertEqual(out["errors"], [])
        self.assertIn("Cancelled \u2014 nothing was changed.", out["value"])

    def test_update_saves_prompt_requires_changes_applied_true_and_plain_text(self):
        self.assertNotIn("--preserve-saves", G.UPDATE_SAVES_QUESTION)
        self.assertIn("Each save is backed up first.", G.UPDATE_SAVES_QUESTION)
        # No-op restore / changes_applied False or omitted -> never prompt
        self.assertFalse(G.should_prompt_update_saves(
            "mwdialog_check", ["--undo-all"], 0, "found",
            gui_result={"status": "completed_ok", "changes_applied": False},
        ))
        self.assertFalse(G.should_prompt_update_saves(
            "mwdialog_check", ["--undo-all"], 0, "found",
            gui_result={"status": "completed_ok"},
        ))
        self.assertTrue(G.should_prompt_update_saves(
            "mwdialog_check", ["--undo-all"], 0, "found",
            gui_result={"status": "completed_ok", "changes_applied": True},
        ))

    # ---- Group 3: Confirmations & states ----
    def test_confirmations_hide_saves_on_restore_and_give_specific_backup_text(self):
        _t, restore_body, _g = G.build_confirmation_summary("Restore previous files", "", "mwdialog_check",
                                                            ["--undo-all"], "D:\\MW")
        self.assertNotIn("Saved games:", restore_body)
        self.assertIn("Puts back plugins from their automatic backups.", restore_body)
        self.assertNotIn("where it can", restore_body)

        _t, upd_body, _g = G.build_confirmation_summary("Update saves", "", "mwdialog_check",
                                                        ["--update-saves"], "D:\\MW")
        self.assertNotIn("Saved games:", upd_body)

        _t, v_body, _g = G.build_confirmation_summary("Apply Vortex changes", "", "vortex_tidy",
                                                      ["--apply"], "D:\\MW")
        self.assertIn("Deploy in Vortex afterwards.", v_body)
        self.assertNotIn("where it can", v_body)

    def test_save_radios_disabled_without_folder_and_vortex_disabled_when_missing(self):
        self.display()
        G.set_game_dir(None)
        with mock.patch.object(G, "game_dir", return_value=G.TOOLS),              mock.patch.object(G, "detect_vortex_staging", return_value=None):
            def check(root):
                radio_labels = {c[0] for c in G.SAVES_CHOICES}
                radios_disabled = [r.instate(["disabled"]) for r in walk_widgets(root)
                                   if r.winfo_class() == "TRadiobutton" and str(r.cget("text")) in radio_labels]
                box = [c for c in walk_widgets(root) if c.winfo_class() == "TCheckbutton"
                       and str(c.cget("text")) == G.MAX_PROTECTION_LABEL][0]
                v_note = widgets_with_text(root, G.VORTEX_NOT_FOUND_NOTE)
                v_states = [str(widgets_with_text(root, G.PRESET_LABELS[k])[0].cget("state"))
                            for k in ("vortex_preview", "vortex_apply", "vortex_undo")]
                return all(radios_disabled), box.instate(["disabled"]), bool(v_note), v_states

            out = self.build(check)
        self.assertEqual(out["errors"], [])
        all_dis, box_dis, has_vnote, v_states = out["value"]
        self.assertTrue(all_dis)
        self.assertTrue(box_dis)
        self.assertTrue(has_vnote)
        self.assertEqual(v_states, ["disabled", "disabled", "disabled"])

    def test_quick_start_opens_builtin_readonly_viewer(self):
        self.display()

        def check(root):
            with mock.patch.object(os, "startfile", create=True) as sf:
                widgets_with_text(root, "Quick Start guide")[0].invoke()
                root.update()
                wins = [w for w in root.winfo_children() if w.winfo_class() == "Toplevel"
                        and w.title() == "Quick Start guide"]
                text_state = None
                if wins:
                    boxes = [c for c in walk_widgets(wins[0]) if c.winfo_class() == "Text"]
                    text_state = str(boxes[0].cget("state")) if boxes else None
                    wins[0].destroy()
                return len(wins), text_state, sf.called

        out = self.build(check)
        self.assertEqual(out["errors"], [])
        n_wins, text_state, startfile_called = out["value"]
        self.assertEqual(n_wins, 1)
        self.assertEqual(text_state, "disabled")
        self.assertFalse(startfile_called)

    # ---- Group 4: Version & persistence ----
    def test_version_in_title_and_header(self):
        self.display()
        ver = G.gui_version()
        self.assertTrue(ver)

        def check(root):
            return root.title(), [str(c.cget("text")) for c in walk_widgets(root) if c.winfo_class() == "TLabel"]

        out = self.build(check)
        self.assertEqual(out["errors"], [])
        title, labels = out["value"]
        self.assertIn(ver, title)
        self.assertIn(f"v{ver}", labels)

    def test_chosen_folder_persists_and_revalidates_on_startup(self):
        with tempfile.TemporaryDirectory() as d:
            mw = make_mw(os.path.join(d, "MyMW"))
            G.save_game_dir(mw)
            self.assertEqual(os.path.normcase(G.load_saved_game_dir()), os.path.normcase(mw))
            G.set_game_dir(None)
            self.assertEqual(os.path.normcase(G.startup_game_dir()), os.path.normcase(mw))
            # If the saved folder loses Morrowind.ini, re-validation rejects it and falls back cleanly
            os.remove(os.path.join(mw, "Morrowind.ini"))
            G.set_game_dir(None)
            self.assertIsNone(G.load_saved_game_dir())




class CodexRetestAndCleanup(unittest.TestCase):
    display = UsabilityAudit.display
    build = UsabilityAudit.build
    entries = staticmethod(Audit101Usability.entries)
    tab = staticmethod(Audit101Usability.tab)

    def setUp(self):
        self._prev = G.active_game_dir()

    def tearDown(self):
        G.set_game_dir(self._prev)

    # ---- 4c8bf37 cleanup ----
    def test_support_report_enabled_without_a_verified_folder(self):
        self.display()
        G.set_game_dir(None)
        with mock.patch.object(G, "game_dir", return_value=os.path.join(tempfile.gettempdir(), "no_mw_here_ctg14")):
            def check(root):
                states = {p[0]: str(widgets_with_text(root, p[2])[0].cget("state")) for p in G.PRESETS}
                started = []

                class FakeJob:
                    display_cmd = "x"
                    rc = 0
                    cancelled = False
                    args = ["--pack-report"]

                    def __init__(self, script, args, **kw):
                        started.append(list(args))

                    def finished(self):
                        return True

                    def close(self):
                        pass

                    def text(self):
                        return ""

                    def pending_prompt(self):
                        return None

                with mock.patch.object(G, "Job", FakeJob), mock.patch("tkinter.messagebox.showinfo") as info:
                    widgets_with_text(root, "Create a support report")[0].invoke()
                    root.update()
                return states, started, info.called

            out = self.build(check)
        G.set_game_dir(FAKE_MW)
        self.assertEqual(out["errors"], [])
        states, started, told = out["value"]
        self.assertEqual(states.pop("support_report"), "normal")
        for key, st in states.items():
            self.assertEqual(st, "disabled", key)
        self.assertEqual(started, [["--pack-report"]])
        self.assertFalse(told)

    def test_count_saves_includes_subfolders(self):
        with tempfile.TemporaryDirectory() as d:
            mw = make_mw(os.path.join(d, "MW"))
            saves = os.path.join(mw, "Saves")
            os.makedirs(os.path.join(saves, "Character One", "older"))
            for p in (os.path.join(saves, "quicksave.ess"), os.path.join(saves, "Character One", "Save1.ESS"),
                      os.path.join(saves, "Character One", "older", "save2.ess")):
                with open(p, "wb") as fh:
                    fh.write(b"x")
            with open(os.path.join(saves, "Character One", "notes.txt"), "w") as fh:
                fh.write("x")
            self.assertEqual(G.count_saves(mw), 3)
            self.assertEqual(G.count_saves(None), 0)

    def test_update_tradeoff_note_has_no_switch_name(self):
        self.assertNotIn("--", G.SAVES_TRADEOFFS["update"])
        self.assertIn("update your saves", G.SAVES_TRADEOFFS["update"])
        for t in G.SAVES_TRADEOFFS.values():
            self.assertNotIn("--", t)

    # ---- CT101-USE-01 (b) ----
    def test_relative_overrides_are_absolute_against_the_selected_folder(self):
        with tempfile.TemporaryDirectory() as d:
            a = make_mw(os.path.join(d, "Install A"))
            b = make_mw(os.path.join(a, "nested", "Install B"))
            nc = os.path.normcase
            rel_data = os.path.join("nested", "Install B", "Data Files")
            got = G.normalize_location_args("mwdialog_check", [rel_data, "--full", "--dry-run"], a)
            self.assertEqual(nc(got[0]), nc(os.path.join(b, "Data Files")))
            self.assertEqual(got[1:], ["--full", "--dry-run"])
            t = G.resolve_effective_target("mwdialog_check", [rel_data, "--full"], a)
            self.assertEqual(nc(t["game_dir"]), nc(b))
            self.assertEqual(nc(t["cwd"]), nc(b))
            self.assertEqual(nc(t["data_dir"]), nc(os.path.join(b, "Data Files")))
            rel_ini = os.path.join("nested", "Install B", "Morrowind.ini")
            for args in (["--full", "--ini", rel_ini], ["--full", "--ini=" + rel_ini]):
                t = G.resolve_effective_target("mwdialog_check", args, a)
                self.assertEqual(nc(t["game_dir"]), nc(b), args)
                self.assertEqual(nc(t["ini"]), nc(os.path.join(b, "Morrowind.ini")), args)
            rel_stage = os.path.join("..", "Vortex Stage")
            for tool in ("vortex_tidy", "mwdialog_luafix", "mwdialog_check"):
                got = G.normalize_location_args(tool, ["--staging", rel_stage], a)
                self.assertEqual(nc(got[1]), nc(os.path.join(d, "Vortex Stage")), tool)
                got = G.normalize_location_args(tool, ["--staging=" + rel_stage], a)
                self.assertEqual(nc(got[0]), nc("--staging=" + os.path.join(d, "Vortex Stage")), tool)
            got = G.normalize_location_args("mwdialog_check", ["--full", "--vortex-dir", rel_stage], a)
            self.assertEqual(nc(got[2]), nc(os.path.join(d, "Vortex Stage")))
            # absolute paths are kept
            got = G.normalize_location_args("mwdialog_check", [os.path.join(b, "Data Files"), "--ini",
                                                              os.path.join(b, "Morrowind.ini")], a)
            self.assertEqual(nc(got[0]), nc(os.path.join(b, "Data Files")))

    def test_relative_overrides_reach_the_child_as_absolute_paths(self):
        self.display()
        with tempfile.TemporaryDirectory() as d:
            a = make_mw(os.path.join(d, "Install A"))
            b = make_mw(os.path.join(a, "nested", "Install B"))
            stage = os.path.join(a, "Vortex Stage")
            os.makedirs(stage)
            G.set_game_dir(a)

            def check(root):
                jobs = []

                class FakeJob:
                    display_cmd = "x"
                    rc = 0
                    cancelled = False

                    def __init__(self, script, args, interactive=False, cwd=None, **kw):
                        self.args, self.cwd = list(args), cwd
                        jobs.append((list(args), cwd))

                    def finished(self):
                        return True

                    def close(self):
                        pass

                    def text(self):
                        return ""

                    def pending_prompt(self):
                        return None

                widgets_with_text(root, "Advanced options")[0].invoke()
                root.update()
                self.tab(root, "Plugin tools")
                fields = self.entries(root)
                dry = [c for c in walk_widgets(root) if c.winfo_class() == "TCheckbutton"
                       and str(c.cget("text")) == "--dry-run"]
                with mock.patch.object(G, "Job", FakeJob), mock.patch.object(G, "ask_live_confirm", return_value=True):
                    fields["data_dir (folder or file)"][0].delete(0, "end")
                    fields["data_dir (folder or file)"][0].insert(0, os.path.join("nested", "Install B", "Data Files"))
                    fields["--ini"][0].delete(0, "end")
                    fields["--ini"][0].insert(0, os.path.join("nested", "Install B", "Morrowind.ini"))
                    fields["--vortex-dir"][0].delete(0, "end")
                    fields["--vortex-dir"][0].insert(0, "Vortex Stage")
                    if dry and not dry[0].instate(["selected"]):
                        dry[0].invoke()
                    root.update()
                    preview_btns = [w for w in widgets_with_text(root, "Preview (changes nothing)")]
                    preview_btns[0].invoke()
                    root.update()
                return jobs, sorted(fields)

            out = self.build(check)
        nc = os.path.normcase
        jobs, fields = out["value"]
        self.assertEqual(out["errors"], [])
        self.assertTrue(jobs, fields)
        args, cwd = jobs[0]
        self.assertEqual(nc(cwd), nc(b))
        paths = [x for x in args if "Install B" in x or "Vortex Stage" in x]
        self.assertTrue(paths, args)
        for p in paths:
            p = p.split("=", 1)[1] if p.startswith("--") and "=" in p else p
            self.assertTrue(os.path.isabs(p), args)
            self.assertEqual(p.lower().count("install b"), p.lower().count("install b"))
            self.assertNotIn(nc(os.path.join(b, "nested")), nc(p))
        self.assertIn(nc(os.path.join(b, "Data Files")), [nc(p) for p in args])
        self.assertIn(nc(os.path.join(b, "Morrowind.ini")), [nc(p) for p in args])
        self.assertIn("--vortex-dir", fields)
        self.assertIn(nc(stage), [nc(p) for p in args])

    # ---- CT101-USE-01 (a) ----
    def test_contextual_apply_after_override_preview_never_targets_the_selected_install(self):
        self.display()
        with tempfile.TemporaryDirectory() as d:
            a = make_mw(os.path.join(d, "Install A"))
            b = make_mw(os.path.join(d, "Install B"))
            G.set_game_dir(a)

            def check(root):
                jobs, confirms = [], []

                class FakeJob:
                    display_cmd = "x"
                    rc = 1
                    cancelled = False

                    def __init__(self, script, args, interactive=False, cwd=None, **kw):
                        self.script, self.args, self.cwd = script, list(args), cwd
                        jobs.append((script, list(args), cwd))
                        if script.startswith("vortex_tidy"):
                            self._t = ('Plan written.\n[[GUI_RESULT]] {"tool": "vortex_tidy", "operation": "plan", '
                                       '"status": "completed_with_findings"}\n')
                        else:
                            self._t = ('Found 2 ERROR, 0 WARN.\n[[GUI_RESULT]] {"tool": "mwdialog_check", '
                                       '"operation": "full", "status": "completed_with_findings", '
                                       '"findings": {"errors": 2, "warnings": 0}}\n')

                    def finished(self):
                        return True

                    def close(self):
                        pass

                    def text(self):
                        return self._t

                    def gui_result(self):
                        return RS.parse_gui_result(self._t)

                    def pending_prompt(self):
                        return None

                def fake_confirm(parent, title, body, label, ico=None):
                    confirms.append(body)
                    return True

                def result_buttons(text):
                    res = [c for c in walk_widgets(root) if c.winfo_class() == "TLabelframe"
                           and str(c.cget("text")).startswith(("Result", "Last result"))]
                    return [c for r in res for c in walk_widgets(r)
                            if c.winfo_class() == "TButton" and str(c.cget("text")) == text and c.winfo_ismapped()]

                info = {}
                with mock.patch.object(G, "Job", FakeJob), mock.patch.object(G, "detect_vortex_staging",
                                                                            return_value=b), \
                        mock.patch.object(G, "ask_live_confirm", side_effect=fake_confirm), \
                        mock.patch("tkinter.messagebox.askyesno", return_value=False), \
                        mock.patch("tkinter.messagebox.showinfo"):
                    widgets_with_text(root, "Advanced options")[0].invoke()
                    root.update()
                    self.tab(root, "Plugin tools")
                    fields = self.entries(root)
                    boxes = {str(c.cget("text")): c for c in walk_widgets(root) if c.winfo_class() == "TCheckbutton"}
                    fields["data_dir (folder or file)"][0].insert(0, os.path.join(b, "Data Files"))
                    if not boxes["--full"].instate(["selected"]):
                        boxes["--full"].invoke()
                    if not boxes["--dry-run"].instate(["selected"]):
                        boxes["--dry-run"].invoke()
                    root.update()
                    widgets_with_text(root, "Preview (changes nothing)")[0].invoke()
                    root.update()
                    info["preview_job"] = jobs[-1]
                    info["repair_ctx"] = len(result_buttons("Apply recommended repairs..."))
                    for btn in result_buttons("Apply recommended repairs..."):
                        btn.invoke()
                        root.update()
                    info["after_repair_click"] = list(jobs)
                    # back to simple: a standard preview still offers the contextual Apply
                    widgets_with_text(root, "Back to the simple view")[0].invoke()
                    root.update()
                    widgets_with_text(root, "Preview repairs")[0].invoke()
                    root.update()
                    info["standard_repair_ctx"] = len(result_buttons("Apply recommended repairs..."))
                    # Vortex: an Advanced preview with a --staging override, then the standard Simple preview
                    widgets_with_text(root, "Advanced options")[0].invoke()
                    root.update()
                    self.tab(root, "Vortex mods")
                    vfields = self.entries(root)
                    info["vfields"] = sorted(vfields)
                    if "--staging" in vfields:
                        vfields["--staging"][0].delete(0, "end")
                        vfields["--staging"][0].insert(0, os.path.join(b, "Vortex Stage"))
                    root.update()
                    widgets_with_text(root, "Preview (changes nothing)")[0].invoke()
                    root.update()
                    info["vortex_preview_job"] = jobs[-1]
                    info["vortex_ctx"] = len(result_buttons("Apply Vortex changes"))
                    for btn in result_buttons("Apply Vortex changes"):
                        btn.invoke()
                        root.update()
                    info["after_vortex_click"] = list(jobs)
                    widgets_with_text(root, "Back to the simple view")[0].invoke()
                    root.update()
                    widgets_with_text(root, "Preview Vortex changes")[0].invoke()
                    root.update()
                    info["standard_vortex_ctx"] = len(result_buttons("Apply Vortex changes"))
                return info, jobs, confirms

            out = self.build(check)
        nc = os.path.normcase
        info, jobs, confirms = out["value"]
        self.assertEqual(out["errors"], [])
        self.assertEqual(nc(info["preview_job"][2]), nc(b), info)
        self.assertEqual(info["repair_ctx"], 0, "contextual Apply offered after an override preview")
        for _s, args, cwd in jobs:
            live = "--apply" in args or ("--full" in args and "--dry-run" not in args)
            self.assertFalse(cwd and nc(cwd) == nc(a) and live, jobs)
        self.assertGreaterEqual(info["standard_repair_ctx"], 1)
        self.assertIn("--staging", info["vfields"], info["vfields"])
        self.assertEqual(info["vortex_preview_job"][0], "vortex_tidy.py", info["vortex_preview_job"])
        self.assertIn("--staging", info["vortex_preview_job"][1], info["vortex_preview_job"])
        self.assertEqual(info["vortex_ctx"], 0, "contextual Vortex Apply offered after a staging override preview")
        self.assertGreaterEqual(info["standard_vortex_ctx"], 1, info)

    def test_preview_is_standard(self):
        with tempfile.TemporaryDirectory() as d:
            a = make_mw(os.path.join(d, "Install A"))
            b = make_mw(os.path.join(d, "Install B"))
            self.assertTrue(G.preview_is_standard("mwdialog_check", ["--dry-run"], a))
            self.assertTrue(G.preview_is_standard("mwdialog_check", ["--full", "--dry-run"], a))
            self.assertTrue(G.preview_is_standard("mwdialog_check", ["--full", "--dry-run", "--preserve-saves"], a))
            self.assertFalse(G.preview_is_standard("mwdialog_check", [os.path.join(b, "Data Files"), "--full",
                                                                      "--dry-run"], a))
            self.assertFalse(G.preview_is_standard("mwdialog_check", ["--full", "--dry-run", "--ini",
                                                                      os.path.join(b, "Morrowind.ini")], a))
            self.assertFalse(G.preview_is_standard("mwdialog_check", ["--full", "--dry-run", "--only", "x.esp"], a))
            self.assertTrue(G.preview_is_standard("vortex_tidy", [], a))
            self.assertFalse(G.preview_is_standard("vortex_tidy", ["--staging", b], a))

    # ---- CT101-USE-02 ----
    def test_long_prompt_context_keeps_choices_and_buttons_visible_at_720x560(self):
        self.display()
        long_names = ["[%d] Very Long Mod Name Number %d - Something Descriptive Edition.esp" % (i, i)
                      for i in range(1, 21)]
        context = ["Conflict %d: a very long context line naming Several Long Mod Names - Descriptive Edition.esp "
                   "and Another Long Mod Name - Extended Cut.esp that wraps onto more than one display line" % i
                   for i in range(1, 5)]

        class PromptJob:
            argv = ["py"]
            display_cmd = "py"
            rc = None
            cancelled = False
            asked = False

            def finished(self):
                return self.asked

            def pending_prompt(self):
                if self.asked:
                    return None
                return {"question": "Which mod should win?", "context": context, "kind": "marker",
                        "choices": [(n, str(i)) for i, n in enumerate(long_names, 1)], "end": 1}

            def text(self):
                return ""

            def stop(self):
                self.asked = True

            def close(self):
                pass

            def send(self, v):
                pass

        def check(root):
            res = {}
            job = PromptJob()
            with mock.patch.object(G, "Job", lambda *a, **k: job), \
                    mock.patch.object(G, "ask_live_confirm", return_value=True):
                widgets_with_text(root, "Apply recommended repairs...").pop(0).invoke()
            end = time.time() + 10
            while time.time() < end and not widgets_with_text(root, long_names[0]):
                root.update()
                time.sleep(0.05)
            root.update()
            ctx = [c for c in walk_widgets(root) if c.winfo_class() == "Text" and c.winfo_ismapped()
                   and "Conflict 1:" in c.get("1.0", "end")]
            res["ctx_found"] = len(ctx)
            if ctx:
                res["ctx_h"] = ctx[0].winfo_height()
                res["ctx_lines"] = int(ctx[0].cget("height"))
                res["ctx_state"] = str(ctx[0].cget("state"))
                line_h = ctx[0].winfo_height() / max(1, int(ctx[0].cget("height")))
                res["line_h"] = line_h
            btns = [widgets_with_text(root, n) for n in long_names]
            res["created"] = all(btns)
            canvas = btns[0][0].master.master
            res["canvas_class"] = canvas.winfo_class()
            res["canvas_h"] = canvas.winfo_height()
            canvas.yview_moveto(1.0)
            root.update()
            lb = btns[-1][0]
            res["last_reachable"] = (lb.winfo_rooty() >= canvas.winfo_rooty() - 1 and
                                     lb.winfo_rooty() + lb.winfo_height() <=
                                     canvas.winfo_rooty() + canvas.winfo_height() + 1)
            W, H = root.winfo_width(), root.winfo_height()
            for name in ("Send", "Stop"):
                w = widgets_with_text(root, name)[0]
                x, y = w.winfo_rootx() - root.winfo_rootx(), w.winfo_rooty() - root.winfo_rooty()
                res[name] = (w.winfo_ismapped() and x >= 0 and y >= 0
                             and x + w.winfo_width() <= W and y + w.winfo_height() <= H)
            ents = [c for c in walk_widgets(root) if c.winfo_class() == "TEntry"
                    and c.master.winfo_class() == "Frame" and widgets_with_text(c.master, "Send")]
            res["entry"] = bool(ents) and ents[0].winfo_ismapped() and \
                ents[0].winfo_rooty() + ents[0].winfo_height() - root.winfo_rooty() <= H
            job.asked = True
            job.rc = 0
            return res

        out = self.build(check, geometry="720x560")
        res = out["value"]
        self.assertEqual(out["errors"], [])
        self.assertEqual(res["ctx_found"], 1, res)
        self.assertLessEqual(res["ctx_lines"], G.PROMPT_CTX_LINES, res)
        self.assertEqual(res["ctx_state"], "disabled")
        self.assertTrue(res["created"])
        self.assertEqual(res["canvas_class"], "Canvas")
        self.assertGreaterEqual(res["canvas_h"], 60, res)
        self.assertTrue(res["last_reachable"], res)
        for k in ("Send", "Stop", "entry"):
            self.assertTrue(res[k], (k, res))

    # ---- CT101-USE-04 ----
    def test_play_button_keeps_a_comfortable_margin_at_default_size(self):
        self.display()

        def check(root):
            canvas = [c for c in walk_widgets(root) if c.winfo_class() == "Canvas" and c.winfo_ismapped()][0]
            play = widgets_with_text(root, "Play Morrowind")[0]
            return (canvas.winfo_rooty() + canvas.winfo_height()) - (play.winfo_rooty() + play.winfo_height())

        out = self.build(check, geometry="940x800")
        self.assertEqual(out["errors"], [])
        self.assertGreaterEqual(out["value"], 24)



if __name__ == "__main__":
    unittest.main()
