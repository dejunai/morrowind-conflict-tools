"""--update-saves, phase 1: the report of what saved games need (nothing is written)."""
import os
import struct

from conftest import m, plugin, rec, sub, tes3, z, _load

MS = _load("mwdialog_saves")


def scpt(name, shorts, longs, floats):
    return rec("SCPT", sub("SCHD", name.encode().ljust(32, b"\0") + struct.pack("<5I", shorts, longs, floats, 0, 0)))


def cell(name, refs):
    """refs: [(frmr bytes, extra subrecords)]."""
    return rec("CELL", sub("NAME", z(name)) + sub("DATA", struct.pack("<3I", 1, 0, 0))
               + b"".join(sub("FRMR", f) + sub("NAME", z("thing")) + extra for f, extra in refs))


def game(tmp_path):
    df = tmp_path / "Data Files"
    (tmp_path / "Saves").mkdir(parents=True)
    df.mkdir()
    plugin(df / "Base.esm", [], [scpt("grows", 2, 0, 1), scpt("same", 1, 0, 0)])
    plugin(df / "Kept.esp", [("Base.esm", 1)], [])
    # Cell Fixes deletes Base.esm's reference 7
    plugin(df / m.CELL_WINNER_PATCH, [("Base.esm", 1)],
           [cell("Here", [(struct.pack("<I", (1 << 24) | 7), sub("DELE", b"\0" * 4))])])
    (tmp_path / "mwdialog_merged.txt").write_text("[Merged.esp]\nGoneA.esp\n")
    return df


def save(path, masters, cells, extra=(), mtime=None):
    data = tes3(masters) + b"".join(cells) + b"".join(extra)
    path.write_bytes(data)
    if mtime:
        os.utime(path, (mtime, mtime))


def test_report_finds_gone_plugins_deleted_refs_and_script_locals(tmp_path):
    df = game(tmp_path)
    base_size = (df / "Base.esm").stat().st_size
    masters = [("Base.esm", base_size), ("GoneA.esp", 5), ("Other.esp", 5), ("Kept.esp", 999)]
    refs = [(struct.pack("<I", (1 << 24) | 7), b""),                       # Cell Fixes deletes it: comes back
            (struct.pack("<I", (1 << 24) | 8), b""),
            (struct.pack("<II", 2, 3), b""),                                # wide form: GoneA.esp's ref 3
            (struct.pack("<I", (2 << 24) | 4), sub("DELE", b"\0" * 4)),
            (struct.pack("<I", (3 << 24) | 1), sub("SCRI", z("grows")) + sub("SLCS", struct.pack("<3I", 1, 0, 1)))]
    globals_ = [rec("SCPT", sub("SCHD", b"same".ljust(52, b"\0")) + sub("SLCS", struct.pack("<3I", 1, 0, 0))),
                rec("SCPT", sub("SCHD", b"gone".ljust(52, b"\0")) + sub("SLCS", struct.pack("<3I", 0, 0, 0)))]
    p = tmp_path / "Saves" / "a.ess"
    save(p, masters, [cell("Here", refs)], globals_)

    s = MS.read_save(str(p))
    assert s["masters"][0] == ("Base.esm", base_size)
    assert (2, 3) in s["refs"] and s["refs"][(2, 4)] is True
    order = [(n, str(df / n)) for n in ("Base.esm", "Kept.esp", m.CELL_WINNER_PATCH)]
    cur = MS.current_state(order, str(df), str(tmp_path), set(s["locals"]))
    a = MS.assess(s, cur)
    assert a["missing"] == [("GoneA.esp", "merged into Merged.esp", 2), ("Other.esp", "not in the load order", 1)]
    assert a["resized"] == ["Kept.esp"]
    assert a["deleted"] == 1
    assert a["short"] == ["grows"] and a["other"] == [] and a["gone_scripts"] == ["gone"]


def test_cli_picks_newest_saves_and_writes_nothing(tmp_path, capsys):
    df = game(tmp_path)
    for i in range(3):
        save(tmp_path / "Saves" / f"s{i}.ess", [("Base.esm", 1)], [], mtime=1_000_000 + i)
    before = {q: q.read_bytes() for q in (tmp_path / "Saves").iterdir()}
    args = [str(df), "--plugins", "Base.esm", "--no-vortex"]
    assert m.main(args + ["--update-saves", "2"]) == 0
    out = capsys.readouterr().out
    assert "s2.ess" in out and "s1.ess" in out and "s0.ess" not in out
    assert m.main(args + ["--update-saves=all"]) == 0
    assert "s0.ess" in capsys.readouterr().out
    assert m.main(args + ["--update-saves", "0"]) == 2
    assert {q: q.read_bytes() for q in (tmp_path / "Saves").iterdir()} == before
