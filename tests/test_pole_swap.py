"""abot's Water Life: fishing poles become his Fishing Rod (mwdialog_itemswap) - the Multipatch's NPCs,
containers and leveled lists, and Cell Fixes' placed poles (turned, moved and scaled from the two models)."""
import math
import random
import struct
import types

import pytest

from conftest import _load, m, lev, plugin, rec, sub, z

IS = _load("mwdialog_itemswap")
FT = _load("mwdialog_footing")

ICON = "m\\Misc_De_Fishing_Pole.tga"
RULES = IS.parse_swaps(IS.DEFAULT_SWAPS_TEXT)


def _rod():
    wpdt = struct.pack("<fIHHffHBBBBBBI", 1.5, 100, 0, 700, 0.55, 10.0, 0, 0, 1, 0, 1, 0, 1, 0)
    return rec("WEAP", sub("NAME", z("ab01wlFishingRod")) + sub("MODL", z("abot\\rod.nif"))
               + sub("FNAM", z("Fishing Rod")) + sub("WPDT", wpdt) + sub("ITEX", z(ICON)))


def _pole(oid, icon=ICON, model="m\\Misc_De_Fishing_Pole.NIF"):
    return rec("MISC", sub("NAME", z(oid)) + sub("MODL", z(model)) + sub("FNAM", z("Fishing Pole"))
               + sub("MCDT", struct.pack("<fii", 1.0, 5, 0)) + sub("ITEX", z(icon)))


def _npc(oid, items, services=0):
    aidt = struct.pack("<BBBBBBBBI", 30, 0, 0, 0, 0, 0, 0, 0, services)
    return rec("NPC_", sub("NAME", z(oid)) + sub("FNAM", z(oid)) + sub("RNAM", z("Dark Elf"))
               + sub("CNAM", z("Commoner")) + b"".join(sub("NPCO", struct.pack("<i", c) + i.encode().ljust(32, b"\0"))
                                                       for i, c in items) + sub("AIDT", aidt))


def _cont(oid, items):
    return rec("CONT", sub("NAME", z(oid)) + sub("MODL", z("o\\crate.nif")) + sub("CNDT", struct.pack("<f", 100.0))
               + sub("FLAG", struct.pack("<I", 8)) + b"".join(
                   sub("NPCO", struct.pack("<i", c) + i.encode().ljust(32, b"\0")) for i, c in items))


def _script(name, text):
    return rec("SCPT", sub("SCHD", name.encode().ljust(32, b"\0") + bytes(20)) + sub("SCTX", text.encode()))


def _npco(raw):
    return [(struct.unpack_from("<i", d)[0], m.cstr(d[4:36])) for n, d in m.iter_subs(raw[16:]) if n == "NPCO"]


def _write(tmp_path, files):
    """files: [(name, masters [(name, size)], records)] -> [(name, path)]"""
    data = tmp_path / "Data Files"
    data.mkdir(exist_ok=True)
    out = []
    for name, masters, records in files:
        plugin(data / name, masters, records)
        out.append((name, str(data / name)))
    return out


# ---- detection and the plan

def test_nothing_without_water_life(tmp_path):
    plugins = _write(tmp_path, [("Morrowind.esm", [], [_pole("misc_de_fishing_pole"),
                                                       _npc("fisher", [("misc_de_fishing_pole", 1)])])])
    assert IS.plan_swaps(plugins, rules=RULES) is None


def test_a_deleted_rod_is_no_rod(tmp_path):
    plugins = _write(tmp_path, [("Morrowind.esm", [], [_pole("misc_de_fishing_pole")]),
                                ("abotWaterLife.esm", [], [_rod()]),
                                ("Gone.esp", [], [rec("WEAP", sub("NAME", z("ab01wlFishingRod")) + sub("DELE", bytes(4)),
                                                      0x20)])])
    assert IS.plan_swaps(plugins, rules=RULES) is None


def test_the_poles_are_matched_by_the_rods_icon_and_quest_poles_left(tmp_path):
    plugins = _write(tmp_path, [
        ("Morrowind.esm", [], [_pole("misc_de_fishing_pole"), _pole("misc_spoon", icon="m\\spoon.tga",
                                                                    model="m\\spoon.nif")]),
        ("abotWaterLife.esm", [], [_rod()]),
        ("Docks.esp", [], [_pole("*misc_de_fishing_pole_DOCK", icon="m\\other.tga")]),   # same model
        ("AFFresh.esm", [], [_pole("AF_galyn_fishing_pole")]),                            # protected
        ("Quest.esp", [], [_pole("quest_pole"), _script("q_sc", 'if ( player->GetItemCount "quest_pole" )')]),
        ("Cyr_Main.ESM", [], [_script("well_sc", "player->GetItemCount misc_de_fishing_pole >= 1")]),
    ])
    plan = IS.plan_swaps(plugins, rules=RULES)
    assert plan.rod == "ab01wlFishingRod"
    assert set(plan.from_ids) == {"misc_de_fishing_pole", "*misc_de_fishing_pole_dock"}
    assert "protected" in plan.skipped["af_galyn_fishing_pole"]
    assert "quest.esp" in plan.skipped["quest_pole"]
    assert "misc_spoon" not in plan.from_ids and "misc_spoon" not in plan.skipped


def test_item_swaps_txt_rules(tmp_path):
    rules = IS.parse_swaps("protect = misc_de_fishing_pole ; no\nskip-origin = Some.esp\nswap = misc_spoon\n")
    assert rules == {"protect": {"misc_de_fishing_pole"}, "skip-origin": {"some.esp"}, "swap": {"misc_spoon"}}
    plugins = _write(tmp_path, [("Morrowind.esm", [], [_pole("misc_de_fishing_pole"),
                                                       _pole("misc_spoon", icon="x.tga", model="x.nif")]),
                                ("abotWaterLife.esm", [], [_rod()])])
    plan = IS.plan_swaps(plugins, rules=rules)
    assert set(plan.from_ids) == {"misc_spoon"}


def test_the_rules_file_is_written_once_and_not_on_a_dry_run(tmp_path, monkeypatch):
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setattr(IS.MPATH, "READ_ONLY", True)
    IS.read_swaps(str(game), create=True)
    assert not (game / IS.SWAPS_FILE).exists()
    monkeypatch.setattr(IS.MPATH, "READ_ONLY", False)
    rules = IS.read_swaps(str(game), create=True)
    assert (game / IS.SWAPS_FILE).read_bytes()[:3] != b"\xef\xbb\xbf"
    assert "am_fishingpole" in rules["protect"] and "cyr_main.esm" in rules["skip-origin"]


# ---- inventories and leveled lists

def _plan(tmp_path, extra=()):
    plugins = _write(tmp_path, [("Morrowind.esm", [], [_pole("misc_de_fishing_pole")]),
                                ("abotWaterLife.esm", [], [_rod()])] + list(extra))
    return IS.plan_swaps(plugins, rules=RULES), plugins


def test_counts_and_restocking_signs_are_kept(tmp_path):
    plan, _p = _plan(tmp_path)
    raw = _npc("trader", [("misc_de_fishing_pole", -4), ("gold_001", 10), ("misc_de_fishing_pole", 2),
                          ("ab01wlFishingRod", 1)], services=0x400)
    new, n = IS.swap_record(raw, plan)
    assert n == 2
    assert _npco(new) == [(-4, "ab01wlFishingRod"), (10, "gold_001"), (3, "ab01wlFishingRod")]
    assert new[8:16] == raw[8:16]                       # flags kept
    assert struct.unpack_from("<I", new, 4)[0] == len(new) - 16
    again, n2 = IS.swap_record(new, plan)               # idempotent: nothing left to swap
    assert again is None and n2 == 0


def test_leveled_list_entries_keep_their_level(tmp_path):
    plan, _p = _plan(tmp_path)
    raw = rec("LEVI", lev(["misc_de_fishing_pole", "misc_spoon"], name=b"junk"))
    new, n = IS.swap_record(raw, plan)
    ents = [(nm, d) for nm, d in m.iter_subs(new[16:]) if nm in ("INAM", "INTV")]
    assert n == 1 and m.cstr(ents[0][1]) == "ab01wlFishingRod" and ents[1] == ("INTV", struct.pack("<H", 1))
    assert m.cstr(ents[2][1]) == "misc_spoon"


def test_multipatch_swaps_winners_merged_records_and_skips_cyr_main(tmp_path):
    plan, plugins = _plan(tmp_path, [
        ("TR_Mainland.esm", [], [_npc("tr_fisher", [("misc_de_fishing_pole", 1)]),
                                 _cont("tr_crate", [("misc_de_fishing_pole", 1)]),
                                 _npc("tr_merchant", [("misc_de_fishing_pole", -1)], services=0x400)]),
        ("Cyr_Main.ESM", [], [_npc("pc_trader", [("misc_de_fishing_pole", -3)], services=0x401)]),
        ("Loot.esp", [], [rec("LEVI", lev(["misc_de_fishing_pole"], name=b"junk"))]),
    ])
    merged = rec("NPC_", _npc("tr_fisher", [("misc_de_fishing_pole", 1), ("gold_001", 5)])[16:])
    recs, notes, left = IS.apply_inventory_swaps([merged], plugins, plan)
    by = {(r[:4].decode(), m.cstr(m.first_sub(r[16:], b"NAME"))): r for r in recs}
    assert _npco(by[("NPC_", "tr_fisher")]) == [(1, "ab01wlFishingRod"), (5, "gold_001")]   # the merged one
    assert _npco(by[("CONT", "tr_crate")]) == [(1, "ab01wlFishingRod")]
    assert ("NPC_", "pc_trader") not in by and any("cyr_main.esm" in x for x in left)
    assert ("LEVI", "junk") in by
    assert any("tr_merchant" in n and "doesn't trade weapons" in n for n in notes)
    assert len(recs) == 4


# ---- the pose: the rod laid over the pole

def _pole_points():
    """A pole along z, thick at its base (z -64) and thin at its tip."""
    pts = []
    for i in range(17):
        zz = -64 + i * 8
        r = 4 - 3 * i / 16
        pts += [(r, 0, zz), (-r, 0, zz), (0, r, zz), (0, -r, zz)]
    return pts


def _rod_points(pole, k, rot, t):
    """The rod's model: the pole's points such that pole = k * rot(rod) + t."""
    inv = tuple(tuple(rot[j][i] for j in range(3)) for i in range(3))
    return [IS.mat_vec(inv, tuple((p[i] - t[i]) / k for i in range(3))) for p in pole]


ROT_Y_TO_Z = ((1, 0, 0), (0, 0, -1), (0, 1, 0))         # the rod lies along y, the pole stands along z


def test_angles_round_trip():
    rnd = random.Random(7)
    for _ in range(200):
        a = tuple(rnd.uniform(0, 2 * math.pi) for _ in range(3))
        got = IS.matrix_angles(IS.ref_matrix(*a))
        m1, m2 = IS.ref_matrix(*a), IS.ref_matrix(*got)
        assert all(abs(m1[i][j] - m2[i][j]) < 1e-9 for i in range(3) for j in range(3))


def test_ref_matrix_is_how_to_world_turns():
    pos = (10.0, 20.0, 30.0, 0.3, 1.1, 2.5)
    place = FT.to_world(pos, 1.5)
    mm = IS.ref_matrix(*pos[3:])
    for p in ((1, 2, 3), (-5, 0.5, 7)):
        a = place(p)
        b = tuple(pos[i] + 1.5 * v for i, v in enumerate(IS.mat_vec(mm, p)))
        assert all(abs(a[i] - b[i]) < 1e-9 for i in range(3))


def test_fit_finds_the_turn_scale_and_shift():
    pole = _pole_points()
    rod = _rod_points(pole, 1.3, ROT_Y_TO_Z, (-1.5, 0.0, -47.0))
    fit, why = IS.fit_pose(rod, pole)
    assert why is None
    assert fit.rot == ROT_Y_TO_Z and abs(fit.k - 1.3) < 1e-6
    assert all(abs(a - b) < 1e-6 for a, b in zip(fit.t, (-1.5, 0.0, -47.0)))


def test_a_pole_the_same_at_both_ends_is_unsure():
    pole = [(r, 0, zz) for zz in range(-64, 65, 8) for r in (2, -2)] + \
        [(0, r, zz) for zz in range(-64, 65, 8) for r in (2, -2)]
    rod = _rod_points(pole, 1.0, ROT_Y_TO_Z, (0, 0, 0))
    fit, why = IS.fit_pose(rod, pole)
    assert fit is None and "which end" in why


def test_unlike_models_are_unsure():
    pole = _pole_points()
    blob = [(x, y, zz) for x in (-30, 30) for y in (-30, 30) for zz in (-5, 5)]
    assert IS.fit_pose(blob, pole)[0] is None


@pytest.mark.parametrize("pos,scale", [((100.0, 200.0, 50.0, 0.0, 0.0, 0.0), 1.0),
                                       ((-5000.0, 70.0, 300.0, 0.2, 6.1, 1.7), 1.0),
                                       ((10.0, 10.0, 10.0, 6.18, 0.1, 3.0), 1.2)])
def test_the_converted_rod_fills_the_poles_space(pos, scale):
    pole = _pole_points()
    rod = _rod_points(pole, 1.3, ROT_Y_TO_Z, (-1.5, 0.0, -47.0))
    fit, _why = IS.fit_pose(rod, pole)
    new_pos, new_scale = IS.convert_pose(pos, scale, fit)
    old_w, new_w = FT.to_world(pos, scale), FT.to_world(new_pos, new_scale)
    for p_pole, p_rod in zip(pole, rod):              # every point lands where its pole point was
        a, b = old_w(p_pole), new_w(p_rod)
        assert all(abs(a[i] - b[i]) < 1e-3 for i in range(3))
    # the base (thick end) stays at the base, the tip at the tip
    assert abs(new_w(rod[0])[2] - old_w(pole[0])[2]) < 1e-3
    assert IS.world_box(rod, new_pos, new_scale) == pytest.approx(IS.world_box(pole, pos, scale), abs=1e-3)


def test_a_scale_the_game_cant_take_is_left():
    pole = _pole_points()
    fit, _ = IS.fit_pose(_rod_points(pole, 1.3, ROT_Y_TO_Z, (0, 0, -40)), pole)
    assert IS.convert_pose((0, 0, 0, 0, 0, 0), 1.9, fit) is None


# ---- Cell Fixes: placed poles

class _FakePoses:
    def __init__(self, read, plan):
        pole = _pole_points()
        self.fitted = IS.fit_pose(_rod_points(pole, 1.3, ROT_Y_TO_Z, (-1.5, 0.0, -47.0)), pole)

    def fit(self, pole_id):
        return self.fitted


def _cell(name, grid, *refs):
    return rec("CELL", sub("NAME", z(name)) + sub("DATA", struct.pack("<Iii", 0, *grid)) + b"".join(refs))


def _ref(index, oid, x, scale=None):
    return (sub("FRMR", struct.pack("<I", index)) + sub("NAME", z(oid))
            + (sub("XSCL", struct.pack("<f", scale)) if scale else b"")
            + sub("DATA", struct.pack("<6f", x, -70000.0, 200.0, 0.0, 0.0, 1.3)))


def _cell_setup(tmp_path, rod=True):
    data = tmp_path / "Data Files"
    data.mkdir()
    size = len(plugin(data / "Master.esm", [], [_pole("misc_de_fishing_pole"),
                                                 _cell("Seyda Neen", (-2, -9), _ref(1, "misc_de_fishing_pole", -10000.0),
                                                       _ref(2, "barrel", -9000.0))]))
    mast = [("Master.esm", size)]
    files = [("abotWaterLife.esm", [], [_rod()] if rod else [misc_rec()])]
    files += [("Mod.esp", mast, [_cell("Seyda Neen", (-2, -9),
                                       _ref((1 << 24) | 1, "misc_de_fishing_pole", -9900.0, 1.1),
                                       _ref((1 << 24) | 2, "barrel", -9100.0),
                                       _ref(3, "misc_de_fishing_pole", -8000.0))]),   # its own pole
              ("Cyr_Main.ESM", mast, [_cell("Anvil", (-120, -55), _ref(1, "misc_de_fishing_pole", -500.0))])]
    for name, masters, records in files:
        plugin(data / name, masters, records)
    order = ["Master.esm", "abotWaterLife.esm", "Mod.esp", "Cyr_Main.ESM"]
    (tmp_path / "Morrowind.ini").write_text("[Game Files]\n" + "".join(f"GameFile{i}={n}\n" for i, n in enumerate(order)))
    m.write_load_order(str(tmp_path), order, "test")
    args = types.SimpleNamespace(data_dir=str(data), dry_run=False, ini=str(tmp_path / "Morrowind.ini"),
                                 fix_log="fix.log", fix=False)
    return data, args, order


def misc_rec():
    return rec("MISC", sub("NAME", z("something_else")) + sub("MODL", z("m\\x.nif")))


def _refs(data):
    """{(master, index): (object, x, scale)} of the Cell Fixes patch's references."""
    out = data / m.CELL_WINNER_PATCH
    if not out.exists():
        return {}
    raw = out.read_bytes()
    masters = m.plugin_masters(raw)
    found = {}
    for _o, tag, _f, body in m.iter_records(raw):
        if tag != "CELL":
            continue
        _head, pers, _n0, temp = m.split_cell(body)
        for blk in pers + temp:
            v = struct.unpack_from("<I", next(d for s, d in blk if s == "FRMR"))[0]
            name = m.cstr(next(d for s, d in blk if s == "NAME"))
            dd = next(d for s, d in blk if s == "DATA")
            sc = next((struct.unpack("<f", d)[0] for s, d in blk if s == "XSCL"), 1.0)
            found[(masters[(v >> 24) - 1], v & 0xFFFFFF)] = (name, struct.unpack_from("<6f", dd), sc)
    return found


def test_placed_poles_become_the_rod_and_cyr_main_is_left(tmp_path, monkeypatch):
    monkeypatch.setattr(m.IS, "PoseCache", _FakePoses)
    data, args, order = _cell_setup(tmp_path)
    m.fix_cell_winners(args, [(n, str(data / n)) for n in order])
    refs = _refs(data)
    name, pos, scale = refs[("Master.esm", 1)]          # the master's pole, as Mod.esp last left it
    assert name == "ab01wlFishingRod"
    assert scale == pytest.approx(1.1 * 1.3, abs=1e-5)
    pole = _pole_points()
    rod = _rod_points(pole, 1.3, ROT_Y_TO_Z, (-1.5, 0.0, -47.0))
    old = (-9900.0, -70000.0, 200.0, 0.0, 0.0, 1.3)
    assert IS.world_box(rod, pos, scale) == pytest.approx(IS.world_box(pole, old, 1.1), abs=1e-2)
    assert refs[("Mod.esp", 3)][0] == "ab01wlFishingRod"
    assert ("Master.esm", 2) not in refs                # the barrel
    assert ("Cyr_Main.ESM", 1) not in refs              # skip-origin


def test_the_master_index_names_the_right_plugin(tmp_path, monkeypatch):
    monkeypatch.setattr(m.IS, "PoseCache", _FakePoses)
    data, args, order = _cell_setup(tmp_path)
    m.fix_cell_winners(args, [(n, str(data / n)) for n in order])
    raw = (data / m.CELL_WINNER_PATCH).read_bytes()
    masters = [x.lower() for x in m.plugin_masters(raw)]
    seen = set()
    for _o, tag, _f, body in m.iter_records(raw):
        if tag == "CELL":
            for blk in m.split_cell(body)[1]:
                v = struct.unpack_from("<I", blk[0][1])[0]
                assert v >> 24 >= 1                     # 0 would be the patch's own object
                seen.add((masters[(v >> 24) - 1], v & 0xFFFFFF))
    assert seen == {("master.esm", 1), ("mod.esp", 3)}


def test_a_second_run_with_its_own_patch_loaded_gives_the_same(tmp_path, monkeypatch):
    monkeypatch.setattr(m.IS, "PoseCache", _FakePoses)
    data, args, order = _cell_setup(tmp_path)
    m.fix_cell_winners(args, [(n, str(data / n)) for n in order])
    first = _refs(data)
    order = order + [m.CELL_WINNER_PATCH]
    m.write_load_order(str(tmp_path), order, "test")
    m.fix_cell_winners(args, [(n, str(data / n)) for n in order])
    assert _refs(data) == first


def test_without_water_life_or_with_no_pole_swap_nothing_is_placed(tmp_path, monkeypatch):
    monkeypatch.setattr(m.IS, "PoseCache", _FakePoses)
    data, args, order = _cell_setup(tmp_path, rod=False)
    m.fix_cell_winners(args, [(n, str(data / n)) for n in order])
    assert not any(v[0] == "ab01wlFishingRod" for v in _refs(data).values())


def test_no_pole_swap_flag(tmp_path, monkeypatch):
    monkeypatch.setattr(m.IS, "PoseCache", _FakePoses)
    data, args, order = _cell_setup(tmp_path)
    args.no_pole_swap = True
    m.fix_cell_winners(args, [(n, str(data / n)) for n in order])
    assert not any(v[0] == "ab01wlFishingRod" for v in _refs(data).values())


def test_unsure_models_leave_placed_poles(tmp_path, monkeypatch):
    class Unsure(_FakePoses):
        def fit(self, pole_id):
            return None, "a model could not be read"
    monkeypatch.setattr(m.IS, "PoseCache", Unsure)
    data, args, order = _cell_setup(tmp_path)
    m.fix_cell_winners(args, [(n, str(data / n)) for n in order])
    assert not any(v[0] == "ab01wlFishingRod" for v in _refs(data).values())
