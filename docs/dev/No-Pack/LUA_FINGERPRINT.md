# Lua duplicate-function report (`lua_fingerprint.py`)

Status: usable developer tool. It is a parallel copy of MWManager's `lua_fingerprint`
(commit 759249f). The two will be unified later.

It scans MWSE Lua mods for shared functions, remade or superseded mods, and shared library code.
It only reads. It never edits a mod.

## Usage

```
python lua_fingerprint.py [--lua-dupes] [data_dir]
python lua_fingerprint.py --mwse DIR
python lua_fingerprint.py --cache-dir DIR --out PATH
python lua_fingerprint.py --no-out
```

- `data_dir`: the game's `Data Files` folder. Default: the `Data Files` of the Morrowind folder
  found from the working folder, its parent, or this script's folder. The scan reads
  `Data Files\MWSE`.
- `--lua-dupes`: write the report. This is the default action.
- `--mwse DIR`: scan this MWSE folder instead.
- `--cache-dir DIR`: folder for the SQLite fingerprint cache (default: `generated/` beside the
  tools). The cache is never written under `Data Files`.
- `--out PATH`: report path (default: `reports/lua_dupes.md` beside the tools).
- `--no-out`: print the report only.

## Output

The report lists:
- mods that remake or supersede another (for example, two mods that hook the same distinctive
  events);
- shared or nearly identical functions;
- shared library code (the same function in 3 or more mods).

The cache stores fingerprints only, never Lua source.
