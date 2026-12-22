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

import conflict_tools_gui as G
import grades as GR
import mwdialog_check as C
import prompt_bridge as PB
import run_summary as RS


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
        for _section, label, tool, switches, _does in G.PRESETS:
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
        pre = [p for p in G.PRESETS if G.is_preview(p[2], G.preset_args(p[3], ""))]
        live = {p[1] for p in G.PRESETS} - {p[1] for p in pre}
        for _s, label, _tool, sw, _d in pre:            # a one-click preset never carries a changing switch
            self.assertFalse({"--apply", "--fix", "--play", "--undo", "--undo-all"} & set(sw), label)
            self.assertTrue("--dry-run" in sw or _tool == "vortex_tidy", label)
        self.assertEqual({p[1] for p in pre}, {"Check my game", "Plan the tidy", "Preview the fixes", "Make a bug report"})
        self.assertEqual(G.NO_QUESTION, {"Play Morrowind"})
        self.assertLessEqual(G.NO_QUESTION | set(G.NEXT), live | {p[1] for p in pre})

    def test_saves_choice_fills_the_fix_presets(self):
        full = next(p[3] for p in G.PRESETS if p[1] == "Fix everything")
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
        self.assertIn("Fix everything", text)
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
        self.assertIn("Apply the tidy", text)
        self.assertNotIn("Morrowind", text)
        text, _l = self.joined("vortex_tidy", True, 0, "\nvortex_tidy summary (plan):\n  Files to move: 0\n")
        self.assertIn("Nothing to tidy", text)

    def test_failure_is_plain_and_points_to_details(self):
        raw = "REFUSED: the plan was made by an older tool.\nTraceback (most recent call last):\n  File \"x.py\", line 3\n"
        text, level = self.joined("vortex_tidy", False, 2, raw)
        self.assertIn("stopped before it finished", text)
        self.assertIn("REFUSED: the plan was made by an older tool.", text)
        self.assertIn("Show details", text)
        self.assertNotIn("Traceback", text)
        self.assertEqual(level, "problem")

    def test_no_raw_text_in_the_main_view(self):
        junk = "ERROR: patched C:\\a\\b.lua\nWARNING: id 0xDEADBEEF\nERROR: " + "x" * 200 + "\n@@ -1 +1 @@\nERROR: fine one\n"
        text, _l = self.joined("mwdialog_luafix", True, 1, junk)
        self.assertIn("ERROR: fine one", text)
        for bad in ("C:\\", "0xDEADBEEF", "@@", "xxxx"):
            self.assertNotIn(bad, text)

    def test_finished_live_run(self):
        text, level = self.joined("vortex_tidy", False, 0, "")
        self.assertIn("Deploy in Vortex", text)
        self.assertEqual(level, "ok")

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

        self.assertEqual(G.display_command("mwdialog_check.py", ["--dry-run"], frozen=True),
                         "conflict-tools.exe --dry-run")
        self.assertEqual(G.display_command("vortex_tidy.py", ["--apply"], frozen=True),
                         "conflict-tools.exe tidy --apply")
        self.assertEqual(G.display_command("mwdialog_luafix.py", ["--diff"], frozen=True),
                         "conflict-tools.exe luafix --diff")

        src_argv = G.cli_argv("vortex_tidy.py", ["--apply"], frozen=False, tools_dir=tdir)
        self.assertEqual(src_argv[1:], [os.path.join(tdir, "vortex_tidy.py"), "--apply"])
        self.assertEqual(G.display_command("vortex_tidy.py", ["--apply"], frozen=False),
                         "py -3 vortex_tidy.py --apply")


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
        for section, label, _tool, _sw, does in G.PRESETS:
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

        def make_job(script, args, interactive=False):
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
            button("Fix everything").invoke()                    # a live interactive run
            button("Check my game").invoke()                     # then a preview
            root.destroy()

        saved = (tk.Tk.mainloop, G.Job, messagebox.askokcancel, messagebox.showinfo)
        tk.Tk.mainloop = fake_loop
        G.Job = make_job
        messagebox.askokcancel = lambda *a, **k: True
        messagebox.showinfo = lambda *a, **k: seen.__setitem__("info", seen["info"] + 1)
        try:
            G.gui()
        finally:
            tk.Tk.mainloop, G.Job, messagebox.askokcancel, messagebox.showinfo = saved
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


if __name__ == "__main__":
    unittest.main()
