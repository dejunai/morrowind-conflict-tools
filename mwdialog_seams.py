"""Terrain seams: where two neighbouring exterior cells' land (the versions in use) don't share their edge heights,
the game shows a gap or a cliff along the cell border. Cell Fixes closes them:
  1. a cell whose last plugin's land leaves a seam, but whose land from an earlier plugin meets all four
     neighbours, gets that earlier land back (the last plugin was made against other land);
  2. any seam left: the side from the plugin that loads later (either side, when one plugin made both) takes the
     neighbour's edge heights, blended back into the cell over enough vertices for the height format.
Objects standing on changed land move with it (Cell Fixes' reshaped-land step). Heights are 65 x 65 lists,
row by row from the south, in game units."""
import math
import struct

SEAM_INVISIBLE = 8           # one VHGT height step: rounding, not a seam
STEP = 127 * 8               # the most one vertex may rise over the next (int8 deltas, 8 units each)
MIN_BAND = 8                 # vertices the blend reaches into the cell at least (1024 units)
SIDES = {"E": (1, 0, "W"), "W": (-1, 0, "E"), "N": (0, 1, "S"), "S": (0, -1, "N")}


def edge(h, side):
    if side == "E":
        return [h[r * 65 + 64] for r in range(65)]
    if side == "W":
        return [h[r * 65] for r in range(65)]
    return h[64 * 65:] if side == "N" else h[:65]


def gap(a, b):
    """(largest difference, highest point) of two matching edges."""
    return max(abs(p - q) for p, q in zip(a, b)), max(max(a), max(b))


def visible(d, top):
    return d > SEAM_INVISIBLE and top >= 0


def neighbours(g):
    for side, (dx, dy, other) in SIDES.items():
        yield side, (g[0] + dx, g[1] + dy), other


def restorations(versions, now):
    """grid -> index into versions[grid] of an earlier land to use. versions: grid -> [heights or None] in load
    order (the last is in use); now: grid -> heights in use. A cell qualifies when its land in use leaves a
    visible seam and an earlier, different land meets every neighbour within SEAM_INVISIBLE. Two touching cells
    are never both changed (each was judged against the other's land in use)."""
    out = {}
    for g, vs in versions.items():
        h = now.get(g)
        if h is None or len(vs) < 2:
            continue
        nb = [(edge(now[n], o), side) for side, n, o in neighbours(g) if now.get(n) is not None]
        if not any(visible(*gap(edge(h, side), e)) for e, side in nb):
            continue
        for i in range(len(vs) - 2, -1, -1):
            old = vs[i]
            if old is not None and old != h and all(gap(edge(old, side), e)[0] <= SEAM_INVISIBLE for e, side in nb):
                out[g] = i
                break
    for g in sorted(out):
        if g in out and any(n in out for _s, n, _o in neighbours(g)):
            for _s, n, _o in neighbours(g):
                out.pop(n, None)
    return out


def stitch(now, later):
    """Blunt pass: {grid: new heights} so every visible seam between cells in `now` closes. later(a, b) -> True
    when a's land should give way to b's (a's plugin loads later; a tie gives way north/east)."""
    out = {}
    corr = {}                                    # grid -> {side: [difference along the edge]}
    for g in sorted(now):
        h = now[g]
        for side in ("E", "N"):
            n = (g[0] + 1, g[1]) if side == "E" else (g[0], g[1] + 1)
            o = now.get(n)
            if o is None:
                continue
            mine, theirs = edge(h, side), edge(o, SIDES[side][2])
            if not visible(*gap(mine, theirs)):
                continue
            if later(g, n):
                corr.setdefault(g, {})[side] = [t - m for m, t in zip(mine, theirs)]
            else:
                corr.setdefault(n, {})[SIDES[side][2]] = [m - t for m, t in zip(mine, theirs)]
    for g, sides in corr.items():
        keep = [s for s, n, _o in neighbours(g) if s not in sides and n in now]
        new = blend(now[g], sides, keep)
        if new is not None:
            out[g] = new
    return out


def blend(h, sides, keep=()):
    """h moved by each side's edge differences, fading into the cell over a band wide enough for the slope the
    height format allows; None if it can't be encoded."""
    big = max(max(abs(v) for v in c) for c in sides.values())
    band = max(MIN_BAND, math.ceil(big / (STEP * 0.75)) + 1)
    while band <= 64:
        new = _blend(h, sides, band, keep)
        if encodable(new):
            return new
        band *= 2
    return None


def encodable(h):
    """No vertex rises over the one before it (along a row, or down the first column) by more than an int8 step."""
    lim = STEP - 8
    return all(abs(h[y * 65 + x] - h[y * 65 + x - 1]) <= lim for y in range(65) for x in range(1, 65)) and \
        all(abs(h[y * 65] - h[(y - 1) * 65]) <= lim for y in range(1, 65))


def _blend(h, sides, band, keep):
    """keep: sides whose edge must not change (a neighbour there already meets it): the blend fades out
    toward them."""
    new = list(h)
    for y in range(65):
        for x in range(65):
            dist = {"E": 64 - x, "W": x, "N": 64 - y, "S": y}
            dz = 0.0
            for side, c in sides.items():
                d = dist[side]
                if d < band:
                    dz += c[y if side in "EW" else x] * (1.0 - d / band)
            for side in keep:
                if dist[side] < band:
                    dz *= dist[side] / band
            new[y * 65 + x] += dz
    return new


def encode_vhgt(h, old_vhgt):
    """VHGT bytes for heights h (the old record's offset and trailing bytes kept), or None when a slope is too
    steep for int8 deltas."""
    off = struct.unpack_from("<f", old_vhgt)[0]
    q = [int(round(v / 8.0 - off)) for v in h]
    off, q = off + q[0], [v - q[0] for v in q]     # the first height in the offset: every other one stays exact
    d = []
    for y in range(65):
        for x in range(65):
            if x:
                v = q[y * 65 + x] - q[y * 65 + x - 1]
            else:
                v = q[y * 65] - (q[(y - 1) * 65] if y else 0)
            if not -128 <= v <= 127:
                return None
            d.append(v)
    return struct.pack("<f", off) + struct.pack("<4225b", *d) + old_vhgt[4 + 4225:]


def normals(h):
    """VNML bytes (65 x 65 x, y, z, int8) for heights h, as the CS makes them: the slope between neighbours."""
    out = bytearray()
    for y in range(65):
        for x in range(65):
            dx = h[y * 65 + min(x + 1, 64)] - h[y * 65 + max(x - 1, 0)]
            dy = h[min(y + 1, 64) * 65 + x] - h[max(y - 1, 0) * 65 + x]
            nx, ny, nz = -dx, -dy, 2 * 128.0
            k = 127.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
            out += struct.pack("<3b", int(round(nx * k)), int(round(ny * k)), int(round(nz * k)))
    return bytes(out)


def rebuilt_land(record, h, subs_of, pack_sub):
    """A LAND record (16-byte header + body) with new heights (and normals, when it has them); None when the
    heights can't be encoded. subs_of(body) -> [(name, data)]; pack_sub(name, data) -> bytes."""
    tag, size, unk, flags = struct.unpack_from("<4sIII", record)
    body = record[16:16 + size]
    subs = subs_of(body)
    out = []
    for name, data in subs:
        if name == "VHGT":
            data = encode_vhgt(h, data)
            if data is None:
                return None
        elif name == "VNML" and len(data) >= 65 * 65 * 3:
            data = normals(h) + data[65 * 65 * 3:]
        out.append(pack_sub(name, data))
    nb = b"".join(out)
    return tag + struct.pack("<III", len(nb), unk, flags) + nb
