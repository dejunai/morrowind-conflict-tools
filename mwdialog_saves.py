"""--update-saves: what saved games need after a run changed the load order (phase 1: report only).

A save lists the plugins it was made with (TES3 MAST/DATA) and keys each changed reference by
(plugin position in that list, 1-based; 0 = made in the game, reference number). The engine matches the
list to the loaded plugins by name, so a moved plugin is fine; a plugin that is gone drops its references'
changes. Scripts' saved locals are per type, in declaration order: mwdialog_scriptfix adds its locals after
the author's, so a save short of locals can be padded. See docs/dev/UPDATE_SAVES_PLAN.md.
"""
import os
import struct
import time
from collections import Counter

import mwdialog_tes3 as T
import mwdialog_state as S

DEFAULT_COUNT = 15
RENAMED = {"mwdialog_check - mwsoundfix.esp": "mwdialog_check - MWScriptFix.esp"}   # old name -> new name
SHOW = 8                                    # names listed per line before "and N more"


def frmr(b):
    """(plugin position, reference number) from a save's FRMR: 4 bytes, or 8 past 255 plugins."""
    if len(b) >= 8:
        return struct.unpack_from("<II", b)
    x = struct.unpack_from("<I", b)[0]
    return x >> 24, x & 0xFFFFFF


def read_save(path):
    """{"masters": [(name, size)], "refs": {(pos, refnum): deleted}, "locals": {script: (shorts, longs, floats)}}."""
    with open(path, "rb") as f:
        data = f.read()
    masters, refs, scripts = [], {}, {}
    for off, tag, _flags, body in T.iter_records(data):
        if tag == "TES3":
            for n, b in T.iter_subs(body, off):
                if n == "MAST":
                    masters.append([T.cstr(b), None])
                elif n == "DATA" and masters and len(b) >= 8:
                    masters[-1][1] = struct.unpack_from("<Q", b)[0]
        elif tag == "CELL":
            key = script = None
            for n, b in T.iter_subs(body, off):
                if n == "FRMR":
                    key, script = frmr(b), None
                    refs[key] = False
                elif key is None:
                    continue
                elif n == "DELE":
                    refs[key] = True
                elif n == "SCRI":
                    script = T.cstr(b).lower()
                elif n == "SLCS" and script and len(b) >= 12:
                    scripts[script] = struct.unpack_from("<3I", b)
        elif tag == "SCPT":                              # running global scripts
            hd, sl = T.first_sub(body, b"SCHD"), T.first_sub(body, b"SLCS")
            if hd and sl and len(sl) >= 12:
                scripts[T.cstr(hd[:32]).lower()] = struct.unpack_from("<3I", sl)
    return {"masters": [tuple(m) for m in masters], "refs": refs, "locals": scripts}


def pick_saves(paths, count):
    """The `count` most recent saves (all for None), newest first."""
    paths = sorted(paths, key=lambda p: os.path.getmtime(p), reverse=True)
    return paths if count is None else paths[:count]


def parse_count(value):
    """--update-saves value: None (all) or a positive count. ValueError otherwise."""
    if str(value).strip().lower() == "all":
        return None
    n = int(value)
    if n < 1:
        raise ValueError(value)
    return n


def walk(path, wanted):
    """Yield (tag, body) for top-level records whose tag is in `wanted`, without copying the others."""
    with open(path, "rb") as f:
        data = f.read()
    pos, n, head = 0, len(data), struct.Struct("<4sI").unpack_from
    while pos + 16 <= n:
        tag, size = head(data, pos)
        if tag in wanted:
            yield tag, data[pos + 16:pos + 16 + size]
        pos += 16 + size


def current_state(order, data_dir, game_dir, script_ids):
    """What the save is compared with: plugins, sizes, Cell Fixes deletions, script local counts."""
    loaded = {n.lower(): (n, p) for n, p in order}
    sizes = {}
    for k, (_n, p) in loaded.items():
        try:
            sizes[k] = os.path.getsize(p)
        except OSError:
            pass
    gone = {}                                                # plugin (lower) -> why it isn't loaded
    for merged, inputs in S.read_merge_record(game_dir).items():
        for i in inputs:
            gone[i.lower()] = f"merged into {merged}"
    for old, new in RENAMED.items():
        gone[old] = f"renamed to {new}"
    for name, why in S.read_disabled(game_dir).items():
        gone.setdefault(name.lower(), f"turned off ({why})" if why else "turned off")
    for name, (kept, _why) in S.read_redundant(game_dir)[0].items():
        gone.setdefault(name.lower(), f"turned off (does the same job as {kept})")
    for loser, winner in S.read_incompatible_losers(game_dir):
        gone.setdefault(loser.lower(), f"turned off (incompatible with {winner})")

    deleted = set()                                          # (plugin lower, refnum) Cell Fixes deletes
    fixes = loaded.get(S.CELL_WINNER_PATCH.lower())
    if fixes:
        masters = []
        for tag, body in walk(fixes[1], {b"TES3", b"CELL"}):
            if tag == b"TES3":
                masters = [T.cstr(b).lower() for n, b in T.iter_subs(body) if n == "MAST"]
                continue
            key = None
            for n, b in T.iter_subs(body):
                if n == "FRMR":
                    x = struct.unpack_from("<I", b)[0]
                    m = x >> 24
                    key = (masters[m - 1], x & 0xFFFFFF) if 0 < m <= len(masters) else None
                elif n == "DELE" and key:
                    deleted.add(key)

    counts = {}                                              # script -> (shorts, longs, floats), last plugin wins
    if script_ids:
        for _n, p in order:
            try:
                for _tag, body in walk(p, {b"SCPT"}):
                    hd = T.first_sub(body, b"SCHD")
                    sid = T.cstr(hd[:32]).lower() if hd and len(hd) >= 44 else None
                    if sid in script_ids:
                        counts[sid] = struct.unpack_from("<3I", hd, 32)
            except (OSError, T.FormatError):
                continue
    return {"loaded": loaded, "sizes": sizes, "gone": gone, "deleted": deleted, "counts": counts}


def assess(save, cur):
    """What one save needs, compared with the current state."""
    masters, refs = save["masters"], save["refs"]
    per_pos = Counter(pos for pos, _r in refs)
    missing, resized = [], []
    for i, (name, size) in enumerate(masters, 1):
        k = name.lower()
        if k not in cur["loaded"]:
            missing.append((name, cur["gone"].get(k, "not in the load order"), per_pos.get(i, 0)))
        elif size is not None and cur["sizes"].get(k) not in (None, size):
            resized.append(name)
    deleted = sum(1 for (pos, r), dele in refs.items()
                  if not dele and 0 < pos <= len(masters) and (masters[pos - 1][0].lower(), r) in cur["deleted"])
    short, other, gone_scripts = [], [], []
    for sid, saved in save["locals"].items():
        now = cur["counts"].get(sid)
        if now is None:
            gone_scripts.append(sid)
        elif now != saved:
            (short if all(a >= b for a, b in zip(now, saved)) else other).append(sid)
    return {"missing": missing, "resized": resized, "deleted": deleted, "short": sorted(short),
            "other": sorted(other), "gone_scripts": sorted(gone_scripts), "plugins": len(masters), "refs": len(refs)}


def names(items):
    items = list(items)
    more = f" and {len(items) - SHOW} more" if len(items) > SHOW else ""
    return ", ".join(items[:SHOW]) + more


def report(path, a, log=print):
    stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(path)))
    log(f"\n{os.path.basename(path)} ({stamp}; {a['plugins']} plugins, {a['refs']} changed references)")
    if not (a["missing"] or a["resized"] or a["deleted"] or a["short"] or a["other"] or a["gone_scripts"]):
        log("  Nothing to repair.")
        return
    if a["missing"]:
        lost = sum(n for _p, _w, n in a["missing"])
        log(f"  {len(a['missing'])} plugin(s) not loaded now; the game drops {lost} changed reference(s) of theirs:")
        by_why = {}
        for name, why, n in a["missing"]:
            by_why.setdefault(why, []).append(f"{name} ({n})" if n else name)
        for why, ps in sorted(by_why.items(), key=lambda kv: -len(kv[1])):
            log(f"    {why}: {names(ps)}")
    if a["resized"]:
        log(f"  {len(a['resized'])} plugin(s) changed size since (the game only warns): {names(a['resized'])}")
    if a["deleted"]:
        log(f"  {a['deleted']} reference(s) the save changed are now deleted by {S.CELL_WINNER_PATCH} "
            f"(the save's copy would bring them back)")
    if a["short"]:
        log(f"  {len(a['short'])} script(s) have more locals now (repair: pad the saved values): {names(a['short'])}")
    if a["other"]:
        log(f"  {len(a['other'])} script(s) have fewer or reordered locals now (saved values can't be matched): "
            f"{names(a['other'])}")
    if a["gone_scripts"]:
        log(f"  {len(a['gone_scripts'])} running script(s) no longer exist: {names(a['gone_scripts'])}")


def update_saves(order, data_dir, game_dir, count, log=print):
    """--update-saves (report only for now). 0, or 1 when no save could be read."""
    folder = os.path.join(game_dir, "Saves")
    paths = [os.path.join(folder, n) for n in (os.listdir(folder) if os.path.isdir(folder) else [])
             if n.lower().endswith(".ess") and os.path.isfile(os.path.join(folder, n))]
    paths = pick_saves(paths, count)
    if not paths:
        log("--update-saves: no saved games (.ess) in Saves.")
        return 0
    log(f"--update-saves: reading {len(paths)} save(s) (newest first; report only, nothing is written)...")
    saves, failed = {}, 0
    for p in paths:
        try:
            saves[p] = read_save(p)
        except (OSError, T.FormatError) as e:
            log(f"  {os.path.basename(p)}: couldn't read it ({e})")
            failed += 1
    script_ids = set().union(*(s["locals"] for s in saves.values())) if saves else set()
    cur = current_state(order, data_dir, game_dir, script_ids)
    for p, s in saves.items():
        report(p, assess(s, cur), log)
    log("\nRepairs aren't built yet (phase 1 reports only). Renamed object IDs and topics aren't checked.")
    return 1 if failed and not saves else 0
