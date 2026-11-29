"""mwpluginpatches: Immersive Travel follows Sorry We're Closed hours
(patches/immersiveTravelHours.lua).

Immersive Travel (rfuzzo) adds a Take me to... button on MenuDialog.
Sorry We're Closed (Povuh) refuses vanilla travel at night through
Service Refusal dialogue, but that button stays available. This
intercept hooks the button without editing either mod's files, and
uses Sorry We're Closed's own Service Refusal infos (hours,
exceptions, Night Travel) rather than hardcoded times.
"""
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUAJIT = os.environ.get("MWMANAGER_LUAJIT", os.path.join(ROOT, "tools", "luajit", "luajit.exe"))
MOD = os.path.join(ROOT, "lua tools", "MWSE", "mods", "mwsuite", "mwpluginpatches").replace("\\", "/")
SUITE = os.path.join(ROOT, "lua tools", "MWSE", "mods", "mwsuite").replace("\\", "/")
pytestmark = pytest.mark.skipif(not os.path.isfile(LUAJIT), reason="LuaJIT not available")

BOOT = r"""
local handlers, logs, boxes, mods, files = {}, {}, {}, {}, {}
event = {
  register = function(name, fn, opts)
    local n = tostring(name)
    handlers[n] = handlers[n] or {}
    for _, row in ipairs(handlers[n]) do if row.fn == fn then return end end
    handlers[n][#handlers[n] + 1] = { fn = fn, opts = opts }
  end,
}
function fire(name, e)
  e = e or {}
  for _, row in ipairs(handlers[tostring(name)] or {}) do row.fn(e) end
  return e
end
mwse = { log = function(fmt, ...) logs[#logs + 1] = string.format(fmt, ...) end, loadConfig = function() return nil end }
lfs = { fileexists = function(p) return files[p] == true end }

local closedNight = {
  id = "swc-night",
  sourceMod = "Sorry We're Closed.ESP",
  text = "I'm sorry. At this hour I really should be packing up.",
  lastContext = nil,
  filter = function(self, actor, reference, source, dialogue)
    self.lastContext = source
    self.lastActor = actor
    return self.passes == true
  end,
}
closedNight.passes = true

local closedAddon = {
  id = "swc-td",
  sourceMod = "Sorry We're Closed - Tamriel_Data.ESP",
  text = "The river-strider is tied up for the night.",
  filter = function(self, actor, reference, source, dialogue)
    return self.passes == true
  end,
}
closedAddon.passes = false

local vanillaRefusal = {
  id = "vanilla-crime",
  sourceMod = "Morrowind.esm",
  text = "I will not deal with criminals.",
  filter = function(self)
    return self.passes == true
  end,
}
vanillaRefusal.passes = true

local dialogue = { info = { vanillaRefusal, closedNight, closedAddon } }

tes3 = {
  event = setmetatable({}, { __index = function(_, k) return k end }),
  dialogueFilterContext = { serviceTravel = 14 },
  dialogueType = { service = 3 },
  dialoguePage = { service = { serviceRefusal = 7 } },
  isModActive = function(name) return mods[name] == true end,
  findDialogue = function(p)
    if p and p.topic == "Service Refusal" then return dialogue end
  end,
  messageBox = function(text) boxes[#boxes + 1] = text end,
  isInitialized = function() return false end,
  findGlobal = function() return nil end,
  getObject = function() return nil end,
  getScript = function() return nil end,
}

package.path = [[SUITE/?.lua;]] .. package.path

local function check(ok, what) if not ok then error(what, 2) end end

files["Data Files/MWSE/mods/rfuzzo/ImmersiveTravel/main.lua"] = true
mods["Sorry We're Closed.ESP"] = true

package.loaded["mwpluginpatches.config"] = nil
package.loaded["mwpluginpatches.patches.immersiveTravelHours"] = nil
local cfg = require("mwpluginpatches.config")
check(cfg.isImmersiveTravelInstalled() == true, "Immersive Travel detected")
check(cfg.isSorryWereClosedActive() == true, "Sorry We're Closed detected")
check(cfg.immersiveTravelHoursEnabled == true, "hours default on when both are present")
cfg.enabled = true

local patch = require("mwpluginpatches.patches.immersiveTravelHours")
check(patch.BUTTON_ID == "rf_id_travel_button", "hooks IT's Take me to... button")
check(patch.pluginNameMatches("Sorry We're Closed.ESP") == true, "main ESP name")
check(patch.pluginNameMatches("Sorry We're Closed - Tamriel_Data.ESP") == true, "Tamriel Data add-on name")
check(patch.pluginNameMatches("Morrowind.esm") == false, "vanilla plugin is not hours")
check(patch.serviceTravelContext() == 14, "uses serviceTravel filter context")

check(patch.init() == true, "init with both mods")
local rows = handlers["uiActivated"] or {}
check(#rows == 1, "one MenuDialog hook")
check(rows[1].opts and rows[1].opts.filter == "MenuDialog", "filtered to MenuDialog")
check(rows[1].opts.priority == -100, "runs after Immersive Travel's button is created")

local hooked, hookFlag, clicks = 0, false, {}
local npc = { id = "teldryn", class = { id = "Caravaner" } }
local mobile = { reference = { baseObject = npc, object = npc }, object = npc, actorType = 1 }
local button = {
  getPropertyBool = function(_, key) return hookFlag and key == patch.HOOK_PROPERTY end,
  setPropertyBool = function(_, key, value)
    if key == patch.HOOK_PROPERTY then hookFlag = value and true or false end
  end,
  registerBefore = function(_, ev, fn)
    check(ev == "mouseClick", "hooks mouseClick")
    clicks[#clicks + 1] = fn
    hooked = hooked + 1
  end,
}
local menu = {
  findChild = function(_, id)
    if id == "rf_id_travel_button" then return button end
  end,
  getPropertyObject = function(_, key)
    if key == "PartHyperText_actor" then return mobile end
  end,
}

fire("uiActivated", { element = menu })
check(hooked == 1 and hookFlag == true, "button hooked once")
fire("uiActivated", { element = menu })
check(hooked == 1, "the same button is not hooked twice")

closedNight.passes = true
vanillaRefusal.passes = true
local blocked = clicks[1]()
check(blocked == false, "click is swallowed when hours would refuse")
check(#boxes == 1 and boxes[1] == closedNight.text, "shows Sorry We're Closed refusal text")
check(closedNight.lastContext == 14, "filter used the travel service context")
check(closedNight.lastActor == npc, "filter used the speaking NPC")

boxes = {}
closedNight.passes = false
closedAddon.passes = false
local daytime = clicks[1]()
check(daytime == nil, "click is left alone when hours would allow service")
check(#boxes == 0, "no refusal box during open hours")

boxes = {}
closedNight.passes = false
closedAddon.passes = true
local addonBlocked = clicks[1]()
check(addonBlocked == false and #boxes == 1 and boxes[1] == closedAddon.text, "Tamriel Data add-on refusal is honoured")

cfg.immersiveTravelHoursEnabled = false
boxes = {}
closedNight.passes = true
closedAddon.passes = false
local toggled = clicks[1]()
check(toggled == nil and #boxes == 0, "toggle off leaves the travel menu alone")
cfg.immersiveTravelHoursEnabled = true

mods["Sorry We're Closed.ESP"] = false
files["Data Files/Sorry We're Closed.ESP"] = false
files["Data Files/Sorry We're Closed.esp"] = false
check(cfg.isSorryWereClosedActive() == false, "inactive when the ESP is off")
boxes = {}
local missing = clicks[1]()
check(missing == nil and #boxes == 0, "no intercept without Sorry We're Closed")
mods["Sorry We're Closed.ESP"] = true

local src = assert(io.open([[MOD/patches/immersiveTravelHours.lua]], "r")):read("*a")
check(not src:find("GameHour", 1, true), "does not hardcode GameHour")
check(src:find(":filter(", 1, true), "uses the engine dialogue filter")
check(src:find("rf_id_travel_button", 1, true), "targets IT's button id")

print("ok")
"""


def test_immersive_travel_hours(tmp_path):
    script = BOOT.replace("SUITE", SUITE).replace("MOD", MOD)
    out = subprocess.run([LUAJIT, "-"], input=script, capture_output=True, text=True, cwd=str(tmp_path), timeout=60)
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), out.stdout + out.stderr


def test_wired_into_main_mcm_and_metadata():
    def read(*parts):
        with open(os.path.join(*parts), encoding="utf-8") as f:
            return f.read()
    main = read(MOD, "main.lua")
    before, after = main.split("local function onInitialized", 1)
    assert 'require("mwpluginpatches.patches.immersiveTravelHours")' in before
    assert "immersiveTravelHours.init" in after
    early_loop = before.split("for _, patch in ipairs", 1)[1]
    assert "immersiveTravelHours" not in early_loop
    assert "immersiveTravelAutosave" in early_loop
    assert 'id = "immersiveTravelHoursEnabled"' in read(MOD, "mcm.lua")
    assert "isSorryWereClosedActive" in read(MOD, "config.lua")
    assert "Take me to" in read(MOD, "mcm.lua")
    assert "Sorry We're Closed" in read(MOD, "mcm.lua")
    meta = read(ROOT, "lua tools", "mwpluginpatches-metadata.toml")
    assert "Sorry We're Closed" in meta
    assert "Take me to" in meta
    assert "immersiveTravelHours" in read(ROOT, "docs", "MORE_INFO.md")


def test_files_are_utf8_lf_without_bom():
    for rel in ("patches/immersiveTravelHours.lua", "config.lua", "main.lua", "mcm.lua"):
        with open(os.path.join(MOD, rel), "rb") as f:
            data = f.read()
        assert not data.startswith(b"\xef\xbb\xbf") and b"\r\n" not in data, rel
        data.decode("utf-8")
    for rel in (os.path.join(ROOT, "lua tools", "mwpluginpatches-metadata.toml"),
                os.path.join(ROOT, "docs", "MORE_INFO.md"),
                os.path.join(ROOT, "tests", "test_immersive_travel_hours.py")):
        with open(rel, "rb") as f:
            data = f.read()
        assert not data.startswith(b"\xef\xbb\xbf") and b"\r\n" not in data, rel


def test_luajit_loadfile_patch():
    path = os.path.join(MOD, "patches", "immersiveTravelHours.lua")
    out = subprocess.run([LUAJIT, "-e", "assert(loadfile([[%s]]))" % path.replace("\\", "/")],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stdout + out.stderr