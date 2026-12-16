# In-game reports (notes)

Status: no open items. One report was fixed on 2026-12-13 (0.100-beta). It is kept here for
history.

## Grey Take hand on an owned book (fixed)

**Reported 2026-12-07:** an owned book read while standing showed a dark-grey Take hand instead
of red, even with "Read owned books standing" on.

**Cause:** the UI palette colours `negative_color` and `positive_color` read as flat grey (0.5)
in game, although `Morrowind.ini` sets them to red.

**Fix:** `mwcriminal` now tints the Take element with `health_color`, which loads with the same
default red (200, 60, 30). The UI Expansion stat-damage line uses `health_color` and
`header_color` the same way. The temporary Take tracer is off. See `docs/dev/CHANGELOG.md`
(0.100-beta).

**Checks that led to the fix:** the three Take textures matched Kezyma's Book & Scroll Buttons
archive. The tint handler matched its earlier version. The Companion Share texture-cache
collision affected only equipped-item frames in `MenuContents`, not books. The 2026-12-06 capture
`20261206-015315` showed the earlier recolouring code reaching image creation.
