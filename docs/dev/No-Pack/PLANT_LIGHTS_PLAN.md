# Plant lights: replacing Harvest Lights

Status: **built** in `lua tools/MWSE/mods/mwsuite/mwpluginpatches/patches/plantLights.lua`.
Tests: `tests/test_plant_lights.py`, `tests/test_suite_review_fixes.py`. In-game playtest and the
frame-rate measurement in busy cells are still to do.

## What it does

The patch replaces Harvest Lights' per-cluster switching with two modes:

- **One light per plant** in every exterior cell, and in an interior with at most `PLANT_LIMIT`
  (40) lit plants. Each unpicked plant gets a small light. The light goes away when the plant is
  picked and comes back when it regrows.
- **Dimmed cluster lights** in busier interiors. The cluster light's radius and brightness follow
  the share of its plants still unpicked.

Harvest Lights must be off in its own Mod Config page. The patch logs that and does not start
while Harvest Lights is on. Neither mod's files are edited.

## How plants are found

There is no per-id list. At start, for each Graphic Herbalism herb object, count its placed
references that have a meshless light within 160 units. A herb glows when most of its references
have one. A cluster light's plants are the glowing herbs within 160 units of it, and the light's
colour gives the plant light's colour. This picks up TR, OAAB and later mods with no list to keep.

Any growing mod's plant objects are found through Graphic Herbalism's own config and hooks
(`referenceActivated`, `containerClosed`, refill on `cellChanged`, `loaded`, `calcRestInterrupt`).
Attached lights are not saved, and cluster lights reset from their base record on load.

## Why the 40-plant cap

A whole-load-order scan (833 plugins) found 94 glowing herbs and about 24,600 lit glowing plants.
173 of 1,097 cells had more than 40 lit plants. Egg mines and caves can hold hundreds (Shulk Egg
Mine Queen's Lair had 265 in the second scan). One light per plant there would put far more
lights in a cell than Glow in the Dahrk does.

The split is by cell, not by plant kind: ordinary Bitter Coast mushrooms are both the everyday
plant and the crowded-cell plant. With N = 40, 924 of 1,097 cells (84%) get per-plant lights and
173 keep cluster dimming. N is counted at runtime from the loaded cell, so no list is needed.

With a cap of 40, Harvest Lights' own list also missed many glowing plants (TR wispstalks, pod
plants, kwama eggs and others) and listed many that rarely glow (lichens, ores).

## Remaining work

- Playtest: a Bitter Coast cave, a mushroom inside a big tree, refill after resting, a load with
  half a cluster picked.
- Measure frame rate in Telvanni Plaza and Ebonheart Underground Caves.
- Decide how far to dim: by plants left, or also by distance.
