"""mwpluginpatches: Glow in the Dahrk window-light intercept (patches/gitdWindowLights.lua).

Glow in the Dahrk can attach a new interior window light on each visit if the Light
attachment is gone but the scene node is kept. This intercept does not edit GITD:
it rebinds an existing niLight under AttachLight, detaches extras, and removes the
light with the attachment when the reference is deactivated or the cell is left.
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
  registered = handlers,
}
function fire(name, e)
  local list = handlers[tostring(name)] or {}
  table.sort(list, function(a, b) return a.priority > b.priority end)
  for _, h in ipairs(list) do h.fn(e) end
end
mwse = { log = function(fmt, ...) logs[#logs + 1] = string.format(fmt, ...) end,
         loadConfig = function() return nil end }
function logged(text) for _, l in ipairs(logs) do if l:find(text, 1, true) then return true end end return false end
tes3 = {
  event = setmetatable({}, { __index = function(_, k) return k end }),
  niType = { NiLight = "NiLight", NiPointLight = "NiPointLight" },
  isModActive = function() return false end, isInitialized = function() return false end,
  findGlobal = function() return nil end, getScript = function() return nil end,
  getObject = function() return nil end, findDialogue = function() return nil end,
}
package.path = [[SUITE/?.lua;]] .. package.path
lfs = { fileexists = function(path)
  return path:gsub("\\", "/") == "Data Files/MWSE/mods/GlowInTheDahrk/interop.lua"
end }

local function makeLight(id)
  return {
    id = id,
    diffuse = { r = 1, g = 1, b = 1 },
    dimmer = 1,
    parentNode = nil,
    setRadius = function() end,
    isInstanceOfType = function(_, typ) return typ == "NiLight" or typ == "NiPointLight" end,
  }
end

local function makeRef(lightIds)
  local attach = { name = "AttachLight", children = {} }
  function attach:detachChild(child)
    for i, c in ipairs(self.children) do
      if c == child then
        table.remove(self.children, i)
        child.parentNode = nil
        return
      end
    end
  end
  local ref = {
    sceneNode = {
      children = { attach },
      getObjectByName = function(_, name)
        if name == "AttachLight" then return attach end
      end,
    },
    attachment = nil,
    light = nil,
    cell = "Tradehouse",
  }
  function ref:getAttachedDynamicLight()
    return self.attachment
  end
  function ref:getOrCreateAttachedDynamicLight(light)
    if self.attachment then return self.attachment end
    if light and light.parentNode == nil then
      light.parentNode = attach
      attach.children[#attach.children + 1] = light
    end
    self.attachment = { light = light }
    self.light = light
    return self.attachment
  end
  function ref:deleteDynamicLightAttachment(removeFromParent)
    local att = self.attachment
    if att and att.light and removeFromParent then
      local parent = att.light.parentNode
      if parent and type(parent.detachChild) == "function" then
        parent:detachChild(att.light)
      end
    end
    self.attachment = nil
    self.light = nil
  end
  for _, id in ipairs(lightIds or {}) do
    local light = makeLight(id)
    light.parentNode = attach
    attach.children[#attach.children + 1] = light
  end
  return ref, attach
end

local gitd = {
  trackedReferences = {},
  checkSupport = function(ref) return gitd.trackedReferences[ref] and gitd.trackedReferences[ref] ~= false end,
  resetConfigurableState = function(ref)
    -- GITD always passes a fresh unparented clone, as in interop.lua / main.lua
    local clone = makeLight("gitd-clone")
    ref:getOrCreateAttachedDynamicLight(clone)
  end,
}
package.preload["GlowInTheDahrk.interop"] = function() return gitd end

package.loaded["mwpluginpatches.config"] = nil
package.loaded["mwpluginpatches.patches.gitdWindowLights"] = nil
local cfg = require("mwpluginpatches.config")
cfg.enabled = true
cfg.gitdWindowLightsEnabled = true
assert(cfg.isGlowInTheDahrkInstalled() == true, "GITD should be detected")
assert(cfg.gitdWindowLightsEnabled == true, "default on when installed")

local patch = require("mwpluginpatches.patches.gitdWindowLights")
assert(patch.init() == true, "init")
assert(logged("Glow in the Dahrk: interior window lights"), "init log")
assert(gitd.resetConfigurableState == patch.wrappedReset, "interop table wrapped")

-- 1. leftover light, no attachment: rebind, GITD must not attach a second light
local ref1, att1 = makeRef({ "old" })
gitd.trackedReferences[ref1] = { supportsLight = true }
gitd.resetConfigurableState(ref1)
assert(#att1.children == 1, "still one light after reset")
assert(att1.children[1].id == "old", "reused the existing light, not a new clone")
assert(ref1.attachment and ref1.attachment.light == att1.children[1], "attachment rebound")

-- 2. two leftover lights: keep one, detach the extra, do not add a third
local ref2, att2 = makeRef({ "keep", "extra" })
gitd.trackedReferences[ref2] = { supportsLight = true }
patch.prepareLight(ref2)
assert(#att2.children == 1, "extras detached")
assert(att2.children[1].id == "keep", "first light kept")
assert(ref2.attachment and ref2.attachment.light.id == "keep", "kept light rebound")

-- 3. no lights yet: do not create one (GITD still may)
local ref3, att3 = makeRef({})
gitd.trackedReferences[ref3] = { supportsLight = true }
patch.prepareLight(ref3)
assert(#att3.children == 0 and ref3.attachment == nil, "no light invented")
gitd.resetConfigurableState(ref3)
assert(#att3.children == 1 and att3.children[1].id == "gitd-clone", "GITD may still add the first light")

-- 4. deactivate cleans attachment and leftover children
local ref4, att4 = makeRef({ "a", "b" })
gitd.trackedReferences[ref4] = { supportsLight = true }
ref4.attachment = { light = att4.children[1] }
ref4.light = att4.children[1]
fire("referenceDeactivated", { reference = ref4 })
assert(ref4.attachment == nil and #att4.children == 0, "deactivate removed lights")

-- 5. cell change cleans a window left behind
local ref5, att5 = makeRef({ "left" })
gitd.trackedReferences[ref5] = { supportsLight = true }
ref5.cell = "Old Cell"
ref5.attachment = { light = att5.children[1] }
ref5.light = att5.children[1]
fire("cellChanged", { cell = "New Cell" })
assert(ref5.attachment == nil and #att5.children == 0, "left-behind window cleaned")

-- 6. simulate pre-pass rebinds before a GITD-style attach
local ref6, att6 = makeRef({ "session" })
gitd.trackedReferences[ref6] = { supportsLight = true }
fire("simulate", { menuMode = false })
assert(ref6.attachment and ref6.attachment.light.id == "session", "simulate rebound")
assert(#att6.children == 1, "simulate did not add a light")

-- 7. toggle off does not start, and missing GITD defaults off
package.loaded["mwpluginpatches.config"] = nil
package.loaded["mwpluginpatches.patches.gitdWindowLights"] = nil
lfs.fileexists = function() return false end
local off = require("mwpluginpatches.config")
assert(off.isGlowInTheDahrkInstalled() == false and off.gitdWindowLightsEnabled == false, "default off when missing")

print("ok")
""".replace("SUITE", SUITE)


def test_gitd_window_lights_dedupe(tmp_path):
    out = subprocess.run([LUAJIT, "-"], input=BOOT, capture_output=True, text=True, cwd=str(tmp_path), timeout=60)
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), out.stdout + out.stderr


def test_wired_into_main_mcm_and_metadata():
    def read(*parts):
        with open(os.path.join(*parts), encoding="utf-8") as f:
            return f.read()
    main = read(MOD, "main.lua")
    assert 'require("mwpluginpatches.patches.gitdWindowLights")' in main
    assert "gitdWindowLights" in main
    assert 'id = "gitdWindowLightsEnabled"' in read(MOD, "mcm.lua")
    assert "isGlowInTheDahrkInstalled" in read(MOD, "config.lua")
    meta = read(ROOT, "lua tools", "mwpluginpatches-metadata.toml")
    assert "Glow in the Dahrk interior window lights" in meta
    assert "gitdWindowLights" in read(ROOT, "docs", "MORE_INFO.md")


def test_files_are_utf8_lf_without_bom():
    for rel in ("patches/gitdWindowLights.lua", "config.lua", "main.lua", "mcm.lua"):
        with open(os.path.join(MOD, rel), "rb") as f:
            data = f.read()
        assert not data.startswith(b"\xef\xbb\xbf") and b"\r\n" not in data, rel
        data.decode("utf-8")
    for rel in (os.path.join(ROOT, "lua tools", "mwpluginpatches-metadata.toml"),
                os.path.join(ROOT, "docs", "MORE_INFO.md")):
        with open(rel, "rb") as f:
            data = f.read()
        assert not data.startswith(b"\xef\xbb\xbf") and b"\r\n" not in data, rel


def test_luajit_loadfile_patch():
    path = os.path.join(MOD, "patches", "gitdWindowLights.lua")
    out = subprocess.run([LUAJIT, "-e", "assert(loadfile([[%s]]))" % path.replace("\\", "/")],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stdout + out.stderr
