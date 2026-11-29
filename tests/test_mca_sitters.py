"""mwpluginpatches: Morrowind Comes Alive bar sitters (patches/mcaSitters.lua).

1. Facing: Small QoL Improvements turns any clicked NPC toward the player in a
   default-priority activate handler. For MCA sitters (script MCA_sitters) and
   NPCs held in place by their own animation (Wander distance 0), the facing is
   saved at priority 10000 and put back at -10000, and once more on menuExit.
2. Seat height: MCA places eaters (AM\\AM_Eater.nif) at floor height for the
   original Animated Morrowind eater pose (Idle2-Idle4, pelvis about 53 units up).
   Danae's Edits / Repopulated Morrowind ship a seat-rooted xAM_Eater.kf with only
   Idle and Idle2. When that one is deployed, an MCA eater is lifted onto the top
   of the nearest stool or bench within 16 units, once, and its Wander idles are
   set to Idle2 only. With MCA's own eater (Idle3/Idle4 present) nothing changes.
Nothing runs per frame.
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
local logs, handlers = {}, {}
event = {
  register = function(name, fn, options)
    local n = tostring(name)
    handlers[n] = handlers[n] or {}
    handlers[n][#handlers[n] + 1] = { fn = fn, priority = type(options) == "table" and options.priority or 0 }
  end,
}
function fire(name, e)
  local list = handlers[tostring(name)] or {}
  table.sort(list, function(a, b) return a.priority > b.priority end)
  for _, h in ipairs(list) do h.fn(e) end
end
mwse = { log = function(fmt, ...) logs[#logs + 1] = string.format(fmt, ...) end,
         loadConfig = function() return nil end, saveConfig = function() end }
function logged(text) for _, l in ipairs(logs) do if l:find(text, 1, true) then return true end end return false end
local wanders = {}
tes3 = {
  event = setmetatable({}, { __index = function(_, k) return k end }),
  objectType = { npc = "NPC", creature = "CREA", static = "STAT", activator = "ACTI" },
  aiPackage = { wander = 0, travel = 1 },
  animationGroup = { idle = 0, idle2 = 1, idle3 = 2, idle4 = 3 },
  activeMods = { ["MCA.esm"] = true },
  isModActive = function(name) return tes3.activeMods[name] == true end,
  isInitialized = function() return false end,
  findGlobal = function() return nil end, getScript = function() return nil end,
  getObject = function() return nil end, findDialogue = function() return nil end,
  getActiveCells = function() return tes3._cells or {} end,
  setAIWander = function(p) wanders[#wanders + 1] = p end,
}
tes3vector3 = { new = function(x, y, z) return { x = x, y = y, z = z } end }
timer = { delayOneFrame = function(fn) fn() end,
          start = function(p) p.callback() end }
lfs = { fileexists = function() return false end }
package.path = [[SUITE/?.lua;]] .. package.path

local sitterScript = { id = "MCA_sitters" }
local function npc(id, opts)
  opts = opts or {}
  local base = { id = id, objectType = tes3.objectType.npc, mesh = opts.mesh or "", script = opts.script }
  local pkg = opts.pkg
  local ref = {
    id = id, object = base, baseObject = base, facing = opts.facing or 1.0,
    position = { x = opts.x or 0, y = opts.y or 0, z = opts.z or 0 }, cell = opts.cell,
    mobile = { isDead = false, aiPlanner = { getActivePackage = function() return pkg end } },
    animationData = opts.layers and { animGroupLayerIndices = opts.layers } or nil,
  }
  return ref
end
local function stat(id, x, y, z, top)
  return { id = id, object = { id = id, boundingBox = { max = { z = top } } }, position = { x = x, y = y, z = z }, scale = 1 }
end
local function cell(refs)
  return { iterateReferences = function(_, filter)
    local i = 0
    return function()
      while true do
        i = i + 1
        local r = refs[i]
        if not r then return nil end
        local t = r.object.objectType or tes3.objectType.static
        local ok = false
        if type(filter) == "table" then
          for _, f in ipairs(filter) do if f == t then ok = true end end
        else ok = (filter == t) end
        if ok then return r end
      end
    end
  end }
end

package.loaded["mwpluginpatches.config"] = nil
package.loaded["mwpluginpatches.patches.mcaSitters"] = nil
local cfg = require("mwpluginpatches.config")
cfg.enabled = true
assert(cfg.isMcaActive() == true, "MCA detected")
assert(cfg.mcaSitterFacingEnabled == true and cfg.mcaSitterSeatEnabled == true, "both default on with MCA")

local patch = require("mwpluginpatches.patches.mcaSitters")
assert(patch.init() == true, "init")
assert(logged("Morrowind Comes Alive sitters"), "init log")
assert(handlers.simulate == nil and handlers.enterFrame == nil, "nothing per frame")
local pr = {}
for _, h in ipairs(handlers.activate) do pr[#pr + 1] = h.priority end
table.sort(pr)
assert(pr[1] == -10000 and pr[2] == 10000, "activate save/restore at +10000 / -10000")

-- Small QoL Improvements' faceMe, default priority
tes3.player = { facing = 0.25 }
tes3.mobilePlayer = { isSneaking = false }
event.register("activate", function(e)
  if e.activator ~= tes3.player then return end
  if e.target and e.target.mobile and not e.target.mobile.isDead then
    e.target.facing = tes3.player.facing - math.pi
  end
end)

local wander0 = { type = tes3.aiPackage.wander, distance = 0, duration = 5 }
local wander512 = { type = tes3.aiPackage.wander, distance = 512, duration = 5 }

-- 1. MCA sitter keeps its facing
local sitter = npc("_mca_sitbar_dunmer_m1", { mesh = "MCA\\MCA_AM_SitBar.nif", script = sitterScript, pkg = wander0, facing = 1.57 })
fire("activate", { activator = tes3.player, target = sitter })
assert(sitter.facing == 1.57, "MCA sitter facing restored: " .. tostring(sitter.facing))
assert(logged("put a seated NPC's facing back"), "restore logged")

-- 2. other posed NPC (own animation, wander 0) keeps facing; walker, vanilla NPC still turn
local reader = npc("am_reader01", { mesh = "AM\\AM_Reader2.nif", pkg = wander0, facing = 2.0 })
fire("activate", { activator = tes3.player, target = reader })
assert(reader.facing == 2.0, "posed NPC facing restored")
local walker = npc("am_walker", { mesh = "AM\\AM_Walk.nif", pkg = wander512, facing = 2.0 })
fire("activate", { activator = tes3.player, target = walker })
assert(walker.facing ~= 2.0, "walker with wander distance still turns")
local vanilla = npc("fargoth", { mesh = "", pkg = wander0, facing = 2.0 })
fire("activate", { activator = tes3.player, target = vanilla })
assert(vanilla.facing ~= 2.0, "vanilla NPC still turns")
local crea = { id = "rat", object = { objectType = tes3.objectType.creature, mesh = "r\\rat.nif" }, facing = 2.0,
               position = { x = 0, y = 0, z = 0 }, mobile = { isDead = false } }
fire("activate", { activator = tes3.player, target = crea })
assert(crea.facing ~= 2.0, "creatures not covered")

-- 3. a turn during the menu is undone when the menu closes; only the last clicked NPC is tracked
local talker = npc("am_eater_talk", { mesh = "AM\\AM_Eater.nif", pkg = wander0, facing = 0.5 })
fire("activate", { activator = tes3.player, target = talker })
talker.facing = 3.0   -- engine dialogue turn
sitter.facing = 0.9   -- unrelated later change to an earlier click
fire("menuExit", {})
assert(talker.facing == 0.5, "menuExit restored the speaker")
assert(sitter.facing == 0.9, "earlier click not touched")

-- 4. seat-rooted (Danae's) eater: lifted onto the nearest seat top, idles set to Idle2 only
local danaeLayers = { 0, 2, 0, 0 }      -- idle(0) base, idle2 custom, idle3/idle4 base
local stool = stat("furn_de_p_stool_01_mca", 5, 0, 15, 30)   -- top at z 45
local farStool = stat("furn_de_p_stool_02_mca", 20, 0, 15, 30)
local tbl = stat("furn_de_p_table_01", 2, 0, 0, 60)
local tavern = cell({ farStool, tbl, stool })
local eater = npc("_mca_sitbar_dunmer_m2", { mesh = "AM\\AM_Eater.nif", script = sitterScript, pkg = wander0,
                  z = 0, cell = tavern, layers = danaeLayers })
tavern.refs = { eater }
fire("mobileActivated", { reference = eater })
assert(eater.position.z == 45, "eater lifted to seat top: " .. tostring(eater.position.z))
assert(#wanders == 1 and wanders[1].reference == eater and wanders[1].idles[1] == 100 and wanders[1].idles[3] == 0
  and wanders[1].range == 0, "idles set to Idle2 only")
assert(logged("seat-rooted version"), "seat log")
assert(patch.fixSeat(eater) == "done", "once per actor")

-- 5. reloaded eater already on its seat is not raised again
local eater2 = npc("_mca_sitbar_dunmer_m3", { mesh = "AM\\AM_Eater.nif", script = sitterScript, pkg = wander0,
                   z = 45, cell = tavern, layers = danaeLayers })
assert(patch.fixSeat(eater2) == "already seated", "idempotent")

-- 6. MCA's own eater deployed (Idle3/Idle4 custom): nothing changes
local mcaEater = npc("_mca_sitbar_imperial_m2", { mesh = "AM\\AM_Eater.nif", script = sitterScript, pkg = wander0,
                     z = 0, cell = tavern, layers = { 2, 2, 2, 2 } })
local before = #wanders
assert(patch.fixSeat(mcaEater) == "MCA eater animation", "MCA's eater left alone")
assert(mcaEater.position.z == 0 and #wanders == before, "no move, no AI change")

-- 7. drinkers, non-MCA eaters and eaters with no seat nearby are left alone
assert(patch.fixSeat(sitter) == "not an MCA eater", "drinker untouched")
local danaeOwn = npc("am_eaternight07", { mesh = "AM\\AM_Eater.nif", pkg = wander0, cell = tavern, layers = danaeLayers })
assert(patch.fixSeat(danaeOwn) == "not an MCA eater", "Danae's own eaters untouched")
local lonely = npc("_mca_sitbar_nord_m2", { mesh = "AM\\AM_Eater.nif", script = sitterScript, pkg = wander0,
                   z = 0, x = 500, cell = tavern, layers = danaeLayers })
assert(patch.fixSeat(lonely) == "no seat" and lonely.position.z == 0, "no seat within radius")

-- 8. missing animation data / nil pieces do not error
local bare = npc("_mca_sitbar_orc_m2", { mesh = "AM\\AM_Eater.nif", script = sitterScript, pkg = wander0 })
bare.cell = nil
assert(patch.fixSeat(bare) == "no animation data", "no animation data handled")
assert(patch.fixSeat(nil) == "invalid", "nil ref")
fire("activate", { activator = tes3.player, target = nil })
patch.onActivateSave(nil)
patch.onActivateRestore(nil)
patch.onMobileActivated(nil)
fire("mobileActivated", {})

-- 9. loaded walks active cells once
local eater3 = npc("_mca_sitbar_breton_f2", { mesh = "AM\\AM_Eater.nif", script = sitterScript, pkg = wander0,
                   z = 0, cell = tavern, layers = danaeLayers })
tes3._cells = { cell({ eater3 }) }
fire("loaded", {})
assert(eater3.position.z == 45, "loaded handler lifted an eater already in the cell")

-- 10. toggles off
cfg.mcaSitterFacingEnabled = false
local s2 = npc("_mca_sitbar_x", { mesh = "MCA\\MCA_AM_SitBar.nif", script = sitterScript, pkg = wander0, facing = 1.0 })
fire("activate", { activator = tes3.player, target = s2 })
assert(s2.facing ~= 1.0, "facing toggle off: Small QoL turn stays")
cfg.mcaSitterSeatEnabled = false
assert(patch.fixSeat(eater3) == "off", "seat toggle off")

-- 11. MCA not active: defaults off and init does nothing
package.loaded["mwpluginpatches.config"] = nil
package.loaded["mwpluginpatches.patches.mcaSitters"] = nil
tes3.activeMods = {}
local off = require("mwpluginpatches.config")
assert(off.isMcaActive() == false and off.mcaSitterFacingEnabled == false and off.mcaSitterSeatEnabled == false,
  "default off without MCA")
assert(require("mwpluginpatches.patches.mcaSitters").init() == false, "init gated on MCA")

print("ok")
""".replace("SUITE", SUITE)


def test_mca_sitters_behaviour(tmp_path):
    out = subprocess.run([LUAJIT, "-"], input=BOOT, capture_output=True, text=True, cwd=str(tmp_path), timeout=60)
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), out.stdout + out.stderr


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


def test_wired_into_main_mcm_config_and_metadata():
    main = read(MOD, "main.lua")
    assert 'require("mwpluginpatches.patches.mcaSitters")' in main
    assert "pcall(mcaSitters.init)" in main and "config.isMcaActive()" in main
    mcm = read(MOD, "mcm.lua")
    assert 'id = "mcaSitterFacingEnabled"' in mcm and 'id = "mcaSitterSeatEnabled"' in mcm
    cfg = read(MOD, "config.lua")
    assert "mcaSitterFacingEnabled = config.isMcaActive()" in cfg
    assert "mcaSitterSeatEnabled = config.isMcaActive()" in cfg
    assert "Morrowind Comes Alive bar sitters" in read(ROOT, "lua tools", "mwpluginpatches-metadata.toml")
    assert "`mcaSitters`" in read(ROOT, "docs", "MORE_INFO.md")


def test_patch_is_event_driven_and_edits_no_third_party_file():
    src = read(MOD, "patches", "mcaSitters.lua")
    for frame_event in ("simulate", "enterFrame", "tes3.event.simulate"):
        assert "event.register(tes3.event.%s" % frame_event not in src
    assert "priority = this.PRIORITY_SAVE" in src and "priority = this.PRIORITY_RESTORE" in src
    assert "e.block =" not in src and "e.claim =" not in src, "activation is never blocked"
    assert "io.open" not in src and "os.remove" not in src and "os.rename" not in src


def test_files_are_utf8_lf_without_bom():
    for rel in ("patches/mcaSitters.lua", "config.lua", "main.lua", "mcm.lua"):
        with open(os.path.join(MOD, rel), "rb") as f:
            data = f.read()
        assert not data.startswith(b"\xef\xbb\xbf") and b"\r\n" not in data, rel
        data.decode("utf-8")
    for rel in (os.path.join(ROOT, "lua tools", "mwpluginpatches-metadata.toml"),
                os.path.join(ROOT, "docs", "MORE_INFO.md"),
                os.path.abspath(__file__)):
        with open(rel, "rb") as f:
            data = f.read()
        assert not data.startswith(b"\xef\xbb\xbf") and b"\r\n" not in data, rel


def test_luajit_loadfile_patch():
    path = os.path.join(MOD, "patches", "mcaSitters.lua")
    out = subprocess.run([LUAJIT, "-e", "assert(loadfile([[%s]]))" % path.replace("\\", "/")],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stdout + out.stderr
