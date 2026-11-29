# Lua duplicate-function report

Read-only scan of MWSE Lua mods for shared functions, remakes or superseded mods, and shared library code. Mods are not modified.

This is a parallel copy of MWManager's `lua_fingerprint` (commit 759249f), to be unified later.

## Usage

```
python lua_fingerprint.py [--lua-dupes] [data_dir]
python lua_fingerprint.py --mwse DIR
python lua_fingerprint.py --cache-dir DIR --out PATH
python lua_fingerprint.py --no-out
```

- `data_dir`: path to the game's `Data Files` folder (default: Data Files of the Morrowind folder found from the working folder, its parent, or this script's folder). The scan looks in `Data Files\MWSE`.
- `--lua-dupes`: write the report. This is the default action of this script.
- `--mwse DIR`: scan this MWSE folder instead of `Data Files\MWSE`.
- `--cache-dir DIR`: folder for the sqlite fingerprint cache (default: `generated/` beside the tools). The cache is never written under Data Files.
- `--out PATH`: write the report to PATH (default: `reports/lua_dupes.md` beside the tools).
- `--no-out`: print the report only; do not write a file.

The report names remake or superseded pairs plainly (for example Impact Sounds and Character Sound Overhaul hooking the same distinctive events), shared or nearly identical functions, and shared library code (an identical function in 3 or more mods). The cache stores fingerprints only, never Lua source.
