# In-game reports: open items (2026-12-04)

Reports from play on the Steam test bed that are not closed. "Built" means code is in and deployed, but not yet
confirmed in game.

## Built, waiting for an in-game check
- Shrine blessing boxes (`shrineMenus`): Cancel on boxes without one (QCVL's mansion shrine, `ElayneUShrineStVelothUL`)
  and spell tooltips on blessing buttons. No shrine tooltip mod is installed; this patch provides them.
- Ingredient search (`alchemySearch`): matches only discovered effects (of Alchemical Knowledge's filtered kind) and
  keeps the search text between ingredient slots.
- Scripted items stack (`scriptedItemStacks`): e.g. `BAB_Skooma_junk` (`MW_BAB_RuinedScript`, no variables). If the
  stacks split again, the engine re-creates item data for scripted items it carries.
- Plant lights dim per pick (`plantLights`, activate-based).
- mwcriminal: K alone steals while standing.
- Selection details: NPC class row.
- Exit chime delay 0.75 s. If still cut off, play it at the player instead of the destination door marker.
- mwcompanions "Companions wear no hoods" / "no robes" (off by default; turn on in the MCM): Jiub's Robe-n-Hood hood.
- Hidden Robe Armor parts (`hiddenRobeArmorParts`): pauldrons drawn on the upper-arm slots hide under a robe, on NPCs too.
- Command hand-off (`commandHandOff`), Shipyards kidnap quest: the Scroll of Lost Souls' Command Humanoid (240 s, now
  padded to 480 s) ended and the engine sent Lalaine back to where the scroll caught her, when Mavon's AiWander dropped
  her AiFollowCell. A jump back to the command's start spot is undone for an actor a script took over. mwsuite.log:
  "Command ended: ... kept in ..."; mwhangwatch.log: `FOLLOWER ... moved`. 2026-12-05: she reached Thelas Ancestral Tomb
  with 322 s left and stopped there (Mavon's stage-60 greeting); the command ran out and she stayed, but mwsuite.log has no "Command ended" line, so the patch may not
  have been needed this time (or its line wasn't flushed yet).
- Camera at the floor / tiny player after a load, paperdoll at two-thirds height, Jiub knocked out on load: `scriptedItemStacks` claimed `loaded` and `menuExit`, so the sneak add-on's scale reset (and other mods' load setup) never ran. Fixed; camera confirmed by two loads (no sneak add-on errors since).
- Diseases Restored stats (`diseasesRestoredStats`): a diseased creature's attribute bonus no longer piles up per cell
  change; the Decayed Skeleton outside the tomb should be hittable. mwsuite.log: "piled-up attribute bonus taken back".
- mwcompanions: a collapsed companion stays down until the fight is over.
- Shipyards tomb door (`shipyardsTombDoor`): the quest's door over Thelas Ancestral Tomb is disabled at ShipyardMOD3 90,
  so the real tomb is entered again. mwsuite.log: "the quest's Thelas tomb door is gone".
- Share frames use the engine's `.tga` paths: your own equipped frames and Jiub's should be the old (bronze) ones again.

## Confirmed in game (2026-12-05)
- Jiub stays up: mwcompanions collapses a companion only on a lethal hit.
- Companion Share: worn items framed, armor rating from the companion's skill.

## Diagnosing
- Plant lights per plant (new game): in a cave with up to 40 glowing plants, each picked one should go dark on its
  own; in an egg mine the group light dims instead. mwsuite.log: "... in quiet cells give each plant its own light".
  Watch the frame rate in a cell just under 40.
- Plant lights (2026-12-05): the glow doesn't fade per pick nor go out when all are picked. Save: herbs correctly
  picked (GH_harvestDay 0-1, day 1). In game: around Seyda Neen only 0-2 enabled cluster lights against 115-418
  herbs, because 46 vanilla `bc mushroom` lights are still disabled by Harvest Lights' leftover `harvestDisabled`
  data (test-bed damage, not recovered). The mushrooms picked had no enabled light near them, so nothing was dimmed
  (and 890cb6b dropped the "no cluster light" line, so no pick was logged). The glow seen is the mushrooms' own.
  Check in a clean install, or near one of the few enabled lights.
  New game, 2026-12-05: 3 picks near Seyda Neen, no dimming; the log paired only 3 lights with 11 of 406 herbs.
  Cause: TLAD Lights widens `bc mushroom 256` to radius 300 at start, past the patch's 256 cap, so most Bitter
  Coast lights were skipped. Cap now under 512 (the coast lights). To check again.
- Game hung (not crashed) 2026-12-05 ~19:32 in Bitter Coast Region (-2, -8) after leaving the shipyard: mwhangwatch
  shows normal fps until 333.9 s, then one frame in 6 s and one in 7 s, memory 1880 -> 1906 MB, then nothing. No
  cell change, menu or suite log line at that time; cause not found.
- Trainer Log: Jimbob (`jimbob 11`, The undergod cult v1.1.esp, autocalc Agent) trains through the vanilla menu but
  shows no "Training - <skill>" topics. Suspect: Sorry We're Closed.ESP's Agent-class night refusals (Random100) make
  the refusal check hide his topics. `mwsuite.log` now names the refusal; talk to him once and read it.
- "fried" -> "friend" (AFFresh `AF_NotSoGreatEscape`): not fixed in the journal (2026-12-05 screenshot). The
  journal book shows the text stored when the entry was added, which never passes infoGetText. Typo fixes for a
  journal quest are now applied to the journal's pages as shown (link marks kept). To check again.
- Pelagiad "cell may be corrupt" on load: suspect references moved between Pelagiad cells (Dallara Pelagiad PFP);
  test a load with that plugin off.

## Not started
- Jiub stuck at stage 1.
- OAAB tomb: "small explosive" vs the blocked scripted door; flaming arrows did nothing.
- "Human Flesh" not stacking: likely QCVL's separate IDs (`ingred_humM01/02Fornicius_Elayne_U`), which never stack
  with the vanilla one.
