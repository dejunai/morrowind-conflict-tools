# `--update-saves` (plan and status)

Status: phases 1 and 2 are built in `mwdialog_saves.py`. Phases 3 and 4 are not built. Tests:
`tests/test_update_saves*.py`.

`--update-saves` brings saved games up to date with a new load order. It is an alternative to
`--preserve-saves`: let `--full` change the plugins, then repair the saves.

```
mwdialog_check.bat --update-saves          the 15 newest saves
mwdialog_check.bat --update-saves 40       the 40 newest
mwdialog_check.bat --update-saves=all      every save in Saves\
                   ... --dry-run           report only
mwdialog_check.bat --update-saves-undo     put back the saves the last run changed
```

Old aliases: `--unscrew-saves`, `--unfuq-saves`.

## What a save holds

A `.ess` is a TES3 file. The existing readers parse it. It holds:

- a `TES3` header with every loaded plugin and its size (`MAST`/`DATA` pairs), plus `GMDT` and the
  screenshot;
- changed references (`CELL` records keyed by `FRMR`; the plugin position is 4 bytes up to 255
  plugins, else 8 bytes);
- changed and new objects (`NPC_`, `NPCC`, `CREC`, `CNTC`, `CLOT`, `ARMO`, `WEAP`, `BOOK`, `LIGH`,
  `SPEL`, `ENCH`);
- quests and dialogue (`QUES`, `JOUR`, `DIAL`, `INFO`, `GLOB`, `SCPT`);
- the player (`PCDT`, `REFR`, `SPLM`, `KLST`, `STLN`, `FMAP`).

The engine matches the header's plugin list against the current load order by name. A missing
plugin prompts the player and drops what belonged to it. A changed size only gives a warning.

## What needs repair

| Change | Effect on a save | Repair | Built? |
|---|---|---|---|
| Load order changed (`--sort`) | The game reloads all plugins if the list differs, even in order only. A reload of 833 plugins crashed (2026-12-03) | Write the list in the current order, remap each reference key | yes |
| Master sizes changed | "plugin has changed" warning | Write current sizes into the header | yes |
| A generated patch renamed | Missing plugin; its changes drop | Rename in the header and remap | yes |
| Plugins merged (`--auto-merge`) | Inputs are missing; the merged plugin places fresh copies, so duplicates appear | Remap `(input, refnum)` to `(merged plugin, new refnum)` | no; the map is not kept |
| Plugins turned off | Objects vanish; changed references drop | Map by twin, or drop cleanly | yes (drop) |
| Cell Fixes deletions | A deleted reference reappears or duplicates | Drop the save's change for deleted references | yes |
| Object IDs renamed | Items and references name missing IDs | Rewrite the ID in the save | no |
| Scripts rewritten (`--scriptfix`) | Saved locals no longer match | Pad with zeros when the script is in `mwscriptfix_data.json` | yes |
| Topics renamed | Heard topics and journal entries are lost | Rename in `DIAL`/`INFO`/`JOUR` | no |

What cannot be repaired: content a plugin removed for good, and engine state the save does not
store. Drop those entries cleanly.

## Safety

- Every original goes into `<backups>\saves\update-saves-<stamp>.zip`, checked by hash before the
  save is rewritten. A `.json` beside it records hashes and dates. `--update-saves-undo` puts back
  saves not saved over since. The save's date is kept.
- The rewritten save is read back with the same parser.
- Refused while Morrowind runs. Refused when the plugin list is cut off, or a listed plugin is
  missing.
- Default: 15 newest saves.

## Phases

1. **Report only** (`--dry-run`): for each save, list missing, renamed, merged and turned-off
   plugins; deleted references; renamed IDs; short script locals. **Built.**
2. **Repairs without renumbering:** renamed patch names, plugin sizes, dropped deleted references,
   padded `--scriptfix` locals (a global script's `SCHD` is replaced), gone plugins and references
   removed, gone scripts and object states removed, objects without a mesh removed. **Built.**
3. **Merges:** keep the reference map in `--auto-merge`, rebuild it for existing merges, and remap
   inputs instead of dropping them. **Not built.**
4. **IDs and topics:** keep the rename tables, then rewrite IDs and rename topics. **Not built.**

`mwdialog_saves.py` prints "Not updated yet" for phases 3 and 4.

Each phase is tested on synthetic saves, then on a copy of a real Steam save, loaded in game.
