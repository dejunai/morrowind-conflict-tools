"""--fix (Cell Fixes): outdoor references a later plugin put in another cell (mwdialog_crosscell).
Relyn Sarano is the known case: Morrowind.esm places him in Arvel Plantation (2,-6); Concept_Arts_plantations.esp,
at load order slot 396, moves him into Dren Plantation (2,-7) with MVRF/CNDT, and a start script names him. Listed
on every --fix; --cross-cell-unmove cancels the move in the patch. Objects a later plugin positions outside their
cell without moving them there are listed; --cross-cell=clamp pulls them back inside, --cross-cell=move files them
where they stand."""
import struct
import types

import pytest

from conftest import m, plugin, rec, sub, z

RELYN = 0x2F4AE
RELYN_AT = (20370.87, -46537.31, 899.42, 0.0, 0.0, 3.6)
FILLERS = 394                                    # Concept Arts lands at slot 396 (1-based), past 255


def data(pos):
    return sub("DATA", struct.pack("<6f", *pos))


def ref(index, oid, pos, moved_to=None):
    frmr = struct.pack("<I", index)
    head = sub("MVRF", frmr) + sub("CNDT", struct.pack("<ii", *moved_to)) if moved_to else b""
    return head + sub("FRMR", frmr) + sub("NAME", z(oid)) + data(pos)


def cell(x, y, refs, name=""):
    return rec("CELL", sub("NAME", z(name)) + sub("DATA", struct.pack("<Iii", 0, x, y)) + b"".join(refs))


def stat(oid):
    return rec("STAT", sub("NAME", z(oid)) + sub("MODL", z("rock.nif")))


def build(tmp_path):
    d = tmp_path / "Data Files"
    d.mkdir()
    master = [rec("NPC_", sub("NAME", z("relyn sarano")) + sub("FNAM", z("Relyn Sarano")))]
    master += [stat(o) for o in ("rock_a", "lamp_named", "wall_far", "wall_parked", "chair_ok")]
    master += [cell(2, -6, [ref(RELYN, "relyn sarano", RELYN_AT)], "Arvel Plantation"),
               cell(0, 0, [ref(1, "rock_a", (1000, 1000, 50, 0, 0, 0)), ref(2, "lamp_named", (2000, 2000, 50, 0, 0, 0)),
                           ref(3, "wall_far", (3000, 3000, 10, 0, 0, 0)), ref(5, "chair_ok", (5000, 5000, 0, 0, 0, 0))]),
               cell(1, 1, [ref(4, "wall_parked", (9000, 9000, 100, 0, 0, 0))])]
    names = ["Morrowind.esm"]
    mw = [("Morrowind.esm", len(plugin(d / "Morrowind.esm", [], master)))]
    for i in range(FILLERS):
        names.append(f"Filler{i:03d}.esp")
        plugin(d / names[-1], mw, [])
    names.append("Concept_Arts_plantations.esp")
    plugin(d / names[-1], mw, [
        cell(2, -6, [ref((1 << 24) | RELYN, "relyn sarano", (18351.23, -49670.52, 1351.4, 0, 0, 0.985), (2, -7))],
             "Arvel Plantation")])
    names.append("Mover.esp")
    plugin(d / names[-1], mw, [
        cell(0, 0, [ref((1 << 24) | 1, "rock_a", (8292, 1000, 77, 0, 0, 1.5)),        # 100 over into (1, 0)
                    ref((1 << 24) | 2, "lamp_named", (2000, -50, 60, 0, 0, 0)),       # 50 over into (0, -1)
                    ref((1 << 24) | 3, "wall_far", (11192, 3000, 10, 0, 0, 0)),       # 3000 over
                    ref((1 << 24) | 5, "chair_ok", (5100, 5100, 0, 0, 0, 0))]),       # moved, still inside
        cell(1, 1, [ref((1 << 24) | 4, "wall_parked", (0, 0, -5000, 0, 0, 0))])])     # parked at the origin
    names.append("NPC_Schedule(beta).esp")
    plugin(d / names[-1], mw, [
        rec("SCPT", sub("SCHD", z("1gr_arvel_1Script").ljust(32, b"\0") + bytes(20))
            + sub("SCTX", b'begin 1gr_arvel_1Script\n"relyn sarano"->disable\n"lamp_named"->enable\nend\n')),
        rec("SSCR", sub("DATA", z("1")) + sub("NAME", z("1gr_arvel_1Script")))])
    (tmp_path / "Morrowind.ini").write_text("[Game Files]\n" + "".join(f"GameFile{i}={n}\n" for i, n in enumerate(names)))
    m.write_load_order(str(tmp_path), names, "test")
    return d, [(n, str(d / n)) for n in names]


def run(tmp_path, **kw):
    d, plugins = build(tmp_path)
    args = types.SimpleNamespace(data_dir=str(d), dry_run=False, ini=str(tmp_path / "Morrowind.ini"),
                                 fix_log="fix.log", fix=False, **kw)
    m.fix_cell_winners(args, plugins)
    blocks = {}
    patch = d / m.CELL_WINNER_PATCH
    if patch.exists():
        for _o, t, _f, body in m.iter_records(patch.read_bytes()):
            if t == "CELL":
                head, pers, _n0, temp = m.split_cell(body)
                grid = struct.unpack_from("<ii", dict(head)["DATA"], 4)
                for b in pers + temp:
                    blocks[m.cstr(dict(b)["NAME"])] = (grid, b)
    return blocks


def pos_of(b):
    return struct.unpack_from("<6f", dict(b)["DATA"])


def test_listed_only_by_default(tmp_path, capsys):
    assert run(tmp_path) == {}
    out = " ".join(capsys.readouterr().out.split())
    assert "Moved by another plugin: 1" in out
    assert "[HIGH] 'relyn sarano' (morrowind.esm #0x2f4ae) moved by concept_arts_plantations.esp (slot 396)" in out
    assert "from (2, -6) to (2, -7)" in out and "slot 396 > 255" in out and "run by 1gr_arvel_1script" in out
    assert "--cross-cell-unmove" in out
    assert "Outside their cell: 4" in out
    assert out.index("'lamp_named'") < out.index("'rock_a'")          # named by a script: first
    assert "[WARN] 'lamp_named'" in out and "[INFO] 'rock_a'" in out and "100 over" in out
    assert "only --cross-cell=move" in out and "parked at the world's origin" in out
    assert "'chair_ok'" not in out


def test_unmove_cancels_the_move_in_the_patch(tmp_path, capsys):
    blocks = run(tmp_path, cross_cell_unmove=True)
    assert set(blocks) == {"relyn sarano"}
    grid, b = blocks["relyn sarano"]
    assert grid == (2, -6) and [s for s, _d in b][:2] == ["FRMR", "NAME"] and "MVRF" not in dict(b)
    assert pos_of(b) == pytest.approx(RELYN_AT, abs=0.01)                # where its owner put it
    assert "check" in capsys.readouterr().out.lower()


def test_clamp_pulls_back_inside(tmp_path):
    blocks = run(tmp_path, cross_cell="clamp")
    assert set(blocks) == {"rock_a", "lamp_named"}                         # too far and parked: left
    grid, b = blocks["rock_a"]
    assert grid == (0, 0) and "MVRF" not in dict(b)
    assert pos_of(b) == pytest.approx((8128, 1000, 77, 0, 0, 1.5))       # height and rotation kept
    assert pos_of(blocks["lamp_named"][1])[:2] == pytest.approx((2000, 64))


def test_move_files_them_where_they_stand(tmp_path):
    blocks = run(tmp_path, cross_cell="move")
    assert set(blocks) == {"rock_a", "lamp_named", "wall_far"}
    for oid, to in (("rock_a", (1, 0)), ("lamp_named", (0, -1)), ("wall_far", (1, 0))):
        grid, b = blocks[oid]
        assert grid == (0, 0) and b[0][0] == "MVRF" and struct.unpack("<ii", dict(b)["CNDT"]) == to, oid
        assert dict(b)["MVRF"] == dict(b)["FRMR"]
    assert pos_of(blocks["rock_a"][1])[:3] == pytest.approx((8292, 1000, 77))


def test_dry_run_writes_nothing(tmp_path):
    d, plugins = build(tmp_path)
    args = types.SimpleNamespace(data_dir=str(d), dry_run=True, ini=str(tmp_path / "Morrowind.ini"),
                                 fix_log="fix.log", fix=False, cross_cell="move", cross_cell_unmove=True)
    m.fix_cell_winners(args, plugins)
    assert not (d / m.CELL_WINNER_PATCH).exists()


def test_helpers():
    xc = m.XC
    assert xc.grid_of(-1, 8192) == (-1, 1)
    assert xc.over_border(8292, 1000, (0, 0)) == pytest.approx(100)
    assert xc.over_border(100, 100, (0, 0)) == 0
    assert xc.clamp_into((-50, 9000, 5, 1, 2, 3), (0, 0)) == pytest.approx((64, 8128, 5, 1, 2, 3))
