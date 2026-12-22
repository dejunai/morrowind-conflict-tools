"""mwsuite audit M7-M10.

M7: lua tools no longer ships MWSE/config/mwguard.json; mwguard's defaults live in its loadConfig call.
M8: mwpluginpatches forgets, once, the saved "off" switches of detection-following patches left by the 0.100.3 MCM.
M9: mwteleportguard keeps the dialogue speaker in a safe handle and holds back only positional lines after a teleport.
M10: mwpluginpatches copies table defaults and compares tables by value, so a Musical Instruments change is saved.
"""
import json
import os
import re
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUAJIT = os.environ.get("MWMANAGER_LUAJIT", os.path.join(ROOT, "tools", "luajit", "luajit.exe"))
LUA_TOOLS = os.path.join(ROOT, "lua tools")
MODS = os.path.join(LUA_TOOLS, "MWSE", "mods", "mwsuite").replace("\\", "/")
pytestmark = pytest.mark.skipif(not os.path.isfile(LUAJIT), reason="LuaJIT not available")


def run_lua(script):
    r = subprocess.run([LUAJIT, "-"], input=script.replace("MODS/", MODS + "/"), capture_output=True, text=True,
                       cwd=ROOT)
    assert r.returncode == 0 and r.stdout.strip().endswith("ok"), r.stdout + r.stderr
    return r.stdout


# ---------------------------------------------------------------- M7
def test_m7_mwguard_json_is_not_shipped_and_defaults_are_in_lua():
    assert not os.path.exists(os.path.join(LUA_TOOLS, "MWSE", "config", "mwguard.json"))
    config_dir = os.path.join(LUA_TOOLS, "MWSE", "config")
    shipped = os.listdir(config_dir) if os.path.isdir(config_dir) else []
    assert "mwguard.json" not in shipped
    with open(os.path.join(MODS, "mwguard", "main.lua"), encoding="utf-8") as f:
        src = f.read()
    m = re.search(r"local defaults = \{(.*?)\n\}\n\s*local config = mwse\.loadConfig\(CONFIG_NAME, defaults\)", src, re.S)
    assert m, "mwguard loads its config with a defaults table"
    for key in ("enabled", "priorityLimit", "sampleEvery", "reportSeconds", "reportTop", "costMs",
                "logNoticeToMWSE", "exemptMods", "perFrameHints"):
        assert re.search(r"^\s+" + key + r"\s*=", m.group(1), re.M), key


# ---------------------------------------------------------------- M8 / M10
CONFIG_HARNESS = r"""
local handlers = {}
event = { register = function(name, fn, opts) handlers[name] = handlers[name] or {}; table.insert(handlers[name], fn) end }
tes3 = setmetatable({ event = setmetatable({}, { __index = function(_, k) return k end }), getObject = function() return nil end },
  { __index = function() return function() return false end end })
lfs = { fileexists = function(p) return INSTALLED[p] or false end }
package.preload["suitelog"] = function() return { info = function() end } end
local saved = nil
mwse = {
  loadConfig = function(name) if name == "mwpluginpatches" and SAVED then return json_copy(SAVED) end return nil end,
  saveConfig = function(name, t) if name == "mwpluginpatches" then saved = json_copy(t) end end,
}
function json_copy(t)
  local o = {}
  for k, v in pairs(t) do if type(v) == "table" then o[k] = json_copy(v) else o[k] = v end end
  return o
end
local function fire(name) for _, fn in ipairs(handlers[name] or {}) do fn() end end
"""


def lua_saved(saved):
    def conv(v):
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, (int, float)):
            return repr(v)
        if isinstance(v, str):
            return json.dumps(v)
        if isinstance(v, dict):
            return "{" + ", ".join("[%s] = %s" % (json.dumps(k), conv(x)) for k, x in v.items()) + "}"
        raise TypeError(v)
    return "nil" if saved is None else conv(saved)


def run_config(saved, installed=(), body=""):
    files = {"Data Files/MWSE/mods/buyingGame/main.lua": True}
    inst = {f: True for f in files} if "buyingGame" in installed else {}
    script = ("INSTALLED = " + lua_saved(inst) + "\nSAVED = " + lua_saved(saved) + "\n" + CONFIG_HARNESS + r"""
local config = assert(loadfile("MODS/mwpluginpatches/config.lua"))()
""" + body + "\nprint('ok')\n")
    return run_lua(script)


def test_m8_upgrade_forgets_frozen_off_detection_switches():
    old_full = {"k%02d" % i: 1 for i in range(70)}  # the 0.100.3 MCM saved every setting
    old_full.update({"contrabandIconEnabled": False, "mcaEnabled": False, "enabled": False,
                     "ssqnGuessEnabled": False})
    run_config(old_full,
               installed=("buyingGame",), body=r"""
fire("initialized")
assert(config.contrabandIconEnabled == true, "Buying Game detected: contraband mark follows detection again")
assert(config.enabled == false, "the suite switch is not a detection switch")
assert(config.ssqnGuessEnabled == false, "a plain off default is kept")
assert(saved and saved.detectionDefaultsMigrated == true, "marker saved")
assert(saved.contrabandIconEnabled == nil, "forgotten off is not saved again")
assert(saved.enabled == false, "other saved values stay")
""")


def test_m8_sparse_saved_off_is_the_players_choice_and_stays():
    # since 0.100.4 only changed settings are saved: a lone "off" is an opt-out
    run_config({"personalEffectsEnabled": False, "contrabandIconEnabled": False}, installed=("buyingGame",), body=r"""
fire("initialized")
assert(config.contrabandIconEnabled == false, "an opt-out saved after 0.100.3 stays")
assert(config.personalEffectsEnabled == false)
assert(saved and saved.detectionDefaultsMigrated == true, "marker saved")
""")


def test_m8_saved_on_and_other_settings_survive_upgrade():
    run_config({"contrabandIconEnabled": True, "herbRespawnDays": 7, "mcaPartySize": 5}, body=r"""
fire("initialized")
assert(config.contrabandIconEnabled == true)
assert(config.herbRespawnDays == 7 and config.mcaPartySize == 5)
""")


def test_m8_after_migration_turning_a_detected_patch_off_is_kept():
    run_config({"detectionDefaultsMigrated": True, "contrabandIconEnabled": False}, installed=("buyingGame",),
               body=r"""
fire("initialized")
assert(config.contrabandIconEnabled == false, "an off chosen after the upgrade stays off")
config.save()
assert(saved.contrabandIconEnabled == false and saved.detectionDefaultsMigrated == true)
""")


def test_m8_fresh_install_gets_marker_and_dynamic_defaults():
    run_config(None, installed=("buyingGame",), body=r"""
fire("initialized")
assert(config.contrabandIconEnabled == true)
assert(config.detectionDefaultsMigrated == true)
config.save()
assert(saved.detectionDefaultsMigrated == true and saved.contrabandIconEnabled == nil, "defaults stay unsaved")
""")


def test_m10_instrument_list_change_in_place_is_saved():
    run_config(None, body=r"""
fire("initialized")
assert(config.musicalInstruments ~= nil)
config.musicalInstruments["misc_de_drum_01"] = false
config.musicalInstruments["my_custom_drum"] = true
config.save()
assert(saved.musicalInstruments, "changed instrument list is saved")
assert(saved.musicalInstruments["misc_de_drum_01"] == false and saved.musicalInstruments["my_custom_drum"] == true)
""")


def test_m10_unchanged_tables_are_not_saved():
    run_config(None, body=r"""
fire("initialized")
config.save()
assert(saved.musicalInstruments == nil, "unchanged instrument list stays a default")
assert(saved.readBooksOpenKey == nil, "unchanged key stays a default")
""")


def test_m10_key_binder_change_in_place_is_saved():
    run_config(None, body=r"""
fire("initialized")
config.readBooksOpenKey.keyCode = 29
config.save()
assert(saved.readBooksOpenKey and saved.readBooksOpenKey.keyCode == 29)
""")


def test_m10_saved_instrument_list_loads_as_saved():
    run_config({"detectionDefaultsMigrated": True, "musicalInstruments": {"misc_de_drum_01": False}}, body=r"""
fire("initialized")
assert(config.musicalInstruments["misc_de_drum_01"] == false)
config.musicalInstruments["misc_de_drum_02"] = false
config.save()
assert(saved.musicalInstruments["misc_de_drum_02"] == false)
""")


# ---------------------------------------------------------------- M9
TG_SETUP = r"""
local handlers, ran, moved, refs = {}, {}, {}, {}
event = { register = function(name, fn) handlers[name] = fn end }
package.preload["suitelog"] = function() return { info = function() end } end
package.preload["mwteleportguard.config"] = function()
  return { enabled = true, fadeTransition = false, forceGoodbye = false, logToMWSE = false }
end
package.preload["mwteleportguard.missingDoors"] = function() return {} end
local speakerAlive = true
local speaker = { id = "guide" }
tes3 = {
  event = setmetatable({}, { __index = function(_, k) return k end }),
  player = { id = "player" },
  runLegacyScript = function(p) ran[#ran + 1] = p.command; refs[#refs + 1] = p.reference end,
  positionCell = function(p) moved[#moved + 1] = p.cell; speakerAlive = false end,
  getCell = function(p) local known = { Balmora = true }; return known[p.id] and { id = p.id } or nil end,
  makeSafeObjectHandle = function(o) return { valid = function() return speakerAlive end,
                                             getObject = function() return o end } end,
}
tes3ui = { findMenu = function() return {} end }
tes3vector3 = { new = function(x, y, z) return { x = x, y = y, z = z } end }
timer = { simulate = "simulate", frame = { delayOneFrame = function(fn) fn() end }, delayOneFrame = function(fn) fn() end }
assert(loadfile("MODS/mwteleportguard/main.lua"))()
handlers.initialized()
"""


def run_tg(body):
    return run_lua(TG_SETUP + body + "\nprint('ok')\n")


def test_m9_only_positional_lines_after_the_teleport_wait():
    run_tg(r"""
local e = { reference = speaker, command =
  'Player->PositionCell 1 2 3 0 "Balmora"\nPlaceAtPC "gold_001" 1 0 0\nJournal "q" 10\nAddItem "gold_001" 5\n' }
handlers.infoResponse(e)
assert(e.block == true)
assert(#ran == 1, "journal and item run now: " .. tostring(ran[1]))
assert(ran[1]:find('Journal "q" 10', 1, true) and ran[1]:find('AddItem "gold_001" 5', 1, true), ran[1])
assert(not ran[1]:find("PlaceAtPC", 1, true), ran[1])
handlers.menuExit()
assert(#moved == 1 and moved[1] == "Balmora")
assert(#ran == 2 and ran[2]:find("PlaceAtPC", 1, true) and not ran[2]:find("Journal", 1, true), tostring(ran[2]))
""")


def test_m9_non_positional_lines_survive_a_load_before_dialogue_closes():
    run_tg(r"""
local e = { reference = speaker, command =
  'Player->PositionCell 1 2 3 0 "Balmora"\nPlaceAtPC "gold_001" 1 0 0\nJournal "q" 10\n' }
handlers.infoResponse(e)
handlers.loaded()
handlers.menuExit()
assert(#moved == 0)
assert(#ran == 1 and ran[1]:find('Journal "q" 10', 1, true), "journal already ran")
""")


def test_m9_speaker_is_a_safe_handle_and_falls_back_to_the_player():
    run_tg(r"""
local e = { reference = speaker, command = 'Player->PositionCell 1 2 3 0 "Balmora"\nPlaceAtPC "gold_001" 1 0 0\n' }
handlers.infoResponse(e)
handlers.menuExit()
assert(#ran == 1 and ran[1]:find("PlaceAtPC", 1, true))
assert(refs[1] == tes3.player, "speaker's cell unloaded: the player runs the line, no stale reference")
""")


def test_m9_valid_speaker_still_runs_the_after_lines():
    run_tg(r"""
tes3.positionCell = function(p) moved[#moved + 1] = p.cell end
local e = { reference = speaker, command = 'Player->PositionCell 1 2 3 0 "Balmora"\nPlaceAtPC "gold_001" 1 0 0\n' }
handlers.infoResponse(e)
handlers.menuExit()
assert(#ran == 1 and refs[1] == speaker, "valid speaker kept")
""")
