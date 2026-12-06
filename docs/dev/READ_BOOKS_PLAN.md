# Read books: skip the window for what you've read (plan, not built)

## 1. abot's Tooltip (`Data Files\MWSE\mods\abot\Tooltip\main.lua`): why some books get no `*`

The `*` is abot's **read skill book** marker, set inside its `uiObjectTooltip` handler (lines 169-210). A book is
renamed only when every one of these holds:

| Condition | Code | Case that misses |
|---|---|---|
| The book taught a skill | `skillId >= 0` records it (line 198-203); the rename branch needs `skill == -1` **and** `skillBooks[obj.id]` (line 173-174) | Every ordinary book, note or letter. They never get `*`: by design, not a bug. This is most "skipped" books. |
| It was hovered **before** it was read, in this run of Morrowind.exe | `local skillBooks = {}` (line 70) is a plain Lua table: not saved, emptied on every game start | Read a skill book, quit, start the game, hover it: `skill` is now -1 but `skillBooks` is empty, so no `*` ever. Same for a skill book read straight from a loot UI that shows no tooltip (Quick Loot, a container taken whole) or read from a save that was made before its first hover. |
| It is hovered again **after** reading | the rename runs only inside the tooltip handler | Until you hover it once more, inventory sorts it with the unread ones. |
| `showSkillBook` is on | the `skillBooks[...] = 1` line is inside `if config.showSkillBook` (line 200) | Off means no marks at all (it is on here: `config\abotTooltip.json`). |
| The name is 30 characters or fewer | `maxBookTitleLen = 31 - #marker` (line 180-181) | A long title is never marked. |

Logs: `logs\abot.tooltip.log` only has its startup and config lines (it logs nothing per book), so the cases above come
from the code. It renames the base object (`obj.name`), so all copies change at once; the save very likely keeps it
because reading already marks that BOOK record changed (skill set to -1); not checked in a save.

## 2. Merlord's Book Worm (`Data Files\MWSE\mods\mer\BookWorm\main.lua`)

- **Decides:** `bookGetText` stores the book as `currentBook`; `uiActivated` for **`MenuBook` only** checks
  `MenuBook_button_next`. When it is hidden (last spread reached; a book of one or two pages at once) the book is
  read. Otherwise it re-registers the menu's `update` and checks again after each page turn.
- **Stores:** `tes3.player.data.bookIndicator.booksRead`, an array of `{ id = book.id, name = book.name }` in the save.
  `bookIndicator.enableMod` switches the tooltip. Lookup is a linear scan by `id` (case as the engine gives it).
- **Shows:** tooltip name gets ` (Read)` for any `tes3.objectType.book` whose id is in the list.
- **Gaps:** notes and letters (book type `scroll`) open `MenuScroll`, which it never registers, so they are never
  recorded. Books read before install aren't listed. Closing before the last page doesn't count (by design).

## 3. New patch: `mwpluginpatches/patches/readBooksTake.lua`

**Behaviour.** Activating a **world** book that is already read puts it in the inventory as plain paper does today
(no window). Hold the "open anyway" key to read it again. Reading from the inventory is unchanged.

**"Read" means** (any one):
1. its id is in Book Worm's `booksRead` (the list the user sees as "(Read)"), or
2. abot's marker is on its name (`*` prefix, or suffix if that's abot's setting): a read skill book.

**Taking it, with ownership and theft.** Don't write a second take: mwcriminal already has one for blank paper,
`takeSheet` (`mwcriminal\main.lua:284`): moves `itemData` with the item, deletes the world ref, marks it stolen
from the owner and calls `tes3.triggerCrime` (theft, value × count). Steps:
- mwcriminal `interop.lua`: add `interop.takeAsPaper(ref)`: runs `core.fixFactionRank(ref)` (the faction rank -1
  fix it does on every activate), then the take. Returns `true` when taken, `false` when ownership forbids it
  (owned, theft needs sneaking/steal key and the player isn't). The body is `takeSheet` moved into `core` (or
  shared) so both callers use one function; `takeSheet`'s `return false` (block) stays at its call site.
- Patch: `activate` handler, priority **9400** (before mwcriminal's 9300). Player only; target is a book;
  read (above); key not held. Call `interop.takeAsPaper(ref)`: `true` → `return false` (block, no window);
  `false` → return nothing, so the book opens as usual (mwcriminal then shows the red Take for an owned one).
- Scripted books: skip any book with `object.script` (an OnActivate script may want the window, e.g. quest notes
  that start a quest when read). Open as usual.
- Enchanted scrolls aren't affected: `object.enchantment ~= nil` → skip (they are never "read" anyway, see 4).

**Config / MCM** (`config.lua`, `mcm.lua`):
- `readBooksTakeEnabled = config.isBookWormInstalled()` (new `lfs.fileexists("Data Files/MWSE/mods/mer/BookWorm/main.lua")`;
  abot's marker alone is only skill books, so Book Worm is the switch).
- `readBooksOpenKey`: a `createKeyBinder` (default Left Shift: Alt never reaches the game, Windows takes it; Ctrl is sneak, mwcriminal's steal mode; K is mwcriminal's), checked with `tes3.worldController.inputController:isKeyDown`.
- MCM: on the first Patches page under **New Patches** (`newPatches`, currently empty), one Yes/No + the key binder.
- `main.lua`: require it and start it in `onInitialized` like the other gameplay patches; needs a restart.

## 4. Notes and letters (book type `scroll`, not enchanted)

Both can be extended from our suite without touching their files:

- **Book Worm:** in the same patch, register `uiActivated` with `filter = "MenuScroll"`. Take the book from our own
  `bookGetText` handler (as Book Worm does), skip `book.enchantment` (magic scrolls) and `book.type ~= scroll`,
  and append `{ id, name }` to `tes3.player.data.bookIndicator.booksRead` if not there. Same data, same format, so
  Book Worm's tooltip shows "(Read)" and its MCM lists them with no change on its side.
  shortcut: a note counts as read when its window opens (a scroll window has no pages to reach); if long letters
  matter, check `MenuScroll_Scroll` reached its end on close instead.
- **abot:** its list is a private local (`skillBooks`), so nothing to hook. We'd have to rename the note's base
  object ourselves, honouring abot's prefix/suffix and 30-char limit. That also needs `object.modified = true` so
  the name survives a save, and it changes the name for every copy and for every mod showing it. **Recommend not
  doing it:** Book Worm's "(Read)" is the record; the take in 3 works off Book Worm's list alone.
- Once a note is on the list, section 3 takes it straight into the inventory next time it is found. Blank
  sheets keep mwcriminal's plain-paper path: they never open, so they never reach the list.

## Test (in game; nothing above is tested)
1. Read a book to its last page, drop it, activate: goes to inventory, no window. Hold Left Shift: window opens.
2. Same with an owned book, not sneaking: window opens, Take red. Sneaking: taken, marked stolen, crime if seen.
3. Open a note, close it: tooltip shows "(Read)"; activating it again takes it. A magic scroll: never marked.
4. A scripted note (quest note): always opens.
5. Lua syntax check (`tools\luajit\luajit.exe`, `loadfile`) and `pytest tests`.
