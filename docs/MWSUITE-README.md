# MW Conflict Tools Lua suite

The Lua suite is the part of Morrowind Conflict Tools that runs inside Morrowind through MWSE. It includes save and exit guards, troubleshooting tools, fixes for specific mod combinations, and a few gameplay conveniences.

**Requirements:** [MWSE](https://github.com/MWSE/MWSE) must be installed (MGE XE installs it). Without MWSE, nothing in this guide runs. To check, start the game once: if **Options** has a **Mod Config** button and `MWSE.log` appears in the Morrowind folder, MWSE is working.

## Getting to the settings

- Start the game through the project's [normal setup and launch workflow](../README.md). The launch workflow brings the Lua suite into Data Files.
- Open **Options → Mod Config → MW Conflict Tools**. Use the main tabs to select a module. If the module has more than one page, its own tabs appear below.
- Hover over a setting or button for its explanation. Settings are saved as you leave a module or close the menu. If a setting asks for a restart, exit Morrowind and start it again.
- Use the module's main switch to turn on its features, then choose the individual changes you want. If an existing mod already does the same job, check the in-game description before letting both handle it.

Morrowind Conflict Tools started as a scripted dialogue repair utility. It now suffers from nuclear-powered feature creep, so the menu has a lot of tabs. The sections below group them by what they are for.

## Saves, transitions and troubleshooting

| Tab | What it does |
| --- | --- |
| **Save Guard** | Lets quicksaves and autosaves wait for loading to settle. Set the delay in seconds. Separate switches handle stray player copies, validation before loading a save, and notices about saves blocked by another mod. If Well Behaved Sound Replacers is detected, its tavern-performance save block can be relaxed separately. |
| **Teleport** | Holds a move triggered by dialogue until you leave the conversation. Choose whether companions follow, whether the conversation offers only **Goodbye** while a move is pending, and whether the screen fades. The fade slider is in seconds. Doors whose interior the tools found missing (the list `--fix` writes) are removed with their frame, or locked in place when removing them would leave a hole; activating one says the doorway is blocked. A separate switch turns this off (the doors go back as their plugins made them). The **Doors** tab lists the remaining ones, 100 to a page (those left in place because removing them would foul the architecture around them): the plugin that placed each door, the door, then which plugin removed its destination and why the door was left in. |
| **Mouse** | Keeps the pointer within Morrowind so the wheel does not scroll a second screen. You can choose gameplay and menus separately. The pointer is released when you leave the window. |
| **Warnings** | Filters selected groups of repetitive warning messages. The general switch controls the filter and the individual switches choose the groups. Disable the filter when you need to collect those messages. |
| **Guard & Watch** | **Memory & Hang Log** shows or warns about how much memory the game uses and can record what the game was doing. **Lua Profiler** times the Lua code mods run and writes reports. These features have separate switches. |
| **Exit Guard** | Closes Morrowind promptly after you confirm Exit. **Save before quitting**, or turn on **Save Before Exiting** (off by default): it saves as "Exit Save (date time)" (`exitsave_<date-time>.ess`, a new file each time) first, and asks before exiting if the save fails. **Exit saves to keep** (1 to 100, default 35) deletes the oldest exit saves past that count; other saves are never touched. The optional skip-confirmation switch makes Exit immediate, and the Alt+F4 switch applies the fast exit to that shortcut. **Skip Renderer Shutdown on Exit** (on, recommended) keeps MGE XE's shutdown from crashing the game on the way out. The separate **New Game** switch blocks a second game start within the same process. Loading another save still works. |

### What to turn on when the game misbehaves

- **Memory rising:** In **Guard & Watch → Memory & Hang Log**, turn on **Show memory usage on screen**. Enable the warning and set its percentage if you want an alert. Morrowind can use at most 4 GB of memory (2 GB without the 4GB / Large Address Aware patch). A big mod list can run out, and the warning tells you before it does.
- **Freeze or crash:** Enable **Record a hang log** before reproducing the problem. Find the output in **Data Files/MWSE/logs/mwhangwatch.log**. The log starts fresh each game launch, so copy it before retesting.
- **Audio problem:** Turn on **Include audio in the log** only when needed. Set **Sound lines per second** to **0** for audio summaries only, or raise the limit to capture individual starts and stops.
- **Frame-time spikes:** Enable the **Lua profiler** and restart. The report interval is in seconds and the slow-handler threshold is in milliseconds. A sample rate of **1** times every frame. Larger numbers sample less often. Reports go to **Data Files/MWSE/logs/mwguard.log**.

## World, dialogue and sound repairs

| Tab | What it does |
| --- | --- |
| **Floating Items** | Lowers loose things onto nearby surfaces. The sliders set the tolerated gap, the maximum drop and the distance that counts as wall-mounted, in game units. Carryable lights have a separate switch. Use **Moved / Never move** to exempt items from the fix. The hide hotkey and **Hidden Objects** page manage objects you hide manually. |
| **Doubled Objects** | Uses the tools' overlap results to hide overlapping copies. After rebuilding the results, use the reload action to refresh the current area. Turning the fix off restores hidden copies as you revisit areas. **Move clipping items aside** shifts a loose item that clips into another mod's object (it is never hidden). The **Clipping Items List** tab lists those items; the **Doubled Objects List** no longer repeats them. |
| **Stranded Objects** | Uses the tools' results for objects and actors left outside a rebuilt interior. Moving useful objects and hiding stranded scenery have separate switches. Reload the results to apply your choices to the current room. |
| **Performers** | Lets one bard or musician perform per building. You can also pause the animation during conversation, change the wait before playing resumes, or choose a performer again in the current building. |
| **Dialogue Loops** | Can check dialogue at startup when the load order (the plugins the game loads, and in what order) changes and stop loops during conversations. Separate controls govern whether to let a line through to break a loop, skip recurring **Choice** responses, and trace every chosen reply. Clearing the last check requests a new scan on the next launch. |
| **Dialogue Trace** | A read-only trace of which reply the game picks for each topic or choice button, and why the others were passed over. Off by default; turning it on needs no restart. Separate switches add every lookup (voice, service, script), routine topic population (thousands of lines) and lookups other Lua mods make. Output: **Data Files/MWSE/logs/mwdialogtrace.log**, new each launch. |
| **Sound Guard** | Stops repeated object sounds from stacking up. Loop gap is in seconds. The runaway count controls when a loop is reported, and the rate setting caps rapid repeats of short sounds. Actor-loop monitoring logs repeats on actors for diagnosis. |
| **Script Repairs** | Lists the script repairs built by the offline script-fix pass (`--scriptfix`), one tab per kind: **Sound Fix** (sounds restarted every frame) and **Recursion Loop: Add/Remove Item** (scripts that named their own object in AddItem/RemoveItem, which could crash). Use **Previous** and **Next** to browse up to 100 entries per page. If a page is empty, the suite has no repair list to display. |

## Console and gameplay

| Tab | What it does |
| --- | --- |
| **Console** | Adds console commands and completion, a selection-details panel and a magic-effect inspector. **Settings** controls what is available, when suggestions appear and which key opens the selection details. **Commands** lists available commands. **Developer** controls saved Lua commands, their safety restrictions, and their instruction limit. **Remove my active magic effects** acts immediately in a loaded game. User snippets on the **Developer** tab stay grayed out until user script commands are turned on. A snippet can have a key (set it when you save it, or later under **Snippet keys**): it runs the snippet in a loaded game, never while you type or in a menu. While the console is open and completion is on, a game action bound to Tab is not run, so Tab completes without toggling the HUD or menus. |
| **Quick Keys** | Pressing the quick key for an item already equipped can take it off. The second switch can restore the previously equipped item, such as the shield you were holding before a two-handed weapon. |
| **Custom Classes** | Saves classes you make through **Create Class**. When starting another character, find those classes at the bottom of the class list. The race, sex, face, hair, name and birthsign of your last character are picked again when you make a new one. |
| **Crime & Locks** | Controls sneak-to-steal behavior (hold the **Steal standing** key, K by default, to take something owned without sneaking), faction goods that plugins left without a rank, reading owned books and plain paper, sneaking detection, and locked-door rules. **Never locked inside** still leaves an exit locked when the lock needs a key or the door has its own script. The inspector shows who can see you. The companion detection list and the separate **Blacklist** for objects have different jobs. Look at a door or container and press the **Blacklist** key (Shift+K by default) to exempt it from this module, and use **Remove** to restore normal handling. Only doors and containers can go on the **Blacklist**; anything else is taken off at start. |
| **Companions** | Controls when followers catch up, share movement abilities, join fights or recover after a killing blow (waiting companions too: they go on waiting when they get up). A knocked-out companion stays down until the fight is over. **Warp Now**, on the Following page, brings every companion following you who is too far away or in another cell, including one who is knocked out. The **Excluded Plugins** page excludes creatures supplied by selected plugins. **Blacklist** excludes specific actors. **Whitelist** takes precedence for listed actors who are actually following you. Check the options you already use in Smart Companions or Attend Me before enabling overlapping features. |

## Compatibility Patches

Open **Patches** and use its master switch. Each patch heading names the mod it works with and tells you whether that mod was detected. Existing choices are saved. **Restart Morrowind after changing a patch setting.**

- **New Patches** (on the first page): patches not yet tested in game. **Seated NPCs: Onto a Free Seat** moves an NPC sitting on thin air (a layout mod or rebuilt interior moved its stool) onto the nearest free seat. **Graphic Herbalism: Plant Lights Dim as You Pick** (Gameplay page) gives each glowing plant its own small light in a cell with up to 40 of them, so a picked plant goes dark on its own; in a busier cell it dims the group's light with each plant picked (replaces Harvest Lights). **UI Expansion: Damaged Stats in Tooltips** lists damage that outlasted its spell in attribute and skill tooltips, where UI Expansion showed nothing. **Friends & Frens: Jiub's Journal Note** adds one journal entry when Jiub joins, saying his quest moves on once twenty cliff racers are dead and you ask him about them. **Intruder: Keyholders Are Welcome** stops Intruder treating you as a night trespasser in a room you carry a key for. **Animated Dialogue: Blocked Close-Up** keeps the dialogue camera out of the speaker's head in cramped rooms. **SSQN** can skip missing quest icons, and (off by default) guess one of SSQN's generic icons for quests that have none, from plain words in the quest name; the button runs it again after you add quest mods.
- **Quests:** Dialogue, quest timing, rewards and starting equipment. **Ruins'n'Relics: Old Journal** puts the journal on Oris Palius, the dead man north of Seyda Neen, instead of a pop-up during character creation. **Quests for Clans and Vampire Legends: Semperio's Hello** makes Semperio Elayne speak as soon as you come near, so the fallen tree he removes is not left blocking the entrance. **Privileges & Services: Scout's Services** is hidden while companions are being warped to you. **Trainer Log** gives every trainer the training topics: trainers added by other mods answer for the three skills they teach, and a trainer who would refuse you training answers none. **Typo Fixes** corrects misspellings in dialogue and journal text from any plugin. The suite's list is **Data Files/MWSE/mods/mwsuite/mwpluginpatches/typos.txt** (replaced on update). Add your own to **Data Files/MWSE/config/mwpluginpatches_typos.txt**, one per line: `plugin | topic | wrong text | right text`. A fix only changes a line that still comes from that plugin and still holds the wrong text. **Shipyards of Vvardenfell: Thelas Tomb Door** takes the kidnap quest's door away once the quest is done, so the door leads into the real Thelas Ancestral Tomb again.
- **Startup:** Answers startup questions for supported mods and handles selected startup messages.
- **Interface:** Dialogue topic display, indicators, and console output related to supported mods.
- **Gameplay:** Harvest timing, follower HUD behavior, combat visuals, and other interactions. **Diseases Restored: Creature Bonus Once** stops a diseased creature's attribute bonus piling up with every cell change (a skeleton with 895 Agility could not be hit).
- **Performance:** Reduces repeated checks or lookups in supported mods.
- **Musical Instruments:** Chooses which items Bardic Inspiration can play when its instrument patch is on. Click an item to move it between the lists.

For automatic startup answers, set your choices before the target mod initializes in that save. Changing answers afterward may leave the save's existing setup in place.

## If something goes wrong

- Turn off the module or patch you suspect with its switch, and restart Morrowind.
- The logs are `MWSE.log` in the Morrowind folder and `Data Files/MWSE/logs/mwsuite.log`. Starting the game again overwrites `MWSE.log`, so copy it first.
- To report it, type `vortex_tidy.bat --pack-report` in the `conflict-tools` folder. It packs the logs into one zip in `conflict-tools\reports\`, with your folder names and Windows user name taken out, and changes nothing in your game. Open an issue on the GitHub page and attach that zip.
