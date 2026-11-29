-- Guild of Vampire Hunters: the rumor stage of "Vampire Hunters: Kill Merta"
-- (VH_Merta index 1, INFO 13776209862664423254) is flagged Finished, so hearing
-- the Vivec rumor completes the quest. Index 10 is Restart, which is why talking
-- to Daydrasi later can reopen it. The plugin is not edited. At start, the
-- Finished flag is cleared on that journal info so a later Journal VH_Merta 1
-- does not complete the quest. A journal hook and a loaded check also un-finish
-- the quest if it is still at index 1 (including a save that already completed
-- from the rumor). The rumor line itself (latest rumors INFO 2752622354292611467)
-- uses NotClass Ordinator, which YAGD's Guard-class ordinators (for example
-- SP_ordinator wan) slip past; an infoFilter blocks that line when the speaker's
-- name or id contains "ordinator".
-- By dej (dejunai).

local config = require("mwpluginpatches.config")

local this = {}
local ready = false

local QUEST = "VH_Merta"
local RUMOR_INDEX = 1
local RUMOR_JOURNAL_INFO = "13776209862664423254"
local RUMOR_TOPIC_INFO = "2752622354292611467"
local OBJECT_FLAGS_OFFSET = 8
local QUEST_STARTED_FLAG = 0x80
local QUEST_FINISHED_FLAG = 0x100

local function hasOrdinator(s)
    return type(s) == "string" and s:lower():find("ordinator", 1, true) ~= nil
end

local function speakerIdAndName(e)
    local id, name
    local function take(obj)
        if not obj then return end
        if obj.id and not id then id = obj.id end
        if obj.name and not name then name = obj.name end
        if obj.baseObject then
            if obj.baseObject.id and not id then id = obj.baseObject.id end
            if obj.baseObject.name and not name then name = obj.baseObject.name end
        end
    end
    if e then
        take(e.actor)
        if e.reference then
            take(e.reference)
            take(e.reference.object)
            take(e.reference.baseObject)
        end
    end
    return id, name
end

local function isOrdinatorSpeaker(e)
    local id, name = speakerIdAndName(e)
    return hasOrdinator(id) or hasOrdinator(name)
end

-- MWSE exposes isQuestFinished / isFinished as getter-only, so assignment is
-- tried first (tables in tests, or a later MWSE setter) and, if that does not
-- stick, the QuestFinished bit is cleared on objectFlags at offset 8.
local function writeObjectFlags(obj, updater)
    local mem = mwse and mwse.memory
    if not (mem and mem.convertFrom and mem.convertFrom.tes3object and mem.readValue and mem.writeBytes) then
        return false
    end
    local addr = mem.convertFrom.tes3object(obj)
    if type(addr) ~= "number" or addr == 0 then return false end
    local flags = mem.readValue({ address = addr + OBJECT_FLAGS_OFFSET, as = "uint" })
    if type(flags) ~= "number" then return false end
    local newFlags = updater(flags)
    if newFlags == flags then return true end
    local b = {
        bit.band(newFlags, 0xFF),
        bit.band(bit.rshift(newFlags, 8), 0xFF),
        bit.band(bit.rshift(newFlags, 16), 0xFF),
        bit.band(bit.rshift(newFlags, 24), 0xFF),
    }
    return mem.writeBytes({ address = addr + OBJECT_FLAGS_OFFSET, bytes = b }) == true
end

local function clearFinishedOnInfo(info)
    if not info then return false end
    if info.isQuestFinished == false then return true end
    local ok = pcall(function() info.isQuestFinished = false end)
    if ok and info.isQuestFinished == false then return true end
    return writeObjectFlags(info, function(flags)
        return bit.band(flags, bit.bnot(QUEST_FINISHED_FLAG))
    end)
end

local function unfinishQuest(quest)
    if not quest then return false end
    if quest.isFinished == false and quest.isStarted == true then return true end
    local ok = pcall(function()
        quest.isFinished = false
        quest.isStarted = true
        if quest.isActive ~= nil then quest.isActive = true end
    end)
    if ok and quest.isFinished == false then return true end
    return writeObjectFlags(quest, function(flags)
        return bit.bor(bit.band(flags, bit.bnot(QUEST_FINISHED_FLAG)), QUEST_STARTED_FLAG)
    end)
end

local function findJournalDialogue()
    if not tes3.findDialogue then return nil end
    local ok, dialogue = pcall(tes3.findDialogue, { topic = QUEST })
    if ok and dialogue then return dialogue end
    return nil
end

local function findRumorJournalInfo()
    local dialogue = findJournalDialogue()
    if dialogue and dialogue.getJournalInfo then
        local ok, info = pcall(function() return dialogue:getJournalInfo(RUMOR_INDEX) end)
        if ok and info then return info end
    end
    if tes3.getDialogueInfo then
        local ok, info = pcall(tes3.getDialogueInfo, { dialogue = dialogue or QUEST, id = RUMOR_JOURNAL_INFO })
        if ok and info then return info end
    end
    if dialogue and dialogue.info then
        local list = dialogue.info
        local ok, n = pcall(function() return #list end)
        if ok and type(n) == "number" then
            for i = 1, n do
                local info = list[i]
                if info and (tostring(info.id) == RUMOR_JOURNAL_INFO or info.journalIndex == RUMOR_INDEX) then
                    return info
                end
            end
        end
    end
    return nil
end

local function neutralizeRumorInfo()
    return clearFinishedOnInfo(findRumorJournalInfo())
end

local function journalIndex()
    if not (tes3 and tes3.getJournalIndex) then return 0 end
    return tes3.getJournalIndex({ id = QUEST }) or 0
end

local function repairQuestIfStillAtRumor()
    if journalIndex() ~= RUMOR_INDEX then return false end
    if not tes3.findQuest then return false end
    local ok, quest = pcall(tes3.findQuest, { journal = QUEST })
    if not (ok and quest) then return false end
    return unfinishQuest(quest)
end

local function infoId(info)
    if not info then return "" end
    return tostring(info.id or "")
end

local function onInfoFilter(e)
    if not e or not e.passes then return end
    if infoId(e.info) ~= RUMOR_TOPIC_INFO then return end
    if isOrdinatorSpeaker(e) then
        e.passes = false
        return false
    end
end

local function onJournal(e)
    if not (e and e.topic and e.topic.id and e.topic.id:lower() == QUEST:lower()) then return end
    if e.index == RUMOR_INDEX then
        neutralizeRumorInfo()
        repairQuestIfStillAtRumor()
    end
end

local function onLoaded()
    neutralizeRumorInfo()
    repairQuestIfStillAtRumor()
end

function this.isOrdinatorSpeaker(e)
    return isOrdinatorSpeaker(e)
end

function this.init()
    if ready then return true end
    if not config.killMertaFixEnabled or not config.isGuildOfVampireHuntersActive() then
        return false
    end

    event.register(tes3.event.loaded, onLoaded)
    event.register(tes3.event.journal, onJournal)
    event.register(tes3.event.infoFilter, onInfoFilter)
    neutralizeRumorInfo()
    ready = true
    if tes3.player and tes3.getJournalIndex then onLoaded() end
    mwse.log("[mwpluginpatches] Guild of Vampire Hunters: Kill Merta rumor stage is not finished; Ordinators are blocked from that rumor.")
    return true
end

return this
