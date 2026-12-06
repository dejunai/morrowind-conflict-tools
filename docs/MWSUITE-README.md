# MW Conflict Tools Lua suite

The Lua suite is the part of Morrowind Conflict Tools that runs inside Morrowind through MWSE. It includes save and exit guards, troubleshooting tools, fixes for specific mod combinations, and a few gameplay conveniences.

**Requirements:** [MWSE](https://github.com/MWSE/MWSE) must be installed (MGE XE installs it). Without MWSE, nothing in this guide runs. To check, start the game once: if **Options** has a **Mod Config** button and `MWSE.log` appears in the Morrowind folder, MWSE is working.

## Getting to the settings

- Start the game through the project's [normal setup and launch workflow](../README.md). The launch workflow brings the Lua suite into Data Files.
- Open **Options -> Mod Config -> MW Conflict Tools**. Use the main tabs to select a module. If the module has more than one page, its own tabs appear below.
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
| **Guard & Watch** | **Memory & Hang Log** shows or warns about how much memory the game uses and can record what the game was doing. **Lua Profiler** times the Lua code mods run and writes reports. The profiler does not time the suite's own modules (Dialogue Trace included). A later addition to that built-in list is merged into a saved setting, so it stays exempt. These features have separate switches. |
| **Exit Guard** | Closes Morrowind promptly after you confirm Exit. **Save before quitting**, or turn on **Save Before Exiting** (off by default): it saves as "Exit Save (date time)" (`exitsave_<date-time>.ess`, a new file each time) first, and asks before exiting if the save fails. **Exit saves to keep** (1 to 100, default 35) deletes the oldest exit saves past that count; other saves are never touched. The optional skip-confirmation switch makes Exit immediate, and the Alt+F4 switch applies the fast exit to that shortcut. **Skip Renderer Shutdown on Exit** (on, recommended) keeps MGE XE's shutdown from crashing the game on the way out. The separate **New Game** switch blocks a second game start within the same process. Loading another save still works. |

### What to turn on when the game misbehaves

- **Memory rising:** In **Guard & Watch -> Memory & Hang Log**, turn on **Show memory usage on screen**. Enable the warning and set its percentage if you want an alert. Morrowind can use at most 4 GB of memory (2 GB without the 4GB / Large Address Aware patch). A big mod list can run out, and the warning tells you before it does.
- **Freeze or crash:** Enable **Record a hang log** before reproducing the problem. Find the output in **Data Files/MWSE/logs/mwhangwatch.log**. The log starts fresh each game launch, so copy it before retesting.
- **Audio problem:** Turn on **Include audio in the log** only when needed. Set **Sound lines per second** to **0** for audio summaries only, or raise the limit to capture individual starts and stops.
- **Frame-time spikes:** Enable the **Lua profiler** and restart. The report interval is in seconds and the slow-handler threshold is in milliseconds. A sample rate of **1** times every frame. Larger numbers sample less often. Reports go to **Data Files/MWSE/logs/mwguard.log**.

## World, dialogue and sound repairs

| Tab | What it does |
| --- | --- |
| **Floating Items** | Lowers loose things onto nearby surfaces. The sliders set the tolerated gap, the maximum drop and the distance that counts as wall-mounted, in game units. Carryable lights have a separate switch. Use **Moved / Never move** to exempt items from the fix. The hide hotkey and **Hidden Objects** page manage objects you hide manually. |
| **Doubled Objects** | Uses the tools' overlap results to hide overlapping copies. After rebuilding the results, use the reload action to refresh the current area. Turning the fix off restores hidden copies as you revisit areas. **Move clipping items aside** shifts a loose item that clips into another mod's object (it is never hidden). The **Clipping Items List** tab lists those items; the **Doubled Objects List** no longer repeats them. |
| **Stranded Objects** | Uses the tools' results for objects and actors left outside a rebuilt interior. Moving useful objects and hiding stranded scenery have separate switches. Reload the results to apply your choices to the current room. The **Listed Objects** tab shows that list by plugin and interior, 100 to a page (read only when the page is opened): each plugin placed its objects for the interior's old layout, and each object says whether it will be brought in, hidden, or left where it is. |
| **Performers** | Lets one bard or musician perform per building. You can also pause the animation during conversation, change the wait before playing resumes, or choose a performer again in the current building. The **Listed Performers** tab shows places with more than one performer, grouped by place, each with the plugin that placed them (read only when the page is opened). Places with a single performer are not shown. In a place with more than one, one performer is picked at random for that playthrough and stays the same on every visit. |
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
| **Crime & Locks** | Controls sneak-to-steal behavior (hold the **Steal standing** key, K by default, to take something owned without sneaking), faction goods that plugins left without a rank, reading owned books and plain paper, sneaking detection, and locked-door rules. **Never locked inside** still leaves an exit locked when the lock needs a key or the door has its own script. The inspector shows who can see you. The companion detection list and the separate **Blacklist** for objects have different jobs. Look at a door or container and press the **Blacklist** key (Shift+K by default) to exempt it from this module, and use **Remove** to restore normal handling. Only doors and containers can go on the **Blacklist**; anything else is taken off at start. The **Detection Plugins** tab lists plugins whose creatures do not spot you sneaking while they are not fighting you and their Fight is at most the cap on Settings (default 70, from 30 to 100). That list needs **Ignore detections from followers and listed actors**. abot's water life, its TR add-on, abot's birds, Clean Waterfowl and Cait's Critters start on the list; Creatures and Critters is not, because it redefines vanilla creatures and listing it would also cover those. The list is re-read when the game starts and when this menu closes. |
| **Companions** | Controls when followers catch up, share movement abilities, join fights or recover after a killing blow (waiting companions too: they go on waiting when they get up). A knocked-out companion stays down until the fight is over. **Warp Now**, on the Following page, brings every companion following you who is too far away or in another cell, including one who is knocked out. The **Excluded Plugins** page excludes creatures supplied by selected plugins. **Blacklist** excludes specific actors. **Whitelist** takes precedence for listed actors who are actually following you. Check the options you already use in Smart Companions or Attend Me before enabling overlapping features. |

## Compatibility Patches

Open **Patches** and use its master switch. Each patch heading names the mod it works with and tells you whether that mod was detected. Existing choices are saved. **Restart Morrowind after changing a patch setting.**

New patches land in **New Patches** on the first page until they have been tested in game; then they move to the page below. That section is empty when nothing is waiting.

- **Quests:** Dialogue, quest timing, rewards and starting equipment.
  - **Friends & Frens: Jiub Delayer:** people do not start talking about Jiub as a companion until you have finished making your character and spent some time exploring.
  - **Friends & Frens: Dialogue:** gives everyday topics back to original NPCs that Friends & Frens turned into companions (Fargoth, for one). Its own new companions are left alone. Restored topics stay in your save.
  - **Friends & Frens: Jiub's Journal Note:** adds one journal entry when Jiub joins, saying his quest moves on once twenty cliff racers are dead and you ask him about them. It is an entry of its own, not a new stage of his quest.
  - **Friends & Frens: Every Cliff Racer Counts:** Jiub's quest waits for twenty cliff racers, but the game only counts the plain `cliff racer`. While his quest is not finished, a cliff racer you or Jiub kill that is another kind (diseased, blighted, or from any mod: it uses the cliff racer model or has cliff racer in its id or name) is added to the count his own dialogue reads, so the quest advances the same way. Nothing is counted twice, no quest text is changed, and Friends & Frens' files are not edited.
  - **The Lost Heir: Delayer:** keeps that mod's people and creatures out of the world until the main quest reaches Mehra Milo's disappearance. Its buildings and containers stay put.
  - **Quest Tidy (all quest plugins):** a topic that only one quest teaches stops being offered once that quest is finished, and a started quest that only named people can finish is left off the journal's quest lists (Active and All, also in abot's Smart Journal) while all of them are dead, deleted or disabled by another plugin, and listed again if one comes back (switch: "Hide Quests Whose People Are Gone From the Quest Lists"). The lists come from the file `--fix` writes.
  - **Typo Fixes (all plugins):** corrects misspellings in dialogue and journal text as the game shows them. The suite's list is **Data Files/MWSE/mods/mwsuite/mwpluginpatches/typos.txt** (replaced on update). Add your own to **Data Files/MWSE/config/mwpluginpatches_typos.txt**, one per line: `plugin | topic | wrong text | right text`. A fix only changes a line that still comes from that plugin and still holds the wrong text.
  - **Guild of Vampire Hunters: Kill Merta:** hearing the rumor that a hunter guild is opening no longer completes the quest, and that rumor is hidden from Ordinators and NoLore speakers. The quest starts properly when Daydrasi gives it.
  - **Shipyards of Vvardenfell: Thelas Tomb Door:** takes the kidnap quest's door away once the quest is done (journal 90), so the door leads into the real Thelas Ancestral Tomb again.
  - **Command Spells: Quest Hand-Off:** when a command spell ends, the game sends the actor back; a quest that then hands them to a script (Shipyards' Lalaine) would lose them. An actor whose AI a script changed while commanded stays where it is.
  - **Trainer Log: Auto-Unlock Topics:** gives all 27 training topics the first time you talk to any trainer. Trainers added by other mods answer for the skills they teach, and a trainer who would refuse you training answers none. A second switch can give the topics as soon as you load a save.
  - **Seyda Neen Coast Guard: Contraband:** optional changes to the Coast Guard "contraband" topic, including turning in several kinds at once and hiding the topic when none is left.
  - **Clean Tales of Seyda Neen: Dazagh:** once the russula quest is finished, den_dazagh is disabled when he is out of your sight, or as soon as his cell is not loaded. The plugin is not edited.
  - **Abot's Water Life: Dead Fish and QuickLoot:** More QuickLoot's menu shows a dead fish as an empty corpse, while Abot's script gives the fish when you activate the corpse normally. With both mods installed, QuickLoot stays off dead fish (slaughterfish included), so a normal activation takes the fish. Live creatures and other corpses keep the QuickLoot menu. Neither mod is edited.
  - **Personal Effects: Census and Excise:** runs that mod's Census and Excise Office scripts in Lua instead (its plugin is still needed): your class's starting chest is unlocked and filled once, and duplicate chests or copies of your character are cleaned up.
  - **Ahead of the Classes: Starting Gear:** each equipment slot gets at most one item when that mod adds your class gear, so items for the same slot do not swap in and out.
  - **Ruins'n'Relics: Old Journal:** puts the journal on Oris Palius, the dead man north of Seyda Neen, instead of a pop-up during character creation.
  - **Quests for Clans and Vampire Legends: Semperio's Hello:** makes Semperio Elayne speak as soon as you come near, so the fallen tree he removes is not left blocking the entrance.
- **Startup:** Answers startup questions for supported mods and handles selected startup messages.
  - **Morrowind Comes Alive: AutoStartup:** starts MCA quietly with the answers you set, instead of asking its questions in pop-ups.
  - **Ebonheart Underworks: AutoStartup:** sets up Ebonheart Underworks quietly with the choices you set, instead of asking in pop-ups.
  - **Mabrigash Distribution: Popup Suppression:** hides the "Distributing Mabrigash" message box that pops up when the game starts or you enter an area.
  - **Watch the Skies: Missing Metadata:** if that mod cannot find its metadata file, you still see its message, but the error is written to MWSE.log and the rest of the mod keeps going.
  - **Party Alchemy: Module Message:** hides only that mod's "Switched to module" message at the main menu; its other messages and its log line are kept.
- **Interface:** Dialogue topic display, indicators, menus and console output related to supported mods.
  - **Privileges & Services: Guard & Topic Fixes:** fixes the screen getting stuck black when that mod's guards act inside interiors added by other mods, and hides the stray "(target)" topic on ordinary NPCs. While companions are being warped to you (Companions tab, or Attend Me), the "scout's services" topic is hidden too.
  - **UI Expansion: Dialogue Topic Colours:** waits until the topic list is ready before colouring topics, so they do not all stay amber when another mod builds the window early.
  - **Visible Alchemy: Refresh Chance:** the success chance shown in the Alchemy menu is updated when your Alchemy skill, Intelligence or Luck changes while the menu is still open. Visible Alchemy Success Chance only writes that figure when the menu is first created. Its files are not edited.
  - **UI Expansion: Ingredient Search:** when picking an ingredient in the alchemy menu, the search matches a name or an effect you have discovered, not one still shown as "?". The search text stays for the next slot until you leave the alchemy menu.
  - **UI Expansion: Damaged Stats in Tooltips:** lists damage that outlasted its spell in attribute and skill tooltips, where UI Expansion showed nothing.
  - **Essential Indicators: Prophecy Warning:** shows the "thread of prophecy" warning only when the hit came from you (including a summon, arrow, bolt, thrown weapon or spell), not when guards or creatures hurt an essential character.
  - **Skyrim Style Quest Notifications: Missing Icons:** uses SSQN's normal fallback icon when a configured quest icon is missing. A second switch (off by default) can guess one of SSQN's generic icons for quests that have none, from plain words in the quest name; the button runs it again after you add quest mods.
  - **Keep This: Marked Sales:** a marked item cannot be put into a barter offer, and an offer that already includes one is blocked.
  - **Shrines: Cancel and Blessing Tooltips:** every shrine's blessing box gets a Cancel button when it has none, and hovering a blessing shows the spell it grants (read from the shrine script's Cast or AddSpell, or from the button's name).
  - **Mechanics Remastered: Map Fast Travel:** map fast travel is offered only to outdoor places you have actually visited, not places you only heard about or saw revealed on the map.
  - **Improved Global Map Markers: Fast Travel from Icons:** a click on a map icon (not a drag) is passed on to the map so a fast-travel mod can see it. A second switch can limit travel to places that have an icon.
  - **Voices of Vvardenfell: Console:** keeps that mod's "Playing Line" and "Missing Line" messages out of the console. Other console messages are untouched.
- **Gameplay:** Harvest timing, follower HUD behavior, combat visuals, and other interactions.
  - **YARR: Ysmir Combat Shield Fix:** Nord NPCs get a shield only while fighting, instead of glowing with a blue bubble all the time.
  - **Diseases Restored: Creature Bonus Once:** stops a diseased creature's attribute bonus piling up with every cell change (a skeleton with 895 Agility could not be hit). Each such creature keeps at most one bonus over its own record, and creatures already piled up are brought back.
  - **Morrowind Comes Alive: Bar Sitters:** seated MCA NPCs keep their facing when clicked, so they are not swung off their stool, and eaters who sank into the floor are lifted onto their stool.
  - **Seated NPCs: Onto a Free Seat:** moves an NPC sitting on thin air (a layout mod or rebuilt interior moved its stool) onto the nearest free seat.
  - **Graphic Herbalism: Respawn Delay:** plants you have picked stay picked for the number of days you set, instead of growing back the next day.
  - **Graphic Herbalism: Plant Lights Dim as You Pick:** in a cell with up to 40 glowing plants, each plant gets its own small light, so a picked plant goes dark on its own and the light comes back when the plant grows again. In a busier cell it dims the group's light with each plant picked. Replaces Harvest Lights: turn Harvest Lights off, or this stays off.
  - **Glow in the Dahrk: Window Lights:** each interior window keeps a single light, so leaving and coming back does not stack lights and make the window brighter on each visit.
  - **Let There Be Darkness: Rebuilt Interiors:** where Cell Fixes uses another mod's rebuilt version of a place, Let There Be Darkness scales that room's own colours instead of applying lighting made for the original layout.
  - **Store Entrance Chimes: Exit Ring:** walking out through a door near a shop chime rings the chime, as the Alternative version of that mod no longer does on the way out.
  - **AFFresh: Warehouse Shipping Log:** any book titled Warehouse Shipping Log counts for Raflod the Braggart's fetch, not only the vanilla book's id.
  - **Immersive Travel: Saving While Travelling:** hides Immersive Travel's "cannot save while travelling" warning when the save is an autosave mid-trip.
  - **Immersive Travel: Service Refusal:** both Travel and **Take me to...** stay in the menu. Clicking **Take me to...** uses the engine's own Travel service check; if that refuses (Sorry We're Closed night hours, or cases such as Blatta Hateria before the Holamayan trip), Immersive Travel is not started and the NPC gives the same refusal the vanilla Travel button would. With no Travel button, a short generic refusal is shown instead.
  - **Animated Dialogue: Blocked Close-Up:** keeps the dialogue camera out of the speaker's head in a cramped room; the camera stays at your own view and turns to the speaker.
  - **Quests for Clans and Vampire Legends:** gives the uncollected Fake Gold Coin a non-currency id so the fake-gold warning does not appear. Copies already picked up are left as they are.
  - **Enchanting Realism: No Paralysis From Enchanters:** takes back spells that act just by being had (such as Ash Shell Paralysis) when that mod temporarily gives you every Magicka Expanded spell at an enchanter.
  - **Robe-n-Hood: Keep Given Helmets:** never removes a helmet that is not one of Robe-n-Hood's hoods or weather hats, so a helmet you gave a companion is not deleted.
  - **Hidden Robe Armor: All Pauldron Parts:** hides every part of a pauldron or bracer under a robe, including shoulder pieces drawn on the upper-arm slots, and does so on NPCs too.
  - **Scripted Items: Stack in Inventory:** carried items whose script keeps no variables can stack. Items with a soul, wear, charge or other data, or a script that has variables, are left alone.
  - **Immersive Travel: Safe Trips:** while a trip is in progress, hostile actors near the mount are calmed so they cannot attack you mid-ride.
  - **Potion Drinking Sound:** drinking a potion plays a gulp instead of the glass clink used when you pick the bottle up.
  - **Empty Merchant Barter:** hides Barter when the speaker has no barter gold and nothing the engine would currently sell, so the menu does not open empty. A merchant with gold but no stock, or stock but no gold, still offers Barter.
  - **Intruder: Keyholders Are Welcome:** stops Intruder treating you as a night trespasser in a room you carry a key for. The room is not added to Intruder's saved blacklist.
  - **Animated Containers: MWCA Interop:** lets Animated Containers Rewritten import mesh replacements from the OAAB and Garden of Dreams container addons.
  - **HUD Companion Health Bar: Same Blacklist as mwcompanions:** keeps that HUD's never-followers list in step with mwcompanions' list, including what mwcompanions excludes on its Excluded Plugins, Blacklist and Whitelist pages.
  - **Bardic Inspiration: Musical Instruments:** lets the items on the Musical Instruments page (drums, flutes, lyres...) be played with Bardic Inspiration, which otherwise only knows lutes.
- **Performance:** Reduces repeated checks or lookups in supported mods.
  - **Keg Drip: Refresh Cadence:** checks for drips and puddles on the interval you set instead of once a second; puddles still grow by the time that passed.
  - **Magican't: Menu Pause:** skips the fill-bar check while a menu is open, so the HUD magic bar updates when the menu closes.
  - **Attend Me: Fewer Eye Rays:** while the command wheel is open, a repeat of the same eye ray in one frame reuses the first answer. Recruit-mode aim labels can also update every third frame.
  - **MWSE Containers Extended: Linked Containers:** finds each linked container once and keeps it, instead of searching every cell on each inventory tile, tooltip and equip.
- **Musical Instruments:** Chooses which items Bardic Inspiration can play when its instrument patch is on. Click an item to move it between the lists.

For automatic startup answers, set your choices before the target mod initializes in that save. Changing answers afterward may leave the save's existing setup in place.

## If something goes wrong

- Turn off the module or patch you suspect with its switch, and restart Morrowind.
- The logs are `MWSE.log` in the Morrowind folder and `Data Files/MWSE/logs/mwsuite.log`. Starting the game again overwrites `MWSE.log`, so copy it first.
- To report it, type `vortex_tidy.bat --pack-report` in the `conflict-tools` folder. It packs the logs into one zip in `conflict-tools\reports\`, with your folder names and Windows user name taken out, and changes nothing in your game. Open an issue on the GitHub page and attach that zip.
