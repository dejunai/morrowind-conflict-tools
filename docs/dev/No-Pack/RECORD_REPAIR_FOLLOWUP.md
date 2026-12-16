# Steam load order record repair follow-up (notes)

Status: notes from a read-only scan on 2026-12-03 (834 active plugins). Counts describe that
load order. Run `mwdialog_check.bat --dry-run` to list current findings.

## Repaired in the tools

- Pathgrid validation rejects bad sizes, connection counts and out-of-range links before exterior
  routing or interior restoration writes a grid. The scan found zero malformed grids.
- Multipatch skips cells a winning override deletes. The Steam deployment removed three redundant
  headers from the generated Multipatch (the Domes of Kasia, Serlyn and Udok); Sotha Sil Expanded
  is already the winner that deletes each room. The other records matched byte for byte, and the
  old patch was backed up.

## Findings from the scan

- **Door destinations (49).** Sotha Sil Expanded accounts for 26 and OAAB Hawia Egg Mine for 11.
  Doors still point into the deleted Domes of Udok and the Imperfect. The scanner names the placed
  reference, its winning plugin, and the plugin that last set the destination. Check any
  replacement against the rebuilt layout or quest path before editing a door.
- **NPC links (11).** Five targets are undefined, four required fields are blank, one definition
  loads late, and one spell was deleted. Hla Odai's `Mad_Fisherman_01` names the unavailable class
  `T_Mw_Fisherman`. YARR deletes `T_Arg_Mys_BloodMagic`, which a Tamriel Data NPC still lists.
- **Terrain seams (291).** The largest was 10,032 units between `TR_Mainland.esm` at (21, -2) and
  `WoM 4.0v Compatibility for TR Version 24.12.ESP` at (21, -1). Review that compatibility patch
  against the installed Tamriel Rebuilt terrain before picking a height source.

## Status on 2026-12-04

- Door destinations: handled.
- NPC links: a new sort rule (`content_rules`, `LINK_WHY`) loads a plugin after the one non-master
  plugin that defines a class, race, faction or spell its NPCs use. Still to build: stand-in
  classes in the placeholder patch, a generic class for classless NPCs, and dropping YARR's
  deleted spell from the NPC that lists it.
- Terrain seams: the report skips seams of 8 units or less and seams under water. `--fix` (Cell
  Fixes) closes the rest (`SEAMS_PLAN.md`). On the Steam order, 140 of 185 closed; 45 stayed
  listed (30 over 2048 units).

Door destinations, NPC links and terrain seams are report-only and need an in-game check when an
author supplies a repair.
