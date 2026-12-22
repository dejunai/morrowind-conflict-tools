"""CT101-02 / B4: [[GUI_RESULT]] changes_applied reports real writes only, never the exit code.
Declined, EOF and no-op runs report false; runs that restored, wrote or turned plugins back on report true.
Temporary folders only."""
import builtins
import io
import json
import os
from collections import OrderedDict

import pytest

import mwdialog_check as CHECK
import mwdialog_console as MC
import mwdialog_paths as MP


def _game(tmp_path, backup=False):
    game = tmp_path / "game"
    data = game / "Data Files"
    data.mkdir(parents=True)
    (game / "Morrowind.ini").write_text("[Game Files]\n", encoding="utf-8")
    if backup:
        (data / "X.esp").write_bytes(b"edited")
        home = game / "mwdialog_backup" / "Data Files"
        home.mkdir(parents=True)
        (home / "X.esp.bak").write_bytes(b"original")
    return game, data


def _result(out):
    lines = [ln for ln in out.splitlines() if ln.startswith(MC.GUI_RESULT_PREFIX)]
    assert lines, out
    return json.loads(lines[-1][len(MC.GUI_RESULT_PREFIX):])


def _run(monkeypatch, capsys, argv, answer=None):
    monkeypatch.setenv("CONFLICT_TOOLS_GUI", "1")
    if answer is not None:
        monkeypatch.setattr(MC, "stdin_interactive", lambda: True)
        import mwdialog_restore as R

        def fake_input(_p=""):
            if answer == "EOF":
                raise EOFError
            return answer
        monkeypatch.setattr(builtins, "input", fake_input)
        monkeypatch.setattr(R._MC, "ask", lambda _p="": None if answer == "EOF" else answer)
    capsys.readouterr()
    try:
        rc = CHECK.main(argv)
    except SystemExit as e:
        rc = e.code
    return rc, _result(capsys.readouterr().out)


def test_restore_all_declined_with_n_reports_no_changes(tmp_path, monkeypatch, capsys):
    _g, data = _game(tmp_path, backup=True)
    rc, rec = _run(monkeypatch, capsys, [str(data), "--restore-all", "--no-vortex"], answer="n")
    assert rec["changes_applied"] is False
    assert (data / "X.esp").read_bytes() == b"edited"


def test_restore_all_declined_with_eof_reports_no_changes(tmp_path, monkeypatch, capsys):
    _g, data = _game(tmp_path, backup=True)
    rc, rec = _run(monkeypatch, capsys, [str(data), "--restore-all", "--no-vortex"], answer="EOF")
    assert rec["changes_applied"] is False
    assert (data / "X.esp").read_bytes() == b"edited"


def test_restore_all_with_no_backups_reports_no_changes(tmp_path, monkeypatch, capsys):
    _g, data = _game(tmp_path)
    rc, rec = _run(monkeypatch, capsys, [str(data), "--restore-all", "--yes", "--no-vortex"])
    assert rc == 0
    assert rec["changes_applied"] is False


def test_restore_all_completed_reports_changes(tmp_path, monkeypatch, capsys):
    _g, data = _game(tmp_path, backup=True)
    rc, rec = _run(monkeypatch, capsys, [str(data), "--restore-all", "--yes", "--no-vortex"])
    assert rc == 0
    assert (data / "X.esp").read_bytes() == b"original"
    assert rec["changes_applied"] is True


def test_restore_all_already_original_reports_no_changes(tmp_path, monkeypatch, capsys):
    _g, data = _game(tmp_path, backup=True)
    _run(monkeypatch, capsys, [str(data), "--restore-all", "--yes", "--no-vortex"])
    rc, rec = _run(monkeypatch, capsys, [str(data), "--restore-all", "--yes", "--no-vortex"])
    assert rec["changes_applied"] is False


def test_undo_all_noop_reports_no_changes(tmp_path, monkeypatch, capsys):
    _g, data = _game(tmp_path)
    rc, rec = _run(monkeypatch, capsys, [str(data), "--undo-all", "--yes", "--no-vortex"])
    assert rc == 0
    assert rec["operation"] == "undo_all"
    assert rec["changes_applied"] is False


def test_undo_all_declined_reports_no_changes(tmp_path, monkeypatch, capsys):
    _g, data = _game(tmp_path, backup=True)
    rc, rec = _run(monkeypatch, capsys, [str(data), "--undo-all", "--no-vortex"], answer="n")
    assert rec["changes_applied"] is False
    assert (data / "X.esp").read_bytes() == b"edited"


def test_undo_all_completed_reports_changes(tmp_path, monkeypatch, capsys):
    _g, data = _game(tmp_path, backup=True)
    rc, rec = _run(monkeypatch, capsys, [str(data), "--undo-all", "--yes", "--no-vortex"])
    assert (data / "X.esp").read_bytes() == b"original"
    assert rec["changes_applied"] is True


def _redundant_off(game, data):
    (data / "Kept.esp").write_bytes(b"kept")
    (data / "Dup.esp").write_bytes(b"dup")
    CHECK.write_redundant(str(game), OrderedDict([("Dup.esp", ("Kept.esp", "test"))]), set())


def test_redundant_undo_noop_reports_no_changes(tmp_path, monkeypatch, capsys):
    _g, data = _game(tmp_path)
    rc, rec = _run(monkeypatch, capsys, [str(data), "--redundant-undo", "--no-vortex"])
    assert rec["changes_applied"] is False


def test_redundant_undo_completed_reports_changes(tmp_path, monkeypatch, capsys):
    game, data = _game(tmp_path)
    _redundant_off(game, data)
    rc, rec = _run(monkeypatch, capsys, [str(data), "--redundant-undo", "--no-vortex"])
    assert rc == 0, rc
    assert rec["changes_applied"] is True


def test_redundant_undo_declined_by_strict_reports_no_changes(tmp_path, monkeypatch, capsys):
    game, data = _game(tmp_path)
    _redundant_off(game, data)
    rc, rec = _run(monkeypatch, capsys, [str(data), "--redundant-undo", "--preserve-saves=strict", "--no-vortex"])
    assert rec["changes_applied"] is False


@pytest.mark.parametrize("flag", ["--merge", "--patch-esm", "--add-all-esp", "--remove-unused-masters",
                                  "--cell-conflicts", "--disable-mismatched"])
def test_save_affecting_switches_are_not_plain_checks(flag):
    import argparse
    args = argparse.Namespace(**{flag[2:].replace("-", "_"): ["Out.esp", "In.esp"] if flag == "--merge" else True})
    assert CHECK._infer_gui_operation(args) == "fix"
    assert CHECK._infer_gui_operation(args, dry_run=True) == "fix"
    assert CHECK._infer_gui_operation(None, [flag]) == "fix"


def test_add_all_esp_noop_reports_no_changes(tmp_path, monkeypatch, capsys):
    game, data = _game(tmp_path)
    (data / "Morrowind.esm").write_bytes(b"TES3")
    (game / "Morrowind.ini").write_text("[Game Files]\nGameFile0=Morrowind.esm\n", encoding="utf-8")
    (game / "mwdialog_load_order.txt").write_text("Morrowind.esm\n", encoding="utf-8")
    rc, rec = _run(monkeypatch, capsys, [str(data), "--add-all-esp", "--no-vortex", "--no-archive-lookup"])
    assert rec["operation"] != "check"
    # creating mwdialog_load_order.txt from Morrowind.ini is a real write; once it exists, nothing changes
    again = _run(monkeypatch, capsys, [str(data), "--add-all-esp", "--no-vortex", "--no-archive-lookup"])[1]
    assert again["changes_applied"] is False


def test_merge_write_reports_changes(tmp_path, monkeypatch, capsys):
    game, data = _game(tmp_path)
    rc, rec = _run(monkeypatch, capsys, [str(data), "--merge", str(data / "Merged.esp"), "--no-vortex"])
    # a refused or failed merge writes nothing
    if not (data / "Merged.esp").exists():
        assert rec["changes_applied"] is False
    else:
        assert rec["changes_applied"] is True


def test_changes_applied_is_never_inferred_from_exit_code():
    import inspect
    src = inspect.getsource(CHECK.main)
    assert "rc in (None, 0, 1)" not in src
