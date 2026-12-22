# What the tools actually fix: a field guide

Every number and log line here comes from the logs, journals and patched files of one heavily modded test install. That install had about 1,000 plugins: roughly 120 curated mods and 850+ picked at random. It was logged from October to December 2026. Treat the totals as historical measurements from that test, not as current claims.

Read it two ways: skim each bullet to learn what a fix does, or read the example line under it for proof.

One note on the totals: the patch files (Multipatch, placeholder patches, Cell Fixes, AutoMerge) are rebuilt on every full run. Their numbers count applications (times a fix was written), not distinct objects. The distinct counts are smaller. The work is the same.

---

## vortex_tidy: the staging-folder cleaner

This tool works on Vortex's staging folder, where each mod has its own folder before deployment. It writes a plan. You review it. Then `--apply` does exactly that plan and nothing else. Everything is journaled, and `--undo` reverses the whole last run. It does not write to Data Files, except for MWSE's own core files (see the last item).

- **Sorts files into the right folders.** Readmes, screenshots, installer leftovers and files that should not deploy go to `Docs\`, `Screenshots\`, `Extras\` or `Off\`. Readmes are renamed after their mod, so one mod's readme cannot overwrite another's.
  - Example: `Docs\ReadME Edited Fields of Humility.txt -> Docs\15. The Fields Of Humility by Kalinter Katya'sEdit - ReadME Edited Fields of Humility.txt`
  - Journaled: **2,408 files moved** over **79 runs**.

- **Checks and repairs staged assets.** It checks every texture, model, sound and animation in staging. Files it can repair are repaired. Files it cannot repair go to `Off\` with a working stand-in. The original of every touched file is backed up with its hash first.
  - Example: `Atmospheric Lights\Textures\EcsAF1v0045.dds` rewritten as a working texture, its SHA-256 journaled.
  - Journaled: **4,950 originals backed up**; **1,732 files created** (1,168 textures, 393 hash records, 52 sounds, 40 animations, 18 models, 51 bug reports).

- **Writes bug reports for mod authors.** A plain-text list of a mod's own problems goes into the mod's `bugreports\` folder.
  - Example: `Keg Drip\bugreports\Keg Drip [Nexus 47903].bugreport.txt`
  - Journaled: **51 bug reports**.

- **Patches Lua in staging.** The Lua doctor (below) runs on every staged mod, so fixes land before deployment.
  - Journaled: **1,204 Lua files** backed up and patched through tidy.

- **Converts OpenMW-only mods.** A mod with OpenMW Lua and no MWSE Lua of its own is handed to an optional experimental OpenMW converter. A mod that already has MWSE Lua keeps it, and its OpenMW files go to `Off\`.

- **Re-patches MWSE after an update.** MWSE's updater overwrites its own core files and removes the Known Bugs fixes there (KB3/KB4, the Mod Config exclusions page that runs out of memory with 100k+ IDs). Tidy remembers `mwse-version.txt`. When it changes, the plan says so and `--apply` puts the fixes back.
  - Example: `MWSE updated -> APPLIED: core/mcm/components/pages/exclusionspage.lua (KB3 KB4; parts 4/4)`

- **Packs a bug report for the tools' authors.** `--pack-report` zips the logs with folder and user names removed. It changes nothing.

---

## mwdialog_check: the plugin fixer

This is a full conflict and repair pass over the active load order. All of the items below run as part of `--fix` or `--full`. You get a report first, and `--undo-all` / `--restore-all` are there afterward. Masters (`.esm`) are never rewritten. Fixes for them go into `mwdialog_check - ESM fixes.esp`.

- **Repairs dialogue chains.** A mod deletes a response that another mod still points to, and the dialogue box can then loop forever. The chain is relinked around the hole.
  - Example: `Finished Morrowind - INCONSISTENCIES - Part 1.ESP: [idle] PNAM pointed at a deleted response -> re-linked PNAM`
  - Logged: **27,803 relinks** (7,367 previous links, 7,593 next links, 12,806 loop breaks), plus 427 responses moved to the top of their topic.

- **Deletes responses that can never fire.** A response whose condition needs a script, variable or journal that no loaded mod has can never be picked. It only slows every lookup.
  - Example: `Dras the Dunmer Legionnaire.esp: [Ice Blade of the Monarch] Local condition on 'iceblade', but speaker 'q_Dras' has no script -> deleted response`
  - Logged: **18,329 deleted** (7,826 speaker has no script, 7,086 missing variable, 3,417 filter that can't match), plus 1,971 voice lines whose sound file was never shipped.

- **Fixes broken result scripts.** Dialogue that adds a topic or sets a journal that does not exist would error in game. The line is commented out.
  - Example: `MaiqMainland.esp: [Greeting 1] result script adds topic 'Bleakrock', which does not exist -> commented out result-script line`
  - Logged: **1,765 lines commented out**.

- **Creates placeholders for missing assets.** A plugin that names a texture, model, icon or sound you do not have gets a small working stand-in instead of a pink object or a crash.
  - Example: `'Icons\rv\duke's blade.dds' is needed by WEAP '_RV_Dukes_longsword' but doesn't exist -> created a placeholder icon`
  - Logged: **27,677** (21,192 textures, 5,940 silent sounds, 545 icons).

- **Places objects scripts need.** A script that acts on an object no plugin places would fail. A hidden copy goes into a tucked-away cell. An object placed before the plugin that defines it gets its definition copied in.
  - Example: `scripts act on 'ks_Sound_Ashl_Chimes' but no copy is placed -> placed one in the hidden cell 'mwdialog_check placeholders'`
  - Logged: **62,391 hidden placements**, **8,431 definitions copied**, **6,403 hidden copies** for scripts that run before their master.

- **Gives objects with no model a working one.** Records that still carry the editor's placeholder model, and money with a missing model, get the Dwemer coin or the invisible editor marker.
  - Logged: **6,325 objects with no model**, **6,826 placeholder gold**, **4,466 coin models**.

- **Repairs deployed assets from your own mods.** A broken file in Data Files is replaced with a good copy from the same mod's staging folder (original kept). A file a mod shipped but never deployed is copied in. A texture too big for the game is shrunk.
  - Example: `textures\hf_cloth01.dds (tex) -> repaired (original: ...Vortex Mods\...Off\Tamriel_Data\textures\hf_cloth01.dds)`
  - Logged: **8,773 repairs** (most from Enhanced Detection, 2,196; Sobitur Facility, 1,416; SSQN Patches, 1,071); **520 files copied in**; **268 textures reduced**.

- **Fixes edits to references a master no longer has.** An edit made against an old version of a master would show errors at startup. It is moved to where the master keeps the reference now, or removed when the reference is gone.
  - Example: `Landscape Waterfalls MW (OTR).ESP: edits reference #477703 from 'Morrowind.esm' as persistent, but the master has it as temporary -> moved the edit into the temporary references`
  - Logged: **2,571** (1,413 moved, 1,158 removed).

- **Syncs master sizes.** A plugin records the size of each master it was saved with. When the master updates, the game warns. The recorded size is updated.
  - Example: `IGE.ESP: master 'OAAB_Data.esm' has changed size -> synced the size recorded (1700569 -> 1733277)`
  - Logged: **1,521**.

- **Cleans plugins (like tes3cmd clean).** Removes duplicate object instances, duplicate records, redundant ambient lighting, junk cells identical to the master, and the "Evil GMSTs" the Construction Set slips into plugins.
  - Example: `Clean_Piran.esp: cleaned [cell Piran] duplicate object instance door_cavern_doors10`
  - Logged: **7,875 cleanings**.

- **Builds the Multipatch (like tes3cmd multipatch).** Merges leveled lists and per-field object changes, so every mod's creatures, loot and changes show up. Fixes interiors with the fog bug (fog density 0). Keeps the exterior cell name the right mod gave.
  - Example: `mwdialog_check Multipatch.esp: CREA alit: merged from Patch for Purists.esm, Vvardenfell Distribution, Tamrielic Integrations - Merged.ESP, BTBGI Creature Buffs.esp, Creatures and Critters.ESP`
  - Logged: **1,037,440 merges written**, **78,089 fog fixes**, **9,308 cell names kept** (rebuilt each full run: applications).

- **Builds Cell Fixes.** When two mods change the same cell, the result is decided by rule and written into one patch, with the winners listed.
  - Example: `Cell Fixes.esp: Abaesen-Pulu Egg Mine: BitterAndBlightedRemastered.ESP over Abaesen-Pulu_exp EN.ESP`
  - Logged: **4,276 Cell Fixes entries** (each lists the cells it decided).

- **Handles doors that lead nowhere.** A door whose interior another mod removed is listed. The in-game Teleport Guard removes or locks it.
  - Recorded: about **470 doors** in `mwdialog_door_owners.txt`.

- **Repairs scripts that misbehave.** `--scriptfix` rewrites scripts that restart a sound every frame or name their own object in AddItem/RemoveItem (which can crash).
  - Recorded: **544 scripts rewritten** into `mwdialog_check - MWScriptFix.esp`.

- **Sorts and fills the load order.** `--sort` orders plugins by rules (mlox and the tools' own). `--add-all-esp` turns on what is installed but left off.

- **Merges plugins to fit under the limit.** MWSE and MGE XE load at most 1,024 plugins. `--auto-merge` folds small plugins that do not conflict into one and turns them off. When that is not enough, `--merge-plan` recommends merges for the rest (cells, land), and `--merge` builds them.
  - Example: `mwdialog_check AutoMerge.esp: merged and deactivated NOD - OAAB Hood-n-Hat AR Value Patch.ESP, KingsOathFix.ESP, AF_Kishni_fix.ESP...`
  - Logged: AutoMerge written **79 times** (rebuilt each run).

- **Brings saves up to date.** After the load order changes, `--update-saves` repairs saves so they load against it, keeping a zipped copy of each original. `--update-saves-undo` puts them back.
  - Recorded: **5 runs** at that time, each with its manifest.

- **Gives nameless topics a name.** A topic with no name cannot be opened in the editor. Its responses move into a named topic.
  - Logged: **464**.

- **And the long tail.** It removes quest flags on responses that are not journal entries (850), removes conditions that can never be true (301), removes items that do not exist from inventories, and corrects plugin headers with the wrong record count (63).
  - Example: `TheGardenOfDreams.esp: [Hello] sound file 'Sound\Vo\x32\deg\deg_proper.mp3' not found -> deleted voice response whose sound file doesn't exist`

- **Typos (history).** Older `--fix` runs wrote 122 typo corrections into plugins. Typo fixing has since moved to the in-game suite (Patches → Typos). It corrects text as it is shown and leaves plugins alone.

---

## mwdialog_luafix: the Lua code doctor

This tool parses every MWSE Lua file into a syntax tree and checks it for known bad habits. It also has a hand-made list of specific bugs in specific mods (the KB series). It writes a patched file only when LuaJIT compiles it. It never patches a file that changed since it was checked. Every original is backed up.

The counts below are historical: the patches in staging at that time (446 files in 190 mods), and **2,831 originals from 51 runs** in the backups.

- **Stops log spam (F1, the log shim).** After a short start-up allowance, a mod's routine log lines go to its own `MWSE\logs\<mod>.log` instead of MWSE.log. Errors still reach MWSE.log. **331 files.**
- **Adds nil checks (A1-A7).** Lookups that can return nothing (`tes3.getObject`, `getReference`, `ref.data`, menus, weather) crash on edge cases when unchecked. **174 checks** (A3 lookups 86, A1 `ref.data` 38, A2 27, A4 10, A7 6, A5 4, A6 3).
- **Calms per-frame work (G2, G3, M1, G2S).** A per-frame handler that only polls runs every 0.35 s instead (G2, 15). A faster timer slows to that (G3, 5). An `enterFrame` handler stops running in menus (M1, 7). A per-frame world scan is throttled (G2S, 2).
  - Example: abot's Well Behaved Sound Replacers, `main.lua`: F1 G1 G2 H1 M1.
- **Normalizes absurd event priorities (G1).** A priority of 10,000 or more is compressed so mods stop out-bidding each other. Their order is kept. **16.**
- **Stops handlers piling up (H1).** A named handler registered again on every load gets an `isRegistered` guard. **3.** Anonymous handlers, timers whose handle is not kept, file I/O every frame and unbounded per-frame ray tests are reported as `report-serious`. No fix for them is safe in general.
- **Caps runaway loops and UI (L1, U1, I2, R1, V1).** Link-walking loops get a 10,000-turn cap (L1, 17). UI built per object of a kind, or text reset every frame, is trimmed (U1, 6). UI timers skip while saving (I2, 3). Timer callbacks get a safe handle to their reference (R1, 2). `number * vector` is turned around (V1, 2).
- **Fixes known bugs in known mods (KB/KR).** Each is a tested patch for one documented bug. It applies when its mod is present. **23 applied here** (KB1, KB2, KB5-KB17, KB19, KB35, KB50-KB53, KR1, KR2), plus KB3/KB4 in MWSE's core.
  - KB8 (Tamriel Data): invisibility detection read actors' spell lists while a save was still loading. It now waits.
  - KB52 (Tamriel Data): Detect Invisibility kept two tables that nothing emptied. They grew all game.
  - KB53 (Animated Dialogue): particle controllers cached at dialogue start were still updated every frame after the game freed them, which crashed it. They are now updated only while the dialogue is open.
  - KB29 (Dynamic Object Replacer) shows how hand repairs are kept. The fix was made by hand first, then turned into a rule, so the mod can return to its released files and still get it.

---

## The MWSE suite: guards and fixes that run in the game

The tools above work offline. The suite runs inside Morrowind (Options → Mod Config → MW Conflict Tools). It writes no fix log, so there are no totals here. Each part is described in [MWSUITE-README.md](MWSUITE-README.md).

- **Saves and exits.** Save Guard holds quicksaves and autosaves until loading settles and checks a save before loading it. Exit Guard closes the game promptly and keeps MGE XE's shutdown from crashing on the way out.
- **World repairs.** Floating items are lowered onto surfaces. Overlapping copies (the doubled objects `--fix` found, about 640 recorded) are hidden. Objects stranded outside a rebuilt interior are moved or hidden. Doors to removed interiors are removed or locked (Teleport Guard).
- **Dialogue.** Dialogue Loops stops conversation loops. Dialogue Trace logs which reply was picked and why. A move triggered by dialogue waits until the conversation ends.
- **Sound and performance.** Sound Guard stops looping sounds stacking up. One bard performs per building. A memory display, hang log and Lua profiler help with troubleshooting.
- **Gameplay.** Console commands, quick-key unequip, saved custom classes, crime and lock rules, and companion behavior.
- **Patches for other mods.** Trainer Log topics for every trainer (none for one who would refuse you), typo fixes from any plugin, the Animated Dialogue camera kept out of heads, SSQN quest icons, and startup answers for supported mods. Each is hooked from the suite. The other mods' files are never edited.

---

## The one-line summary

| Tool | Works on | Counted here |
| :--- | :--- | :--- |
| vortex_tidy | Vortex staging (plus MWSE core after an update) | 2,408 moves, 4,950 backed-up originals, 1,732 created files, 1,204 Lua patches, over 79 runs |
| mwdialog_check | Active load order and Data Files | over 1.3 million logged fix applications (1,037,440 of them Multipatch merges) |
| mwdialog_luafix | MWSE Lua in staging and MWSE core | 446 patched files in 190 mods then; 2,831 originals backed up |
| MWSE suite | The running game | no fix log; see what each part does above |

That is well over a million fix applications on one install, each written to a log or journal. Each tool has its own undo (`--undo`, `--undo-all`, `--restore-all`, `--update-saves-undo`). The stress test continues, and the logs keep growing.
