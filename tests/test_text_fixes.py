"""Dialogue and journal typo fixes: read from the suite's typos.txt and the user's own file (made with notes the
first time, never overwritten), applied through infoGetText only to a line that still comes from that plugin,
under that topic, holding the wrong text."""
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUAJIT = os.environ.get("MWMANAGER_LUAJIT", os.path.join(ROOT, "tools", "luajit", "luajit.exe"))
MOD = os.path.join(ROOT, "lua tools", "MWSE", "mods", "mwsuite", "mwpluginpatches").replace("\\", "/")

SCRIPT = r"""
local handlers, logged = {}, {}
package.loaded["suitelog"] = { info = function(fmt, ...) logged[#logged + 1] = string.format(fmt, ...) end }
event = { register = function(n, f) handlers[n] = f end }
mwse = { log = function(fmt, ...) logged[#logged + 1] = string.format(fmt, ...) end }
package.loaded["mwpluginpatches.config"] = {}
tes3ui = { registerID = function(n) return n end }
tes3 = { dialogueType = { journal = 4 }, getModList = function() return { "Morrowind.esm", "AFFresh.esm" } end,
  findDialogue = function(p) return { id = p.topic, type = p.topic == "af_notsogreatescape" and 4 or 0 } end }
local T = assert(loadfile("MOD/patches/textFixes.lua"))()
T.SHIPPED = "MOD/typos.txt"
T.USER = "@USERFILE@"
assert(T.init())
local f = assert(io.open("@USERFILE@", "rb")); local notes = f:read("*a"); f:close()
assert(notes:find("plugin | topic | wrong text | right text", 1, true), "the user's file is made with its notes")

local function get(mod, topic, original, preset)
  local e = { text = preset, info = { id = "1", sourceMod = mod, findDialogue = function() return { id = topic } end } }
  function e:loadOriginalText() return original end
  handlers.infoGetText(e)
  return e.text
end
local EGG = "My master loved the mea thatl I cooked for him, %PCName."
assert(get("Clean Tales of Seyda Neen.esp", "those eggs", EGG) == "My master loved the meat that I cooked for him, %PCName.")
assert(get("clean tales of seyda neen.esp", "Those Eggs", EGG):find("the meat that", 1, true), "case of plugin and topic")
assert(get("Other.esp", "those eggs", EGG) == nil, "the line now comes from another plugin")
assert(get("Clean Tales of Seyda Neen.esp", "eggs", EGG) == nil, "another topic")
assert(get("Clean Tales of Seyda Neen.esp", "those eggs", "My master loved the meat.") == nil, "a fixed or rewritten line")
assert(get("Clean Tales of Seyda Neen.esp", "those eggs", "x", "Ed: loved the mea thatl I cooked") ==
  "Ed: loved the meat that I cooked", "text another handler set is used, not the original")
assert(get("AFFresh.esm", "AF_NotSoGreatEscape", "asked me to find his fried, Sky-Crest, who") ==
  "asked me to find his friend, Sky-Crest, who", "a journal entry, by its quest id")
assert(get("Service_Requirements.esp", "Service Refusal",
  "I do not feel obligated to server you unless you were a member.") ==
  "I do not feel obligated to serve you unless you were a member.")

-- the user's own fixes, with any topic, and a line that can't be read
f = assert(io.open("@USERFILE@", "ab"))
f:write("My Mod.esp | * | teh | the\nnot a fix line\n")
f:close()
logged = {}
T.load()
assert(get("My Mod.esp", "Greeting 5", "I saw teh guard.") == "I saw the guard.", "a user fix, any topic")
assert(#logged == 1 and logged[1]:find("left out", 1, true), "an unreadable line is logged")

-- the journal book shows the text stored when the entry was added: its pages are fixed as they are shown,
-- with the topic link's marks kept, including when a wrap puts a newline in the line
T.init()
local saw
for i = 1, #logged do
  if logged[i]:find("%d for the journal book") and logged[i]:find(", 1 for the journal book", 1, true) then
    saw = logged[i]
  end
end
assert(saw, table.concat(logged, "\n"))
assert(T.fixJournalText("to find his fried, @Sky-Crest#, who") == "to find his friend, @Sky-Crest#, who")
assert(T.fixJournalText("to find his friend, @Sky-Crest#, who") == nil, "already right")
assert(T.fixJournalText("to find his fried,\nSky-Crest, who") == "to find his friend,\nSky-Crest, who", "wrap after the comma")
assert(T.fixJournalText("to find his fried, Sky-\nCrest, who") == "to find his friend, Sky-\nCrest, who", "wrap in Sky-Crest")
assert(T.fixJournalText("to find his friend,\n@Sky-Crest#, who") == nil, "already right, wrapped")
local layouts = 0
local hyper = { id = "MenuBook_hypertext", text = "asked me to find his fried, @Sky-Crest#, who may" }
local page = { children = { hyper }, updateLayout = function() layouts = layouts + 1 end }
local menu = { findChild = function(_, id) return id == "MenuBook_page_1" and page or nil end }
local after
handlers.uiActivated({ newlyCreated = true, element = { registerAfter = function(_, n, f) after = f end } })
after({ source = { getTopLevelMenu = function() return menu end } })
assert(hyper.text == "asked me to find his friend, @Sky-Crest#, who may", hyper.text)
assert(layouts == 1, "the page is laid out once after the text is fixed")

-- already-correct page text is left alone, and is not laid out again
local layouts2 = 0
local hyper2 = { id = "MenuBook_hypertext", text = "asked me to find his friend, @Sky-Crest#, who may" }
local page2 = { children = { hyper2 }, updateLayout = function() layouts2 = layouts2 + 1 end }
local menu2 = { findChild = function(_, id) return id == "MenuBook_page_1" and page2 or nil end }
after({ source = { getTopLevelMenu = function() return menu2 end } })
assert(layouts2 == 0)

-- a nested update from the page layout must not loop, and a wrapped line is still fixed
local layouts3 = 0
local hyper3 = { id = "MenuBook_hypertext", text = "asked me to find his fried, Sky-\nCrest, who may" }
local page3, menu3
page3 = { children = { hyper3 }, updateLayout = function()
  layouts3 = layouts3 + 1
  if layouts3 > 8 then error("layout loop") end
  after({ source = { getTopLevelMenu = function() return menu3 end } })
end }
menu3 = { findChild = function(_, id) return id == "MenuBook_page_1" and page3 or nil end }
after({ source = { getTopLevelMenu = function() return menu3 end } })
assert(hyper3.text == "asked me to find his friend, Sky-\nCrest, who may", hyper3.text)
assert(layouts3 == 1, tostring(layouts3))
print("OK")
"""


@pytest.mark.skipif(not os.path.isfile(LUAJIT), reason="LuaJIT not available")
def test_typo_fixes_come_from_both_files_and_only_touch_their_line(tmp_path):
    user = (tmp_path / "mwpluginpatches_typos.txt").as_posix()
    got = subprocess.run([LUAJIT, "-"], input=SCRIPT.replace("MOD", MOD).replace("@USERFILE@", user),
                         capture_output=True, text=True)
    assert got.returncode == 0 and got.stdout.strip().endswith("OK"), got.stdout + got.stderr
