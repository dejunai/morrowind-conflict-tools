# Terrain seams in Cell Fixes

Status: **built**. `mwdialog_seams.repair` is wired into `fix_cell_winners` in `mwdialog_check.py`.
Tests: `tests/test_seams.py`. Steam dry run: 185 visible seams, 140 closed, 45 left and listed
(30 over 2048 units, 13 too steep, the rest next to a cell that cannot change). Not tested in game.

## How it works

The repair decides every shared edge and corner once, then reshapes each giving cell in one pass.
That stops one fix from reopening another.

1. **Land in use.** For each seam cell and its eight neighbours, read the last plugin's heights.
2. **Restore first.** A cell whose earlier land meets all four neighbours gets it back. Then
   re-measure the seams.
3. **Who gives way.** On each remaining visible seam, the later plugin's side gives way. The other
   side's edge is the target.
4. **Corners.** Each corner height comes from the cell that gives way on none of its edges there.
   If every cell gives way, use the earliest-loading one. Every cell at that corner reaches that
   height.
5. **Reshape.** Each giving cell gets one blend of all its target edges and fixed corners. The
   blend is a Coons patch, so each side is exact and neighbours agree.
6. **Too steep.** The blend widens its band up to the whole cell. If VHGT still cannot hold the
   slope, the cell is left alone and reported.
7. **Too big.** A seam over 2048 units is a patch made for another land version, not a seam. It
   is reported with both plugins and left alone.

A cell's earlier land is given back only when it is within 2048 units of the land in use. No
corner height is taken across a seam over 2048. A change that opens a new seam is dropped. `LAND`
carries its textures as `LTEX` copies renumbered in the patch, and `WNAM` follows the new heights.

## Writing the land

- New `LAND` records go into Cell Fixes' patch, each right after that grid's exterior `CELL` head.
  A cell with no other change gets a bare head.
- Other subrecords (textures, vertex colours) are kept. VHGT and VNML are rewritten.
- Masters: the plugin whose LAND it replaces.
- Backups and `--undo` work as for the rest of the patch. The report names each cell, both
  plugins, and how far the land moved.

## Cell Fixes on repaired land

Everything that reads "the land in use" reads the repaired land:

- `shift()` moves references by the change under them. Guards stay: under 16 units nothing moves;
  more than 400 above land is not standing on it; never from above the sea to below it.
- Door arrivals on repaired cells get their arrival z moved.
- Exterior pathgrid points move by the change under them. They are written after the LAND record.
- Seams run before the reshaped-land step, so that step and float drops see the final land.

## After a run

- Regenerate MGE XE distant land after a run that changes land. The tools print this in the last
  lines.
- In game: walk three repaired borders (one restored, one blended, one corner) and one seam left
  too big. Look for floating or buried objects and creatures crossing the border.

## Not decided

- Whether 2048 is the right cap.
- Whether a shallow seam (under about 64 units) covered by objects should be left alone.
