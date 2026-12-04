"""Friends & Frens: once Jiub follows while his quest is at 1, stage 1 is entered again with rewritten text
(a dated note if the journal refuses). Privileges & Services: the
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
  addJournalEntry = function(p) entries[#entries + 1] = "note:" .. p.text end,
  findDialogue = function(p) if p.topic == "aa_FF_jiub" then return quest end end,
  updateJournal = function(p)                        -- the engine fetches the stage's text through infoGetText
    if refuse then return false end
    local e = { info = quest.stages[p.index], text = "rumor" } handlers.infoGetText(e)
    entries[#entries + 1] = "stage:" .. e.text return true
  end,
}
quest = { stages = { [1] = {} } }
function quest:getJournalInfo(i) return self.stages[i] end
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
assert(#entries == 1 and entries[1]:find("^stage:Jiub has thrown in"), "stage 1 entered again, rewritten")
local e = { info = quest.stages[1], text = "rumor" } handlers.infoGetText(e)
assert(e.text == "rumor", "the rumor entry itself is left alone")
tes3.player.data = {} index = 10 entries = {}
handlers.menuExit()
assert(#entries == 0, "quest already moved on")
tes3.player.data = {} index = 1 refuse = true
handlers.menuExit()
assert(#entries == 1 and entries[1]:find("^note:"), "a dated note when the journal refuses")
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
