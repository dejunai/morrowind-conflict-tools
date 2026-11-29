"""mwpluginpatches: Guild of Vampire Hunters Kill Merta fix (patches/killMertaFix.lua).

VH_Merta index 1 is wrongly flagged Finished, so the Vivec rumor completes the
quest. The Finished flag is cleared on that journal info, and a quest still at
index 1 is un-finished on journal and on load. The rumor INFO is also blocked
when the speaker is an Ordinator matched by name or by id (YAGD Guard-class
ids such as SP_ordinator wan slip past NotClass Ordinator).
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
local handlers, logs, mods, objects, scripts, stage = {}, {}, { ["Guild of Vampire Hunters.ESP"] = true }, {}, {}, 0
event = {
  register = function(name, fn)
    local n = tostring(name)
    handlers[n] = handlers[n] or {}
    for _, f in ipairs(handlers[n]) do if f == fn then return end end
    handlers[n][#handlers[n] + 1] = fn
  end,
  unregister = function(name, fn)
    local list = handlers[tostring(name)] or {}
    for i = #list, 1, -1 do if list[i] == fn then table.remove(list, i) end end
  end,
}
function fire(name, e)
  e = e or {}
  for _, fn in ipairs(handlers[tostring(name)] or {}) do fn(e) end
  return e
end
mwse = { log = function(fmt, ...) logs[#logs + 1] = string.format(fmt, ...) end, loadConfig = function() return nil end }
local rumorInfo = { id = "13776209862664423254", journalIndex = 1, isQuestFinished = true }
local quest = { isFinished = true, isStarted = true, isActive = false }
local dialogue = {
  id = "VH_Merta",
  info = { rumorInfo },
  getJournalInfo = function(self, idx) if idx == 1 then return rumorInfo end end,
}
tes3 = {
  event = setmetatable({}, { __index = function(_, k) return k end }),
  player = {},
  isModActive = function(name) return mods[name] == true end,
  findDialogue = function(p) if p and p.topic == "VH_Merta" then return dialogue end end,
  getDialogueInfo = function(p) if p and p.id == "13776209862664423254" then return rumorInfo end end,
  findQuest = function(p) if p and p.journal == "VH_Merta" then return quest end end,
  getJournalIndex = function() return stage end,
  getObject = function(id) return objects[id] end,
  getScript = function(id) return scripts[id] end,
  isInitialized = function() return false end,
  findGlobal = function() return nil end,
  getSound = function() return nil end,
}
package.path = [[SUITE/?.lua;]] .. package.path
lfs = { fileexists = function() return false end }

local function check(ok, what) if not ok then error(what, 2) end end
local RUMOR = { id = "2752622354292611467" }
local function offer(speaker, info, passes)
  return fire("infoFilter", { info = info or RUMOR, passes = passes ~= false, actor = speaker, reference = speaker and { object = speaker, baseObject = speaker } })
end

package.loaded["mwpluginpatches.config"] = nil
package.loaded["mwpluginpatches.patches.killMertaFix"] = nil
local cfg = require("mwpluginpatches.config")
check(cfg.isGuildOfVampireHuntersActive() == true and cfg.killMertaFixEnabled == true, "default on when the ESP is active")

local patch = require("mwpluginpatches.patches.killMertaFix")
check(patch.init() == true, "init with the plugin")
check(rumorInfo.isQuestFinished == false, "Finished is cleared on the rumor journal info at init")
check(#(handlers["journal"] or {}) == 1 and #(handlers["infoFilter"] or {}) == 1 and #(handlers["loaded"] or {}) == 1, "hooks registered")

-- assignment path: hearing the rumor un-finishes a quest marked complete at index 1
stage = 1
quest.isFinished, quest.isStarted, quest.isActive = true, true, false
rumorInfo.isQuestFinished = true
fire("journal", { topic = { id = "VH_Merta" }, index = 1 })
check(rumorInfo.isQuestFinished == false, "journal at 1 clears the info flag again")
check(quest.isFinished == false and quest.isStarted == true and quest.isActive == true, "journal at 1 un-finishes the quest")

stage = 10
quest.isFinished, quest.isStarted, quest.isActive = true, true, false
fire("journal", { topic = { id = "VH_Merta" }, index = 10 })
check(quest.isFinished == true, "a later stage is left finished")
fire("journal", { topic = { id = "other_quest" }, index = 1 })
check(quest.isFinished == true, "other journal topics are left alone")

stage = 1
quest.isFinished, quest.isStarted, quest.isActive = true, true, false
rumorInfo.isQuestFinished = true
fire("loaded")
check(rumorInfo.isQuestFinished == false and quest.isFinished == false and quest.isActive == true, "a save already finished at 1 is repaired on load")

stage = 100
quest.isFinished, quest.isStarted, quest.isActive = true, true, false
fire("loaded")
check(quest.isFinished == true, "a save finished at 100 is left finished")

stage = 0
quest.isFinished = false
fire("loaded")
check(quest.isFinished == false, "an unstarted save is left alone")

-- Ordinator rumor filter: id, name, and a regular citizen
local e = offer({ id = "SP_ordinator wan", name = "Ordinator Wan", class = "Guard" })
check(e.passes == false, "YAGD Guard-class ordinator blocked by id")
e = offer({ id = "yagd_guard_01", name = "Ordinator", class = "Guard" })
check(e.passes == false, "ordinator blocked by name")
e = offer({ id = "ordinator_wander_01", name = "High Ordinator", class = "Guard" })
check(e.passes == false, "id and name both match")
e = offer({ id = "meril hlaano", name = "Meril Hlaano", class = "Noble" })
check(e.passes == true, "a regular citizen still tells the rumor")
e = offer({ id = "SP_ordinator wan", name = "Ordinator Wan" }, { id = "19688155412090520273" })
check(e.passes == true, "other rumor lines from an ordinator are left alone")
e = offer({ id = "SP_ordinator wan", name = "Ordinator Wan" }, RUMOR, false)
check(e.passes == false, "an already-failing filter stays failing")
check(patch.isOrdinatorSpeaker({ actor = { id = "SP_ordinator wan" } }) == true, "helper matches id")
check(patch.isOrdinatorSpeaker({ actor = { name = "Ordinator" } }) == true, "helper matches name")
check(patch.isOrdinatorSpeaker({ actor = { id = "meril hlaano", name = "Meril Hlaano" } }) == false, "helper rejects a citizen")

-- getter-only objects fall back to mwse.memory objectFlags at offset 8
local memFlags = 0x100
local memQuestFlags = bit.bor(0x80, 0x100)
local function box(getters)
  return setmetatable({}, {
    __index = getters,
    __newindex = function() error("readonly", 2) end,
  })
end
local memInfo = box({ id = "13776209862664423254", journalIndex = 1, isQuestFinished = function() return bit.band(memFlags, 0x100) ~= 0 end })
-- isQuestFinished as a boolean field via __index returning values:
memInfo = box({ id = "13776209862664423254", journalIndex = 1 })
getmetatable(memInfo).__index = function(_, k)
  if k == "isQuestFinished" then return bit.band(memFlags, 0x100) ~= 0 end
  if k == "id" then return "13776209862664423254" end
  if k == "journalIndex" then return 1 end
end
local memQuest = setmetatable({}, {
  __index = function(_, k)
    if k == "isFinished" then return bit.band(memQuestFlags, 0x100) ~= 0 end
    if k == "isStarted" then return bit.band(memQuestFlags, 0x80) ~= 0 end
    if k == "isActive" then return bit.band(memQuestFlags, 0x80) ~= 0 and bit.band(memQuestFlags, 0x100) == 0 end
  end,
  __newindex = function() error("readonly", 2) end,
})
local stored = { [0x2000 + 8] = function() return memFlags end, [0x3000 + 8] = function() return memQuestFlags end }
mwse.memory = {
  convertFrom = { tes3object = function(obj) if obj == memInfo then return 0x2000 elseif obj == memQuest then return 0x3000 end end },
  readValue = function(p) local fn = stored[p.address]; if fn then return fn() end end,
  writeBytes = function(p)
    local n = 0
    for i = 1, 4 do n = n + (p.bytes[i] or 0) * (256 ^ (i - 1)) end
    n = math.floor(n)
    if p.address == 0x2000 + 8 then memFlags = n elseif p.address == 0x3000 + 8 then memQuestFlags = n end
    return true
  end,
}
dialogue.getJournalInfo = function(self, idx) if idx == 1 then return memInfo end end
tes3.findQuest = function(p) if p and p.journal == "VH_Merta" then return memQuest end end
stage = 1
fire("journal", { topic = { id = "VH_Merta" }, index = 1 })
check(bit.band(memFlags, 0x100) == 0, "memory path clears Finished on the journal info")
check(bit.band(memQuestFlags, 0x100) == 0 and bit.band(memQuestFlags, 0x80) ~= 0, "memory path un-finishes the quest and keeps it started")

package.loaded["mwpluginpatches.config"] = nil
package.loaded["mwpluginpatches.patches.killMertaFix"] = nil
mods["Guild of Vampire Hunters.ESP"] = false
local off = require("mwpluginpatches.config")
check(off.isGuildOfVampireHuntersActive() == false and off.killMertaFixEnabled == false, "default off when the plugin is missing")
print("ok")
"""


def test_kill_merta_fix(tmp_path):
    script = BOOT.replace("SUITE", SUITE)
    out = subprocess.run([LUAJIT, "-"], input=script, capture_output=True, text=True, cwd=str(tmp_path), timeout=60)
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), out.stdout + out.stderr


def test_wired_into_main_mcm_and_metadata():
    def read(*parts):
        with open(os.path.join(*parts), encoding="utf-8") as f:
            return f.read()
    main = read(MOD, "main.lua")
    assert 'require("mwpluginpatches.patches.killMertaFix")' in main
    assert "killMertaFix" in main
    assert 'id = "killMertaFixEnabled"' in read(MOD, "mcm.lua")
    assert "isGuildOfVampireHuntersActive" in read(MOD, "config.lua")
    assert "Quests" in read(MOD, "mcm.lua")
    meta = read(ROOT, "lua tools", "mwpluginpatches-metadata.toml")
    assert "Kill Merta" in meta
    assert "killMertaFix" in read(ROOT, "docs", "MORE_INFO.md")


def test_files_are_utf8_lf_without_bom():
    for rel in ("patches/killMertaFix.lua", "config.lua", "main.lua", "mcm.lua"):
        with open(os.path.join(MOD, rel), "rb") as f:
            data = f.read()
        assert not data.startswith(b"\xef\xbb\xbf") and b"\r\n" not in data, rel
        data.decode("utf-8")
    for rel in (os.path.join(ROOT, "lua tools", "mwpluginpatches-metadata.toml"),
                os.path.join(ROOT, "docs", "MORE_INFO.md"),
                os.path.join(ROOT, "tests", "test_kill_merta_fix.py")):
        with open(rel, "rb") as f:
            data = f.read()
        assert not data.startswith(b"\xef\xbb\xbf") and b"\r\n" not in data, rel


def test_luajit_loadfile_patch():
    path = os.path.join(MOD, "patches", "killMertaFix.lua")
    out = subprocess.run([LUAJIT, "-e", "assert(loadfile([[%s]]))" % path.replace("\\", "/")],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stdout + out.stderr
