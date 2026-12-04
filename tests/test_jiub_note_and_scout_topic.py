"""Friends & Frens: one journal note once Jiub follows while his quest is at 1. Privileges & Services: the
"scout's services" companion topic is hidden while companions warp to the player."""
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUAJIT = os.environ.get("MWMANAGER_LUAJIT", os.path.join(ROOT, "tools", "luajit", "luajit.exe"))
MOD = os.path.join(ROOT, "lua tools", "MWSE", "mods", "mwsuite", "mwpluginpatches").replace("\\", "/")
pytestmark = pytest.mark.skipif(not os.path.isfile(LUAJIT), reason="LuaJIT not available")

BOOT = r"""
handlers, entries, index = {}, {}, 1
package.loaded["suitelog"] = { info = function() end }
package.loaded["mwpluginpatches.config"] = { enabled = true, jiubJoinedNoteEnabled = true,
  isFriendsAndFrensActive = function() return true end }
event = { register = function(n, f) handlers[n] = f end }
jiub = { context = { companion = 0 } }
tes3 = {
  event = setmetatable({}, { __index = function(_, k) return k end }),
  player = { data = {} },
  getJournalIndex = function() return index end,
  getReference = function(id) if id == "aa_comp_jiub" then return jiub end end,
  addJournalEntry = function(p) entries[#entries + 1] = p.text end,
}
"""


def run(script):
    out = subprocess.run([LUAJIT, "-"], input=(BOOT + script).replace("@@MOD@@", MOD), capture_output=True, text=True,
                         cwd=ROOT)
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), out.stdout + out.stderr


def test_one_note_once_jiub_follows_at_stage_one():
    run(r"""
local note = assert(loadfile([[@@MOD@@/patches/jiubJoinedNote.lua]]))()
assert(note.init())
handlers.menuExit()
assert(#entries == 0, "not following yet")
jiub.context.companion = 1
handlers.menuExit() handlers.menuExit()
assert(#entries == 1 and entries[1]:find("cliff racers"), "one note")
tes3.player.data = {} index = 10 entries = {}
handlers.menuExit()
assert(#entries == 0, "quest already moved on")
print("ok")
""")


def test_scout_topic_hidden_only_while_companions_warp():
    run(r"""
local cc = { enabled = true, warp = false }
package.loaded["mwcompanions.config"] = cc
package.loaded["mwcompanions.core"] = { attendMeHandlesWarping = function() return false end }
local ps = assert(loadfile([[@@MOD@@/patches/pandsfixes.lua]]))()
local function try(topic) local e = { passes = true, dialogue = { id = topic } } ps.onInfoFilter(e) return e.passes end
assert(try("scout's services"), "no warp: kept")
cc.warp = true
assert(not try("Scout's Services"), "warp on: hidden")
assert(try("little secret"), "other topics untouched")
print("ok")
""")
