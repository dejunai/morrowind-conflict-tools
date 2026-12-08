# In-game reports: open items (2026-12-07)

Reports from play on the Steam test bed that are not closed. Everything else from earlier reports has been checked
in game.

## Owned book's Take hand is grey when reading while standing

**Seen:** an unowned book shows the outlined hand. An owned book opened while standing shows a solid dark-grey hand
instead of the red one. It should be red: Steam has "Read owned books standing" on and a red negative palette
(200,60,30).

**Regression window:** the red hand worked for over a week, then went grey during the local Companion Share work.
Compare a known-good build from before that change (1badd2b) with the first affected build, using the same assets and
settings. The Book Worm interception (7d1d60f) only belongs in the comparison if it was already installed when the
grey hand first appeared.

**Ruled out so far:**
- The three Take DDS files match Kezyma's Book & Scroll Buttons archive.
- The live mwcriminal tint handler matches its version from before the Companion Share frame change.
- The Companion Share change has a confirmed texture-cache collision, but only for equipped-item frames in
  MenuContents. The book uses separate textures.
- The 2026-12-06 capture (20261206-015315) showed the earlier recolouring code reaching image creation. Its white
  result was reverted.

**Next playtest:** log the following, before tint, after tint and after layout:
- the book's ownership and the stance gate
- the MenuBook or MenuScroll Take element and its visible children
- content paths, alpha, colours and button state

Do this for an owned book while standing, an unowned book, and the same owned book while sneaking. Check each at
idle and on hover. An RGB tint leaves the texture's alpha unchanged, so also check whether a different image is
selected, or whether a later menu update changes which child is drawn.

Lua and assets are unchanged for this so far.
