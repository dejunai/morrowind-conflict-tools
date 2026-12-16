# Read books: skip the window for books you have read

Status: **built** in `lua tools/MWSE/mods/mwsuite/mwpluginpatches/patches/readBooksTake.lua`,
with settings in `mwpluginpatches/config.lua` and `mcm.lua` (Interface > "Book Worm: Read Books Go
Straight to the Inventory"). Needs Book Worm. Off by default when Book Worm is not installed.
In-game playtest still to do.

## Behaviour

Activating a **world** book that is already read puts it in the inventory, like plain paper. Hold
the open key (default Left Shift) to read it again. Reading from the inventory is unchanged.

A book counts as read when either:
1. its id is in Book Worm's `booksRead` list (the list that shows "(Read)"), or
2. it is a read skill book marked by abot's Tooltip (prefix or suffix, as abot is set).

Ownership and theft use `mwcriminal`'s take: `interop.takeAsPaper(ref)` calls
`core.takeAsPaper`. An owned book opens as usual when the player cannot take it (not sneaking,
or no steal key). A taken book is marked stolen and triggers the theft crime.

Skipped on purpose: scripted books (a quest note may start a quest on open) and enchanted scrolls.

## Notes and letters

Notes and letters (book type `scroll`, not enchanted) open `MenuScroll`. Book Worm only watches
`MenuBook`, so it never records them. The patch adds them to Book Worm's `booksRead` list when
their window opens, in the same format, so Book Worm's "(Read)" tooltip and MCM list work
unchanged. Magic scrolls are skipped. Plain paper keeps `mwcriminal`'s path: it never opens, so it
never joins the list.

abot's list is a private local. The patch does not rename note objects, so note names stay the
same across all copies and mods.

## Settings

- `readBooksTakeEnabled`: on when Book Worm is installed.
- `readBooksOpenKey`: key binder, default Left Shift. Alt never reaches the game, Ctrl is sneak,
  K is the steal key.

## Test in game

1. Read a book to its last page, drop it, activate: it goes to the inventory, no window. Hold
   Left Shift: the window opens.
2. Owned book, not sneaking: window opens, Take red. Sneaking: taken, marked stolen, crime if
   seen.
3. Open a note, close it: tooltip shows "(Read)"; activating it again takes it. Magic scroll:
   never marked.
4. Scripted note (quest note): always opens.
