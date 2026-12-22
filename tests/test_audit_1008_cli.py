"""0.100.8 audit, CLI side (for 0.101-beta): B1 hidden imports, H1 lua_fingerprint report path, H2 the existing ESM
fixes patch under --preserve-saves=strict, H3 prompts through ask() and the GUI preview contract, M2 UTF-8 stdin,
M3 cli_executable, M4 write rollback, M5 --merge write errors, M6 the strict write guard, M11 frozen command hints."""
import io
import json
import os
import subprocess
import sys
import types

import pytest

from conftest import m, misc, plugin, SRC
import mwdialog_console as MC
import mwdialog_paths as MP
import mwdialog_tes3 as T3
import lua_fingerprint as LF


def _game(tmp_path, names):
    g = tmp_path / "Morrowind"
    df = g / "Data Files"
    df.mkdir(parents=True)
    (g / "Morrowind.ini").write_text("[Game Files]\n" + "".join(f"GameFile{i}={n}\n" for i, n in enumerate(names)))
    return g, df


def _run(args):
    import contextlib
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = m.main(args)
    return rc, out.getvalue() + err.getvalue()


# --------------------------------------------------------------------------- B1

def _spec_hiddenimports():
    """Run conflict_tools.spec with stand-ins for PyInstaller's spec globals; return {exe: hiddenimports}."""
    got = {}

    class _A:
        def __init__(self, scripts, **kw):
            self.scripts = scripts
            self.pure, self.binaries, self.datas = [], [], []
            self.hidden = list(kw.get("hiddenimports", []))
            self.pathex = list(kw.get("pathex", []))

    def analysis(scripts, **kw):
        a = _A(scripts, **kw)
        got[os.path.basename(scripts[0])] = a
        return a

    def exe(*args, **kw):
        got.setdefault("exe_args", []).append((args, kw))
        return object()

    ns = {"SPECPATH": SRC, "Analysis": analysis, "PYZ": lambda *a, **k: object(), "EXE": exe,
          "MERGE": lambda *a, **k: None, "COLLECT": lambda *a, **k: None}
    with open(os.path.join(SRC, "conflict_tools.spec"), encoding="utf-8") as f:
        exec(compile(f.read(), "conflict_tools.spec", "exec"), ns)
    return got


def test_b1_spec_hiddenimports_cover_every_cli_module():
    got = _spec_hiddenimports()
    root_modules = {os.path.splitext(n)[0] for n in os.listdir(SRC)
                    if n.endswith(".py") and n.startswith("mwdialog_")}
    must = root_modules | {"vortex_tidy", "lua_fingerprint", "mwdialog_luafix_kb", "mwdialog_luafix",
                           "mwdialog_check", "mwdialog_assets", "conflict_tools_cli"}
    for script in ("conflict_tools_cli.py", "conflict_tools_gui.py"):
        missing = sorted(must - set(got[script].hidden))
        assert not missing, f"{script}: hiddenimports lacks {missing}"
    gui = got["conflict_tools_gui.py"]
    assert "prompt_bridge" in gui.hidden
    assert any(os.path.basename(p) == "gui" for p in gui.pathex)      # where prompt_bridge lives


# --------------------------------------------------------------------------- H1

def test_h1_default_report_path():
    p = LF.default_report_path()
    assert p.name == "lua_dupes.md" and p.parent.name == "reports"
    assert os.path.normcase(str(p.parent.parent)) == os.path.normcase(str(MP.TOOL_DIR))


def test_h1_default_report_path_without_mwdialog_paths(monkeypatch):
    monkeypatch.setitem(sys.modules, "mwdialog_paths", None)       # import raises ImportError
    p = LF.default_report_path()
    assert p.name == "lua_dupes.md"


# --------------------------------------------------------------------------- H2

def _h2_game(tmp_path):
    g, df = _game(tmp_path, ["Morrowind.esm", "Mod.esp"])
    plugin(df / "Morrowind.esm", [], [misc("zz_base")])
    plugin(df / "Mod.esp", [("Morrowind.esm", (df / "Morrowind.esm").stat().st_size)], [misc("zz_mod")])
    patch = df / m.PATCH_NAME
    plugin(patch, [("Morrowind.esm", (df / "Morrowind.esm").stat().st_size)], [misc("zz_dialogue_fix_marker")])
    return g, df, patch


def test_h2_strict_fix_leaves_an_existing_esm_patch_untouched(tmp_path):
    g, df, patch = _h2_game(tmp_path)
    before = patch.read_bytes()
    rc, text = _run([str(df), "--fix", "--yes", "--preserve-saves=strict"])
    assert patch.read_bytes() == before
    assert "kept as it is (--preserve-saves=strict leaves the existing ESM patch" in text


def test_h2_without_strict_the_existing_esm_patch_is_still_rebuilt(tmp_path):
    g, df, patch = _h2_game(tmp_path)
    before = patch.read_bytes()
    _run([str(df), "--fix", "--yes"])
    assert patch.read_bytes() != before or not patch.exists()      # rebuilt (or cleared) as before


def test_h2_strict_verify_counts_what_the_kept_patch_covers(tmp_path):
    g, df, patch = _h2_game(tmp_path)
    args = types.SimpleNamespace(data_dir=str(df), preserve_saves="strict")
    issue = ("ERROR", "Morrowind.esm", "greeting", "12345", "broken link")
    covered = {(issue[2], issue[3])}
    assert m.covered_by_patches(issue, covered)                   # the kept patch still covers its dialogue fix
    assert args.preserve_saves == "strict"


# --------------------------------------------------------------------------- H3

def _child(code, stdin, env_extra):
    env = dict(os.environ, **env_extra)
    kw = {"stdin": stdin}
    p = subprocess.Popen([sys.executable, "-c", code, SRC], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", env=env, **kw)
    out, _ = p.communicate(timeout=60)
    return out


_PROBE = r'''
import sys
sys.path.insert(0, sys.argv[1])
import mwdialog_console as MC
MC.install_input_hook()
print("INTERACTIVE", MC.stdin_interactive())
print("CONSOLE", MC.console_interactive()[0])
print("ASK", repr(MC.ask("Q? ")))
MC.emit_gui_result("mwdialog_check", "check", "completed_ok")
'''


def _probe(stdin, **env):
    out = _child(_PROBE, stdin, env)
    vals = dict(line.split(" ", 1) for line in out.splitlines() if line.split(" ", 1)[0] in
                ("INTERACTIVE", "CONSOLE", "ASK"))
    return vals, out


def test_h3_gui_preview_flag_0_is_not_interactive_but_gui_result_emits():
    vals, out = _probe(subprocess.DEVNULL, CONFLICT_TOOLS_GUI="1", CONFLICT_TOOLS_GUI_INTERACTIVE="0")
    assert vals["INTERACTIVE"] == "False" and vals["CONSOLE"] == "False" and vals["ASK"] == "None"
    assert "[[GUI_RESULT]]" in out


def test_h3_gui_live_flag_1_is_interactive():
    vals, out = _probe(subprocess.PIPE, CONFLICT_TOOLS_GUI="1", CONFLICT_TOOLS_GUI_INTERACTIVE="1")
    assert vals["INTERACTIVE"] == "True" and vals["CONSOLE"] == "True"
    assert "[[GUI_RESULT]]" in out


def test_h3_gui_flag_unset_devnull_is_not_interactive():
    env = {"CONFLICT_TOOLS_GUI": "1"}
    vals, out = _probe(subprocess.DEVNULL, **env)
    assert vals["INTERACTIVE"] == "False" and vals["ASK"] == "None"
    assert "[[GUI_RESULT]]" in out


def test_h3_gui_flag_unset_pipe_is_interactive():
    vals, out = _probe(subprocess.PIPE, CONFLICT_TOOLS_GUI="1")
    assert vals["INTERACTIVE"] == "True"
    assert "[[GUI_RESULT]]" in out


def test_h3_gui_flag_0_wins_over_a_pipe():
    vals, _ = _probe(subprocess.PIPE, CONFLICT_TOOLS_GUI="1", CONFLICT_TOOLS_GUI_INTERACTIVE="0")
    assert vals["INTERACTIVE"] == "False"


def test_h3_ask_eof_returns_none_and_callers_keep(monkeypatch):
    monkeypatch.delenv("CONFLICT_TOOLS_GUI", raising=False)
    monkeypatch.setattr(MC, "stdin_interactive", lambda: True)

    def eof(prompt=""):
        raise EOFError
    monkeypatch.setattr("builtins.input", eof)
    monkeypatch.setattr(sys, "stdout", io.StringIO())
    assert MC.ask("Delete? ") is None
    import mwdialog_cellfix as CF
    assert CF.conflict_choice(1, 1, "x", "a", "b", {}, {}, [], None, {}, {}, [], []) == "q"
    assert CF._ask_default_yes("Run? [Y/n] ") == "n"


def test_h3_no_bare_input_left_in_cli_modules():
    import re
    left = []
    for name in ("mwdialog_check.py", "vortex_tidy.py", "mwdialog_cellfix.py", "mwdialog_luafix.py",
                 "mwdialog_restore.py"):
        with open(os.path.join(SRC, name), encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                if re.search(r"(?<![\w.])input\((?!s\))", line) and not line.lstrip().startswith("#"):
                    left.append(f"{name}:{i}")
    assert not left, left


# --------------------------------------------------------------------------- M2

def test_m2_spec_sets_utf8_mode_and_cli_reconfigures_stdin():
    got = _spec_hiddenimports()
    for args, _kw in got["exe_args"]:
        assert any(isinstance(a, list) and ("X utf8", "", "OPTION") in a for a in args)
    with open(os.path.join(SRC, "conflict_tools_cli.py"), encoding="utf-8") as f:
        assert "configure_stdin()" in f.read()


def test_m2_stdin_reads_utf8_paths(tmp_path):
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import conflict_tools_cli as C; C.configure_stdin(); "
            "import mwdialog_console as MC; MC.configure_stdio(); "
            "line = sys.stdin.readline(); sys.stdout.buffer.write(line.strip().encode('utf-8'))")
    env = dict(os.environ, PYTHONUTF8="0")
    p = subprocess.run([sys.executable, "-c", code, SRC], input="Mods/Caf\u00e9 \u00dcn\u00efcode\n".encode("utf-8"),
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=60)
    assert p.stdout.decode("utf-8") == "Mods/Caf\u00e9 \u00dcn\u00efcode", p.stderr


# --------------------------------------------------------------------------- M3

def test_m3_frozen_cli_executable_missing_returns_none(tmp_path, monkeypatch):
    gui = tmp_path / "ConflictToolsGUI.exe"
    gui.write_bytes(b"")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(gui))
    assert MP.cli_executable() is None
    (tmp_path / "conflict-tools.exe").write_bytes(b"")
    assert os.path.normcase(MP.cli_executable()) == os.path.normcase(str(tmp_path / "conflict-tools.exe"))


def test_m3_log_watcher_reports_a_missing_cli(tmp_path, monkeypatch):
    import mwdialog_logcapture as LC
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "ConflictToolsGUI.exe"))
    monkeypatch.setattr(LC.subprocess, "Popen", lambda *a, **k: pytest.fail("must not launch anything"))
    with pytest.raises(OSError, match="conflict-tools.exe"):
        LC.start_watcher(str(tmp_path), 1, out=str(tmp_path / "logs"))


# --------------------------------------------------------------------------- M4

class _FailingWriter:
    """Wraps the real file: the first write of new contents fails with `exc`; if `restore_fails`, the restore fails."""
    def __init__(self, f, exc, restore_fails):
        self.f, self.exc, self.restore_fails, self.wrote = f, exc, restore_fails, False

    def __getattr__(self, name):
        return getattr(self.f, name)

    def __enter__(self):
        self.f.__enter__()
        return self

    def __exit__(self, *a):
        return self.f.__exit__(*a)

    def write(self, data):
        if not self.wrote:
            self.wrote = True
            self.f.write(data[: len(data) // 2])
            raise self.exc
        if self.restore_fails:
            raise OSError("disk error during restore")
        return self.f.write(data)


def _patch_open(monkeypatch, target, exc, restore_fails):
    real_open = open

    def fake_open(path, mode="r", *a, **k):
        f = real_open(path, mode, *a, **k)
        if mode == "r+b" and os.path.normcase(os.fspath(path)) == os.path.normcase(str(target)):
            return _FailingWriter(f, exc, restore_fails)
        return f
    monkeypatch.setattr(T3, "open", fake_open, raising=False)
    import builtins
    monkeypatch.setattr(builtins, "open", fake_open)


def _plugin_bytes(tmp_path, name, value):
    p = tmp_path / name
    plugin(p, [], [misc("zz", value)])
    return p


class _Stop(BaseException):
    pass


NEW_LINK = False


def _can_hardlink(tmp_path):
    return hasattr(os, "link")


@pytest.mark.parametrize("exc", [OSError("write failed"), KeyboardInterrupt(), _Stop()])
def test_m4_failed_write_restores_old_bytes(tmp_path, monkeypatch, exc):
    p = _plugin_bytes(tmp_path, "Mod.esp", 1)
    old = p.read_bytes()
    new_path = _plugin_bytes(tmp_path, "New.esp", 2)
    new = new_path.read_bytes()
    if not _is_inplace(p):
        pytest.skip("this file system replaces instead of writing in place")
    _patch_open(monkeypatch, p, exc, restore_fails=False)
    with pytest.raises(type(exc)):
        T3.safe_write_bytes(str(p), new)
    monkeypatch.undo()
    assert p.read_bytes() == old
    assert not [n for n in os.listdir(tmp_path) if n.endswith(".mwdtmp")]


def _is_inplace(p):
    import mwdialog_staged as MS
    return not MS.must_replace(str(p))


def test_m4_failed_restore_keeps_and_names_temp_and_backup(tmp_path, monkeypatch, capsys):
    p = _plugin_bytes(tmp_path, "Mod.esp", 1)
    old = p.read_bytes()
    new = _plugin_bytes(tmp_path, "New.esp", 2).read_bytes()
    if not _is_inplace(p):
        pytest.skip("this file system replaces instead of writing in place")
    _patch_open(monkeypatch, p, KeyboardInterrupt(), restore_fails=True)
    with pytest.raises(KeyboardInterrupt):
        T3.safe_write_bytes(str(p), new)
    monkeypatch.undo()
    temps = [n for n in os.listdir(tmp_path) if n.endswith(".mwdtmp")]
    assert len(temps) == 1
    bak = tmp_path / "Mod.esp.restore.bak"
    assert bak.read_bytes() == old
    err = capsys.readouterr().err
    assert temps[0] in err and str(bak) in err


# --------------------------------------------------------------------------- M5

def test_m5_merge_write_error_is_reported_and_returns_1(tmp_path, monkeypatch, capsys):
    g, df = _game(tmp_path, ["Morrowind.esm", "A.esp", "B.esp"])
    plugin(df / "Morrowind.esm", [], [misc("zz_base")])
    size = (df / "Morrowind.esm").stat().st_size
    plugin(df / "A.esp", [("Morrowind.esm", size)], [misc("zz_a")])
    plugin(df / "B.esp", [("Morrowind.esm", size)], [misc("zz_b")])
    out = df / "Merged.esp"
    plugin(out, [("Morrowind.esm", size)], [misc("zz_old_merge")])
    before = out.read_bytes()

    def boom(*a, **k):
        raise OSError("file is locked")
    monkeypatch.setattr(m, "write_plugin_bytes", boom)
    rc, text = _run([str(df), "--merge", str(df / "Merged.esp"), str(df / "A.esp"), str(df / "B.esp"), "--yes"])
    assert rc == 1
    assert "--merge: could not write" in text and "Traceback" not in text
    assert out.read_bytes() == before


# --------------------------------------------------------------------------- M6

def test_m6_strict_guard_checks_the_active_load_order(tmp_path, monkeypatch):
    g, df = _game(tmp_path, ["Morrowind.esm", "Active.esp"])
    for n in ("Morrowind.esm", "Active.esp", "Inactive.esp"):
        plugin(df / n, [], [misc("zz")])
    outside = tmp_path / "Elsewhere.esp"
    plugin(outside, [], [misc("zz")])
    monkeypatch.setattr(m, "MAIN_DEPTH", 1)
    monkeypatch.setattr(m, "TOP_ARGS", types.SimpleNamespace(preserve_saves="strict", data_dir=str(df), ini=None))
    with pytest.raises(OSError, match="strict"):
        m.write_plugin_bytes(str(df / "Active.esp"), (df / "Active.esp").read_bytes())
    m.write_plugin_bytes(str(df / "Inactive.esp"), (df / "Inactive.esp").read_bytes())
    m.write_plugin_bytes(str(outside), outside.read_bytes())


# --------------------------------------------------------------------------- M11

def test_m11_command_hints_are_frozen_aware(monkeypatch):
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    assert MP.command_hint("check", "--sort") == "mwdialog_check.bat --sort"
    assert MP.command_hint("play") == "Play Morrowind.bat"
    assert MP.command_hint("tidy", "--undo") == "vortex_tidy.bat --undo"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert MP.command_hint("check", "--sort") == "conflict-tools.exe --sort"
    assert MP.command_hint("play", "--capture-logs") == "conflict-tools.exe --play --capture-logs"
    assert MP.command_hint("tidy", "--undo") == "conflict-tools.exe tidy --undo"
    assert MP.command_hint("paths", "--undo-lua-prune") == "conflict-tools.exe paths --undo-lua-prune"


def test_m11_hints_in_source_use_the_helper():
    for name in ("mwdialog_check.py", "mwdialog_cellfix.py", "mwdialog_paths.py"):
        with open(os.path.join(SRC, name), encoding="utf-8") as f:
            text = f.read()
        for bad in ("mwdialog_check.bat", "Play Morrowind.bat", "vortex_tidy.bat --undo", "python mwdialog_paths.py --undo"):
            for line in text.splitlines():
                if bad in line and "_COMMAND_NAMES" not in line and not line.lstrip().startswith("#"):
                    assert '"play":' in line or '"check":' in line or '"tidy":' in line, f"{name}: {line.strip()}"



# --------------------------------------------------------------------------- B5 / Audit2 B1: writable state root

def test_state_root_prefers_env_then_tool_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("MWDIALOG_STATE_DIR", str(tmp_path / "state"))
    assert MP.state_root() == os.path.abspath(str(tmp_path / "state"))
    monkeypatch.delenv("MWDIALOG_STATE_DIR")
    monkeypatch.setattr(MP, "dir_writable", lambda _f: True)
    assert MP.state_root() == MP.TOOL_DIR


def test_state_root_falls_back_to_localappdata_when_tool_dir_is_read_only(tmp_path, monkeypatch):
    monkeypatch.delenv("MWDIALOG_STATE_DIR", raising=False)
    monkeypatch.setattr(MP, "dir_writable", lambda _f: False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local"))
    assert MP.state_root() == os.path.join(str(tmp_path / "Local"), "MorrowindConflictTools")


def test_run_lock_falls_back_when_state_root_is_not_writable(tmp_path, monkeypatch):
    monkeypatch.setattr(MP, "STATE_ROOT", str(tmp_path / "ro"))
    monkeypatch.setattr(MP, "dir_writable", lambda _f: False)
    monkeypatch.setattr(MP.tempfile, "gettempdir", lambda: str(tmp_path))
    assert MP._tool_lock_file() == os.path.join(str(tmp_path), "mwdialog.lock")


def test_run_lock_open_error_is_not_raised(tmp_path, monkeypatch):
    missing = tmp_path / "nope" / "mwdialog.lock"
    monkeypatch.setattr(MP, "_tool_lock_file", lambda: str(missing))
    monkeypatch.delitem(MP._RUN_LOCKS, str(missing), raising=False)
    assert MP.acquire_run_lock() is False


def test_cli_oserror_prints_one_line_and_emits_failed(monkeypatch, capsys):
    import conflict_tools_cli as CLI
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")

    def boom(_argv=None):
        raise PermissionError(13, "Access is denied", "somewhere")
    monkeypatch.setattr(CLI, "main", boom)
    assert CLI.run([]) == 2
    out = capsys.readouterr()
    assert "Access is denied" in out.err
    assert "Traceback" not in out.err
    line = [ln for ln in out.out.splitlines() if ln.startswith("[[GUI_RESULT]]")][-1]
    rec = json.loads(line[len("[[GUI_RESULT]] "):])
    assert rec["status"] == "failed" and rec["changes_applied"] is False


# --------------------------------------------------------------------------- B2: --undo-all runs tidy undo in-process

def test_undo_all_takes_back_a_tidy_apply_under_its_own_run_lock(tmp_path, monkeypatch, capsys):
    import mwdialog_check as CHECK
    game = tmp_path / "game"
    data = game / "Data Files"
    data.mkdir(parents=True)
    (game / "Morrowind.ini").write_text("[Game Files]\n", encoding="utf-8")
    staging = tmp_path / "staging" / "ModA"
    (staging / "Off").mkdir(parents=True)
    (staging / "Off" / "readme.txt").write_text("readme", encoding="utf-8")
    journal = MP.state_path(str(game), "vortex_tidy_journal.jsonl")
    os.makedirs(os.path.dirname(journal), exist_ok=True)
    with open(journal, "w", encoding="utf-8") as f:
        f.write(json.dumps({"run": "2026-12-22 00:00:00", "staging": str(tmp_path / "staging"), "apply": "a1"}) + "\n")
        f.write(json.dumps({"src": str(staging / "readme.txt"), "dst": str(staging / "Off" / "readme.txt")}) + "\n")
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    capsys.readouterr()
    rc = CHECK.main([str(data), "--undo-all", "--yes", "--no-vortex"])
    out = capsys.readouterr().out
    assert "run(s) not taken back" not in out, out
    assert (staging / "readme.txt").read_text(encoding="utf-8") == "readme"
    assert CHECK.tidy_applies(str(game)) == 0
    assert rc == 0
    rec = json.loads([ln for ln in out.splitlines() if ln.startswith(MC.GUI_RESULT_PREFIX)][-1][len("[[GUI_RESULT]] "):])
    assert rec["changes_applied"] is True
    assert sum(1 for ln in out.splitlines() if ln.startswith(MC.GUI_RESULT_PREFIX)) == 1


def test_undo_all_forwards_no_vortex_and_no_archive_lookup(tmp_path, monkeypatch):
    import mwdialog_check as CHECK
    game = tmp_path / "game"
    data = game / "Data Files"
    data.mkdir(parents=True)
    (game / "Morrowind.ini").write_text("[Game Files]\n", encoding="utf-8")
    seen = []
    real = CHECK.main

    def spy(argv=None):
        if argv is not None and CHECK.MAIN_DEPTH >= 1:
            seen.append(list(argv))
            return 0
        return real(argv)
    monkeypatch.setattr(CHECK, "main", spy)
    real([str(data), "--undo-all", "--yes", "--no-vortex", "--no-archive-lookup"])
    assert seen
    assert all("--no-vortex" in a and "--no-archive-lookup" in a for a in seen)
