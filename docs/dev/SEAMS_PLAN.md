# Terrain seams: wiring the repair into Cell Fixes (plan, 2026-12-05)

**Status (2026-12-05): built** (`mwdialog_seams.repair`, wired into `fix_cell_winners`; tests in
`tests/test_seams.py`). Steam dry run: 185 visible seams, 140 closed, 45 left and listed (30 over 2048 units,
13 too steep, the rest next to a cell that can't change). Differences from the plan below: the blend is a Coons
patch of all four sides' corrections (each side exact, so neighbours agree); an earlier land is given back only
when it is within 2048 units of the land in use (one was 5864 off: it would erase the later mod's terrain); no
corner height is taken from across a seam over 2048; a change that opens a seam the land didn't have is dropped;
LAND carries its textures as LTEX copies renumbered in the patch (texture numbers are per plugin); WNAM is moved
by the height change (the stored values follow no formula of the heights). Not tested in game (section 4).

Before building: `mwdialog_seams.py` existed (restore an earlier land version; slope the later plugin's side to meet
its neighbour; encode VHGT and normals) and is tested on its own, but nothing calls it. On the Steam load order the
report lists 196 visible seams; three passes of the module closed 85 and left 111, mostly because fixing one edge
reopened a corner. The user approved moving objects with the land.

## 1. Seams: decide every edge once, then reshape

The reopening comes from `stitch()` deciding each edge on its own and blending each cell afterwards, so a cell that
gives way east and north also moves the corner its north-east neighbour shares with a third cell. Replace the
passes with one decision per shared edge and per corner, then one reshape per cell:

1. **Land in use.** For every exterior grid: the last plugin's heights (`land_vers[g][-1]`), read only for seam
   cells and their eight neighbours (as `land_h` is read now for contested cells).
2. **Restore first.** `restorations()` as it is: a cell whose earlier land meets all four neighbours gets it back.
   Re-measure the seams after.
3. **Who gives way.** For each remaining visible seam, the side from the later plugin gives way (unchanged rule:
   it was made against other land). The other side's edge is the target, and is fixed.
4. **Corners.** Each grid corner is shared by up to four cells. Its height is taken from the cell that gives way
   on none of its edges at that corner; if every cell there gives way somewhere, from the earliest-loading one.
   Every cell touching that corner must reach that value.
5. **Reshape.** Each giving cell gets one `blend()` with all its target edges and its fixed corners at once
   (sides that already meet stay fixed, as `keep` does now). An edge's ends are pinned to its corner values, so the
   two cells either side of a corner agree by construction: nothing reopens.
6. **Too steep to encode.** `blend()` widens the band up to the whole cell; if VHGT still can't hold the slope
   (int8 deltas: about 1000 units from one vertex to the next), leave the cell and report it.
7. **Too big to blend.** A seam over 2048 units (the largest is 10,032 between `TR_Mainland.esm` (21, -2) and
   `WoM 4.0v Compatibility for TR Version 24.12.ESP` (21, -1)) is a patch built for another version of the land,
   not a seam: report it with both plugins and leave it. 2048 to be checked against the Steam report before
   building.

Tests: a 2x2 and a 3x3 block where every edge and the middle corner disagree close in one pass and stay closed;
a too-steep cell is left and reported; the 2048 cap.

## 2. Writing the land

- New `LAND` records go into Cell Fixes' patch (`CELL_WINNER_PATCH`), each right after that grid's exterior `CELL`
  head (the patch already writes heads for moved objects: `out_heads`, `heads`). A cell with no other change gets
  a bare head.
- `rebuilt_land()` keeps every other subrecord (textures, vertex colours) and rewrites VHGT and VNML. Also
  rewrite `WNAM` (the 9x9 world-map heights) from the new heights, so the map matches.
- The patch loads last among ours, so its land is the land in use. Masters: the plugin whose LAND it replaces.
- `--undo` and backups as for the rest of the patch; the report names each cell, both plugins and how far the land
  moved.

## 3. Cell Fixes on repaired land

Everything in Cell Fixes that reads "the land in use" must read the repaired land, and everything standing on a
repaired cell must follow it. Repaired cells join `contested` (today: cells two plugins reshape).

1. **One source of land.** A `land_in_use(g)` that returns the repaired heights when the seam step changed `g`,
   else `land_vers[g][-1]`. Used by `shift()` (as `h_new`), `Placements._land_of` (known None), and the land list
   `find_float_drops` gets.
2. **Objects.** `shift()` moves a reference by the change under it (old land: the version its plugin saw, as now;
   new land: the repaired one). Its existing guards stay: under 16 units it doesn't move; more than 400 above the
   land it isn't standing on it; never from above the sea to below it (`kept_dry`). Statics, actors, containers
   and doors alike; carried items fall to the new ground through the float-drop step.
3. **Door arrivals.** Doors that arrive on a repaired cell (`door_hist`, already handled for reshaped land) get
   their arrival z moved the same way.
4. **Pathgrids.** Exterior `PGRD` points on a repaired cell are moved by the change under each point, so creatures
   don't path through the air or underground. New: today no pathgrid follows reshaped land. Written into the same
   patch after the LAND record.
5. **Order.** Seams run before the reshaped-land step, so that step and float drops already see the final land.
6. **Report.** Per cell: the seam closed, objects moved, doors and pathgrid points moved, anything left above the
   sea instead of sinking.

Tests: an object, a door arrival and a pathgrid point on a reshaped seam cell move by the land's change; one in the
air or under water does not; float drops read the repaired land.

## 4. After building

- `--dry-run` on the Steam load order: seams closed, left (too steep, too big), objects/doors/points moved.
- MGE XE distant land must be regenerated after a run that changes land (the far terrain is built from LAND).
  The tools say so in the run's last lines.
- In game: walk three repaired borders (one restored, one blended, one corner) and one left too big; look for
  floating or buried objects there and creatures crossing the border.

## Not decided

- The 2048 cap (step 1.7).
- Whether a cell whose only seam is shallow (under, say, 64 units) and covered by objects is better left alone.
