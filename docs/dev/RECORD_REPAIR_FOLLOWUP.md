# Steam load order record repair follow-up

The December 3, 2026 read-only scan covered 834 active plugins. The counts below describe the load order
at the time of that scan.

## Repaired in the tools

- Pathgrid validation now rejects inconsistent sizes, connection counts and out-of-range links before
  exterior routing or interior restoration can write a grid. The scan found zero malformed grids.
- Multipatch skips cells deleted by a winning override. The Steam deployment removed three redundant headers
  from the generated Multipatch: the Domes of Kasia, Serlyn and Udok. Sotha Sil Expanded is already the
  winning source that deletes each room. The rest of the patch's records were verified byte-for-byte, and
  the previous patch was backed up.

## Open findings

- **Door destinations (49).** Sotha Sil Expanded accounts for 26 and OAAB Hawia Egg Mine for 11. Doors still
  point into the deleted Domes of Udok and the Imperfect. The scanner names the placed reference, its winning
  plugin, and the plugin that last set the destination when it differs. A replacement destination needs to
  be checked against the rebuilt layout or quest path before editing a door.
- **NPC links (11).** Five targets are undefined, four required fields are blank, one definition loads late,
  and one spell was deleted. Hla Odai's `Mad_Fisherman_01` still names the unavailable class `T_Mw_Fisherman`.
  YARR deletes `T_Arg_Mys_BloodMagic`, which a Tamriel Data NPC still lists. The correct replacements and
  the intent behind YARR's deletion are unverified.
- **Terrain seams (291).** The largest is 10,032 game units between `TR_Mainland.esm` at (21, -2) and
  `WoM 4.0v Compatibility for TR Version 24.12.ESP` at (21, -1). Review that compatibility patch against the
  installed Tamriel Rebuilt terrain before choosing a height source. `Dwemer Airship_Exterior.ESP` and
  `Solstheim Tomb of The Snow Prince.esm` also have large shared-edge differences around (-24, 24).

Run `mwdialog_check.bat --dry-run` to list the current findings. Door destinations, NPC links and terrain
seams are report-only and need an in-game check when an author supplies a repair.
