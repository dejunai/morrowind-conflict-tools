"""conflict_tools_gui: the switches come from the tools' parsers, a layered switch's included switches are not
passed again, and mwdialog_check.INCLUDES matches what --all and --full really run."""
import inspect
import os
import re
import sys
import time
import unittest

GUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [GUI, os.path.dirname(GUI)]              # gui/ and the tools beside it

import conflict_tools_gui as G
import grades as GR
import mwdialog_check as C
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
        import tempfile
        from unittest import mock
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

    def test_run_and_pause_waits_only_when_asked(self):
        from unittest import mock
        for always, rc, waits in ((True, 0, True), (False, 0, False), (False, 3, True)):
            with mock.patch("subprocess.call", return_value=rc), mock.patch("builtins.input") as inp, \
                    mock.patch("builtins.print"):
                self.assertEqual(G.run_and_pause(["x.py"], always=always), rc)
            self.assertEqual(inp.called, waits, (always, rc))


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


class JobRuns(unittest.TestCase):
    def test_job_captures_output_and_exit_code(self):
        import tempfile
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
    """Open issue 1: a console run and a preview never run together (they share the plan files)."""

    def drive(self, launcher):
        try:
            import tkinter as tk
            from tkinter import messagebox
            tk.Tk().destroy()
        except Exception as e:                                   # no display
            self.skipTest(str(e))
        seen = {"info": 0, "jobs": 0}

        class FakeJob:
            def __init__(self, *_a):
                seen["jobs"] += 1
                self.argv, self.rc = ["py"], 0

            def finished(self):
                return False

            def text(self):
                return ""

            def stop(self):
                pass

        def fake_loop(root, n=0):
            def walk(w):
                for c in w.winfo_children():
                    yield c
                    yield from walk(c)
            def button(text):
                return next(c for c in walk(root) if "text" in c.keys() and str(c.cget("text")) == text)
            button("Fix everything").invoke()                    # a changing preset: a console run
            button("Check my game").invoke()                     # then a preview
            root.destroy()
        saved = (tk.Tk.mainloop, G.run_in_console, G.Job, messagebox.askokcancel, messagebox.showinfo)
        tk.Tk.mainloop = fake_loop
        G.run_in_console, G.Job = launcher, FakeJob
        messagebox.askokcancel = lambda *a, **k: True
        messagebox.showinfo = lambda *a, **k: seen.__setitem__("info", seen["info"] + 1)
        try:
            G.gui()
        finally:
            tk.Tk.mainloop, G.run_in_console, G.Job, messagebox.askokcancel, messagebox.showinfo = saved
        return seen

    def test_a_preview_waits_for_a_console_run(self):
        class Running:
            returncode = None

            def poll(self):
                return None
        seen = self.drive(lambda script, sw, pause="--run": Running())
        self.assertEqual((seen["info"], seen["jobs"]), (1, 0))

    def test_a_failed_launch_frees_the_slot(self):
        def fail(script, sw, pause="--run"):
            raise OSError("no console")
        seen = self.drive(fail)
        self.assertEqual((seen["info"], seen["jobs"]), (0, 1))



class GuiErrorReport(unittest.TestCase):
    """Open issue 2: under pythonw a failed callback writes its trace to a log and names it in a dialog."""

    def test_a_callback_failure_is_logged_and_shown(self):
        import tempfile
        from unittest import mock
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
