# Changelog (DRAFT, rebuilt 2026-11-29)

Morrowind Conflict Tools: mwdialog_check, mwdialog_luafix, vortex_tidy, `--play`, and the mw* MWSE Lua suite.
By dej (dejunai).

This is a reconstruction, not a log kept at the time. It was rebuilt from the git history, the GitHub
release pages, the fix archive (`conflict-tools\backups\fixes.archive.txt`), the sort undo log
(`generated\mwdialog_loadorder_undo.txt`), the legacy script backups (`backups\legacy\scripts\*.bak_*`),
the deploy backups (`_deploy_backups\`, beside the project folder) and file dates in the Steam install. Short hashes are
git commits. Dates are Pacific time (PT). Anything marked "(approx.)" is dated from a backup file or a
log entry, not a commit. The "Sources and gaps" section at the end lists what could not be recovered.

The format loosely follows Keep a Changelog. Newest first.

Keeping this file current: every change that ships gets an entry here, under [Unreleased] until it is
released. Each release section has a Tests line with the results of the test suites for what went into
that release zip (Python 3.15 and 3.9, run on the released code), not per commit. Releases from before
this rule were tested after release and are marked post-release.

---

## [Unreleased] (after v0.96-beta)

### Added
- The checker reports malformed pathgrids, broken placed-door destinations, missing NPC class/race/faction/spell
  links, and height differences along adjacent winning LAND records. See the [December 3 repair follow-up](RECORD_REPAIR_FOLLOWUP.md)
  for the findings still open in the Steam load order. (2053332)
- Suite development: after editing or refreshing the **lua tools** payload, run
  **python mwdialog_paths.py --deploy-lua** from **conflict-tools** with the game closed. This runs the same
  backup and hash-tracked Lua deployment as **--play** without launching the game. A blocked copy returns
  exit 2. Make suite changes in the payload so deployment keeps the installed files and their hashes in sync. (a48f7d6)
- mwpluginpatches robenHoodHelmets: Robe-n-Hood marks an NPC it first saw bareheaded as never owning a helmet. On
  every weather change and load after that, it deletes whatever helmet the NPC wears (`tes3.removeItem`) and
  puts on a hood or weather hat. A helmet the player gave Jiub vanished that way, more than once; Robe-n-Hood
  only spares followers while they are on a follow package. Now, just before its handlers run, an NPC wearing
  a helmet that isn't one of its hoods or weather hats (read from its own staticConfig and leveled lists) is
  marked as owning it, so Robe-n-Hood leaves it on. MCM: Robe-n-Hood: Keep Given Helmets. (aa4bda1)
- mwcriminal: hold `K` while standing to take owned items with "Must sneak to steal" on. This helps with
  high shelves or the back of a counter. When both actions share `K`, tap it while sneaking to open the
  detection inspector. The two keys can also be bound separately in the MCM. (58662f5, 4b58b0b)
- mwpluginpatches immersiveTravelBubble: during an Immersive Travel trip (silt strider, boat), any actor within
  about half a cell of the player, or hostile to the player, gets Fight 0 and its combat stopped. A cliff racer
  could take aggro mid-trip while the player could not fight back. Its own Fight comes back when the trip ends
  or it is left behind (kept in `ref.data`, so a save or cell unload mid-trip still restores it). Companions and
  Immersive Travel's own crew and passengers are left alone. The trip is read from Immersive Travel's own
  `isTraveling`, found through its save handler as mwsaveguard does. MCM: Immersive Travel: Safe Trips. (1dd2778)
- Cell Fixes: a placed object one mod moves and another mod, not built on it, replaces in place (another object
  at the original spot) is put together: the replacement goes where the mover put it, whichever of the two
  loads last. The mover's own copies of the original object left at the original spot get the replacement
  too. A later plugin built on both is left to decide. This builds what the hand-made
  "The_Stolen_Sweetrolls - Seyda Neen Patch.esp" did (the Sweetrolls house and window with Shabby Seyda Neen
  and abotWindowsGlow) and 568 more such clashes on this load order (window, kelp, menhir, creature and
  sound-emitter replacers against mods that moved the same objects).
- mwpluginpatches quest tidy, for every quest plugin: `mwdialog_check --fix` reads the load order's dialogue
  into `MWSE\config\mwpluginpatches_quests.json`. A topic only one plugin has, that tests one quest's journal
  only and that nobody teaches outside that quest, is hidden once the quest is finished. A started quest that
  only named speakers can finish is closed when all of them are dead or have been disabled for 72 game hours
  (for example Note to Hrisskar after Vanilla Quest Tweaks' warn-Fargoth ending disables Hrisskar). It opens
  again if one of them comes back. This replaces the Clean Tales of Seyda Neen "illegible handwriting" and
  Bitter and Blighted "Abaesen-Pulu Egg Mine" patches; both topics are caught by the general rule.
- mwpluginpatches: dialogue and journal typo fixes through infoGetText (no plugin is edited), switched by "Fix
  Dialogue and Journal Typos" (Plugin Patches, Quests page). The fixes are plain text, one per line
  (`plugin | topic | wrong text | right text`): the suite's own in `mwpluginpatches\typos.txt`, and the user's
  in `MWSE\config\mwpluginpatches_typos.txt`, made with notes on first start and never overwritten. A fix only
  changes a line that still comes from that plugin, under that topic, and still holds the wrong text. Fixes so
  far: Clean Tales of Seyda Neen, Iyani's "those eggs" line after Egg Hunt ("the mea thatl I cooked"); AFFresh's
  "his fried, Sky-Crest" journal entry and Fine-Mouth's "He is true friend of"; Service Requirements' refusal
  "obligated to server you". (3e14d46)
- mwconsole: a "Clear stuck combat" quick key (unbound by default) for when the engine keeps the player in
  combat after every fight is over: every actor on the player's hostile list stops combat, then the player.
- mwcustomclasspersistence: the race, sex, face and hair accepted in the race menu are saved and picked again
  the first time that menu opens in a later new game (can still be changed there; MCM "Remember race, sex,
  face and hair", on by default with the mod).
- `--cell-conflicts` / mwcollide: unrelated objects that clip are spread, never hidden. The data file's new
  `spread` part lists loose, unscripted items within 64 units of an unrelated mod's visible object (the later
  mod's item when both are items; never ivy, webs, banners, rugs and other mostly empty shapes). In the game,
  with "Move clipping items aside" on (off by default), an item whose bounding box is at least 20% inside the
  other's (an object at most 40 times its size) is moved at most 48 units, away from it first, onto a flat
  surface within 12 units of its old height, with room above and clear of everything near it; with no such
  spot it stays. Items already moved from where their mod put them are left alone; switched off or no longer
  listed, a moved item goes back unless moved again since. Live dry run: 512 candidates in 89 cells.

### Changed
- Asset scans reuse relative paths and find empty folders that need ASCII renames during the same walk.
  The plugin read cache tracks its byte total as files are loaded, replaced, or evicted. (afae413)
- Routine MWSE suite messages go to the suite and module logs. Errors remain visible in `MWSE.log`. (d812087)
- Dialogue Trace leaves routine topic population off by default and distinguishes confirmed results from
  results whose post-response event never arrived. Hang Watch repeats detailed reference rankings only when
  the census changes or a slow frame triggers a report. (25e8f1e)
- `--undo-all` also undoes the asset changes. After `--restore-all`, `--redundant-undo` and `--reenable` it runs
  `--remove-generated` (stand-ins out) and `--restore-textures` (reduced textures back to full size). It then
  runs `vortex_tidy --undo` once for every `--apply` in tidy's journal (its moves, Lua patches and asset
  repairs), as a separate process, until none is left or one can't be put back (exit 2, and it says so). With
  `--dry-run` it only reports how many tidy runs there are. (b2d8d60)
- `mwdialog_check.py` no longer imports 65 names it never uses (Copilot audit D2). The 38 that other code reads
  through it (tests, `mwdialog_assets`, `vortex_tidy`, `mwdialog_longpaths`, MWManager) stay, listed in a comment. (b2d8d60)
- Review of 0.96-beta (Perplexity, 44be920):
  - Cell Fixes' objects-adrift rule also keeps a build in the sky. Four or more of one plugin's high objects
    within 2048 units of each other, at any heights, now count like a stash, so a sky island's lowest piece is
    kept. Before, the height-band rule protected the pieces above it, but the bottom piece could be deleted.
  - `--preserve-saves=basic`: README, MORE_INFO and `--help` now say outright that it still rebuilds Cell
    Fixes. Objects adrift in the sky and doubled objects can be deleted, and unowned things given owners,
    mid-playthrough. Only `strict` leaves Cell Fixes alone.
  - luafix: an in-place write (kept so Vortex's hard links stay shared) that fails now writes the original
    bytes straight back before raising, so neither name is left half written.
  - Tests outside Windows: LuaJIT tests use a `luajit` on PATH or skip, and the tes3conv, texconv and
    MWRecompile tests skip, since the bundled tools are Windows programs.
- deploy.py retires files an earlier deploy shipped that the project no longer has (renamed or deleted, per git
  history): backed up like an overwrite, then removed, and ROLLBACK.ps1 puts them back. A copy changed in the
  target is kept, with a warning. Before this, the old `mwsoundfix` helper stayed in the deployed lua tools
  after the rename, and `--play` put it back into Data Files on every launch, so its MCM page still showed.
- `--soundfix` is now `--scriptfix` (it fixes more than sound loops); the old switches (`--soundfix`,
  `--soundfix-report`, `--soundfix-undo`, `--soundfix-loop-mode`, `--no-soundfix`) still work. Its patch is
  `mwdialog_check - MWScriptFix.esp`, its data `MWSE\config\mwscriptfix_data.json` and its MWSE helper
  `mwscriptfix` (MCM page "Script Repairs"). The next build removes `mwdialog_check - MWSoundFix.esp` (backed
  up) and `mwsoundfix_data.json`, and `--play` prunes the old helper. A save made with the old patch names it
  as a missing file once on load; the game carries on. The MWSF_Epoch global and the mwsf* script variables
  keep their names, since saves hold their values.
- mwperformers MCM: "Listed Performers" shows only places with more than one performer (the others have no one
  to pick between); the summary says so.

### Fixed
- `--full` keeps the old Cell Fixes file available for save protection and excludes its records from
  scans until the final rebuild. The final scan uses the rebuilt patch or the version save protection
  retained. A dry run previews the rebuild without treating an old patch as new.
- Cell Fixes skips malformed pathgrids during routing and interior restoration. Multipatch excludes deleted cells
  from its fog and exterior-name passes. The Steam repair removed three redundant deletion headers for the Domes
  of Kasia, Serlyn and Udok from the backed-up generated Multipatch. Sotha Sil Expanded still supplies the original
  deletions, and the patch hash recorded for `--play` matches the repaired file. (2053332, 0050cc4)
- `--fix` and `--full` review repairs that can change authored content. Both Apply and Keep decisions are remembered.
  Unattended runs replay saved decisions and defer undecided changes. `--discard-fix-answers` resets the saved answers.
  Dry runs defer prompts, repair writes, reports, and cache and settings updates. (2053332)
- Third-party ESP master-size synchronization requires `--sync-master-sizes`. Same-count repairs preserve the
  header record count. Byte-identical repairs skip plugin writes and backups, and unchanged generated patches
  still refresh the manifest used by `--play`. `--only` preserves shared patches. Hidden placeholder references
  retain their numbers across builds, including when objects are removed and later return. (2053332)
- Result-script checks recognize actual Journal and AddTopic commands and preserve quoted semicolons and message
  text. Mesh aliases are checked against their source before a plugin is retargeted. An overridden broken asset
  record stays in its plugin when a later working version masks it. Master-name repair uses active targets, and
  duplicate placement repair keeps a copy that another plugin edits. (2053332)
- MWConsole's Developer page shows the current user-script setting after confirmation or a redraw. Its new
  command name and Lua fields save a one-line snippet directly from the MCM. (099f450)
- Bard dialogue uses an installed third-person animation set with an override layer when available. The borrowed
  sets only replace Idle9, so the dialogue uses the actor's normal Idle without MWSE's missing-layer warning. (4b58b0b)
- Float Fix warns when the hide confirmation targets a static object that could be architecture. Closing the
  console clears its previous selection from consideration for the hide hotkey. (4b58b0b)
- Quests for Clans and Vampire Legends: the placed Fake Gold Coin uses a non-currency ID to avoid the engine's
  unknown-gold warning. Its appearance, value and ownership are carried over. Previously collected coins keep
  their original ID. (68a60ee)
- Store Entrance Chimes waits half a real-time second after leaving a shop to give the cell transition time
  to finish. Another cell change or save load during that delay cancels the pending chime. (68a60ee)
- SSQN uses its existing fallback for quest icons whose image files are missing. (25e8f1e)
- `--scriptfix` also guards explicit weather-driven sound loops with a per-reference flag so the same loop
  starts once until its script stops it. (25e8f1e)
- Copilot review of 0.96-beta (89fc292):
  - `mwdialog_check` stops with "needs Python 3.9 or newer" on an older Python, instead of failing later with
    an unclear error. `mwdialog_check.bat` and `vortex_tidy.bat` skip the Windows Store `python.exe`
    placeholder, which only opens the Store, and use the first real Python on PATH.
  - A `<plugin>.mwdtmp` left in Data Files by a plugin write that failed or was cut off is reported at the
    start of each run, with which copy reads as a whole plugin (delete the leftover, or rename it over a
    damaged plugin). Nothing is changed.
  - mwconsole's "Safe mode for scripts" now says it guards against mistakes, not a script written to get
    round it (scripts can still reach the unblocked functions through `_G`).
  - Report scrubbing no longer replaces a Windows account name that is very short or an ordinary word (User,
    Admin, Owner...) everywhere it appears as a word; the profile folder path is still replaced.
- mwpluginpatches enchantingRealismSpells: when an enchanter answers "- to enchant", Enchanting Realism gives the
  player every spell Magicka Expanded tracks, to fill the enchanting menu. That included the Weather Magic pack's
  Ash Shell Paralysis, a disease. The player was left paralysed after the conversation, and Modernized 1st Person
  Experience's view roll built up into a slow lean while they couldn't move (Galbedir). Any spell it gives that
  acts just by being had (disease, ability, curse, blight) is now taken back at once; castable ones stay for the
  menu. MCM: Enchanting Realism: No Paralysis From Enchanters. (b6bf89f)
- mwpluginpatches UI Expansion topics: UI Expansion keeps, on each topic row, the response the topic gave when it
  first coloured the list, and greys the row only once that response has been heard. A conversation that moves a
  quest on (Caius Cosades's orders) changes a topic's response, so asked topics stayed amber while others greyed.
  The kept response is now cleared before each refresh, so UI Expansion looks up the current one.
  (0264313, changelog 6502e6e)
- Cell Fixes: a rebuilt interior's lighting/fog (AMBI) and water height are the winner's, written out in the
  patch's CELL head. Before, the head was copied from the last plugin other than the loser; when that head had
  no AMBI the game kept the one loaded before it, which could be the loser's (loser after the winner, then a
  plugin that only adds an object). `--fix` also lists the rebuilt interiors in
  `MWSE\config\mwpluginpatches_rebuilt.json`. (88b750e)
- mwpluginpatches ltbdRebuiltCells (new): Let There Be Darkness sets an interior's ambient, fog and sun colour
  from a table by place name, tuned for the original layout. Balmora, South Wall Cornerclub as
  South Wall_TG_Hideout.esp builds it (ambient 55,35,35, no sun) got ambient 20,20,20 and a blue sun: dark
  corners and glaring lamps. The interiors Cell Fixes rebuilt are taken out of that table (module table only,
  LTBD's files untouched), so LTBD scales the rebuilt room's own colours with its sliders. (88b750e)
- mwpluginpatches mcaSitters: a sitter (eater or MCA drinker) with no seat where it was placed sits in mid-air
  when a layout mod, Cell Fixes or mwstranded moved its stool (MCA's drinker in the Cornerclub was 126 units
  from the nearest one). It is moved onto the nearest free stool, chair or bench on its floor within 192
  units, facing the seat's way, one sitter per seat; if none is free it is left and logged. Done in the game,
  not offline: MCA's sitters come from levelled lists, the seat offset depends on the deployed .kf, and which
  seats are taken depends on who is in the cell. (88b750e)
- mwcompanions: the repair that makes a companion with no AI package follow again only takes one it has seen
  following the player (marked in the companion's saved data). Companions of Morrowind sets `companion = 1` on
  its people before they are hired, so an unhired Argonian on an Immersive Travel silt strider joined the player. (0203019)
- `--soundfix` (the MWSoundFix patch) also rewrites a script that names its own object as the target of AddItem
  or RemoveItem (`"NV_P_Crate"->AddItem ...` in NV_P_Crate's own script) to the implicit form, which acts on the
  running reference. The Stolen Sweetrolls' crate restocking itself that way sent the engine into endless
  recursion when you left Arrille's after sleeping, and the game ran out of stack (no MWSE crash report could
  be written). Only scripts attached to exactly one object and never started with StartScript are touched;
  27 on this load order. The usual fidelity gate applies.
- AFFresh's "his fried, Sky-Crest" journal entry and Fine-Mouth's "He is true friend of" line are now fixed by
  mwpluginpatches' typo fixes in the game; `--fix` no longer writes them into the ESM fixes patch.
- mwpluginpatches: Empty Barter Hide no longer logs "Invalid item parameter provided" for each leveled list in a
  merchant's unrestocked stock. It checks the possible items in the list and keeps Barter visible if any can
  be sold or if the list cannot be resolved safely. (25e8f1e)
- mwcriminal: Intruder no longer forbids resting (or turns anyone hostile) in a home whose household is all
  dead, such as a killed owner's shack: it judges by cell name and hour alone, and there is no one left to trespass
  against.
- mwcompanions: a companion (`companion = 1`) left with no AI package at all stood still, was missing from the
  follower list and the HUD, and its script's follow part never ran (Jiub; seen live: package nil, AI on, not
  knocked down). It gets its follow on the player back after a load, a cell change, a closed menu or dialogue,
  and on the follower sweep. One told to wait (a wander package) and Attend Me companions are left alone.
  The package is checked a second later (an actor takes a new package on its next AI update). Still none: if
  the engine is not running the actor's AI, its AI distance check is forced once; otherwise the reference is
  disabled and enabled once per load so the engine builds a new planner. Each step is logged.
- mwcompanions: a collapsed companion whose object has a second reference (a clone) never got up: the recovery
  looked it up by object id and found the other one. It now finds the collapsed reference itself.
- mwcompanions: a companion that goes from following to no AI package at all is logged with the last 30
  companion events before it (dialogue results run on it, damage, collapse, recovery, combat, cell changes), to
  find the cause of Jiub's lost package; a fresh actor of his follows and survives collapse and recovery, his
  own mobile takes no package at all.
- mwcompanions resilient followers: a collapsed companion whose recovery timer was not in the save stayed on
  wander where it fell, for good (Jiub, found in the water off Seyda Neen). Its recovery is now started again
  when the save loads and whenever it comes into a loaded cell.
- mwcriminal evening locks: a home with no owner on its door whose household is all dead is no longer locked
  (no one is left to lock it). What is seen is kept in the save per cell, so it stays open after the interior
  leaves memory, until someone alive is seen there again.
- README: `--collide-radius` still described the old rule (anything within 32 units hidden).

### Documentation
- Reconciled the December 2 evening changelog and added the December 3 Steam deployment and open findings to
  the [record repair follow-up](RECORD_REPAIR_FOLLOWUP.md). (311de0d, 0050cc4)

## [0.96-beta] - 2026-11-30

Tests: 3.15 2472 passed, 44 skipped; 3.9 2509 passed, 7 skipped (also in mwdialog_version.TESTED).

### Added
- vortex_tidy's plan ends with a "# made by:" stamp: the version and a digest of vortex_tidy.py and
  mwdialog_*.py. --apply refuses a plan made by other code (an update since, or a plan from before stamps),
  even when its lines read the same, and writes a fresh plan for review; the old one is kept as
  vortex_tidy_plan.prev.txt.
- vortex_tidy's asset check: a TGA or BMP under Textures\ that one of the mod's own world models draws gets a
  DXT DDS with mipmaps in its place (power-of-two size, BC1 unless the image has alpha); the game loads the
  .dds for the .tga/.bmp name, and the original goes to Off like every other repair (--undo puts it back).
  Skipped when a .dds of that name exists anywhere (the mod, another staged mod, Data Files or a BSA), since a
  new one could change what is shown. A TGA texconv refuses (junk colour-map fields with no colour map, as in
  The Sable Dragon) or can't read (8-bit palette TGAs, as in Better Heads) is read by the tools' own TGA
  reader, which now also expands palette TGAs, and handed to texconv as a clean true-colour copy.
- `--play --capture-logs` (also `Play Morrowind.bat --capture-logs`, which now passes its switches on to
  `--play`): when the game exits, a hidden watcher copies MWSE.log, `Data Files\MWSE\logs\`, Warnings.txt,
  the MGE XE / mgeHost64 / d3d / MSOC logs, Morrowind.ini and the Windows Application Error events for the
  game to `reports\log-captures\<date-time>[-crash]\`, so a relaunch can't overwrite them. Logs only,
  scrubbed as they are copied of the user name and folder, PC name, account id (SID) and the game's full
  path, by the same Scrubber as `--pack-report`; a file that isn't plain text is left out. Keeps the
  newest 20; pruning deletes only its own timestamped folders (`mwdialog_logcapture.py`).
  (untested in game)
- `--pack-report` also replaces the PC name (`%COMPUTERNAME%`, whole token, any case) with `<COMPUTERNAME>`
  and a Windows account id (`S-1-5-21-...`) with `<SID>` (`mwdialog_report.Scrubber`, shared with `--capture-logs`).
- A checkbox GUI in `gui/` (`Conflict Tools GUI.bat`) with a tab per tool (mwdialog_check,
  vortex_tidy, mwdialog_luafix). The switches come from each tool's own parser; Run opens the
  command in its own console. It deploys to the Steam `conflict-tools` folder;
  it stays out of the release zip until tested. (d37ad75, 2026-11-29)
- The GUI: MWManager's dark "ash and brass" theme (0757c60); vortex_tidy's tab first and luafix's set apart
  on the right, a finished plan opened in its own window, no Python placeholder shown as a default
  (3903ed7); the OpenMW conversion switches and the legacy `--patch-esm` hidden (f23dfd8, 3f4ec3a); each
  tab's everyday switches up front with the rest in a collapsible Advanced section, and a Common menu of
  one-click runs such as Build Report and Build Tidy Plan (6777349); a plain-English help line for every
  switch, the tool's own help one click away (1c4aaec). (2026-11-29)
- `--fix` deletes an outdoor object left adrift in the sky: the lowest point of its model more than a cell
  (8192 units) above the highest thing under it (land, sea or another object). 2048-8192 units up is only
  listed, as some hang there on purpose (Baar Dau's ropes). Markers, scripted objects, objects a script
  or dialogue names, actors, objects moved between cells and stashes (4 or more of one plugin's objects
  at one height) are left alone. The test install: 5 deleted (a tree at z 19057, Kogoruhn's lava fires
  near 75000), 38 listed. (c83947e, 2026-11-29)
- `--fix` checks outdoor references a later plugin put in another cell (`mwdialog_crosscell.py`).
  Things scripts or dialogue name that a plugin other than their owner moves to another cell (MVRF)
  are listed, ranked by whether a script names them and whether it is their only outdoor
  reference, not by load order slot (Relyn Sarano, moved by Concept_Arts_plantations.esp at slot
  396, and Adondasi Sadalvel, moved by Vivec Striderport.ESP at slot 178, both gave "Unable to
  find referenced object" after a load). `--cross-cell-unmove` cancels such moves in Cell Fixes; the cause is unproven, so check
  in the game. References put outside their cell without a move record are listed too;
  `--cross-cell=clamp` pulls them back inside (height and rotation kept), `--cross-cell=move`
  files them in the cell they stand in. Nothing changes without those switches. (2026-11-29)
- `--cross-cell-moves` (with `--fix`; `--all` and `--full` include it) keeps such moves where the
  mod put them: Cell Fixes deletes the moved reference and places an equal one of its own in the
  target cell, with no move record. Unproven, so check in the game. It can't be used with
  `--cross-cell-unmove`. (2026-11-29)
- A read-only Lua duplicate-function report (`python lua_fingerprint.py [--lua-dupes] [data_dir]`).
  Parallel copy of MWManager's lua_fingerprint (759249f), to be unified later. It fingerprints
  MWSE functions and event hooks, names remakes or superseded mods (for example Impact Sounds
  vs Character Sound Overhaul) and shared library code (identical in 3 or more mods), and writes
  `reports/lua_dupes.md`. The sqlite cache lives in `generated/`, not under Data Files. Mods
  are not modified. (2026-11-29)
- `mwstranded_data.json` (`--cell-conflicts`) gives each interior `rebuiltBy`, the plugins that rebuilt
  it in load order, and an object to move that is not a door `to`, `[x, y, z]`: where it stands in the
  rebuilt layout, when the rebuilding plugin moved the whole layout by one offset (at least 4 objects of
  the old layout found again in the new one, three in four of them moved alike, by 64 units or more).
  mwstranded uses `to` first, as before; without it, it still looks along the path grid from the way in.
  Both are additions to version 1: `to` is left out when there is none, and older lists still load.
  (2026-11-29)
- `--fix` (Cell Fixes) gives an owner to things a mod adds, with no owner, to an official interior that one
  person owns: at least 10 takeable things from the official master there, at most 10% of them unowned, and
  one person owning 85% or more who is still placed there and not dead (never a guard). Things with a
  script, a mod's own things a script or dialogue names (quest items), and things with an owner, faction or
  global already are left alone. Listed in `mwdialog_door_owners.txt`. Found by OAAB Ebonheart Six Fishes,
  which leaves 207 takeable things in the Six Fishes unowned; the install's dry run gives 958 their owner
  across the load order (`unowned_added_verdicts` in `mwdialog_ownership.py`). (2026-11-29)
- The asset check reads each font Morrowind.ini names (`[Fonts]`) and reports one whose texture isn't in
  `Fonts\` (a `.fnt` names it at byte 12; the game adds `.tex`): its text shows blank. Found by Better
  Daedric Font installed without its `daedric_font_obw.tex`, which left every magic scroll blank. Only a
  loose `.fnt` is read (`font_texture_problem` in `mwdialog_datatree.py`). (2026-11-30)

### Fixed
- The tools' TGA reader skipped colour-map bytes a TGA without a colour map doesn't have, misreading such
  files (splash screens and the new texture conversion).
- A dry run (`--dry-run`) of mwdialog_check writes nothing into the game folder or Data Files, and
  the tools' caches are never kept beside Morrowind.ini. Run from outside the game install (the
  repository, or another copy of the tools), the asset check wrote `mwdialog_asset_cache.sqlite` into
  the game folder; the master check's `mwdialog_mastercheck_cache.json` and
  `mwdialog_mastercheck_facts.json`, the object and pathgrid caches and a dry run's
  `mwdialog_soundfix_report.txt` went there too, and a dry run made `mwdialog_auto-merge.blacklist.txt`
  when it was missing. The caches now go where the tools keep their own files: `conflict-tools\generated\`
  when installed in the game, the folder a caller such as MWManager routes them to, or else
  `generated\game-<name>-<hash>\` beside the tools (or under `MWDIALOG_CACHE_DIR` when that is set), one
  folder per game. A dry run uses the blacklist's
  default without writing it. A cache an older run left in the game folder is no longer used; delete it
  when you like. (2026-11-29)
- Inventory icons are checked the way the game looks for them. A `.tga` or `.bmp` name is also
  found as `.dds`, but a `.dds` name is never found as `.tga`, so a record naming `x.dds` with only
  `x.tga` there shows the default icon. The check matched icons by name without extension and
  passed them: Vanilla_TR_OAAB_Armors_Rebalance.ESP names `.dds` icons over Tamriel_Data's `.tga`
  ones (the Templar tower shield, the dwarven scrap and trollbone sets), and Price Balance - Merged
  does the same for ambergris. `--fix` now gives such a placed or used record the icon an earlier
  plugin's version uses (Tamriel_Data's `.tga`), else the same path with the extension of the file
  that is there; no placeholder icon is made over it, and a twin under the wrong extension is no
  longer copied in from Vortex or moved back from `.Orphaned`. Icons are no longer looked for
  under Textures, and book art follows the same rule (it may name `textures\` itself). Textures
  still match `.dds`, `.tga` or `.bmp` whatever the extension says, as the game loads them.
  Multipatch's icon check follows the same rule. (2026-11-29)
- The floating-items list (`mwfloatfix_data.json`) no longer lists items `--fix` already handled
  or that still rest. An item was judged by its author plugin but placed where Cell Fixes put it,
  and its support was compared with where the author saw it, never with how far the item itself
  moved: items carried along with their support or lowered with the land were listed as
  floating. Now a support (or the land) counts only when it moved differently from the item,
  the support is looked for where the item's author put it, and a deleted support doesn't
  count while an equal one (the same object or model, scale and height, within 16 units: a
  doubled-object deletion's kept copy, Repopulated Morrowind's re-placed furniture) still
  stands under the item. `--fix` records the outdoor items its floating-items pass put down or
  found resting (`mwdialog_float_settled.json`, tied to that build of Cell Fixes by size and
  FNV-1a) and the list leaves them out, so outdoors the game only checks what that pass left.
  On the current load order the list goes from 3323 items (2993 inside, 330 outside) to 3180
  (2831 inside, 349 outside) before that record exists; the next `--fix` drops the outdoor
  items it put down. (2026-11-29)
- Doubled objects (`mwcollide_data.json`, and what `--fix` deletes in Cell Fixes) no longer pair
  different things that just sit close together. Anything of the earlier mod within 32 units of
  anything of the later mod's counted, so va_imperialbank's ivy, shelf, ledgers and bookend in
  #1,-13 were all "doubled" with Dallara Ebonheart's one lantern, and Adamantium Armor
  Naturalized's helm with sb_smith's anvil activator. Now a double is the same object within 64
  units; the same model under another id of the same record type within `--collide-radius`
  (now default 8) at the same turn and scale; or another object of the same type (not land or
  buildings) at the very same spot, turn and scale (a tree swapped for a tree). Never across
  record types, with types and models read from the plugins. Pairs are one to one, surest and
  nearest first, so one kept object hides at most one other. On the current load order 86 of
  824 listed objects drop out (107 cells to 62); the 712 same-object doubles stay. Rerun
  `--fix` (or `--cell-conflicts`) to rewrite the list. (2026-11-29)
- `--cross-cell-moves`: the new references in Cell Fixes are numbered 1, 2, 3..., as the Construction
  Set numbers a plugin's own. Numbered from 0x700000, the game rejected all six at startup ("Object
  reference ... missing in master file", in the cell each was moved to: Relyn Sarano, Adondasi
  Sadalvel, dul gro-dush, cliff racer, p_fortify_luck_s, TR_m3_OE_Pack_Guar). The deletions were fine.
  Rerun `--fix --cross-cell-moves` (or `--all`/`--full`) to rebuild the patch. (2026-11-29)
- Cell Fixes copies an exterior cell's head with the name `--fix` gives back to an .esp that blanked it.
  Cell Fixes is built before that fix is written and loads after the mods, so a copied blank head could
  blank the name again. (2026-11-29)
- luafix KB53: Animated Dialogue's particle service starts again. The first KB53 listened for a
  `uiUnactivated` event that MWSE doesn't have, so the handler table got a nil key ("table index
  is nil", particlecontroller.lua:60) and particles never initialized. The dialogue window closing
  is now caught the way the mod itself does it: `uiActivated` for MenuDialog, then that window's
  `destroy` event. A file the first KB53 already patched is corrected on the next luafix run. A new
  test checks that every Known Bugs patch names only events in MWSE's own event list. (2026-11-29)
- luafix KB14: Nocturnal Moths no longer restarts its moth loop on every cell change, load and
  night/weather change. Its guard asked `tes3.getSoundPlaying`, which says a playing loop on a
  light isn't (mwsoundguard.log RUNAWAY on `light_com_lantern_02`); the mod now keeps its own
  record of the loops it started. Restore the mod's release files and re-run luafix. (2026-11-29)
- luafix now writes through Vortex hard links when it patches a file in place, so the staged file that
  wins in Data Files keeps its patch. Before this, a patched file could be split from its Vortex copy and
  the old version kept loading (the repeated Tamriel Data / KB52 errors). (2c9af6c, 2026-11-28)
- luafix KB53: Animated Dialogue 2.4.0 no longer crashes on particle controllers that were freed while
  dialogue was open. Controllers are looked up again from the live scene, dead references are dropped,
  and the per-frame handler runs only while a dialogue is open. (b2a48db, 2026-11-29)
- tidy now walks and, when safe, renames non-ASCII folder names the same way it already does
  for files, including a top-level asset folder whose transliterated name is a known game
  folder and an empty non-ASCII folder. A master, a model or another plugin that names the
  folder still blocks the rename. User lines say "file or folder name" when a folder is
  involved. (2026-11-29)
- tidy no longer leaves a file or folder in place just because a plugin names the old path.
  A `.esp` or `.omwaddon` that names it is edited in place (backed up first). A master is
  never edited; an override is inserted into `mwdialog_check - ESM fixes.esp`, recorded in
  `generated/mwdialog_ascii_journal.jsonl`, and reapplied each time that patch is rebuilt
  after checking the renamed asset is still in the active load and the referencing master
  is still in the load order. Stale journal entries are skipped and logged.
  `vortex_tidy --undo` marks the run so the next rebuild leaves those overrides out.
  A model that names the path still blocks the rename. (2026-11-29)

### Lua suite
- mwpluginpatches killMertaFix: the Guild of Vampire Hunters Vivec rumor's `Journal VH_Merta 1` now
  runs as `SetJournalIndex VH_Merta 1` (blocked on infoResponse, then run again with
  `tes3.runLegacyScript`), so the quest no longer starts or finishes from the rumor and no
  notification is shown. The journal info's Finished flag is no longer cleared and saves are no
  longer un-finished on load. The rumor is also hidden from speakers whose script has a NoLore local
  (Imperial Employment Office's Augustus Severinus told it). Ordinators are still blocked.
  (2026-11-29)
- mwcriminal (MWS-29): evening knocks stay open; a knock may or may not be answered, mainly from
  disposition; a real knock sound now ships (the Pixabay recording replaces the generated wav).
  (be8250e, e9cfd48, e9e8334, 2026-11-28)
- mwpluginpatches (MWS-31): items marked with Keep This are blocked from barter offers. (148762d)
- mwpluginpatches (MWS-32): Glow in the Dahrk window lights no longer stack. (12e94aa)
- mwcompanions (MWS-33): companion aggression controls. (18f03dd, 2026-11-29)
- mwcriminal (MWS-29): a successful knock also takes the player inside. (6f1f200)
- mwcriminal: after-hours shop doors are locked from public interiors; ladders and sewer hatches are
  never evening-locked; hostile or wild creature detection is no longer suppressed. (1e4b03c, cb046bf,
  fd8f382)
- mwpluginpatches: the Abaesen-Pulu Egg Mine topic is hidden after Bitter and Blighted ends; any
  Warehouse Shipping Log counts for AFFresh; Store Entrance Chimes ring when leaving a shop; map fast
  travel only goes to visited places, and works through map icons; the Immersive Travel save warning is
  hidden for autosaves; Kill Merta is no longer completed from the rumor; drinking a potion plays a gulp.
  (b6074e8, 2ec36bc, 6660bc4, 383320e, 3ae28b5, 5b1b81c, 2e3ae90)
- mwpluginpatches: with Sorry We're Closed installed, Immersive Travel's "Take me to..." uses that mod's
  service refusal for the NPC at the current hour; a refused service shows the refusal line and the travel
  menu does not open. (a1970f7)
- mwcriminal: sneak-witness protection covers creature followers and non-hostile creatures (such as
  Seyda Neen farm animals); hostile creatures always detect the player, and hostile ids are scrubbed from
  the saved list. (b47ffee)
- mwcriminal: sneak-witness protection for ordinary creatures now covers only those with fight
  30 or less (Seyda Neen farm animals stay covered); unlisted wild creatures from 31 up detect
  the player again. Creature followers stay protected below 50. (edec90a, 2026-11-29)
- mwcriminal: the knock sound is now abot's knockdoor.wav from Door Locks, used with permission,
  in place of the Pixabay clip. (ac4abd1, 2026-11-29)
- mwexitguard: a new exit.lua ends the game by flushing the C runtime buffers and calling
  TerminateProcess, falling back to ExitProcess if that fails, so DLL shutdown does not run.
  The Exit button, the confirm box and Alt+F4 all use this path. That avoids the exit crash
  (ucrtbase 0xc0000409, fail-fast code 7) from MGE XE's d3d8.dll destroying its still-joinable
  FixedFuncEmu shader-precache thread during shutdown. A new MCM switch, "Skip Renderer
  Shutdown on Exit", is on by default; turning it off restores the old ExitProcess path.
  (66e75cd, 2026-11-29)
- mwconsole: the qqq command now exits through mwexitguard.exit.now, with ExitProcess kept as
  the fallback if that module cannot load. (24e8178, 2026-11-29)
- mwpluginpatches (MWS-32): the Glow in the Dahrk window-light patch no longer walks windows
  every frame. Duplicate lights are cleaned up when a window is activated, when GITD resets or
  updates a light, and on cell change. Extra lights are unlinked from the nodes they light
  before they are removed. On exterior cell changes, only windows whose cell has unloaded are
  cleaned; interiors still get a full cleanup. deleteDynamicLightAttachment(true) is never
  called. Friends and Frens' Jiub delay is now a 1-second timer instead of a per-frame clock.
  (780a596, 2026-11-29)
- mwconsole (MWS-47): selection details collapse the Variables section behind "Variables (N) [+]",
  add a Combat target line, and list attached animation files (base and custom .nif/.kf) under
  the Mesh line, marked loose or BSA. No per-frame work. (2026-11-29)
- mwdialogtrace (MWS-48): a new read-only dialogue trace, off by default (Dialogue Trace tab). It
  logs which reply each lookup picks, whether each reply's result script runs, is blocked or is
  skipped, and the choice-button count, to `MWSE\logs\mwdialogtrace.log`. It never reads reply
  text and changes nothing. (2026-11-29)
- mwpluginpatches (MWS-44): Immersive Travel's "Take me to..." is hidden when any Service Refusal
  info matches the speaker (Sorry We're Closed night hours, vanilla cases such as Blatta Hateria,
  or any other plugin), not only Sorry We're Closed's. (6360802, 2026-11-29) A click now shows a
  short generic refusal; the refusal's own text is never read, so Hide the Skooma no longer stashes
  the player's skooma. (2026-11-29)
- mwpluginpatches (MWS-49): Barter is hidden when the speaker has no barter gold and nothing the
  engine would currently sell, including stock in containers they own in the same cell; equipped
  items, gold coins and sold-out restock slots do not count. On by default. (2026-11-29)
- mwpluginpatches (MWS-50): Morrowind Comes Alive bar sitters keep their facing when clicked (Small
  QoL Improvements' turn is put back; pickpocketing still works), and MCA eaters are lifted onto
  their stool when Danae's Edits' or Repopulated Morrowind's seat-rooted `AM\xAM_Eater.kf` wins over
  MCA's own; with MCA's version deployed nothing changes. (2026-11-29)
- mwpluginpatches (MWS-49): fixed a crash when talking to an NPC with no barter gold and no stock
  (Augustus Severinus, 10:04 PT). The Barter button belongs to the engine, which shows or hides it
  whenever the topic list is rebuilt; the patch destroyed it, so `ui_updateDialogueTopics` hit a missing
  element. The button is now only hidden, never destroyed, and no layout is forced. Only NPCs whose AI
  services offer Barter are checked; the decision is made once each time the dialogue menu is
  activated, and later menu updates only re-hide the button from that decision without scanning
  containers again. (2026-11-29)
- mwdialogtrace 1.0.1: TEXT lines are written only during a choice click or for a watched info; other
  text fetches (about 10,500 during one save load) return before reading the info's id from disk.
  Lookups, results and walks outside a click are buffered instead of flushed line by line; click,
  watched, verdict and warning lines are still flushed at once, and the buffer is flushed when a menu
  is left and when the log is closed. (2026-11-29)
- mwpluginpatches affreshShippingLog: fixed greetings and Choice answers running
  `Journal AF_BraggingRights 10` instead of their own result scripts (Augustus Severinus' register
  step, the skooma seller's "Yes"). The patch read each candidate's text and result in infoFilter;
  on a real info that loads the line into the engine's shared buffer and replaced the result the game
  was about to run. The three AFFresh lines are now recognised by INFO id only, after the topic and
  the stage-10 check, and the prompt is only forced for Raflod. A new test fails if any mwsuite module
  that handles a dialogue event reads an info's text or result; no other module did. (2026-11-29)
- mwdialogtrace 1.0.2: TEXT lines name the Lua file and line that read the text ("read by engine"
  otherwise). A verdict warns when Lua read another INFO's text during the click before the result,
  and when the result's command is the same as one a different INFO already ran; RESULT> lines mark
  the latter too. The trace still never reads text or results itself. (2026-11-29)
- mwpluginpatches (MWS-50) mcaSitters: which `AM\xAM_Eater.kf` is deployed is now read from the file's
  own idles, once per session, and logged with its size; the actor's animation layers also carry the
  base animation's Idle3/Idle4, which gave a false "MCA's own eater animation is deployed" at 10:53 PT.
  Danae's Edits' own eaters (such as Farys in Pelagiad's Halfway Tavern) are lifted onto their stool
  too; Repopulated Morrowind's own eaters are left alone. MCA's bar drinkers, whose animation has only
  Idle8/Idle9 and no Idle, loop their seated drink as their resting pose instead of standing up
  between drinks; a fight hands their AI back. Lowering eaters when MCA's file wins is not done.
  (2026-11-29)
- mwconsole (MWS-47): selection details list animation files in game again. niSequence.filename is
  empty at runtime, so the sequence name is used when it ends in .kf, and the game's naming rules fill
  in the rest: the base animation (female and beast variants) and, for an actor with its own
  animation, `xname.kf` and `xname.nif` next to its mesh, each only when the game can find it.
  (2026-11-29)
- mwfloatfix, mwcollide, mwperformers: a read-only list page in each one's Mod Config tab (Listed
  Items, Doubled Objects List, Listed Performers) shows its `MWSE\config\*_data.json` from
  `--cell-conflicts`: the plugin that placed each object as a header, each cell under it (indented,
  bulleted), its objects under that (indented further), 100 objects to a page with Previous/Next as
  on mwsoundfix's page. The file is read only when the page is opened and kept until it changes. The
  performers page starts with a note that in a place with more than one bard, one is picked at random
  for each playthrough. Shared code in `mwsuite\suitelistpages.lua`. (2026-11-29)
- mwstranded: the same kind of list page, Listed Objects, for `MWSE\config\mwstranded_data.json`: by the
  plugin that placed each object for the interior's old layout, then the interior, then each object with
  what it is and what happens to it (brought into the rebuilt layout, hidden, or left where it is).
  (2026-11-29)
- List pages and mwsoundfix's Repaired sound scripts page: indented lines no longer start with a run of
  'A'-circumflex. The indents were UTF-8 no-break spaces, whose lead byte the game's fonts draw as a
  letter; they are now each label's left border, with an ASCII '- ' bullet. Floating Items' Moved / Never
  move page uses '-' for its bullets too. A test keeps every string in the suite's Lua ASCII (one known
  exception: mwpluginpatches' '(target)' topic name with its degree sign, waiting on the pending
  mwpluginpatches change).
- mwperformers' Listed Performers page is grouped by place: each place is the header with its count,
  and each performer is a '- ' line under it with the plugin that placed them after it. (2026-11-29)
- mwcriminal (MWS-52 crab, 16:49 PT; fish, 16:56 PT): whole plugins can be listed as sneak witnesses
  to ignore, on a new Detection Plugins page, as mwcompanions does for followers. Creature ids are
  read from each listed plugin file and matched on the base object, so spawned copies count too. A
  listed creature is ignored while it is not fighting you and its Fight is at or below a cap (default
  70, MCM slider). Preset: abotWaterLife.esm, abotWaterLifeTRaddon.esp, abotWhereAreAllBirdsGoing.esp,
  Clean_Waterfowl_Of_Morrowind_Expanded.esp and Cait's Critters Unleashed 2.0.esp; Creatures and
  Critters.ESP is left off (it changes vanilla creatures and guards). The hermit crab (Fight 40, 60
  after its script's ModFight 20) and the Red Parrotfish (Fight 50) were above the old Fight 50 / 30
  limits. A dead detector now counts as not detecting and its Stealth Overhaul suspicion is cleared,
  and the [k] inspector also lists actors with partial suspicion, which is what Stealth Overhaul's
  crosshair shows. (2026-11-29)
- mwconsole (MWS-47): selection details list Fight, Alarm, Hello and Flee, live with the base value
  when they differ. (2026-11-29)
- mwpluginpatches (MWS-44) immersiveTravelHours: Take me to... is never removed. A click on it asks
  the engine's Travel service check (the one the vanilla Travel button makes); when that refuses,
  Immersive Travel is not started and the click goes to the vanilla Travel button, so the NPC gives the
  same refusal reply (a short generic line in the dialogue without that button). The earlier version
  removed the button from a bare Service Refusal topic filter, which matched in daylight too. (2026-11-29)
- mwpluginpatches (MWS-44) immersiveTravelHours: in open hours Take me to... opened the vanilla travel
  menu. The engine check asked for `tes3.merchantService.travel`, which MWSE doesn't have (travel comes
  from destinations, not a service flag), so it never ran and every click fell back to the bare filter,
  which refused in daylight and handed the click to vanilla Travel. The check now leaves the service out
  and runs in the Travel context. The test had stubbed a travel flag; it uses the real table now.
  (2026-11-29)
- mwpluginpatches potionDrinkSound: the gulp was "Sound file not found: data files\sound\Sound\4NM\...".
  Its paths are from Data Files (the file check), but `tes3.playSound`'s `soundPath` starts in
  Data Files\Sound; the leading `Sound\` is now dropped when it plays. The test checked for the same
  doubled path and now checks the played path. (2026-11-29)
- mwperformers: a bard's Choice menus did nothing while you talked to him (Raflod the Braggart's
  "travel across ..." and AFFresh's "fetch a book"; the same menus worked with Elone). The bard's own
  script is held through `scriptExecute` during the dialogue, and a dialogue result runs in that script's
  context, so his results were blocked too and Choice made no buttons. A result (`e.info` set) is now
  always let through. (2026-11-30)
- mwdialogtrace 1.0.3: follows a result's script into `scriptExecute` (highest and lowest priority,
  registered only while a result is pending). A script a handler stops or blocks there is logged as
  `!! RESULT SCRIPT STOPPED` / `!! RESULT SCRIPT BLOCKED` (and the click verdict says so) instead of
  `RESULT RAN`, which postInfoResponse alone had reported for Raflod's blocked results. `RESULT RAN` now
  ends with ", its script ran" when the script was seen to run. (2026-11-30)
- mwguard: mwdialogtrace is in its default exempt mods, like the rest of the suite, so the trace's own
  hooks are never watched as another mod's. (337fb1d, 2026-11-29)
- mwpluginpatches storeEntranceChimesExit: the chime on leaving a shop was cut short. It started inside
  `cellChanged`, in the middle of the cell load, and the rest of the load cut it off. It now starts on the
  next frame (a real-time timer), still at the arrival door, or beside the player if that door is gone by
  then. (2026-11-30)
- mwcriminal: evening locks locked Seyda Neen's PrisonMarker (Morrowind.esm), a door object whose
  destination is the Census and Excise Office. The lock (FLTV) was saved on a marker with no 3D, and every
  save holding it crashed on load (EXCEPTION_ACCESS_VIOLATION in RecordsHandler::readSaveMasterList). A
  location marker (`object.isLocationMarker`) is now never locked or unlocked, even with an old
  mwcriminalLocked mark: tes3.unlock leaves a lock node too, and that is saved. Saves made before this
  still hold the lock. (2026-11-30)
- mwcriminal: with Intruder (Syanide) installed, evening locks also lock a door where Intruder would call
  entering trespassing (its cell keywords, blacklist and hours, read from its own detectSneak handler and
  live config, never copied). Doors into places mwcriminal called public ("hall", "district"...) or left
  open stayed unlocked and Intruder turned the people inside hostile. Access, quest scripts, ladders and
  never locking the player in still come first. If Intruder's rule can't be read, one MWSE.log line says so
  and mwcriminal's own rule applies. mwsaveguard's event-table reader moved to `mwsaveguard/events.lua`,
  shared by both. (2026-11-30)
- mwcriminal: a player let in by an answered knock is a guest, not an intruder. Intruder's detectSneak,
  activate and uiShowRestMenu handlers are wrapped in place (their own priorities, Intruder's files not
  edited) and passed over while the player is in the cell the knock opened; leaving it or loading a game
  ends that. With Intruder's hours set to start when doors lock, a knock answered in the evening no longer
  turns the household hostile. (2026-11-30)
- mwcriminal: knocks used the raw base disposition for an NPC behind the door. Such an NPC is usually not
  loaded, so MWSE has no effective disposition for it, and an NPC at 30 in dialogue (50 base) passed the
  "willing at 33" gate and answered nearly every knock. The disposition is now worked out the way the engine
  does (OpenMW's getDerivedDisposition, game settings as installed): race, personality, faction reaction and
  rank, bounty and disease. A loaded NPC still uses MWSE's own value. Changes made earlier in play
  (ModDisposition, persuasion) are not known for an NPC that was never loaded. (2026-11-30)
- mwcriminal: a "Lock doors on Intruder's hours" switch (off by default; greyed out without Intruder).
  When on, doors lock from Intruder's trespass start until the hour after its end, read live from its
  own settings, and the "doors lock at" / "doors open at" sliders are greyed out (EasyMCM checkDisabled
  when drawn, disable/enable when the switch is flipped). The knock cutoff stays mwcriminal's. (2026-11-30)
- mwpluginpatches (MWS-49) emptyBarterHide: after a topic click the hidden Barter button came back
  drawn but dead (17:36 PT). The engine shows and lays out the button when it rebuilds the topics; the
  update hook hid it after that layout. A re-hide now asks for one menu layout on the next frame (not
  from inside the engine's update), so the button stays hidden across every refresh. (2026-11-29)
- mwpluginpatches (MWS-52) affreshShippingLog: book names match without regard to capitals or spaces,
  and Raflod's "fetch a book" logs its stage and the Warehouse Shipping Logs carried, once per change.
  mwpluginpatches' MCM text is now plain ASCII (the stray topic is named '(target)'), so the ASCII test
  has no exceptions left. (2026-11-29)

---

## [0.95-beta] - 2026-11-28 (published 19:46 PT)

Tests (post-release): 3.15 1739 passed, 85 skipped; 3.9 1767 passed, 57 skipped.

### Fixed
- Asset check: when a model names a texture the game cannot find, `--fix` first looks for a real texture
  with the same file name (in `.Orphaned`, an undeployed Vortex folder, another Data Files folder, Vortex
  staging or a BSA) and copies it to the path the model names. A grey placeholder (or flat normal map)
  is used only when no real source exists, and a grey stand-in from an earlier run is replaced once a
  real one turns up. (0c78940)

### Changed
- Docs: dialogue response links are now described the way the checker handles them. INFO responses are a
  doubly linked list (INAM/PNAM/NNAM); placement goes by PNAM; a broken NNAM is a note (a self-pointing
  NNAM is cleared); only a loop in one plugin's own PNAM links is an error. (16178ff)
- Version string set to 0.95-beta. (ee472c6)

---

## [0.94-beta] - 2026-11-28 (published 17:43 PT)

Tests (post-release): 3.15 1731 passed, 85 skipped; 3.9 1759 passed, 57 skipped.

### Added
- luafix A6: a `cell.region` read is guarded when the value is provably a cell (a cell's region is nil in
  interiors and in exteriors no region covers). (4abdbf2)
- luafix A7: `spellResist`, `magicEffectRemoved`, `magicEffectActivated` and `activate` handlers get a
  nil guard on `.target.mobile`. (4abdbf2)

### Fixed
- `test_version.py` still collects in a checkout that does not vendor `release.py`. (3ad8705)

### Changed
- `docs/dev/LUA_MOD_BUGS.md` uses relative links. (3a65162)
- Version string set to 0.94-beta. (2ba4f5d)

---

## [0.93-beta] - 2026-11-27 (published 22:42 PT)

Tests (post-release): 3.15 1719 passed, 82 skipped; 3.9 1745 passed, 56 skipped.

### Added
- A version string (`0.93-beta`): `--version` prints it, and it appears in each tool's run header and
  in the pack-report summary. (a3e074a)
- A bare `mwdialog_check --full` that finds `.ess` saves now asks `[y/N]` before rewriting plugins and
  the load order and suggests `--preserve-saves=strict`; `--yes` skips the question; with no console
  and no `--yes` it refuses and changes nothing. (a3e074a)

### Changed
- `vortex_tidy.bat` tries `py -3` and then `python`, and only pauses when double-clicked; `Play
  Morrowind.bat` uses the same pause rule. (a3e074a)
- Blacklists and other user-edited text lists ignore a byte-order mark. (a3e074a)
- Docs: Python 3.9 minimum; download the release zip, not "Source code"; what makes up the ~24 MB zip;
  the OpenMW converter is optional and not included. (a3e074a)

---

## [0.92-beta] - 2026-11-27 (published 20:20 PT)

Tests (post-release): 3.15 1710 passed, 82 skipped; 3.9 1736 passed, 56 skipped.

### Added
- Default `vortex_tidy_blacklist.txt` and `mwdialog_auto-merge.blacklist.txt` are generated when
  missing. An existing file is never overwritten or added to. (b45e6cc)
- `docs\dev` ships in a deploy too (it was already in the 0.91 zip). (b45e6cc)

### Fixed
- README: the tes3conv line now says tes3conv is bundled under `tools\tes3conv\`; `tes3diff.py` is a
  developer script and is not deployed. (b45e6cc)

---

## [0.91-beta] - 2026-11-27 (published 19:46 PT)

Tests (post-release): 3.15 1708 passed, 82 skipped; 3.9 1734 passed, 56 skipped.

### Changed
- `docs\dev` ships in the package for the first time.
- Lua suite settings menus refreshed and a player guide added. (07a6fd0)
- The Lua suite guide moved into `docs\`. (9067855)

---

## [0.9-beta] - 2026-11-27 (published 19:12 PT) - first public beta

Tests (post-release): 3.15 1706 passed, 83 skipped; 3.9 1732 passed, 57 skipped.

The first packaged release (`conflict-tools-v0.9-beta.zip`, tag on 6a1c227). Everything in the weekly
sections below is in it. The main commits of the release day (24 in all):

### Added
- A plain-language quick start guide. (317ff46)
- `--undo-all`; `--restore-all` honours `--dry-run`; the quick start points to `--pack-report`. (b68c0f0)
- luafix U1: lists of every object drawn at once are paged. (f0f68ec)
- mwcompanions: never-followers come from plugin lists, with a whitelist. (47d654b)

### Changed
- Beta blockers fixed; shipping default for the OpenMW converter; converter wording. (8034c7b)
- Tidy ends with a short summary; Purge before `--apply` is optional. (7f2bcc4)
- A changed plan at `--apply` is a friendly note, not REFUSED. (c35660f)
- Examples write `--preserve-saves=strict` (the `=` form). (c32b038)
- The suite's own Lua follows the rules luafix sets for other mods; mwfloatfix works by known cells;
  `--play` plugin check. (8ba5870, 0442a6c)
- mwperformers works from a list of known bards per interior. (e3d0f97)
- HUD Companion Health Bar mirrors mwcompanions; guard checks read `isGuard` from the instance. (6a1c227)

---

## Development history before the first release (git)

### Week of 2026-11-23 to 2026-11-27 (before v0.9-beta)

#### Added
- `--soundfix`: sound scripts guarded by GetSoundPlaying are rewritten and recompiled with MWRecompile;
  nested guards get their own state; skip reasons recorded. (d11d49d, c4252c0, c8c1072, 11-24)
- `--preserve-saves[=strict]`: hold back fixes that would break a game in progress. (dfac7d4, 11-24)
- Broken models are moved out and replaced with stand-ins from Morrowind.bsa; models whose links point
  past the header's block count are reported. (32ee5d9, 962bffb, bd701d4, 11-24)
- luafix Known Bugs KB10-KB13 (post-new-game nil weather/UI errors), KB14-KB17, KB19, G1 unregister,
  log shim v6. (6c85d3f, 5fb0f11, 11-24)
- luafix frame-drain and safe-handle patches. (f23d8a8, 11-25)
- Vortex `state.v2` is read as a real LevelDB, with a marker fallback; `--staging` flag. (59ec2da, 11-25)
- mwdialog_check: dialogue tests, a 1024-plugin warning, duplicate and deleted-record fixes. (941a543)
- Tidy `--undo` restores original assets; broken-asset dummies. (9841f3e, 11-25)
- mwconsole (console commands, Tab completion, selection panel, effect inspector). (f95bce2, 05a1d7c)
- luafix `--core-only` for the MWSE core Known Bugs; KB rules from a hand-edit survey; KB51 (MUSE);
  generic tuning rules G2S, G8, U1. (bcf8d59, e38d114, 218c7c7, 11-25)
- Tidy `--no-coins`; a non-blocking warning when core files were altered. (10df85e)
- OpenMW-only mods are handed to the omw2mwse converter (hybrids stay MWSE-first); `--undo` reverses a
  conversion; unconverted packages go to `Off\`. (336a350, 55a6081, f31470a, 2cbb3f4, 0a2bbdd, ffa7ed5,
  193acde, 11-25/26)
- Cell conflicts can mark a plugin as always losing, and an INCOMPATIBLE choice's loser is remembered.
  (08a9014, 1ddb6c3, 52296ab, aedd725)
- `--play` hash check of core files and patches; `--rebaseline-hashes`. (fcf7fef, 6824890, 11-26)
- `deploy.py`, `doc_scan.py` (documented switches checked against the code). (e37ed96, 985951f, d1a4160)
- `tes3diff.py` (optional tes3conv diffs); tes3conv v0.4.1 vendored, later moved to `tools\tes3conv`.
  (510b0b8, 61e3c50, eb9cdba)
- Multipatch gives beast-race NPCs the beast skeleton, grafting bones into a pose model that lacks them.
  (ddd1a0f, 54f7eec)
- Tidy `--pack-report`: one scrubbed archive of logs for a bug report (CT-42). (6834d75)
- luafix KB52: Tamriel Data's Detect Invisibility nil loop (CT-45). (dd31d7e)
- Asset check quarantines actor models whose bounding box crashes the blood splash; every deployed
  model's textures get stand-ins, not only those records name. (477be48, fd2ee3c, 11-27)
- In-game master warnings after reinstalling TR, Tamriel Data or Sky_Main are handled (CT-50). (5c4ce42)

#### Changed
- Install reorganised into subfolders; redistributable tools bundled (texconv, LuaJIT, static audio-only
  FFmpeg, 7-Zip) with MIT LICENSE, GPLv3 text and exact sources. (d88c933, 837839d, 1532786, 1e8f63e,
  8751fcf, 11-23)
- The tools' own files live in `conflict-tools\generated\`; one backup beside generated and plan files;
  no rules file ships. (df89bfe, ad575f1, 11-23/24)
- `--fix` puts the ESM fixes and Placeholder patches back in the load order. (1e9b2c8)
- Suite data: `--fix` rewrites mwfloatfix/mwcollide/mwstranded data last, Cell Fixes as the last word.
  (40ff5a2)
- Bug reports keep tidy sections, attribute mesh textures and omit normal maps. (4dd3cd3)
- `--play` deploys newer Lua tools files; MWSE core fixed only by KB patch; an older version never goes
  over a newer one. (ba85517, 6f13e7d)
- Performers Patch removed; mwperformers keeps one performer per inn. (df8c934, 6983d8e, 11-25)
- One "Off" layout for everything set aside: `Off\<plugin>\<reason>\<path>`. (858adb1, 9969229)
- Release tidy: docs in `docs/`, dev notes in `docs/dev/`, nothing generated in the checkout.
  (0f34b5b, cb8c611, c0a1636, 11-26)
- luafix: general rules run before Known Bugs; 7 KB ids retired; KP1-KP4 removed (now mwpluginpatches
  intercepts); no icon or texture rules (I1, KB20, KB25, KB26 removed). (73de61f, 56783b9, d0bbe6d)
- Tidy works on staged files only; Data Files is left to deploy (CT-41). After a successful MWSE update
  only the core patches are re-applied. (bed3bbd, e30fc09, 11-26)
- `--full` runs pathgrids once, after `--clean` and the last sort, and builds its generated patches once
  (CT-48). (bd1156f, e7aa23e, e352f2d)
- `sync.py` moved into the repo as a one-way tool (repository -> MWManager). (db4a85b)

#### Fixed
- Cell conflicts replay saved answers fast; a kept incompatible plugin wins its other pairs. (40b70c6)
- A wrong header record count no longer rewrites a released plugin. (4c9590c)
- Never edit a master: ASCII renames skip `.esm`, and in-place writes refuse one. (a666ff1)
- Pathgrid cache survives unrelated edits and CRLF deploys (CT-43); console title cleared (CT-49).
  (5b5713a, 6b4227a, 086c845)
- Four issues from MWManager's GUI stress test. (2d754ac)

#### Lua suite
- mwsoundfix MCM page; mwguard address-space readout; mwhangwatch measures address space; one Guard &
  Hang Watch MCM; wall-clock or elapsed MWSE.log timestamps. (3d0e607, 80a432a, e8ea653, 27942c6)
- Personal Effects becomes a mwpluginpatches patch. (0b76018)
- mwpluginpatches intercepts: Watch the Skies, Party Alchemy, Keg Drip, Essential Indicators, Magican't,
  Ahead of the Classes equip pass, Ruins'n'Relics Old Journal; one-shot intercepts unload when done.
  (ee88714, 182a56b, 917ed26, a423689, 71d3049, 079f5c5, 0d186f8, 61aea25)
- mwcriminal: a picked loading door only unlocks; faction goods at rank -1; knocks (MWS-29).
  (dd0b122, b56ce51, 551e034)
- mwexitguard blocks a second New Game in one session. (52d8a93)
- Bard fixes (MWS-27): save guard, WBSR deferred save block, performers restore and timing.
  (0481919, 61888ca, 5aa9353, 778106d, 1ee2f2a)
- Credits for borrowed mods and ideas; Lua bug log author credits corrected. (523679b, f056b67, 473c88f)

### Week of 2026-11-16 to 2026-11-22

#### Added
- Data safety: atomic writes, undo limit, keep the only copy, timeouts; moves journaled before they are
  made; safe record writes and a run lock. (8f781f4, 70f053e, 2556ed8)
- `--fix` re-matches renumbered master references and renamed interiors, and uses Tamriel Data's rename
  map (Translation.txt). (bf12da9, d882f81)
- Master check finds patches the updated master already covers. (a962488)
- luafix rules L1/M1/V1, H7, K1 (exact fixes), S1, A5; door-owner check; Lua bug notes; aggressive log
  shim; Known Bugs KB1-KB4. (1798bd2, 492a57c, b7b71aa, 751ed9d, 9fd81f6)
- Hooks for downstream manager extensions (MWManager). (4322d7e)
- Tidy splash rule: RLE TGA, cap 2048, 24-bit, re-encode only when 10% smaller. (b6a2822, 7362df2)
- Pathgrid repair with a per-cell cache. (756a346)
- Merge recommendations; `mwdialog_auto-merge.blacklist.txt`; auto-merge allows plugins with scripts.
  (8926bf7, dd6c46d, 6e19094)
- Safe choices required for incompatible plugin families (11-23). (76053db, 8bc43c7)
- mwcompanions, the companion core; Companion Sneak absorbed. (8a6a22a, fd0b072)

#### Changed
- Faster default check (ASCII fast path, master-check facts cache). (a0032db)
- Plugins left with nothing are taken out. (034561d)
- Conflict prompt confirms an `.esm`-vs-`.esp` winner and asks again when last time's answer no longer
  fits. (804340f, 40be43e)
- MGE XE grass plugins left out of every run. (e8477a0)
- CELL reference repairs moved from tidy to `--fix`; `--fix` findings go in bug reports. (297a042,
  4768c30, 5781a63)
- Every mw* mod starts disabled; master switches; suite consolidated; own mods use native logging.
  (cd0299c, 5594b5c, 565eaa9)

#### Fixed
- Non-ASCII asset names take their base from cp1252 bytes. (66f9dfb)
- Full-size texture kept in place until its smaller copy is swapped in. (faf1924)
- Audit fixes: no WAV-to-MP3; no repair loses an update; shared game lock. (2f1fa59, a3936b7)

#### Lua suite
- Save-safe UI timers, config after the save, Lua images to real DDS; conditional teleports, floatfix,
  performer keys, save guard, Lost Heir; mwquicktoggle; settings pages; door-lock exits; Graphic
  Herbalism respawn; sound guard MCM; hang watch; P&S, Tales of Seyda Neen and Trainer Log patches.
  (3f47cc1, f46b050, dde179d, 0ce5aeb, 806f7d1, 5d7b73a, 7f58b91)

### Week of 2026-11-11 to 2026-11-15 (git history starts)

#### Added
- First commit of mwdialog_check.py, mwdialog_assets.py and vortex_tidy.py. (26557a6, 11-11 06:39)
- Asset pass speed-ups: sqlite cache, cached model textures, one walk. (b4335a9)
- `--redundant` / `--redundant-auto` / `--redundant-undo`: find plugins doing the same job as another;
  `--full` runs it early and asks. (8b8877a, 0a99686, 25f98e7, 7b288ec)
- Mipmaps only for textures a world model draws; `mwdialog_mip_exempt.txt`. (abddb63)
- Long paths: assets over Windows' 259-character path move to `lp\`; `--longpaths-undo`. (29ea759)
- Master mismatch guard; `--disable-mismatched`. (432526f)
- mwdialog_luafix: static checker and in-place patcher for MWSE Lua habits, wired into tidy; log shim;
  nil guards A1-A4. (97cb9d7, bbab3d7, a34509e)
- Plans are blanked after `--apply`; strict `--apply` enacts only the reviewed plan. (344c1a9, 84930b7)
- README, configs, launchers; relative and Vortex-derived paths; LuaJIT under `tools/`. (dd6eae7, f828118)
- MWSE mod suite (mw* mods) added to the repo. (2f5249c, 11-14)

#### Changed
- AutoMerge measures merged records by their input's masters. (b796749)
- Tidy moves a normal map only when its diffuse exists; normal-map pack folders matched in any
  spelling. (4bee78e, 2b81f2c)
- Human-readable output wrapped at 115 characters. (50a2a8c)
- mwdialog_check.py split into modules; shared TES3 reader; Patch for Purists becomes a sort rule;
  `[NearStart]/[NearEnd]` are `[Order]` rules. (1c251e9, 30be84a, 08ca20d, 874c069)
- mwdialog_multipatch split out; Lua suite optimisations. (5a8f92f, 5ebb53d)

#### Removed
- `mlox_user.txt` (user rules belong in `mwdialog_check.rules.txt`). (2df68b0)
- mwespreplacements (personal load-order patches). (f094ef6)

#### Fixed
- Review fixes: quadratic reads, stderr leak, broad tests, unused imports (PR #1). (27c7810)

---

## Before git (2026-10-28 to 2026-11-10, approx.)

No commits exist for this period. Dates come from the first appearance of each kind of fix in
`fixes.archive.txt` (382 runs, 2026-10-28 16:19 to 2026-11-25), the sort undo log (first entry
2026-10-30 08:26), the legacy script backups, and file creation dates in the Steam install. A feature
was in use by the date given; it may be older.

### 2026-11-09 to 2026-11-10 (approx., from 45 pre-change script backups)
- Backups moved into one folder (`mwdialog_backup`); the fix log is capped at 20 MB and older runs go to
  `fixes.archive.txt` (archive created 2026-11-09 06:00).
- Conflict prompt: answer all, re-ask on a slip of the keyboard, save after each answer, postpone with
  `[s]`, revisit postponed pairs; `--conflict-all-places`; pairs that only overlap a few objects are left
  to mwcollide and counted, not asked.
- Rules file decides `[Order]` pairs, and `.esm`-vs-`.esp` pairs are not asked.
- Asset checks: found-clean cache keyed by size and date; non-ASCII names renamed (and look-alike
  Cyrillic/Greek letters); MP3 tag stripping; power-of-two; repairs done in one ordered pass per file.
- Tidy: OpenMW-only content to `Off\OpenMW\`, BAIN option folders, `Off\<plugin>\<feature>` layout,
  normal maps named by pack, screenshots prefixed with the mod's name.
- Missing normal maps get a flat stand-in; missing icons a visible grey icon; vanished masters dropped
  from patches (2026-11-10).
- Missing meshes get a copy of `mwdialog_dummy.nif`; KF text keys rewritten with Windows line endings
  (2026-11-10 03:59).
- A merged copy for MWManager was set aside as `*.discarded_mwmanager` (2026-11-09 12:11).

### 2026-11-05 to 2026-11-07 (approx.)
- Cell Fixes patch (first run 2026-11-06 05:02); quest name entries without text fixed (11-06).
- Performers Patch (11-05); oversize textures reduced (11-05); `.omwaddon` masters renamed to `.esp`
  (11-05); `mwdialog_check.rules.txt` and cell winners in use (backups from 11-06).
- Tidy in use by 11-06 (`vortex_tidy_blacklist.txt`); normal-map handling reworked (11-07).
- Sound files with junk in front are no longer used; broken textures repaired from Vortex staging;
  unused assets moved out; empty files set aside (11-07). Dummy NIF/KF assets created (11-07).

### 2026-11-01 to 2026-11-03 (approx.)
- AutoMerge (`mwdialog_check AutoMerge.esp`, first 11-01 13:42).
- Cell names that are only spaces fixed; deletions of records other plugins still place undone (11-02).
- mlox rules used in sorting (mlox_user.txt backup 11-02).
- Asset check: missing models, icons, textures and sounds get stand-ins; files Vortex did not deploy are
  copied from the mod folder; files sent to `.Orphaned` brought back (11-03).

### 2026-10-28 to 2026-10-31 (approx.)
- First recorded `--fix` run (2026-10-28 16:19): orphaned and dead dialogue responses, missing journals
  and topics in conditions and result scripts, PNAM/NNAM re-linking, PNAM loops, missing voice files,
  unnamed topics, QSTR flags, edits to master references that no longer exist, persistent/temporary
  mismatches. The `mwdialog_check - ESM fixes.esp` patch is written from the first day.
- First `--sort` with an undo log (10-30 08:26).
- Multipatch, PlaceholderCell patch, placeholder objects for things scripts need, header size sync,
  record cleaning, header record counts (10-30). bsapack.dej.exe built (10-30).
- Missing enchantments and inventory items repaired (10-31). `Play Morrowind.bat` created (10-31).

---

## Sources and gaps

Sources: git history (310 commits, 2026-11-11 to 2026-11-29); GitHub release pages v0.9-beta to
v0.95-beta (current text); `dist/RELEASE_NOTES-v*.md`; `backups\fixes.archive.txt` and
`mwdialog_fixes.log`; `generated\mwdialog_loadorder_undo.txt`; `backups\legacy\scripts\` and
`backups\legacy\mwdialog_backup\legacy\`; `_deploy_backups\` (2026-11-25 onward); MWManager's
`tools\steam-upstream\previous-*` copies; file dates in the Steam install.

Gaps:
- Early October to 2026-10-27: nothing found. The Steam install itself dates from 2026-10-18, and the
  fix archive starts 2026-10-28. Any work on another install or machine before then is not recorded here.
- 2026-10-28 to 2026-11-06: features are dated by first appearance in logs only; no code copies exist.
- Pre-git backups are named for the change about to be made, so each date is when work started on that
  change, not when it was finished.
- Deploy backups start 2026-11-25 and only add deploy times; they show no changes git lacks.
