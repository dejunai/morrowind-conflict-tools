--[[
Friends & Frens: Jiub's quest (aa_FF_jiub) stays at stage 1, "I should talk to him if I want company", from the
rumor until twenty cliff racers are dead and he is asked about cliff racers (his count, the global aacliffkilled, is
only taken when asked); long after he has joined, that is still the quest's last entry. Once he follows (his
`companion` local is 1) while the quest is still at 1, stage 1 is entered again, its text rewritten for a Jiub who
has joined, so the quest's latest entry says what he wants. A stage can't be added from Lua, so stage 1 is reused;
the text the journal keeps is the one fetched when an entry is written, so the rumor entry stays as it was.
Once per save (tes3.player.data); if the journal refuses the stage, a dated entry of its own says the same.
]]

local logInfo = require("suitelog").info
local config = require("mwpluginpatches.config")

local this = {}

this.QUEST = "aa_FF_jiub"
this.JIUB = "aa_comp_jiub"
this.FLAG = "mwpluginpatches_jiubStage1Rejoined"   -- new name: saves with the old dated note get the stage too
this.TEXT = "Jiub has thrown in with me. Old habits from the prison ship die hard: his eyes follow every shadow that "
    .. "crosses the sun, and at the first shriek of a cliff racer his blades are out before I can blink. He swears "
    .. "the beasts remember him, and that he means to give them reason to. He keeps a tally of every one we bring "
    .. "down together, and only the common kind counts; the sickly ones, he says, are beneath his notice. Once we "
    .. "have put a score of them in the dirt, I should ask him about cliff racers."

local rewriting = false       -- only while stage 1 is entered again here

function this.onInfoGetText(e)
    if not rewriting then return end
    local dialogue = tes3.findDialogue({ topic = this.QUEST })
    if dialogue and e.info == dialogue:getJournalInfo(1) then e.text = this.TEXT end
end

function this.check()
    local data = tes3.player and tes3.player.data
    if not data or data[this.FLAG] then return end
    if tes3.getJournalIndex({ id = this.QUEST }) ~= 1 then return end
    local ref = tes3.getReference(this.JIUB)
    local ok, companion = pcall(function() return ref and ref.context and ref.context.companion end)
    if not (ok and companion == 1) then return end
    data[this.FLAG] = true
    rewriting = true
    local okJ, added = pcall(tes3.updateJournal, { id = this.QUEST, index = 1 })
    rewriting = false
    if not (okJ and added) then tes3.addJournalEntry({ text = this.TEXT }) end
end

function this.init()
    if not (config.enabled and config.jiubJoinedNoteEnabled and config.isFriendsAndFrensActive()) then return false end
    event.register(tes3.event.infoGetText, this.onInfoGetText)
    event.register(tes3.event.menuExit, this.check)     -- he joins in dialogue; the entry follows when it closes
    return true
end

return this
