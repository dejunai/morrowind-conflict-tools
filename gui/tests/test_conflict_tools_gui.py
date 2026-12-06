"""conflict_tools_gui: the switches come from the tools' parsers, a layered switch's included switches are not
passed again, and mwdialog_check.INCLUDES matches what --all and --full really run."""
import inspect
import os
import re
import sys
import unittest

GUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [GUI, os.path.dirname(GUI)]              # gui/ and the tools beside it

import conflict_tools_gui as G
import mwdialog_check as C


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

    def test_basic_switches_and_common_launchers_are_real(self):
        for name, _script, parser, _inc, _start in self.tools:
            keys = {f["flag"] or f["dest"] for _t, rows in G.fields(parser) for f in rows}
            self.assertLessEqual(G.BASIC[name], keys, name)        # a renamed switch would silently go Advanced
            self.assertLess(len(G.BASIC[name]), len(keys), name)
        checks = {"mwdialog_check.bat": C.parse_check_argv, "vortex_tidy.bat": lambda a: G.tools()[0][2].parse_args(a)}
        for label, bat, switches in G.COMMON:
            self.assertTrue(os.path.isfile(os.path.join(G.TOOLS, bat)), label)
            checks[bat](switches)                                   # the switches parse

    def test_plain_help_names_real_switches(self):
        from plain_help import NO_DETAILS as G_NO_DETAILS, PLAIN
        for name, _script, parser, _inc, _start in self.tools:
            keys = {f["flag"] or f["dest"] for _t, rows in G.fields(parser) for f in rows}
            self.assertLessEqual(set(PLAIN[name]), keys, name)    # a renamed or hidden switch leaves a stale line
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
        src = "".join(inspect.getsource(f) for f in (C.run_full, C.full_redundant_step, C.full_conflict_step))
        lists = re.findall(r'\[((?:\s*"--[a-z-]+",?)+)\s*\]', src)
        steps = {flag for l in lists for flag in re.findall(r'"(--[a-z-]+)"', l)}
        modifiers = {"--no-follow-up", "--no-interactive", "--only-incompatible", "--use-answers", "--only-new",
                     "--redundant-auto", "--add-all-esp", "--play", "--play-anyway", "--play-force", "--ini",
                     "--yes", "--preserve-saves", "--collide-radius", "--vortex-dir", "--fix-log", "--encoding"}
        self.assertEqual(steps - modifiers, set(C.INCLUDES["--full"]))
        self.assertNotIn("--capture-logs", steps)
        self.assertNotIn("--capture-logs", C.INCLUDES["--full"])


if __name__ == "__main__":
    unittest.main()
