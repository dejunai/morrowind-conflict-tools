# Removing unused masters from a plugin (plan)

Status: built. Implemented in `mwdialog_masters.py` (`master_usage`, `unused_masters`, `remap_master_refs`,
`remove_unused_masters`), run by `--remove-unused-masters` and automatically in every `--full` run
(`run_remove_unused_masters` in `mwdialog_check.py`). Tests: `tests/test_unused_masters.py`.

## Goal

Remove a master listed in a plugin's `TES3` header when the plugin no longer uses it. Typical cause: the
Construction Set saved every loaded master into the plugin, or content was moved to another mod. Removing
it stops false "missing master" errors and drops a load-order dependency.

## When a master counts as unused

For listed master M at 1-based header index `i`, all of these must hold:

1. **No reference uses its index.** No `FRMR`/`MVRF` in any `CELL` record has high byte `i` (4-byte form,
   `(i << 24) | ref`). References to a *later* master do not block removal: their high byte is decremented
   when M is removed.
2. **No record overrides a record M defines.** For every record ID in the plugin (`tag`, `id`), M does not
   define the same ID. An override is measured against the master's version, so it makes M used.
3. **No name the plugin uses is defined only by M.** Scan the string IDs the plugin names (subrecords and
   dialogue/script references; reuse `record_id`, `defined_names` and the dialogue reference reader) and
   compare with the IDs defined by the installed masters. If M is the only place one is defined, keep M.
4. **M is installed and readable.** If the master file is missing, rules 1-2 can still be checked, but rule 3
   cannot. Default: keep it and report "master not installed; usage by name not checked".

Conservative default: report first, remove only with an explicit switch and `--yes`.

## Functions in `mwdialog_masters.py`

- `master_usage(path, master_name, lookup)` -> dict of what the plugin uses from that master:
  `{"ref": bool, "overrides": [ids], "names": [ids], "missing": bool}`.
  Uses one scan of the plugin (collect CELL reference master indices from `FRMR`/`MVRF`, record IDs the
  plugin contains, and the names it uses).
- `unused_masters(path, lookup)` -> `[(master_name, reason_if_kept_or_None, usage)]` for every `MAST` in
  the header. Indexes and name sets are cached per master file (path + size).
- `remap_master_refs(recs, index_map)` -> records with every 4-byte `FRMR`/`MVRF` value whose high byte is
  a removed master index rewritten to its new index. `index_map[old] = new` (1-based; 0 = the plugin's own
  records, unchanged). Multiple removals are handled in one pass.
- `remove_unused_masters(path, lookup, apply=False)` -> list of `(master, outcome, reason)`:
  `"removed"`, `"would remove"` or `"kept"`. Builds the new `TES3` body without the chosen `MAST`+`DATA`
  pairs, remaps all CELL refs, and calls `write_inplace` (`.bak` first, date kept). Never edits `.esm`
  (refuse / leave to report). Refuses if any `FRMR`/`MVRF` is malformed.
- Keep the existing `remove_master` as the narrow "remove one master that no reference uses" helper; the new
  code can share its header editing.

## Where it runs

- Own switch: `--remove-unused-masters` (report only with `--dry-run`; asks or needs `--yes` before writing,
  same as `--clean`). Not automatic in `--full` or `--all`.
- `--clean` may list unused masters as INFO lines without changing the header.
- Skip our own generated patches (`is_our_patch`); their masters are managed by `--sort` rules.
- Log removals to `mwdialog_fixes.log`.

## Tests (new `tests/test_unused_masters.py`)

1. Unused master is removed; remaining master order and size entries are unchanged.
2. Removing master 2 of 3 decrements references to master 3 only, keeping the referenced object's id.
3. Removing master 1 of 2 decrements references to master 2.
4. Override of a record from the master keeps it.
5. A name used by the plugin and defined only by that master keeps it.
6. Master file missing: kept, reason says usage by name was not checked.
7. `.esm` target is never edited; dry run writes nothing.
8. `.bak` is created and the file date is kept.
9. After removal, `check_masters_for_play` passes and no reference points at the removed index.

## Open choices

- Count a name mentioned only in script text? Yes: conservative, keep the master.
- Compare name definitions against all active plugins or only the plugin's masters? Plan: all active plugins
  plus the masters, because another plugin may still define the name.
