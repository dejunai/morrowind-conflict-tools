"""mwdialog_itemswap.py - with abot's Water Life active, the fishing poles other mods place, sell and hand out
become his Fishing Rod. His fish only answer to that one object (their scripts test HitAttemptOnMe on its id),
so a plain fishing pole can never catch anything; the rod is a short blade the player equips.

  - the Multipatch: every NPC, container and item leveled list whose winning version carries a pole gets the
    rod in its place (count and sign kept: a merchant's restocking -1 stays -1)
  - Cell Fixes: every placed pole becomes the rod, turned, moved and scaled so it fills the space the pole did
    (worked out from the two models: the rod's model lies along another axis than the pole's). When the models
    can't be read or matched with confidence, placed poles are left as they are.

Left alone: poles named by a script or dialogue (a quest checks or takes that exact item), the ids listed as
protect in item_swaps.txt, and whatever the plugins listed as skip-origin made (Cyr_Main's Anvil quests ask for
the plain pole). --no-pole-swap turns the whole thing off.
"""
import math
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mwdialog_redundant import OUR_PATCHES  # noqa: E402
from mwdialog_tes3 import (  # noqa: E402
    ENC, MW_ERRORS, FormatError, cstr, first_sub, iter_records, iter_subs, pack_sub, read_plugin_bytes)
import mwdialog_paths as MPATH  # noqa: E402

ROD_ID = "ab01wlfishingrod"                     # abot's Water Life: the only object his fish answer to
SWAPS_FILE = "item_swaps.txt"
SWAP_TAGS = ("NPC_", "CONT", "LEVI")
DEFAULT_PROTECT = ("AF_galyn_fishing_pole", "TR_m4_q_grumpole", "PC_m1_Anv_WorkOrc_Pole", "AM_FishingPole")
DEFAULT_SKIP_ORIGIN = ("Cyr_Main.ESM",)
WEAPON_SERVICE = 0x1                            # AIDT services: buys and sells weapons
BARTER_SERVICES = 0x37FF                        # any of the barter services (items, not spells or training)
SCALE_MIN, SCALE_MAX = 0.5, 2.0                 # the game's range for a placed object's scale
FIT_TOLERANCE = 0.03                            # mean gap between the two models, as a share of the pole's length
FIT_MARGIN = 1.5                                # the rod the other way round must fit this many times worse
LONG_AXIS = 2.0                                 # the pole's length must be this many times its other sizes
MAX_POINTS = 240                                # model points compared (evenly picked when there are more)

DEFAULT_SWAPS_TEXT = """; item_swaps.txt - mwdialog_check: with abot's Water Life, fishing poles become his Fishing Rod
; (the Multipatch: NPCs, containers, item leveled lists; Cell Fixes: placed poles). --no-pole-swap turns it off.
;   protect = <id>        never swapped (quest items, Animated Morrowind's poles)
;   skip-origin = <file>  nothing that plugin made is swapped (its placed poles, NPCs, containers, lists)
;   swap = <id>           also swap this item (a pole the automatic match misses)
; Poles a script or dialogue names are never swapped (unless only skip-origin plugins name them).
""" + "".join(f"protect = {x}\n" for x in DEFAULT_PROTECT) + "".join(f"skip-origin = {x}\n"
                                                                     for x in DEFAULT_SKIP_ORIGIN)


def _norm(path):
    return (path or "").replace("/", "\\").strip().lower()


def parse_swaps(text):
    """item_swaps.txt -> {"protect": set, "skip-origin": set, "swap": set} (all lowercase)."""
    out = {"protect": set(), "skip-origin": set(), "swap": set()}
    for line in (text or "").splitlines():
        line = line.split(";", 1)[0].strip()
        if "=" not in line:
            continue
        key, value = (x.strip() for x in line.split("=", 1))
        key = key.lower()
        if key in out and value:
            out[key].add(value.lower())
    return out


def swaps_path(game_dir):
    return MPATH.state_path(game_dir, SWAPS_FILE) if game_dir else None


def read_swaps(game_dir, create=False):
    """The rules: item_swaps.txt, written with the defaults when it is missing and create is set (not on a dry
    run); the defaults when there is no file."""
    path = swaps_path(game_dir)
    if path and os.path.isfile(path):
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return parse_swaps(f.read())
    if path and create and not MPATH.READ_ONLY:
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(DEFAULT_SWAPS_TEXT)
        except OSError:
            pass
    return parse_swaps(DEFAULT_SWAPS_TEXT)


class SwapPlan:
    """What is swapped for what: rod (its id as written), from_ids {lower: id} (the poles), skipped
    {lower: reason} (poles left alone), skip_origin (plugins lower), origin {(tag, id lower): first plugin
    lower}, history {(tag, id lower): set of plugins lower}, models {pole id lower: model} and rod_model."""

    def __init__(self):
        self.rod, self.rod_model, self.rod_icon = None, None, None
        self.from_ids, self.skipped, self.models = {}, {}, {}
        self.skip_origin, self.origin, self.history = set(), {}, {}

    def record_skipped(self, tag, oid):
        """Why a record (NPC_, CONT, LEVI) is left alone, or None."""
        key = (tag, oid.lower())
        hit = sorted(self.history.get(key, set()) & self.skip_origin)
        return f"made or changed by {', '.join(hit)} (skip-origin)" if hit else None


def _ours():
    return {x.lower() for x in OUR_PATCHES}


def _id_re(oid):
    return re.compile(rb"(?<![a-z0-9_*])" + re.escape(oid.encode(ENC, MW_ERRORS)) + rb"(?![a-z0-9_])")


def plan_swaps(plugins, game_dir=None, rules=None, create=False):
    """A SwapPlan when abot's Fishing Rod (a WEAP record with ROD_ID) is defined by an active plugin, else None.
    plugins: [(name, path)] in load order (this tool's own patches are left out). rules: parse_swaps' result
    (else item_swaps.txt in game_dir, written with the defaults when missing and create is set)."""

    ours = _ours()
    rod = None
    miscs = {}                                   # id lower -> (id, model, icon, deleted)
    texts = []                                   # (plugin lower, lowercase text) of scripts and dialogue results
    cond_ids = []                                # (plugin lower, id lower) a dialogue condition names
    origin, history = {}, {}
    for name, path in plugins:
        low = name.lower()
        if low in ours:
            continue
        try:
            data = read_plugin_bytes(path)
            recs = list(iter_records(data))
        except (OSError, FormatError):
            continue
        for _off, tag, fl, body in recs:
            try:
                if tag == "SCPT":
                    texts.append((low, (first_sub(body, b"SCTX") or b"").lower()))
                    continue
                if tag == "INFO":
                    texts.append((low, (first_sub(body, b"BNAM") or b"").lower()))
                    for n, d in iter_subs(body):
                        if n == "SCVR" and len(d) > 5:
                            cond_ids.append((low, cstr(d[5:]).lower()))
                    continue
                if tag not in ("WEAP", "MISC") + SWAP_TAGS:
                    continue
                nm = first_sub(body, b"NAME")
                if not nm:
                    continue
                oid = cstr(nm)
                dele = bool(fl & 0x20) or first_sub(body, b"DELE") is not None
                if tag == "WEAP" and oid.lower() == ROD_ID:
                    rod = None if dele else (oid, cstr(first_sub(body, b"MODL") or b""),
                                             cstr(first_sub(body, b"ITEX") or b""))
                elif tag == "MISC":
                    miscs[oid.lower()] = (oid, cstr(first_sub(body, b"MODL") or b""),
                                          cstr(first_sub(body, b"ITEX") or b""), dele)
                else:
                    key = (tag, oid.lower())
                    origin.setdefault(key, low)
                    history.setdefault(key, set()).add(low)
            except FormatError:
                continue
    if rod is None:
        return None
    if rules is None:
        rules = read_swaps(game_dir, create)
    plan = SwapPlan()

    plan.rod, plan.rod_model, plan.rod_icon = rod
    plan.origin, plan.history = origin, history
    plan.skip_origin = set(rules["skip-origin"])
    # the poles: items drawn with the icon the rod borrows (the original fishing pole's), the models those use,
    # and any listed as swap
    icon = _norm(plan.rod_icon)
    models = {_norm(mo) for _i, mo, ic, de in miscs.values() if icon and _norm(ic) == icon and not de and mo}
    cands = {k: v for k, v in miscs.items()
             if not v[3] and ((icon and _norm(v[2]) == icon) or (v[1] and _norm(v[1]) in models)
                              or k in rules["swap"])}
    for k, (oid, model, _icon, _de) in sorted(cands.items()):
        if k in rules["protect"]:
            plan.skipped[k] = "protected (item_swaps.txt)"
            continue
        rx = _id_re(k)
        named = sorted({pl for pl, t in texts if k.encode(ENC, MW_ERRORS) in t and rx.search(t)}
                       | {pl for pl, c in cond_ids if c == k})
        outside = [pl for pl in named if pl not in plan.skip_origin]
        if outside:
            plan.skipped[k] = f"named by a script or dialogue of {', '.join(outside)}"
            continue
        plan.from_ids[k] = oid
        plan.models[k] = model
    for k in sorted(rules["protect"]):
        if k not in cands and k not in plan.skipped:
            plan.skipped[k] = "protected (item_swaps.txt)"
    return plan


# ---- inventories and leveled lists (the Multipatch)

def swap_record(raw, plan):
    """A whole NPC_/CONT/LEVI record (header included) with each pole entry pointed at the rod: an NPCO keeps
    its count and sign (and joins a rod entry of the same sign already there), a leveled list entry its level.
    Returns (new record bytes or None for nothing to change, entries swapped)."""
    tag = raw[:4].decode("ascii", "replace")
    head, body = raw[:16], raw[16:]
    subs = [[n, d] for n, d in iter_subs(body)]
    rod = plan.rod.encode(ENC, MW_ERRORS)
    swapped = 0
    if tag == "LEVI":
        for s in subs:
            if s[0] == "INAM" and cstr(s[1]).lower() in plan.from_ids:
                s[1] = rod + b"\0"
                swapped += 1
    elif tag in ("NPC_", "CONT", "CREA"):
        def npco(cnt):
            return struct.pack("<i", cnt) + rod.ljust(32, b"\0")[:32]

        def entry(s, ids):
            return s[0] == "NPCO" and len(s[1]) >= 36 and cstr(s[1][4:36]).lower() in ids
        rod_entry = {}                           # sign (restocking or not) -> the rod's entry with it
        for s in subs:
            if entry(s, (ROD_ID,)):
                rod_entry.setdefault(struct.unpack_from("<i", s[1])[0] < 0, s)
        keep = []
        for s in subs:
            if entry(s, plan.from_ids):
                cnt = struct.unpack_from("<i", s[1])[0]
                swapped += 1
                have = rod_entry.get(cnt < 0)
                if have is not None:             # joins the rod entry already there
                    have[1] = npco(struct.unpack_from("<i", have[1])[0] + cnt)
                    continue
                s[1] = npco(cnt)
                rod_entry[cnt < 0] = s
            keep.append(s)
        subs = keep
    if not swapped:
        return None, 0
    nb = b"".join(pack_sub(n, d) for n, d in subs)
    return head[:4] + struct.pack("<I", len(nb)) + head[8:16] + nb, swapped


def npc_services(raw):
    """The AIDT services of an NPC_ record (whole record), 0 when it has none."""
    a = first_sub(raw[16:], b"AIDT")
    return struct.unpack_from("<I", a, 8)[0] if a and len(a) >= 12 else 0


def inventory_swaps(plugins, plan, merged=None):
    """[((tag, id lower), new record bytes, note)] for every NPC_, CONT and LEVI whose winning version carries
    a pole, and [notes] about what was left alone. merged: {(tag, id lower): record bytes} the Multipatch already
    writes (those are changed instead of the winning plugin's version)."""
    merged = merged or {}
    ours = _ours()
    last = {}
    for name, path in plugins:
        low = name.lower()
        if low in ours:
            continue
        try:
            data = read_plugin_bytes(path)
        except OSError:
            continue
        try:
            for off, tag, fl, body in iter_records(data):
                if tag not in SWAP_TAGS:
                    continue
                nm = first_sub(body, b"NAME")
                if nm:
                    dele = bool(fl & 0x20) or first_sub(body, b"DELE") is not None
                    last[(tag, cstr(nm).lower())] = (low, None if dele else data[off:off + 16 + len(body)])
        except FormatError:
            continue
    out, left = [], []
    for key in sorted(set(last) | {k for k in merged if k[0] in SWAP_TAGS}):
        pl, raw = last.get(key, (None, None))
        raw = merged.get(key, raw)
        if raw is None:
            continue
        new, n = swap_record(raw, plan)
        if not n:
            continue
        why = plan.record_skipped(*key)
        if why:
            left.append(f"{key[0]} {key[1]}: {n} pole(s) left: {why}")
            continue
        nm = cstr(first_sub(raw[16:], b"NAME") or b"")
        note = f"{key[0]} {nm}: {n} fishing pole entr{'y' if n == 1 else 'ies'} -> {plan.rod}"
        if key[0] == "NPC_":
            svc = npc_services(raw)
            if svc & BARTER_SERVICES and not svc & WEAPON_SERVICE:
                note += " (a merchant that doesn't trade weapons: sells it, won't buy one back)"
        out.append((key, new, note))
    return out, left


def apply_inventory_swaps(recs, plugins, plan):
    """The Multipatch's records with the swaps made: a record it already writes is changed in place, the rest are
    added. Returns (records, notes, left notes)."""
    index, merged = {}, {}
    for i, r in enumerate(recs):
        tag = r[:4].decode("ascii", "replace")
        if tag in SWAP_TAGS:
            nm = first_sub(r[16:], b"NAME")
            if nm:
                index[(tag, cstr(nm).lower())] = i
                merged[(tag, cstr(nm).lower())] = r
    swaps, left = inventory_swaps(plugins, plan, merged)
    recs = list(recs)
    notes = []
    for key, new, note in swaps:
        if key in index:
            recs[index[key]] = new
        else:
            recs.append(new)
        notes.append(note)
    return recs, notes, left


# ---- placed poles (Cell Fixes): the rod turned, moved and scaled to fill the pole's space

AXIS_ROTATIONS = []                              # the 24 turns that map axes onto axes (determinant +1)
for _perm in ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)):
    for _signs in ((1, 1, 1), (1, 1, -1), (1, -1, 1), (1, -1, -1), (-1, 1, 1), (-1, 1, -1), (-1, -1, 1),
                   (-1, -1, -1)):
        _m = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
        for _r, (_c, _s) in enumerate(zip(_perm, _signs)):
            _m[_r][_c] = _s
        _det = (_m[0][0] * (_m[1][1] * _m[2][2] - _m[1][2] * _m[2][1])
                - _m[0][1] * (_m[1][0] * _m[2][2] - _m[1][2] * _m[2][0])
                + _m[0][2] * (_m[1][0] * _m[2][1] - _m[1][1] * _m[2][0]))
        if _det == 1:
            AXIS_ROTATIONS.append(tuple(tuple(r) for r in _m))


def mat_vec(m, v):
    return tuple(m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] for i in range(3))


def mat_mul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def _rx(t):
    c, s = math.cos(t), math.sin(t)
    return ((1, 0, 0), (0, c, -s), (0, s, c))


def _ry(t):
    c, s = math.cos(t), math.sin(t)
    return ((c, 0, s), (0, 1, 0), (-s, 0, c))


def _rz(t):
    c, s = math.cos(t), math.sin(t)
    return ((c, -s, 0), (s, c, 0), (0, 0, 1))


def ref_matrix(rx, ry, rz):
    """The turn of a reference with rotations rx, ry, rz, as mwdialog_footing.to_world applies it."""
    return mat_mul(_rx(-rx), mat_mul(_ry(-ry), _rz(-rz)))


def matrix_angles(m):
    """ref_matrix's inverse: (rx, ry, rz) in [0, 2 pi)."""
    sb = max(-1.0, min(1.0, m[0][2]))
    b = math.asin(sb)
    if abs(math.cos(b)) > 1e-6:
        a = math.atan2(-m[1][2], m[2][2])
        c = math.atan2(-m[0][1], m[0][0])
    else:
        a, c = math.atan2(m[2][1], m[1][1]), 0.0
    out = []
    for x in (a, b, c):
        v = (-x) % (2 * math.pi)
        out.append(0.0 if v > 2 * math.pi - 1e-9 else v)
    return tuple(out)


def model_points(data):
    """The drawn points of a model (mwdialog_footing's reading, collision shapes left out), or None."""
    from mwdialog_footing import nif_triangles
    tris = nif_triangles(data, visual=True) if data else None
    if not tris:
        return None
    pts = sorted({v for t in tris for v in t})
    if len(pts) > MAX_POINTS:
        step = len(pts) / MAX_POINTS
        pts = [pts[int(i * step)] for i in range(MAX_POINTS)]
    return pts


def _box(pts):
    lo = tuple(min(p[i] for p in pts) for i in range(3))
    hi = tuple(max(p[i] for p in pts) for i in range(3))
    return lo, hi


def _gap(a, b):
    """Mean distance from each point of a to the nearest of b."""
    total = 0.0
    for p in a:
        total += math.sqrt(min((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2 for q in b))
    return total / len(a)


class PoseFit:
    """pole point = k * R(rod point) + t: how the rod's model is laid over the pole's."""

    def __init__(self, rot, k, t, gap, flipped_gap, long_axis):
        self.rot, self.k, self.t = rot, k, t
        self.gap, self.flipped_gap, self.long_axis = gap, flipped_gap, long_axis

    def __repr__(self):
        return (f"PoseFit(k={self.k:.4f}, t=({self.t[0]:.2f}, {self.t[1]:.2f}, {self.t[2]:.2f}), "
                f"gap={self.gap:.4f}, other way round={self.flipped_gap:.4f})")


def fit_pose(rod_pts, pole_pts):
    """(PoseFit, None) when the rod's model can be laid over the pole's with confidence, else (None, why).
    The pole's longest side must be clearly its longest; each of the 24 axis turns of the rod is scaled to that
    length and centred, and the closest wins - if it fits within FIT_TOLERANCE and the best turn with the rod
    the other way round (tip where the butt was) fits FIT_MARGIN times worse."""
    if not rod_pts or not pole_pts:
        return None, "a model could not be read"
    plo, phi = _box(pole_pts)
    pext = [phi[i] - plo[i] for i in range(3)]
    axis = max(range(3), key=lambda i: pext[i])
    if any(i != axis and pext[axis] < LONG_AXIS * pext[i] for i in range(3)):
        return None, "the pole's model has no clear long side"
    pc = tuple((plo[i] + phi[i]) / 2 for i in range(3))
    fits = []
    for rot in AXIS_ROTATIONS:
        a = [mat_vec(rot, p) for p in rod_pts]
        lo, hi = _box(a)
        ext = [hi[i] - lo[i] for i in range(3)]
        if ext[axis] <= 0 or any(i != axis and ext[axis] < LONG_AXIS * ext[i] for i in range(3)):
            continue                             # the rod's long side would lie across the pole
        k = pext[axis] / ext[axis]
        c = tuple((lo[i] + hi[i]) / 2 for i in range(3))
        t = tuple(pc[i] - k * c[i] for i in range(3))
        moved = [tuple(k * p[i] + t[i] for i in range(3)) for p in a]
        gap = (_gap(moved, pole_pts) + _gap(pole_pts, moved)) / 2 / pext[axis]
        # which way the rod points along the long side: the sign its long axis maps with
        src = next(j for j in range(3) if rot[axis][j])
        fits.append((gap, rot, k, t, (src, rot[axis][src])))
    if not fits:
        return None, "the rod's model has no clear long side"
    fits.sort(key=lambda f: f[0])
    gap, rot, k, t, way = fits[0]
    other = min((f[0] for f in fits if f[4] != way), default=float("inf"))
    if gap > FIT_TOLERANCE:
        return None, f"the models don't match (gap {gap:.3f} of the pole's length)"
    if other < FIT_MARGIN * gap or other - gap < 1e-9:
        return None, "can't tell which end of the rod goes where the pole's base was"
    return PoseFit(rot, k, t, gap, other, axis), None


def convert_pose(pos, scale, fit):
    """A placed pole's (x, y, z, rx, ry, rz) and scale -> the rod's, so the rod fills the pole's space.
    Returns (pos, scale) or None when the scale would leave the game's range."""
    x, y, z, rx, ry, rz = pos
    m = ref_matrix(rx, ry, rz)
    off = mat_vec(m, fit.t)
    new_scale = scale * fit.k
    if not SCALE_MIN <= new_scale <= SCALE_MAX:
        return None
    ang = matrix_angles(mat_mul(m, fit.rot))
    return (x + scale * off[0], y + scale * off[1], z + scale * off[2]) + ang, new_scale


def swap_ref_block(blk, plan, fit):
    """A reference block ([[sub, data]...], FRMR first) of a placed pole -> the rod's, or (None, why)."""
    dd_at = next((i for i, (s, d) in enumerate(blk) if s == "DATA" and len(d) >= 24), None)
    nm_at = next((i for i, (s, _d) in enumerate(blk) if s == "NAME"), None)
    if dd_at is None or nm_at is None:
        return None, "no position"
    if any(s == "DELE" for s, _d in blk):
        return None, "deleted"
    sc_at = next((i for i, (s, _d) in enumerate(blk) if s == "XSCL"), None)
    scale = struct.unpack_from("<f", blk[sc_at][1])[0] if sc_at is not None else 1.0
    pos = struct.unpack_from("<6f", blk[dd_at][1])
    got = convert_pose(pos, scale, fit)
    if got is None:
        return None, f"the rod would need scale {scale * fit.k:.2f} (the game allows {SCALE_MIN}-{SCALE_MAX})"
    new_pos, new_scale = got
    out = [list(x) for x in blk]
    out[nm_at] = ["NAME", plan.rod.encode(ENC, MW_ERRORS) + b"\0"]
    out[dd_at] = ["DATA", struct.pack("<6f", *new_pos) + bytes(blk[dd_at][1][24:])]
    xscl = ["XSCL", struct.pack("<f", new_scale)]
    if sc_at is not None:
        out[sc_at] = xscl
    else:                                        # after NAME (and UNAM), where the construction set writes it
        at = nm_at + 1
        while at < len(out) and out[at][0] == "UNAM":
            at += 1
        out.insert(at, xscl)
    return out, None


def world_box(pts, pos, scale):
    """The box (min x, max x, min y, max y, min z, max z) of model points placed at pos with scale."""
    from mwdialog_footing import to_world
    place = to_world(pos, scale)
    w = [place(p) for p in pts]
    return tuple(f(p[i] for p in w) for i in range(3) for f in (min, max))


class PoseCache:
    """fit_pose per pole model, the models read through read(model path) -> bytes or None."""

    def __init__(self, read, plan):
        self.read, self.plan, self.fits = read, plan, {}
        self.rod_pts = model_points(read(plan.rod_model)) if plan.rod_model else None

    def points(self, model):
        return model_points(self.read(model)) if model else None

    def fit(self, pole_id):
        model = self.plan.models.get(pole_id.lower(), "")
        key = _norm(model)
        if key not in self.fits:
            if self.rod_pts is None:
                self.fits[key] = (None, f"the rod's model {self.plan.rod_model} could not be read")
            else:
                pts = self.points(model)
                self.fits[key] = fit_pose(self.rod_pts, pts) if pts else (None, f"model {model} could not be read")
        return self.fits[key]

