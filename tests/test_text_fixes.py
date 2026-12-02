"""Dialogue typo fixes: applied through infoGetText, and only to the exact line each fix fingerprints."""
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUAJIT = os.environ.get("MWMANAGER_LUAJIT", os.path.join(ROOT, "tools", "luajit", "luajit.exe"))
MOD = os.path.join(ROOT, "lua tools", "MWSE", "mods", "mwsuite", "mwpluginpatches").replace("\\", "/")

SCRIPT = r"""
local handlers = {}
event = { register = function(n, f) handlers[n] = f end }
local T = assert(loadfile("MOD/patches/textFixes.lua"))()
T.init()
local LINE = "My master loved the mea thatl I cooked for him, %PCName. I couldn't have done it without you."
local function get(id, mod, topic, original, preset)
  local e = { text = preset, info = { id = id, sourceMod = mod,
    findDialogue = function() return { id = topic } end } }
  function e:loadOriginalText() return original end
  handlers.infoGetText(e)
  return e.text
end
local ID, ESP = "29832147911071617594", "Clean Tales of Seyda Neen.esp"
assert(get(ID, ESP, "those eggs", LINE) ==
  "My master loved the meat that I cooked for him, %PCName. I couldn't have done it without you.")
assert(get(ID, ESP:lower(), "Those Eggs", LINE):find("the meat that I cooked", 1, true), "case of plugin and topic")
assert(get(ID, "Other.esp", "those eggs", LINE) == nil, "line now from another plugin")
assert(get(ID, ESP, "eggs", LINE) == nil, "other topic")
assert(get(ID, ESP, "those eggs", "My master loved the meat I cooked.") == nil, "changed line")
assert(get("1", ESP, "those eggs", LINE) == nil, "other info")
assert(get(ID, ESP, "those eggs", "x", "Edited: the mea thatl I cooked") == "Edited: the mea thatl I cooked",
  "text another handler set is used, not the original")
assert(get(ID, ESP, "those eggs", "x", "Ed: loved the mea thatl I cooked") == "Ed: loved the meat that I cooked")
"""


@pytest.mark.skipif(not os.path.isfile(LUAJIT), reason="LuaJIT not available")
def test_only_the_fingerprinted_line_is_fixed():
    got = subprocess.run([LUAJIT, "-"], input=SCRIPT.replace("MOD", MOD), capture_output=True, text=True)
    assert got.returncode == 0, got.stderr
