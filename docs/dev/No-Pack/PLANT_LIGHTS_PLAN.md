# Plant lights: replacing Harvest Lights (plan, 2026-12-04)

**Status (2026-12-05):** built in `mwpluginpatches/patches/plantLights.lua` as A plus a capped B: one attached
light per plant in a cell with at most `PLANT_LIMIT` (40) lit plants, dimmed cluster lights above that (see "Are the
crowded cells one kind of plant?" below). Tests: `tests/test_plant_lights.py`, `tests/test_suite_review_fixes.py`.
Not yet tested in game (a new game, without Harvest Lights' leftover `harvestDisabled` lights); the frame rate in a
cell just under 40 is still to be measured.

## What Harvest Lights does (checked in its main.lua, v1.1 by Kynesifnar)

- It adds no lights. It switches off the lights the level designers placed over a group of plants
  (`bc mushroom 64/128/177/256`, `blue_256_ci_01`, TR's bloatspore, glowshroom and lichen lights, and so on),
  paired with plant ids in one text list in its config.
- When Graphic Herbalism (GH) reports a pick (`containerClosed`, `data.GH > 0`), every listed light within
  `singleDistance` (160) of the plant is switched off, but only if no unpicked listed plant of the same group is
  within 160 of that light. On load, cell change and rest it switches a light back on once any plant near it
  has grown back.
- So yes, it works by cluster: picking 1 or 2 of 3 mushrooms changes nothing, and a mushroom that can't be
  picked (inside a big tree mesh) keeps its light on for good. It also scans every light and container in the
  loaded cells on each pick and calls `updateLighting` on every reference in an interior.

## The numbers (Morrowind.esm only)

- 160 cells, 2166 glowing plants (bc mushrooms and pod plants 03/04), 648 cluster lights: about 3.3 plants per light.
- Busiest cells: Vivec Telvanni Plaza 97 plants / 9 lights, Ebonheart Underground Caves 81 / 7,
  Vivec Hlaalu Plaza 68 / 5, Cavern of the Incarnate 65 / 4, Koal Cave 39 / 1.
- TR and other mods add more of both. A full count across the load order comes in step 1.

## Frame rate

- An attached light (`reference:getOrCreateAttachedDynamicLight`, which Glow in the Dahrk already uses for its
  window lights) is a dynamic light. The engine works out each frame which objects it reaches. Every object then
  takes at most 8 lights; the rest are ignored, which costs nothing but means less glow.
- One light per plant raises the light count from 3 to 10 times in the busy cells (9 to 97 in Telvanni
  Plaza). Small lights (radius 48 to 96 instead of 128 to 256) reach few objects each, so the cost grows with
  the number of lights more than with their size.
- Expected: no visible cost in an ordinary cave (5 to 20 plants). Possible: a drop of a few fps in the Vivec
  plazas and Ebonheart Underground Caves. This is an estimate: it has to be measured (step 4).
- The cluster light alone costs no more than vanilla, because the same lights stay.

## Two ways to do it

**A. Dimming clusters (recommended first).** Keep each placed cluster light, and scale its radius and brightness
by the share of its plants that are still unpicked. Pick 1 of 3 and it drops to 2/3; pick all and it is off. A
mushroom stuck in a tree keeps only its own share (1/3 or less), so it hardly shows. This is dynamic on every pick
and adds no lights, so it costs no frame rate.

**B. One light per plant.** Every unpicked glowing plant gets its own small attached light. When it is picked, the
light is removed; when it grows back, the light returns. The cluster lights are switched off for good. This gives
the most exact result and the highest cost (see above). It can be capped: lights only within N units of the
player, or at most M per cell.

Both are layered on GH's own hooks (`referenceActivated`, `containerClosed`, refill on `cellChanged`, `loaded`,
`calcRestInterrupt`), after GH. They don't edit GH's files, and they don't write lights into the save: an
attached light isn't saved, and a cluster light's radius is reset from its base record on load.

## Which plants glow: derived, not listed

No per-id table. At start, for each GH herb object, count how many of its placed references have an invisible
light (a light with no mesh, the level designers' kind) within 160 units, across all cells (cached to a json and
rebuilt when the load order changes). A herb counts as glowing when most of its references have one. A cluster
light's plants are then the glowing herbs within 160 units of it, and the light's colour gives the plant
light's colour. This picks up TR, OAAB and any later mod with no list to keep up to date.

## Steps

1. Scan (no game change): run the rule over the whole load order. List the glowing herbs it finds, and compare
   them with Harvest Lights' list (anything it misses, or wrongly adds). Count plants and lights per cell across
   all plugins.
2. Build A in `mwpluginpatches` (New Patches, a switch). Turn Harvest Lights off in its own MCM: it is a separate
   mod, so the user removes it in Vortex (we never delete another mod's files).
3. Test A in game: a Bitter Coast cave, a mushroom inside a big tree (the light should hardly show), a refill after
   resting, a load with half a cluster picked.
4. Measure: MGE XE's fps counter in Telvanni Plaza and Ebonheart Underground Caves, with A on, then with a
   test switch for B. Decide on B, or a capped B, from the numbers.
5. Remove Harvest Lights from the load order once A (or B) is tested.

## Scan results (step 1, 2026-12-04, all 833 plugins)

Read-only scan of the whole load order: 2208 organic, unscripted containers (GH herbs), 163,205 placed; 942
meshless lights. Rule: a herb glows when at least 3 are placed and at least half have a meshless light within 160.

- **108 herbs glow by the rule.** Harvest Lights' list covers about 35 of them. It misses: TR's wispstalks (573
  placed), pod plants 01 and 02, blister spores, kwama cocoons (OAAB and TR), Mad DR's luminous and violet caps,
  the `bs_` flora, Skyrim's midwinter, moosebite and fungal pods, bog beacons, and ruby ore.
- **Harvest Lights lists plants that mostly have no light:** lichens (black, green, red and TR's, 5 to 48% lit),
  ebony, glass, adamantium and sapphire ore (0 to 25%), cairn bolete (16%), blackspore cap (9%), cavern spore
  (32%), glowing muscaria (46%). So for these it pairs a plant with whatever light happens to be near it.
- **False positives to filter:** kelp under `blue coast ref 512` (a coastline light), and a few others under the
  big `* ref 512` water lights. A cap on light radius (256) or leaving out lights that also cover many non-herb
  objects should remove them. This is to be settled before building.
- **Kwama eggs are the biggest case:** 6888 placed, 86% under `eggsack_glow_256`. The busiest interiors are all egg
  mines and caves: Riharradroon 552 glowing plants, Shulk Egg Mine Queen's Lair 498, Marvani Ancestral Tomb 413,
  Hawia Egg Mine Cavern 343, Pryai-Nur Egg Mine 273, Hla Odai Sewers 261.

Consequence for frame rate: one light per plant (B) would put hundreds of lights in a single egg mine (498 in the
Queen's Lair), far past anything Glow in the Dahrk does. **B is ruled out without a cap; A is the way.** A capped
B (only the nearest few plants around the player) stays possible later.

The scan script and its full report were in the session scratchpad (`plantscan.py`, `plantscan.txt`), which a
reboot can clear; the rule is to be rebuilt in Lua for the patch anyway.

## Not decided yet

- How far to dim: by count left (simple), or also by the distance of the picked plant from the light
  (closer plants weigh more).
- Whether to change a placed light's radius at runtime (to be checked: the radius and dimmer of its `niPointLight`,
  as Let There Be Darkness and Glow in the Dahrk change light colour) or to switch it for an attached light of the
  right size.

## Are the crowded cells one kind of plant? (2026-12-05 rescan)

Same rule, whole load order: 94 glowing herbs, 24,624 lit glowing plants in 1097 cells. Cells over 20 lit plants:
372; over 40: 173; over 60: 91; over 100: 33.

- Egg mines are mostly one kind: Shulk Queen's Lair 265 kwama eggs (only kind), Ralit 119, Puzur-Attin 112.
- But most crowded cells are caves and tombs full of the ordinary bc mushrooms, 6 to 13 kinds each: Marvani
  Ancestral Tomb 358 (8 kinds), Riharradroon 221, Kumarahaz 219, Salka Cave 197, Almassu 197, Hla Odai Sewers 234
  (Mad DR caps, 11 kinds).
- In cells over 40, the plants are kwama eggs 4220 and bc mushrooms 01-08 about 7700, the same mushrooms that are
  the common case everywhere else.

So a split by plant kind doesn't work: the bc mushrooms are both the everyday plant and the crowded-cell plant. A
split by cell does: one light per plant in a cell with at most N lit plants, dimmed clusters in a busier one. With
N = 40, 924 of 1097 cells (84%) get per-plant lights; the 173 others keep cluster dimming. N is counted at runtime
from the loaded cell, so it needs no list.
