"""mwexitguard Save Before Exiting: every Exit Guard exit saves to exitsave first when the switch is on; a save that
doesn't go through (a save handler held or blocked it) asks before exiting instead of quitting unsaved."""
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUAJIT = os.environ.get("MWMANAGER_LUAJIT", os.path.join(ROOT, "tools", "luajit", "luajit.exe"))
GUARD = os.path.join(ROOT, "lua tools", "MWSE", "mods", "mwsuite", "mwexitguard").replace("\\", "/")
needs_luajit = pytest.mark.skipif(not os.path.isfile(LUAJIT), reason="LuaJIT not available")

BOOT = r"""
calls, handlers, boxes = {}, {}, {}
saveResult, mainMenu, dead = true, false, false
local function rec(s) calls[#calls + 1] = s end
package.loaded["suitelog"] = { info = function() end }
package.loaded["mwexitguard.config"] = @@CONFIG@@
package.loaded["mwexitguard.exit"] = { now = function(reason) rec("exit:" .. reason) end }
package.loaded["mwexitguard.newgame"] = { init = function() end }
event = { register = function(name, fn) handlers[name] = fn end }
mwse = { log = function() end }
tes3ui = { registerID = function(s) return s end }
tes3 = {
  scanCode = { f4 = 62 }, gmst = {},
  findGMST = function() return nil end,
  onMainMenu = function() return mainMenu end,
  messageBox = function(t) boxes[#boxes + 1] = t end,
  saveGame = function(p) rec("save:" .. p.file .. ":" .. p.name) return saveResult end,
}
tes3.player = {}
tes3.mobilePlayer = setmetatable({}, { __index = function(_, k) if k == "isDead" then return dead end end })
assert(loadfile([[@@GUARD@@/main.lua]]))()
handlers.initialized()
function altF4() return handlers.keyDown({ keyCode = 62, isAltDown = true }) end
function seq() return table.concat(calls, ",") end
"""


def run(script, config="{ enabled = true, enableAltF4 = true, skipConfirmation = true, exitSave = true }"):
    script = BOOT.replace("@@CONFIG@@", config).replace("@@GUARD@@", GUARD) + script
    out = subprocess.run([LUAJIT, "-"], input=script, capture_output=True, text=True, cwd=ROOT)
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), out.stdout + out.stderr


@needs_luajit
def test_saves_then_exits():
    run(r"""
altF4()
assert(seq() == "save:exitsave:Exit Save,exit:Exit Guard", seq())
print("ok")
""")


@needs_luajit
def test_a_save_that_did_not_go_through_asks_first():
    run(r"""
saveResult = false
altF4()
assert(seq() == "save:exitsave:Exit Save" and #boxes == 1, seq())
boxes[1].callback({ button = 1 })            -- Cancel: still running
assert(seq() == "save:exitsave:Exit Save", seq())
boxes[1].callback({ button = 0 })            -- Exit without saving
assert(calls[#calls]:find("^exit:"), seq())
print("ok")
""")


@needs_luajit
def test_no_save_from_the_main_menu_or_when_dead_or_switched_off():
    run(r"""
mainMenu = true altF4()
mainMenu, dead = false, true altF4()
assert(seq() == "exit:Exit Guard,exit:Exit Guard", seq())
print("ok")
""")
    run(r"""
altF4()
assert(seq() == "exit:Exit Guard", seq())
print("ok")
""", config="{ enabled = true, enableAltF4 = true, skipConfirmation = true }")
