# Quick Start (beta)

These tools check a modded Morrowind and fix what they safely can. They fix plugin conflicts, broken dialogue, missing or broken files, load order, and known bugs in MWSE Lua mods. They are built for big mod lists and for players who do not want to fix mods by hand.

You do not need to know any code. You will double-click a few files and now and then type one short command.

**It is a beta.** The tools back up every change first, and every change can be undone. Still, back up your saved games before your first real run.

---

## 1. Install

The recommended download is the compiled Main File. It needs no Python.

1. **Download the tools**: `conflict-tools-<version>.zip` (the Main File) from the GitHub **Releases** page. Do not use the green "Code > Download ZIP" button. That one holds the developer files too.
2. **Unzip it into your Morrowind folder**, the folder with `Morrowind.exe` in it. You should now have a `conflict-tools` folder beside `Morrowind.exe`.
3. **Open the window**: double-click `ConflictToolsGUI.exe` in the `conflict-tools` folder. Its buttons follow this guide: **Check my game**, **Preview Vortex changes** and **Apply Vortex changes**, **Preview repairs** and **Apply recommended repairs...**, **Play Morrowind**, and the undo buttons.

That is all. Nothing is installed into Windows. Deleting the `conflict-tools` folder removes the tools.

**Python scripts (Optional File).** Power users who run Python can download `conflict-tools-<version>-scripts.zip` instead. It holds the `.bat` launchers and `.py` scripts named below. For it, first install Python (free) from [python.org/downloads/windows](https://www.python.org/downloads/windows/), version 3.9 or newer, and tick **"Add python.exe to PATH"**. Where this guide names a `.bat` file, the compiled suite uses `conflict-tools.exe` instead: `mwdialog_check.bat --full` is `conflict-tools.exe --full`, `vortex_tidy.bat --apply` is `conflict-tools.exe tidy --apply`, and **Play Morrowind** is `conflict-tools.exe --play`. The current v0.100.8-beta release is scripts-only.

## 2. Typing a command (when this guide asks you to)

1. Open the `conflict-tools` folder in File Explorer.
2. Click the address bar at the top, type `cmd` and press Enter. A black window opens in the right folder.
3. Type the command shown here and press Enter.

Close the game before you run any of these.

## 3. Have a look (changes nothing)

Press **Check my game** in `ConflictToolsGUI.exe`, or double-click **`mwdialog_check.bat`** from the scripts download.

It reads your plugins and opens a report in Notepad. It changes nothing in your game. Each problem has a level:

- **ERROR**: something that can break your game (a crash, a missing master, a broken quest line).
- **WARN**: something that probably does not work as the mod author meant.
- **INFO** (hidden unless you ask for it): harmless notes.

Do not worry if the list is long. A big mod list always has many items, and most get fixed in step 5.

## 4. Tidy your mods (Vortex users only)

Skip this step if you do not use Vortex. Mod Organizer 2 is not supported.

Tidy sorts each mod folder in Vortex. It moves readmes and screenshots out of the way, sets aside files the game cannot use, repairs textures, swaps broken files for harmless stand-ins, and patches known bugs in MWSE Lua mods.

1. Double-click **`vortex_tidy.bat`**. This only makes a **plan** and changes nothing. The plan is in `conflict-tools\plans\vortex_tidy_plan.txt`. Read it.
2. Optional, but good practice: in Vortex, click **Purge**.
3. Type `vortex_tidy.bat --apply` (see section 2). It does exactly what the plan said. If anything changed since the plan was made, it refuses and makes a fresh plan for you to read.
4. In Vortex, click **Deploy**. Vortex removes the files tidy moved and puts the rest in place.

Tidy offers to delete an OpenMW-only mod (a mod that needs OpenMW's Lua and does nothing in Morrowind). It will not do so while Vortex still has that mod deployed. Remove the mod in Vortex, or Purge first.

Changed your mind? `vortex_tidy.bat --undo` puts back everything the last `--apply` did. Deploy in Vortex again after that.

## 5. Fix everything

1. **See what it would do** (nothing changes): type `mwdialog_check.bat --full --dry-run`.
2. **Do it**: type `mwdialog_check.bat --full`.

If you have saved games in the `Saves` folder, a bare `--full` (no `--preserve-saves`, not a dry run) asks you to confirm first. It rewrites plugins and the load order. Mid-playthrough, use `--preserve-saves=strict` instead. `--yes` skips the question. With no console and no `--yes`, the run refuses and changes nothing.

**Mid-playthrough?** Add `--preserve-saves`, for example `mwdialog_check.bat --full --preserve-saves`. It holds back fixes that could upset a saved game and tells you what it held back. For the most careful version, use `--preserve-saves=strict`. It also leaves your active plugins exactly as they are.

`--full` turns off plugins that do nothing your other plugins do not already do, cleans and fixes plugins, sorts the load order, merges what can be merged, and builds a patch for the rest. It backs up each plugin it changes first as a `.bak` file beside it.

It may ask questions in the black window. For example, which of two mods should win where they change the same place. It remembers your answers, so the next `--full` only asks about new conflicts.

If something is missing (for example a plugin's master file), it stops before changing anything and tells you what to install.

**Undo**: `mwdialog_check.bat --undo-all` puts every changed plugin back to its original and turns back on the plugins it turned off. Add `--dry-run` first to see what it would do.

## 6. Play

Press **Play Morrowind** in `ConflictToolsGUI.exe`, or double-click **`Play Morrowind.bat`** in the `conflict-tools` folder (scripts download). You can also copy it into the Morrowind folder.

It checks that every plugin's masters are there, writes your load order into `Morrowind.ini`, brings the MWSE helper mods up to date, and starts Morrowind. MGE XE and MWSE still load as usual. If it finds a problem, it does not start the game. The window stays open and tells you why.

---

## Where things are

| What | Where |
|---|---|
| The report | `conflict-tools\generated\mwdialog_report.txt` |
| Your load order | `conflict-tools\generated\mwdialog_load_order.txt` |
| Tidy's plan | `conflict-tools\plans\vortex_tidy_plan.txt` |
| Backups | `conflict-tools\backups\`, and `.bak` files beside changed plugins |
| Notes for mod authors | `<plugin>.bugreport.txt`, in a `bugreports` folder in the mod's Vortex folder (or in the Morrowind folder) |

## Something went wrong?

- **Undo tidy**: `vortex_tidy.bat --undo`
- **Undo plugin fixes**: `mwdialog_check.bat --undo-all`
- **"Python was not found"**: this only applies to the scripts download. Install Python again and tick "Add python.exe to PATH", or use the compiled Main File, which needs no Python.
- **Still stuck?** Type `vortex_tidy.bat --pack-report`. It packs the report and logs into one zip in `conflict-tools\reports\`, with your folder names and Windows user name removed. It changes nothing in your game. Open an issue on the GitHub page and attach the zip, plus a copy of what the black window said.

## Want more?

The [README](../README.md) lists every switch. [MORE_INFO](MORE_INFO.md) explains how every part works.
