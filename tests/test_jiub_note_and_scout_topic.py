"""Friends & Frens: once Jiub follows while his quest is at 1, a dated journal note is written.
Stage 1's plugin text is left alone (wording goes through typos.txt, not a hardcoded rewrite). A save
that already has the old flag, or where he is already following at stage 1, gets the note once on
load. Privileges & Services: the "scout's services" companion topic is hidden while companions warp
to the player."""
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUAJIT = os.environ.get("MWMANAGER_LUAJIT", os.path.join(ROOT, "tools", "luajit", "luajit.exe"))
MOD = os.path.join(ROOT, "lua tools", "MWSE", "mods", "mwsuite", "mwpluginpatches").replace("\\", "/")
pytestmark = pytest.mark.skipif(not os.path.isfile(LUAJIT), reason="LuaJIT not available")

BOOT = r"""
handlers, entries, index, updates, logs = {}, {}, 1, 0, {}
package.loaded["suitelog"] = { info = function(fmt, ...) logs[#logs + 1] = fmt end }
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
  updateJournal = function(p) updates = updates + 1 return true end,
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
assert(note.FLAG == "mwpluginpatches_jiubJoinNoteWritten")
assert(note.OLD_FLAG == "mwpluginpatches_jiubStage1Rejoined")
assert(note.TEXT:find("every kind counts, even the sickly ones", 1, true), "new notes say every kind counts")
assert(not note.TEXT:find("only the common kind counts", 1, true), "the old wording is not written")
assert(note.onInfoGetText == nil, "stage 1 is not rewritten")
assert(handlers.infoGetText == nil, "infoGetText is not hooked")
handlers.menuExit()
assert(#entries == 0, "not following yet")
jiub.context.companion = 1
handlers.menuExit() handlers.menuExit()
assert(#entries == 1 and entries[1]:find("^note:Jiub has thrown in"), "one dated note")
assert(entries[1]:find("every kind counts, even the sickly ones", 1, true), "the dated note uses the new wording")
assert(tes3.player.data[note.FLAG] == true, "flag set after the note")
assert(updates == 0, "does not re-enter stage 1")
assert(#logs == 1, "one log line when the note is written")
tes3.player.data = {} index = 10 entries = {} logs = {}
handlers.menuExit()
assert(#entries == 0, "quest already moved on")
-- catch-up: a save that already set the old flag
tes3.player.data = { [note.OLD_FLAG] = true } index = 1 entries = {} logs = {}
jiub.context.companion = 0
handlers.loaded()
assert(#entries == 1 and entries[1]:find("^note:Jiub has thrown in"), "catch-up from the old flag")
assert(tes3.player.data[note.FLAG] == true, "new flag after catch-up")
handlers.loaded()
assert(#entries == 1, "catch-up once")
-- catch-up: already following at stage 1, no flags
tes3.player.data = {} index = 1 entries = {} logs = {}
jiub.context.companion = 1
handlers.loaded()
assert(#entries == 1 and tes3.player.data[note.FLAG] == true, "catch-up when already following")
-- a failed write does not set the flag
tes3.player.data = {} entries = {} logs = {}
tes3.addJournalEntry = function() error("fail") end
handlers.menuExit()
assert(#entries == 0 and not tes3.player.data[note.FLAG], "flag withheld when the note fails")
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
