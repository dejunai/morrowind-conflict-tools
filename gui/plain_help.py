r"""plain_help.py - the GUI's plain-English help line for each switch.

The tools' own --help text stays the full reference (the GUI shows it on a click); this is the short line a player
reads first. A switch missing here shows its tool's text. A test checks every entry names a real switch.

Written for someone deciding whether to tick a box: what it does to their game first, then any warning they need.
"""

# Switches whose tool text the GUI doesn't offer under "details" (it mentions OpenMW conversion, which the GUI
# doesn't show).
NO_DETAILS = {"vortex_tidy": {"--undo"}}

PLAIN = {
    "vortex_tidy": {
        "--staging": "Your Vortex staging folder. Leave blank to use the one Vortex is set to.",
        "--only": "Tidy only these mods (their Vortex folder names; * works as a wildcard).",
        "--skip": "Leave these mods alone this time. To skip a mod every time, add it to "
                  "vortex_tidy_blacklist.txt.",
        "--apply": "Make the changes. Unticked, tidy only builds a plan for you to read.",
        "--yes": "With Apply: don't ask before making the changes.",
        "--undo": "Put back everything the last Apply changed: moved files, patched Lua scripts and repaired "
                  "files.",
        "--force": "With Undo: also put back files that have been changed since the Apply.",
        "--no-assets": "Don't check the mods' meshes, textures and sounds.",
        "--no-lua": "Don't check the mods' MWSE Lua scripts.",
        "--lua-only": "Check only the MWSE Lua scripts; move no files and check no other files.",
        "--lua-level": "Which Lua fixes Apply makes: high (only the surest ones, the default) or medium (more).",
        "--luajit": "The LuaJIT program used to check that patched Lua scripts still load. Leave blank to find it "
                    "by itself.",
        "--lua-log": "Quiet mods that flood MWSE.log by sending their routine lines to their own log file: "
                     "flagged (mods that look noisy, the default), all, or off.",
        "--no-reduce-textures": "Keep textures larger than 2048 pixels at full size instead of shrinking them.",
        "--no-reduce-splash": "Keep loading-screen pictures wider than 2048 pixels at full size.",
        "--no-coins": "A broken or missing model is replaced by an invisible one instead of a Dwemer coin. The "
                      "coin is the default so you can spot what is missing.",
        "--pack-report": "Collect the logs for a bug report into one zip file, with your folder and Windows user "
                         "names replaced. Changes nothing in the game.",
        "--after-mwse-update": "For MWManager: re-apply the MWSE fixes after it has updated MWSE. Not needed "
                               "by hand.",
        "--mwse-version-before": "For MWManager, with the switch above: the MWSE version before the update.",
    },
    "mwdialog_check": {
        "data_dir": "Your Morrowind Data Files folder. Leave blank to find it from where the tools are.",
        "--plugins": "Check this exact list of plugins, in this order, instead of your load order.",
        "--ini": "The Morrowind.ini to read. Leave blank for the one in your Morrowind folder.",
        "--only": "Report (and fix) only problems that come from these plugins.",
        "--min-severity": "How much the report shows: ERROR (only errors), WARN (errors and warnings, the "
                          "default) or INFO (also harmless notes).",
        "--no-sounds": "Don't check that voice and sound files exist (faster).",
        "--csv": "Also save the report as a spreadsheet (CSV) file with this name.",
        "--encoding": "The language encoding of your plugins' text: cp1252 for English and Western European "
                      "(the default), cp1251 Russian, cp1250 Polish.",
        "--fix": "Fix the errors the report finds. You see the plan first and confirm it. Your .esp files are "
                 "backed up, then fixed; .esm masters are never changed (their fixes go in a separate patch "
                 "plugin).",
        "--dry-run": "Show what would be done, and change nothing.",
        "--yes": "With Fix: don't ask before making the changes.",
        "--cross-cell": "With Fix: outdoor objects a mod placed outside their own cell. clamp pulls each back "
                        "inside; move puts it in the cell where it stands. Unset: only listed.",
        "--cross-cell-unmove": "Experimental. With Fix: put back where they were the people and objects scripts or dialogue use "
                               "that another mod moved to a different area (it can cause 'Unable to find referenced object' after "
                               "loading a save).",
        "--cross-cell-moves": "Experimental. With Fix: keep the people and objects scripts or dialogue use that another mod "
                              "moved to a different area where that mod put them, in a form saves can find again. All and Full include it.",
        "--restore": "Put these plugins back as they were before the last fix (from their newest backup), then "
                     "stop.",
        "--no-placeholders": "With Fix: don't add a stand-in gold coin for objects a script needs but no mod "
                             "provides.",
        "--no-copy-dedupe": "With Fix: keep both a companion and a later mod's copy of it in the same cell, "
                            "instead of removing the original in Cell Fixes.",
        "--restore-all": "Put every plugin back to its original, from its oldest backup, then stop.",
        "--undo-all": "Undo everything at once: original plugins back, the plugins the tools turned off turned "
                      "back on, stand-in files removed, reduced textures back to full size, and every Vortex tidy "
                      "(moves, Lua patches, asset repairs) taken back.",
        "--clean-up": "Delete old backup files, keeping each plugin's original and newest backup. Backups of "
                      "plugins you no longer have are deleted too. Try with Dry run first.",
        "--clean-up-undo": "Put back the backups the last Clean up set aside (deleted ones can't come back).",
        "--fix-log": "The file a record of every fix is added to.",
        "--multipatch": "Build a patch plugin that makes your mods work together: merged leveled lists, fixed "
                        "fog and cell names, and the changes several mods make to the same NPC, creature, item "
                        "or spell combined. It loads last.",
        "--disable-mismatched": "Turn off plugins made for a different version of a master than the one you "
                                "have installed.",
        "--mismatch-threshold": "How sure the check must be (0 to 1) before it treats a master as a different "
                                "mod. Default 0.75.",
        "--vortex-downloads": "Your Vortex downloads folder, used to look at a plugin as it was first downloaded. Leave "
                       "blank to use Vortex's setting.",
        "--no-archive-lookup": "Don't open the downloaded mod archives for the master check.",
        "--no-master-guard": "Skip the check for plugins made for a different master version.",
        "--longpaths-undo": "Put back the files that were moved to shorter paths (for Windows' path length limit).",
        "--restore-unused": "Put back the unused textures and sounds the asset check set aside.",
        "--repair-sounds": "Re-save sound files that can hang or crash the game, keeping their names. Needs "
                           "ffmpeg. The originals are kept.",
        "--no-merge-objects": "With Multipatch: don't combine the changes several mods make to the same NPC, "
                              "creature, item or spell.",
        "--no-beast-skeleton": "With Multipatch: don't give Khajiit and Argonian NPCs that lack it the beast "
                               "body skeleton.",
        "--no-voice-carry": "With Multipatch: don't put a voice add-on's lines back on dialogue a later mod "
                            "saved without them.",
        "--all": "The usual repair pass: Clean, then Fix, then Multipatch.",
        "--full": "Rebuild everything from scratch: undoes earlier merges and switch-offs, then sorts, cleans, "
                  "fixes, merges and rebuilds all patches, asking you about conflicts along the way. It asks "
                  "first if you have saved games; Preserve saves keeps a game in progress working.",
        "--header": "Show a plugin's author and description (change them with the two switches below).",
        "--set-author": "With Header: the new author ('+' at the start adds to the old one).",
        "--set-description": "With Header: the new description ('+' at the start adds to it; \\n starts a new "
                             "line).",
        "--conflict-all-places": "With Cell conflicts: also list mods that only put a few objects near each "
                                 "other (handled in the game, not asked about).",
        "--cell-conflicts": "Find mods that build in the same place or change the same objects, and ask you, one "
                            "conflict at a time, which should win or load first.",
        "--defer-pathgrids": "With Fix or All: leave pathgrid repairs for a later Full run.",
        "--only-incompatible": "With Cell conflicts: ask only about mods that can't be used together.",
        "--only-new": "With Cell conflicts: reuse your earlier answers and ask only about new conflicts.",
        "--fresh-answers": "With Full: forget your earlier conflict answers and ask about every conflict again.",
        "--discard-fix-answers": "Forget the keep or apply answers from earlier Fix runs, so changes you once "
                                 "left alone are applied too.",
        "--use-answers": "With Cell conflicts: reuse all your earlier answers, ask only about conflicts that have "
                         "none, then sort and rebuild what they need.",
        "--sync-master-sizes": "With Fix or Full: update the recorded sizes of compatible third-party plugins "
                               "used as masters.",
        "--conflict-min": "With Cell conflicts: how many new objects a mod must add to a place to count. "
                          "Default 5.",
        "--conflict-top": "With Cell conflicts: how many of the worst conflicts the summary lists. Default 40.",
        "--conflict-all": "With Cell conflicts: list every conflict in the summary.",
        "--collide-radius": "With Cell conflicts: how close (in game units) a later mod's renamed copy of the same "
                            "model must be for the earlier mod's copy to be hidden in the game. Default 8; 0 only "
                            "hides the very same object.",
        "--no-interactive": "With Cell conflicts: only report; don't ask about each conflict.",
        "--vortex-dir": "Your Vortex staging folder, searched for files that were never deployed. Leave blank to "
                     "use Vortex's setting.",
        "--no-vortex": "Don't search the Vortex mod folders.",
        "--restore-textures": "Put back the full-size textures the asset check shrank to 2048 pixels.",
        "--remove-unused-masters": "Remove masters a plugin lists but never uses (.esp only, backed up first). Fix everything does this.",
        "--remove-generated": "Delete the silent stand-in sound and music files Fix made for missing ones.",
        "--asset-check": "Also check that every mesh, texture, icon, sound and music file your mods use exists. "
                         "With Fix, missing ones are found in your mod folders or replaced by stand-ins. Adds "
                         "a few minutes.",
        "--no-reduce-textures": "With Asset check: keep textures larger than 2048 pixels at full size.",
        "--no-reduce-splash": "With Asset check: keep loading-screen pictures wider than 2048 pixels at full size.",
        "--no-doubled": "With Fix: don't look for (or turn off) plugins that place the same objects twice.",
        "--scriptfix": "Fix mod scripts that restart a sound over and over (a stuck or stuttering sound), in a "
                      "separate patch plugin. Fix does this too. Scripts it can't change safely are listed in "
                      "a report.",
        "--scriptfix-report": "Only write the sound-script report; change nothing.",
        "--scriptfix-undo": "Take out the sound-script patch (it is backed up first).",
        "--scriptfix-loop-mode": "How fixed sound loops start again: flag (the default, needs MWSE) or restart "
                                "(on every cell change, for a game without MWSE).",
        "--no-scriptfix": "With Fix: don't rebuild the sound-script patch.",
        "--preserve-saves": "Keep a game in progress working: skip the changes that can break an existing save. "
                            "basic skips the risky changes; strict also keeps your active plugins and merges "
                            "exactly as they are.",
        "--mwrecompile": "The MWRecompile program used to rebuild fixed scripts. Leave blank to use the one that "
                         "comes with the tools.",
        "--reenable": "Turn back on plugins Fix turned off for placing the same objects twice (leave blank for "
                      "all of them).",
        "--redundant": "Find plugins that do nothing another doesn't already do (or two versions of one mod) and "
                       "ask which to keep.",
        "--redundant-auto": "Like Redundant, but turn off the plugins that clearly do nothing without asking. "
                            "Two versions of one mod are still asked about.",
        "--no-redundant": "With Full: skip the redundant-plugins step.",
        "--redundant-undo": "Turn back on plugins Redundant turned off (leave blank for all of them).",
        "--trace": "Follow these object IDs through your load order: which mods add, place, delete or "
                   "script them.",
        "--clean": "Clean your .esp plugins of accidental edits: duplicated records, copies of master records "
                   "and other junk (like tes3cmd clean). They are backed up first.",
        "--sort": "Sort your load order: masters first, then the sorting rules (yours and mlox's).",
        "--no-mlox-rules": "With Sort: use only your own rules, not mlox's.",
        "--update-rules": "Remove the mlox rules the sort has to ignore, editing mlox's rule files (your own "
                          "rules file is never edited). Try with Dry run first.",
        "--bug-reports": "Write a bug report file for each plugin that has problems of its own, to send to its "
                         "author.",
        "--no-bug-reports": "Don't write the per-plugin bug report files.",
        "--no-add-masters": "With Sort: don't make a patch name the mod it changes as its master; only sort it "
                            "after that mod.",
        "--no-content-order": "With Sort: don't automatically load a small patch right after the mod it patches.",
        "--restore-dates": "Undo the last Sort (put the old load order back).",
        "--add-all-esp": "Turn on every plugin in Data Files (except MGE XE grass plugins). Try with Dry run "
                         "first.",
        "--merge": "Merge plugins into one: first the new plugin's name, then the plugins or folders to merge. "
                   "Later ones win where they disagree.",
        "--auto-merge": "Merge small plugins into one to free load order slots. Only plugins that don't change "
                        "places or land and can be merged without changing what wins are merged. Try with Dry "
                        "run first.",
        "--merge-name": "With Auto-merge: the merged plugin's name.",
        "--merge-plan": "Suggest bigger merges Auto-merge doesn't make, as a plan to read. Changes nothing. "
                        "Merges that place objects in the world need a new game.",
        "--update-saves": "Bring recent saved games up to date after the load order changed (renamed patches, "
                          "plugin sizes, and the like). You can set how many, or all. Each save is backed up "
                          "first. Try with Dry run first.",
        "--update-saves-undo": "Put back the saves the last Update saves changed (not those you have saved over "
                               "since).",
        "--plan-size": "With Merge plan: at most this many plugins per suggested merge.",
        "--no-follow-up": "Don't run the usual follow-up steps (fix and patch again) after a merge, unmerge or "
                           "sort that changed things.",
        "--unmerge": "Undo an Auto-merge: turn its plugins back on and remove the merged plugin (leave blank for "
                     "every merge).",
        "--merge-all": "With Merge: merge every plugin given, even ones that would normally be left out.",
        "--merge-with": "With Merge: plugins to count as installed for the check, such as the mod the merged "
                        "patches are for.",
        "--play": "Start Morrowind when the other steps are done, without the Launcher.",
        "--steam-appid": "With Play: the Steam app ID (default 22320, Morrowind GOTY).",
        "--play-anyway": "With Play: start the game even if a plugin's master is missing or loads after it, "
                         "or a newly added or updated mod would load among the tools' patches.",
        "--capture-logs": "With Play: when Morrowind closes, save a copy of its logs so the next launch does "
                          "not overwrite them. Keeps the newest 20.",
        "--exe": "With Play: the game program to start (default Morrowind.exe).",
        "--play-force": "With Play: start the game even if Morrowind's own files or the tools' patches have "
                        "changed since they were checked.",
        "--rebaseline-hashes": "Accept Morrowind's own files and the tools' patches as they are now, so Play stops "
                               "warning that they changed.",
    },
    "mwdialog_luafix": {
        "paths": "The mod folders or Lua files to check. Leave blank for every staged mod with MWSE scripts.",
        "--staging": "Your staging folder (Vortex's or MWManager's). Leave blank to use Vortex's setting.",
        "--apply": "Patch the scripts. Unticked, it only shows the plan.",
        "--yes": "With Apply: don't ask before patching.",
        "--undo": "Put back the scripts the last Apply patched.",
        "--force": "With Undo: also put back scripts changed since the Apply.",
        "--level": "Which fixes are made: high (only the surest ones, the default) or medium (more).",
        "--include-own": "Also check this tool suite's own MWSE mods (mwguard, mwcollide and the others).",
        "--luajit": "The LuaJIT program used to check that patched scripts still load. Leave blank to find it by "
                    "itself.",
        "--no-syntax-check": "Patch even without LuaJIT to check the result (less safe).",
        "--log-shim-always": "Quiet a mod's routine log lines even where the suite's guard already does.",
        "--lua-log": "Quiet mods that flood MWSE.log by sending their routine lines to their own log file: "
                     "flagged (mods that look noisy, the default), all, or off.",
        "--no-cache": "Read every script again instead of reusing the last check's results.",
        "--all": "Also list what was left alone on purpose.",
        "--json": "Also save the results to this file (JSON, for other programs).",
        "--diff": "Show each patch as the exact lines it changes.",
        "--core-only": "Fix only the known bugs in MWSE's own files, at once. For MWManager after an MWSE update.",
        "--dry-run": "With Core only: check, change nothing.",
    },
}
