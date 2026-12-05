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
  "Command ended: ... kept in ..."; mwhangwatch.log: `FOLLOWER ... moved`.
- Camera at the floor / tiny player after a load, paperdoll at two-thirds height, Jiub knocked out on load: `scriptedItemStacks` claimed `loaded` and `menuExit`, so the sneak add-on's scale reset (and other mods' load setup) never ran. Fixed; camera confirmed by two loads (no sneak add-on errors since).
- Jiub knocked out from the first frame after a load and never up: mwcompanions collapsed him on any magic hit under half health (fixed: lethal hits only). mwsuite.log: "collapsed instead of dying" / "got up".
- mwcompanions "Show what companions wear in their inventory" (off by default; turn on in the MCM): equipped frame on
  Jiub's worn items in Companion Share, armor rating from his skill in the tooltip. Not seen yet (switch on): mwsuite.log "share: owner ..." says whether he was found and what the tile frame was.

## Diagnosing
- Trainer Log: Jimbob (`jimbob 11`, The undergod cult v1.1.esp, autocalc Agent) trains through the vanilla menu but
  shows no "Training - <skill>" topics. Suspect: Sorry We're Closed.ESP's Agent-class night refusals (Random100) make
  the refusal check hide his topics. `mwsuite.log` now names the refusal; talk to him once and read it.
- "fried" -> "friend" (AFFresh `AF_NotSoGreatEscape`): the fix is in the journal entry, not his dialogue.
- Pelagiad "cell may be corrupt" on load: suspect references moved between Pelagiad cells (Dallara Pelagiad PFP);
  test a load with that plugin off.

## Not started
- Jiub stuck at stage 1.
- OAAB tomb: "small explosive" vs the blocked scripted door; flaming arrows did nothing.
- "Human Flesh" not stacking: likely QCVL's separate IDs (`ingred_humM01/02Fornicius_Elayne_U`), which never stack
  with the vanilla one.
