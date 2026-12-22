"""Unit tests for the [[GUI_RESULT]] {...} structured completion record emitted when CONFLICT_TOOLS_GUI=1."""
import builtins
import io
import json
import os
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUI_DIR = os.path.join(REPO_ROOT, "gui")
if GUI_DIR not in sys.path:
    sys.path.insert(0, GUI_DIR)

import conflict_tools_cli as CLI
import mwdialog_check as CHECK
import mwdialog_console as MC
import mwdialog_luafix as LUAFIX
import mwdialog_paths as MP
import mwdialog_planfile as PF
import mwdialog_text as MT
import run_summary as RS
import vortex_tidy as TIDY


# --------------------------------------------------------------------------- emit_gui_result & stream passthrough

def test_emit_gui_result_silent_outside_gui_mode(monkeypatch, capsys):
    monkeypatch.delenv("CONFLICT_TOOLS_GUI", raising=False)
    res = MC.emit_gui_result("vortex_tidy", "plan", "completed_ok", changes_applied=False)
    assert res is None
    assert capsys.readouterr().out == ""

    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "0")
    assert MC.emit_gui_result("mwdialog_check", "check", "completed_ok") is None
    assert capsys.readouterr().out == ""


def test_emit_gui_result_emits_valid_single_line_json_and_parses_in_gui(monkeypatch, capsys):
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    res = MC.emit_gui_result(
        "mwdialog_check",
        "check",
        "completed_with_findings",
        reason=None,
        changes_applied=False,
        deployment_required=None,
        findings={"errors": 2, "warnings": 5, "info": 1},
        message="Found 2 errors.",
    )
    out = capsys.readouterr().out
    lines = out.splitlines()
    assert len(lines) == 1
    assert lines[0].startswith(MC.GUI_RESULT_PREFIX)
    parsed = RS.parse_gui_result_line(lines[0])
    assert parsed == res
    assert parsed["tool"] == "mwdialog_check"
    assert parsed["operation"] == "check"
    assert parsed["status"] == "completed_with_findings"
    assert parsed["findings"] == {"errors": 2, "warnings": 5, "info": 1}
    assert parsed["changes_applied"] is False
    assert RS.strip_gui_result_lines("hello\n" + out + "bye\n") == "hello\nbye\n"


def test_emit_gui_result_rejects_invalid_status(monkeypatch):
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    with pytest.raises(ValueError):
        MC.emit_gui_result("vortex_tidy", "plan", "bogus_status")


def test_gui_result_never_wrapped_by_text_writer():
    buf = io.StringIO()
    w = MT._WrapWriter(buf, width=40)
    payload = json.dumps({
        "tool": "vortex_tidy",
        "operation": "apply",
        "status": "completed_ok",
        "reason": None,
        "changes_applied": True,
        "deployment_required": True,
        "message": "A fairly long plain English summary message that exceeds forty characters easily.",
    }, separators=(",", ":"))
    line = f"{MC.GUI_RESULT_PREFIX}{payload}\n"
    w.write(line)
    w.flush()
    assert buf.getvalue() == line
    assert RS.parse_gui_result(buf.getvalue())["status"] == "completed_ok"


def test_full_filter_stream_passes_gui_result_and_flushes_held():
    class FakeFilter:
        def __init__(self):
            self.buf = ["held line\n"]

        def feed(self, line):
            return [line]

        def _flush(self):
            out = list(self.buf)
            self.buf = None
            return out

        def finish(self):
            return []

    raw = io.StringIO()
    fs = CHECK._FullConsoleFilterStream(raw)
    fs._filter = FakeFilter()
    rec_line = f'{MC.GUI_RESULT_PREFIX}{{"tool":"mwdialog_check","operation":"full","status":"completed_ok"}}\n'
    fs.write(rec_line)
    assert raw.getvalue() == "held line\n" + rec_line


# --------------------------------------------------------------------------- vortex_tidy

def test_vortex_tidy_run_lock_emits_blocked_and_gui_summarizes(monkeypatch, capsys):
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    monkeypatch.setattr(MP, "acquire_run_lock", lambda: False)
    rc = TIDY.main(["--apply"])
    assert rc == 1
    out = capsys.readouterr().out
    rec = RS.parse_gui_result(out)
    assert rec is not None
    assert rec["tool"] == "vortex_tidy"
    assert rec["operation"] == "apply"
    assert rec["status"] == "blocked"
    assert rec["reason"] == "run_lock"
    assert rec["changes_applied"] is False
    head, _lines, level = RS.summarize("vortex_tidy", False, rc, out)
    assert head == "Another Conflict Tools run is already in progress."
    assert level == "problem"


def test_vortex_tidy_no_gui_result_when_env_unset(monkeypatch, capsys):
    monkeypatch.delenv("CONFLICT_TOOLS_GUI", raising=False)
    monkeypatch.setattr(MP, "acquire_run_lock", lambda: False)
    assert TIDY.main(["--apply"]) == 1
    assert RS.RESULT_MARKER not in capsys.readouterr().out


def test_vortex_tidy_interrupted_recovery_emits_incomplete(tmp_path, monkeypatch, capsys):
    staging = tmp_path / "staging"
    staging.mkdir()
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    monkeypatch.setattr(MP, "acquire_run_lock", lambda: True)
    monkeypatch.setattr(MP, "acquire_game_lock", lambda *_a, **_k: True)
    monkeypatch.setattr(TIDY, "HERE", str(tmp_path))
    monkeypatch.setattr(TIDY, "read_intent", lambda: {"mod": "fake"})
    monkeypatch.setattr(TIDY, "reconcile_intent", lambda _p: True)
    rc = TIDY.main(["--apply", "--staging", str(staging)])
    assert rc == 1
    out = capsys.readouterr().out
    rec = RS.parse_gui_result(out)
    assert rec is not None
    assert rec["status"] == "incomplete"
    assert rec["reason"] == "interrupted_recovery"
    assert rec["changes_applied"] is False
    head, lines, level = RS.summarize("vortex_tidy", False, rc, out)
    assert head == "This did not finish completely."
    assert any("interrupted" in ln.lower() for ln in lines)
    assert level == "problem"


def test_vortex_tidy_plan_clean_and_with_findings(tmp_path, monkeypatch, capsys):
    staging = tmp_path / "staging"
    staging.mkdir()
    plan_file = tmp_path / "vortex_tidy_plan.txt"
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    monkeypatch.setattr(MP, "acquire_run_lock", lambda: True)
    monkeypatch.setattr(MP, "acquire_game_lock", lambda *_a, **_k: True)
    monkeypatch.setattr(TIDY, "HERE", str(tmp_path))
    monkeypatch.setattr(TIDY, "PLAN", str(plan_file))
    monkeypatch.setattr(TIDY, "mwse_core_due", lambda _h: (False, "", ""))
    monkeypatch.setattr(TIDY, "summary_lines", lambda *a, **k: ["vortex_tidy summary (plan):"])

    # Clean plan
    monkeypatch.setattr(TIDY, "fresh_plan", lambda _a: ("plan\n", ["moves"], [], None, None))
    monkeypatch.setattr(TIDY, "REVIEW", [])
    monkeypatch.setattr(TIDY, "CONVERT", {})
    rc = TIDY.main(["--staging", str(staging)])
    assert rc == 0
    rec = RS.parse_gui_result(capsys.readouterr().out)
    assert rec["status"] == "completed_ok"
    assert rec["operation"] == "plan"
    assert rec["changes_applied"] is False

    # Plan with findings (1 move)
    monkeypatch.setattr(TIDY, "fresh_plan", lambda _a: ("plan\n", ["moves"], [("a", "b", "r")], None, None))
    rc = TIDY.main(["--staging", str(staging)])
    assert rc == 0
    rec = RS.parse_gui_result(capsys.readouterr().out)
    assert rec["status"] == "completed_with_findings"
    assert rec["operation"] == "plan"
    assert rec["changes_applied"] is False


def test_vortex_tidy_apply_cancelled_by_user(tmp_path, monkeypatch, capsys):
    staging = tmp_path / "staging"
    staging.mkdir()
    plan_file = tmp_path / "vortex_tidy_plan.txt"
    mv_lines = TIDY.moves_as_lines([(str(staging / "ModA" / "a"), str(staging / "ModA" / "b"), "reason")], str(staging))
    plan_text = TIDY.compose("\n".join(mv_lines))
    PF.write_atomic(str(plan_file), plan_text)

    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    monkeypatch.setattr(MP, "acquire_run_lock", lambda: True)
    monkeypatch.setattr(MP, "acquire_game_lock", lambda *_a, **_k: True)
    monkeypatch.setattr(TIDY, "HERE", str(tmp_path))
    monkeypatch.setattr(TIDY, "PLAN", str(plan_file))
    monkeypatch.setattr(TIDY, "AUDIT_ROOT", str(tmp_path / "audit"))
    monkeypatch.setattr(TIDY, "read_intent", lambda: None)
    monkeypatch.setattr(TIDY, "mwse_core_due", lambda _h: (False, "", ""))
    monkeypatch.setattr(TIDY, "fresh_plan", lambda _a: (plan_text, ["moves"], [("a", "b", "r")], None, None))
    monkeypatch.setattr(TIDY, "review", lambda _st, mv, assume_keep=False: (mv, []))
    monkeypatch.setattr(TIDY, "CONVERT", {})
    monkeypatch.setattr(builtins, "input", lambda _p="": "n")

    rc = TIDY.main(["--apply", "--no-lua", "--no-assets", "--staging", str(staging)])
    assert rc == 0
    out = capsys.readouterr().out
    rec = RS.parse_gui_result(out)
    assert rec["status"] == "cancelled"
    assert rec["reason"] == "user_cancelled"
    assert rec["changes_applied"] is False
    head, _lines, level = RS.summarize("vortex_tidy", False, rc, out)
    assert head == "Stopped before finishing."
    assert level == "problem"


# --------------------------------------------------------------------------- mwdialog_check

def test_mwdialog_check_run_lock_emits_blocked(monkeypatch, capsys):
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    monkeypatch.setattr(MP, "acquire_run_lock", lambda: False)
    rc = CHECK.main(["--fix"])
    assert rc == 1
    out = capsys.readouterr().out
    rec = RS.parse_gui_result(out)
    assert rec is not None
    assert rec["tool"] == "mwdialog_check"
    assert rec["operation"] == "fix"
    assert rec["status"] == "blocked"
    assert rec["reason"] == "run_lock"
    assert rec["changes_applied"] is False
    head, _lines, level = RS.summarize("mwdialog_check", False, rc, out)
    assert head == "Another Conflict Tools run is already in progress."
    assert level == "problem"


def test_mwdialog_check_no_gui_result_when_env_unset(monkeypatch, capsys):
    monkeypatch.delenv("CONFLICT_TOOLS_GUI", raising=False)
    monkeypatch.setattr(MP, "acquire_run_lock", lambda: False)
    assert CHECK.main(["--fix"]) == 1
    assert RS.RESULT_MARKER not in capsys.readouterr().out


def test_mwdialog_check_completed_ok_and_with_findings(monkeypatch, capsys):
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    monkeypatch.setattr(MP, "acquire_run_lock", lambda: True)

    def fake_ok(_argv):
        CHECK._GUI_RESULT_STATE["findings"] = {"errors": 0, "warnings": 2, "info": 0}
        return 0

    monkeypatch.setattr(CHECK, "_main", fake_ok)
    rc = CHECK.main(["--dry-run"])
    assert rc == 0
    rec = RS.parse_gui_result(capsys.readouterr().out)
    assert rec["status"] == "completed_ok"
    assert rec["operation"] == "check"
    assert rec["findings"] == {"errors": 0, "warnings": 2, "info": 0}
    assert rec["changes_applied"] is False

    def fake_findings(_argv):
        CHECK._GUI_RESULT_STATE["findings"] = {"errors": 3, "warnings": 1, "info": 0}
        return 1

    monkeypatch.setattr(CHECK, "_main", fake_findings)
    rc = CHECK.main(["--dry-run"])
    assert rc == 1
    out = capsys.readouterr().out
    rec = RS.parse_gui_result(out)
    assert rec["status"] == "completed_with_findings"
    assert rec["findings"] == {"errors": 3, "warnings": 1, "info": 0}
    head, lines, level = RS.summarize("mwdialog_check", True, rc, out)
    assert level == "attention"
    assert any("3 errors, 1 warning found." in ln for ln in lines)


def test_mwdialog_check_play_missing_exe_emits_blocked(tmp_path, monkeypatch, capsys):
    data_dir = tmp_path / "Data Files"
    data_dir.mkdir()
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    monkeypatch.setattr(MP, "acquire_run_lock", lambda: True)
    monkeypatch.setattr(MP, "acquire_game_lock", lambda *_a, **_k: True)
    rc = CHECK.main([str(data_dir), "--play"])
    assert rc == 2
    out = capsys.readouterr().out
    rec = RS.parse_gui_result(out)
    assert rec is not None
    assert rec["operation"] == "play"
    assert rec["status"] == "blocked"
    assert rec["reason"] == "missing_game_dir"


# --------------------------------------------------------------------------- mwdialog_luafix

def test_mwdialog_luafix_run_lock_emits_blocked(tmp_path, monkeypatch, capsys):
    mod_dir = tmp_path / "MyMod"
    mod_dir.mkdir()
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    monkeypatch.setattr(LUAFIX, "HERE", str(tmp_path / "game"))
    monkeypatch.setattr(MP, "acquire_run_lock", lambda: False)
    rc = LUAFIX.main([str(mod_dir)])
    assert rc == 1
    out = capsys.readouterr().out
    rec = RS.parse_gui_result(out)
    assert rec is not None
    assert rec["tool"] == "mwdialog_luafix"
    assert rec["operation"] == "plan"
    assert rec["status"] == "blocked"
    assert rec["reason"] == "run_lock"


def test_mwdialog_luafix_apply_no_plan_emits_blocked(tmp_path, monkeypatch, capsys):
    mod_dir = tmp_path / "MyMod"
    mod_dir.mkdir()
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    monkeypatch.setattr(LUAFIX, "HERE", str(tmp_path / "game"))
    monkeypatch.setattr(LUAFIX, "PLAN_FILE", str(tmp_path / "no_plan.txt"))
    monkeypatch.setattr(MP, "acquire_run_lock", lambda: True)
    monkeypatch.setattr(MP, "acquire_game_lock", lambda *_a, **_k: True)
    rc = LUAFIX.main(["--apply", str(mod_dir)])
    assert rc == 2
    out = capsys.readouterr().out
    rec = RS.parse_gui_result(out)
    assert rec["operation"] == "apply"
    assert rec["status"] == "blocked"
    assert rec["reason"] == "no_plan"


def test_mwdialog_luafix_plan_clean_emits_completed_ok(tmp_path, monkeypatch, capsys):
    mod_dir = tmp_path / "MyMod"
    lua_dir = mod_dir / "MWSE" / "mods" / "MyMod"
    lua_dir.mkdir(parents=True)
    (lua_dir / "main.lua").write_text("local x = 1\n", encoding="utf-8")

    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    monkeypatch.setattr(LUAFIX, "HERE", str(tmp_path / "game"))
    monkeypatch.setattr(LUAFIX, "PLAN_FILE", str(tmp_path / "luafix_plan.txt"))
    monkeypatch.setattr(MP, "acquire_run_lock", lambda: True)
    monkeypatch.setattr(MP, "acquire_game_lock", lambda *_a, **_k: True)
    rc = LUAFIX.main(["--no-syntax-check", "--no-cache", str(mod_dir)])
    assert rc == 0
    rec = RS.parse_gui_result(capsys.readouterr().out)
    assert rec["tool"] == "mwdialog_luafix"
    assert rec["operation"] == "plan"
    assert rec["status"] == "completed_ok"
    assert rec["changes_applied"] is False


def test_mwdialog_luafix_json_stdout_suppresses_gui_result(tmp_path, monkeypatch, capsys):
    game_dir = tmp_path / "game"
    data_dir = game_dir / "Data Files"
    data_dir.mkdir(parents=True)
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    rc = LUAFIX.main(["--core-only", "--dry-run", "--no-syntax-check", "--json", "-", str(game_dir)])
    out = capsys.readouterr().out
    assert RS.RESULT_MARKER not in out
    doc = json.loads(out)
    assert doc["tool"] == "mwdialog_luafix"
    assert rc == doc["exit_code"]


# --------------------------------------------------------------------------- conflict_tools_cli unified routing

def test_unified_cli_emits_gui_result_for_tidy_and_check(monkeypatch, capsys):
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    monkeypatch.setattr(MP, "acquire_run_lock", lambda: False)

    assert CLI.main(["tidy", "--apply"]) == 1
    rec1 = RS.parse_gui_result(capsys.readouterr().out)
    assert rec1["tool"] == "vortex_tidy"
    assert rec1["operation"] == "apply"
    assert rec1["status"] == "blocked"
    assert rec1["reason"] == "run_lock"

    assert CLI.main(["--fix"]) == 1
    rec2 = RS.parse_gui_result(capsys.readouterr().out)
    assert rec2["tool"] == "mwdialog_check"
    assert rec2["operation"] == "fix"
    assert rec2["status"] == "blocked"
    assert rec2["reason"] == "run_lock"
