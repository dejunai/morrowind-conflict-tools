# `--update-saves`: plan (investigation, 2026-12-03)

An alternative to `--preserve-saves`: let `--full` (or any other run that breaks saves) do its work, then bring the
saved games up to date with the new load order. Planned aliases, added later: `--unscrew-saves`, `--unfuq-saves`.

```
mwdialog_check.bat --update-saves            the 15 most recent saves (by date)
mwdialog_check.bat --update-saves 40         the 40 most recent
mwdialog_check.bat --update-saves=all        every save in Saves\
                   ... --dry-run             report only; nothing is written
mwdialog_check.bat --update-saves-undo       put back the saves the last run changed
```

## What a save is

A `.ess` is a TES3 file that the existing readers (`mwdialog_tes3.iter_records` / `iter_subs`) already parse. The
latest Steam save (10 MB) has:

- **A `TES3` header.** It lists every plugin loaded when the game was saved, with its size: 834 `MAST`/`DATA`
  pairs, plus `GMDT` and the screenshot.
- **Changed references.** These are `CELL` records holding each changed reference, keyed by `FRMR`: the plugin's
  position in that header list, 1-based (0 for the save's own new objects), and the reference's number in that
  plugin. Up to 255 plugins it is 4 bytes (position in the top byte); past that, 8 bytes (position, number).
- **Changed and new objects.** `NPC_`, `NPCC`, `CREC`, `CNTC`, `CLOT`, `ARMO`, `WEAP`, `BOOK`, `LIGH`, `SPEL` and
  `ENCH` hold objects and inventories, which name object IDs.
- **Quests and dialogue.** `QUES`, `JOUR`, `DIAL`, `INFO` (topics and responses heard), `GLOB`, and `SCPT` (running
  global scripts and their locals).
- **The player.** `PCDT`, `REFR` (the player), `SPLM`, `KLST`, `STLN`, `FMAP`.

The engine matches the header's plugin list against the current load order by name. A plugin that is missing makes
the game ask whether to continue, and drops everything that belonged to it. A plugin whose size changed only
produces a warning.

## What our tools change that a save depends on

| Change (which step) | What it does to a save | Repair | Data we have |
| :--- | :--- | :--- | :--- |
| Load order changed (`--sort`) | The game reloads every plugin to load a save whose list differs from the load order, even only in order; with 833 plugins that reload crashed (2026-12-03, `resolveScriptInternalIDs`) | Write the list in the current load order, each reference key remapped to its plugin's new position | the load order |
| Master sizes changed (ESM fixes, master-size sync) | "plugin has changed" warning | Write the current sizes into the header | the files themselves |
| A generated patch renamed (MWSoundFix → MWScriptFix) | Missing plugin: its changed references are dropped | Rename in the header (index remap) | a fixed table in code |
| Plugins merged (`--auto-merge`, Merge 01–NN) | The inputs are missing, so their references' changes are dropped. The merged plugin places fresh copies: **duplicates** (moved items back, taken items back) | Remap `(input, refnum)` to `(merged plugin, new refnum)` | **Not kept.** `remap_frmr` numbers them in order and the map is discarded. Keep it from now on (`mwdialog_merge_refmap.json`); for merges made before, rebuild it by re-running the numbering on the inputs, which `--unmerge` keeps |
| Plugins turned off (redundant, doubled, incompatible losers) | Missing: its objects vanish, its changed references are dropped | Doubled/redundant: its references usually have a twin in the plugin that stays, so map by object and position. Otherwise drop its entries cleanly (stops the prompt) | `mwdialog_disabled.txt`, `mwdialog_redundant.txt`, `mwdialog_doubled_deleted.txt` |
| Cell Fixes deletions (doubled objects, adrift, floating, revived) | The save may hold a changed copy of a reference the patch now deletes: it reappears, or a duplicate stays | Drop the save's change for each reference the patch deletes | Cell Fixes itself (its `DELE` references) |
| Object IDs renamed (IDs over 31 characters, TD renames) | Inventory items and references name an ID that no longer exists: they disappear | Rewrite the ID everywhere the save names it (references, inventories, `SPLM`, `ENCH`) | Short-ID renames are printed but not kept: keep them (`mwdialog_id_renames.json`). TD renames come from `tools/Translation.txt` |
| Scripts rewritten (`--scriptfix` adds locals; a plugin update changes them) | The saved locals of a script no longer match its declarations | More locals now: pad `SLSD`/`SLLD`/`SLFD` with zeros (scriptfix adds its locals after the author's). Fewer or reordered: can't be matched; drop the saved values | the save's `SLCS` counts against the current `SCHD` |
| Topics renamed (nameless topics) | Topics and journal entries heard are lost | Rename in `DIAL`/`INFO`/`JOUR` | the fix log; keep a rename table |
| References moved between persistent and temporary groups | Matched by `FRMR` either way | Probably nothing to do; check in game | — |

## What can't be repaired

Content a plugin removed for good: its objects and quests are gone, and the save's references to them can only
be dropped cleanly. Engine state the save doesn't store, such as AI packages already lost: mwcompanions handles
those in the game.

## Safety

- **Backups:** every save's original goes into the run's zip, `<backups>\saves\update-saves-<stamp>.zip`, checked by hash before the save is rewritten.
  `--update-saves-undo` puts the last run back.
- **Checks before and after:** the rewritten save is read back with the same parser.
- **Refused while Morrowind runs**, like every write to the install.
- **The default of 15** keeps a run short and leaves older saves alone unless asked.

## Phases

1. **Report only** (`--update-saves --dry-run`; built 2026-12-03): for each save, what it needs, by the table above: plugins
   missing, renamed, merged, turned off; references the patch now deletes; IDs renamed; scripts short of locals.
   This shows how much a real save needs before anything is written.
2. **Repairs that need no renumbering** (built 2026-12-03): renamed patches' names in the header, plugin sizes,
   the save's changes to references Cell Fixes now deletes (with the moved-reference pair before them), and the
   locals of scripts `--scriptfix` rewrote (counts raised, values padded with zeros; a global script's saved
   `SCHD` replaced with the current one). Only scripts in `mwscriptfix_data.json` are padded: a mod update may
   add a local anywhere. Originals zipped into `<backups>\saves\update-saves-<stamp>.zip`, with a `.json` beside it of the repaired hashes and dates;
   `--update-saves-undo` puts back the saves not saved over since. The file date is kept, so the game's list keeps
   its order. Plugins no longer loaded are taken out of the header with their references (the game drops those
   anyway, after its "masters don't match" warning), and the keys after them renumbered (`FRMR`/`MVRF` in `CELL`
   are the only plugin positions a save holds; 4-byte form up to position 255, 8-byte past it).
   Scripts no loaded plugin defines lose their `SCRI` and saved variables (references, objects) or their record
   (running globals). References and `NPCC`/`CREC`/`CNTC` states of objects no plugin defines and the save doesn't
   make are taken out (the game's per-instance copies, id + 8 hex digits, and `PlayerSaveGame` count as present),
   and objects the save made whose mesh is neither loose nor in a loaded BSA go with their references.
3. **Merges:** keep the reference map in `--auto-merge`, rebuild it for existing merges, and remap the merged
   inputs' references to the merged plugin instead of dropping them (from the run's zip of the originals).
4. **IDs and topics:** keep the rename tables, then rewrite IDs and rename topics.

Each phase is tested on synthetic saves, then on a copy of a real Steam save, loaded in the game.
