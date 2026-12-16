# Off layout: one place for everything the tools set aside

Status: specification. Owned by `mwdialog_offlayout.py` (shared code) and `vortex_tidy.py`. Used by
vortex_tidy, mwdialog_check, MWManager and the OpenMW converter (omw2mwse).

## 1. The layout

    <staged mod folder>\Off\<plugin>\<reason>\<path the file had in the mod>

- Each staged mod has one `Off\` folder. Vortex deploys everything in staging, so each set-aside
  file sits under `<plugin>` and `<reason>`.
- `<path>` is the file's path relative to the mod folder, unchanged.
- A reason folder holds paths only.
- Nothing else sits directly in `Off\`. There are no loose files, no reason folders, and no
  `<path>` folders at that level.
- One exception: the game install's `Data Files\Off\` uses the same shape with a fixed owner name
  instead of a plugin (`Found at Setup`, `Official Add-Ons`). It is not a staged mod.

## 2. `<plugin>`

The mod's plugin stem, cleaned the converter's way: keep only letters, digits, `_` and `-`.
Use `OpenMWMod` when nothing is left.

Each staged mod folder has one `<plugin>`, chosen in this order:

1. The stem of the first plugin at the root (`.esp` / `.esm`, sorted).
2. Else the stem of the first `*.omwscripts` at the root.
3. Else the stem of the first `.omwaddon` / `.omwgame`.
4. Else the first plugin already put aside in `Off\`.
5. Else the supplied hint, then the mod's folder name without Vortex's id, version and stamp.

When a mod has several plugins, the first one decides for the whole mod.

If `Off\` already holds exactly one folder in this layout (only reason folders in it, plus the
MAX_PATH list), that folder stays the owner, whatever its name. Matching ignores case. Names are
written exactly as in this document.

## 3. `<reason>`: the fixed list

Reasons are lower case, except `OpenMW`. Each reason has one meaning. No other reason may be
written. To add one, add it here and to `mwdialog_offlayout.REASONS` first.

| reason | what is in it | older spellings it replaces |
|---|---|---|
| `OpenMW` | OpenMW-only content that Morrowind cannot use | `openmw` |
| `normal maps` | normal-map textures (OpenMW only) | - |
| `broken` | an asset that can't be repaired; a stand-in took its place | `damaged assets` |
| `orphaned animations` | animation files whose model exists nowhere | `orphan`, `orphaned` |
| `unused assets` | textures and sounds nothing refers to, and empty files | `unused` |
| `ascii` | a file or folder whose name has non-standard (non-ASCII) characters; the original under its old name | `names`, `non-ascii`, `reprocessed filenames` |
| `shortened paths` | the original of a file whose path was shortened | `long paths`, `longpaths` |
| `converted sounds` | the original of a sound that was converted or repaired | `reprocessed sounds`, `sound` |
| `converted textures` | the original of a texture that was converted or reduced | `reprocessed textures`, `textures` |
| `reduced textures` | the original of a texture that was downscaled | `texture-reduction` |
| `converted splash screens` | the original of a splash screen that was converted | `splash screens` |
| `fixed text keys` | the original of an animation or model whose text keys were fixed | `reprocessed unix line joins`, `text keys` |
| `fixed texture paths` | the original of a model whose texture paths were fixed | `reprocessed texture paths`, `texture paths` |
| `plugin repairs` | a plugin as it was before a tool changed it | `added masters`, `cell references`, `original plugin headers`, `plugin-repair`, `plugin-repairs`, `reprocessed plugin headers` |
| `repaired originals` | the original of a changed file with no more specific reason | `converted`, `repair` |
| `lua repairs` | a Lua file as it was before a tool patched it | `luarepair`, `luarepairs` |
| `disabled plugins` | plugin files (and their archives) put aside so they don't load | - |
| `superseded plugins` | plugin files a newer install replaced | - |
| `duplicate omwaddon` | an .omwaddon kept because its .esp name was already taken | `openmw-addon-duplicate` |
| `redundant splash sources` | splash images a better copy made redundant | `splash` |
| `executables` | programs, libraries and scripts a mod shipped | - |
| `packaging metadata` | installer and packaging files | - |
| `packed into bsa` | loose files that were packed into a BSA archive | `bsa packed`, `bsa-pack` |
| `unused fomod options` | plugin choices of FOMOD options that were not installed | `fomod option plugin choices` |
| `replaced files` | files an install replaced | `replaced` |
| `protected textures` | textures kept when an install would have replaced them | - |
| `altered assets` | files a plugin deployed that changed afterwards, kept instead of deleted | - |

Reasons are never nested. Inside a reason folder, a folder named like a reason is still part of
the file's `<path>`. One approved exception: MWManager's BSA packing may use a batch folder
`Off\<plugin>\packed into bsa\<uuid>\`.

## 4. Older layouts that tidy migrates

Tidy plans these moves in the same plan and journal as its other moves. Mods on the blacklist,
or mods that install into the game folder, are not touched.

| older layout | becomes |
|---|---|
| a loose file in `Off\` (plugin, `.bsa`) | `Off\<plugin>\disabled plugins\<file>` |
| a loose `.omwscripts` or a program in `Off\` | `OpenMW` / `executables` |
| `Off\<older reason>\<plugin>\<path>` | `Off\<plugin>\<reason>\<path>` |
| `Off\OpenMW\<mod>\<path>` | `Off\<plugin>\OpenMW\<path>` |
| `Off\<path>` or `Off\<name>\<path>`, starting at a game folder | `Off\<plugin>\repaired originals\<path>` |
| `Off\<name>\<plugin file>` | `Off\<plugin>\disabled plugins\<file>` |
| `Off\<name>\<older reason spelling>\` | `Off\<plugin>\<reason>\` |

Left alone, with one NOTE per mod: anything else, a folder already in the layout, and anything an
omw2mwse manifest lists (the converter put it there). A mod that holds converter output keeps its
legacy `Off\OpenMW\` folder until the converter moves it.

`Off\sound\...` counts as a path folder unless everything in it is a folder holding game folders.
Only then is it the older reason layout.

## 5. Collisions

Never overwrite a destination that exists or that another move of the same plan uses. Move a
folder's entries one by one. Give a file a ` (2)`, ` (3)` suffix before its extension. Case
differences do not count. Nothing is deleted. A folder is removed only when it is empty.

## 6. MAX_PATH

A path with more than 259 characters (MAX_PATH 260 with the closing NUL) is never moved. A file
whose new path would be too long stays where it is too.

Such a file is listed in `Off\<plugin>\max_path_too_long.txt`: one path per line, relative to the
mod folder, backslashes, sorted without regard to case, no repeats, UTF-8. The list holds this
run's offenders plus earlier lines whose file is still there and still too long. A short source
whose Off copy would be too long stays listed too, so tidy and the converter agree. A run with
nothing new rewrites nothing, and the file is removed when nothing is too long any more. A folder
holding such a file moves piece by piece.

A file that is both too long and broken is shortened and repaired in the same `--apply`. The
original goes to `Off\<plugin>\broken\<short path>`.

## 7. Journal and undo

Every move, including the migration, is journaled before it runs (`vortex_tidy_journal.jsonl`).
One `--undo` reverses the whole last `--apply`, byte for byte. Files are renamed, never copied.

The MAX_PATH list is journaled with its previous text. `--undo` puts that text back, or removes
the file when there was none. `--undo --force` also overwrites a list that changed since. The
migration is idempotent: a second plan lists nothing.

## 8. Who writes what

- `mwdialog_generated.off_dest` / `backup_asset_original`: originals of asset repairs, broken,
  unused, orphaned, names, long paths, text keys, texture paths and masters.
- `vortex_tidy`: OpenMW (hybrid and whole packages), normal maps, broken dummies, the migration,
  the MAX_PATH list.
- MWManager and omw2mwse: the change lists in the hand-over notes.
- Records that name an Off path (`mwdialog_unused_assets.txt`) still work after a migration:
  `mwdialog_offlayout.relocated` finds the new path.
