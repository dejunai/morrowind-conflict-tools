--[[
Friends & Frens: Jiub's quest (aa_FF_jiub) stays at stage 1, "I should talk to him if I want company", from the
rumor until twenty cliff racers are dead and he is asked about cliff racers (his count, the global aacliffkilled, is
only taken when asked); long after he has joined, that is still the quest's last entry. A plugin stage can't be
added from Lua, and entering stage 1 again does not write a new entry. Once he follows (his `companion` local is 1)
while the quest is still at 1, a dated journal note says what he wants, and stage 1's text is rewritten to the same
wording (the rumor line changes too). Once per save (tes3.player.data). A save that already tried the old
stage-1 rewrite, or where he is already following at stage 1, gets the note once on load.
]]

local logInfo = require("suitelog").info
local config = require("mwpluginpatches.config")

local this = {}

this.QUEST = "aa_FF_jiub"
this.JIUB = "aa_comp_jiub"
this.FLAG = "mwpluginpatches_jiubJoinNoteWritten"
this.OLD_FLAG = "mwpluginpatches_jiubStage1Rejoined"
this.TEXT = "Jiub has thrown in with me. Old habits from the prison ship die hard: his eyes follow every shadow that "
    .. "crosses the sun, and at the first shriek of a cliff racer his blades are out before I can blink. He swears "
    .. "the beasts remember him, and that he means to give them reason to. He keeps a tally of every one we bring "
    .. "down together, and only the common kind counts; the sickly ones, he says, are beneath his notice. Once we "
    .. "have put a score of them in the dirt, I should ask him about cliff racers."

local function playerData()
    return tes3.player and tes3.player.data
end

local function following()
    local ref = tes3.getReference(this.JIUB)
    local ok, companion = pcall(function() return ref and ref.context and ref.context.companion end)
    return ok and companion == 1
end

local function questAtOne()
    return tes3.getJournalIndex({ id = this.QUEST }) == 1
end

function this.joinHasHappened()
    local data = playerData()
    if not data then return false end
    if data[this.FLAG] or data[this.OLD_FLAG] then return true end
    return questAtOne() and following()
end

function this.shouldWrite()
    local data = playerData()
    if not data or data[this.FLAG] then return false end
    if data[this.OLD_FLAG] then return true end
    return questAtOne() and following()
end

function this.write()
    if not this.shouldWrite() then return end
    local ok = pcall(tes3.addJournalEntry, { text = this.TEXT })
    if not ok then return end
    tes3.player.data[this.FLAG] = true
    logInfo("[mwpluginpatches] Friends & Frens: wrote Jiub's joined journal note.")
end

function this.onInfoGetText(e)
    if not this.joinHasHappened() then return end
    local dialogue = tes3.findDialogue({ topic = this.QUEST })
    if dialogue and e.info == dialogue:getJournalInfo(1) then e.text = this.TEXT end
end

function this.check()
    this.write()
end

function this.init()
    if not (config.enabled and config.jiubJoinedNoteEnabled and config.isFriendsAndFrensActive()) then return false end
    event.register(tes3.event.infoGetText, this.onInfoGetText)
    event.register(tes3.event.menuExit, this.check)     -- he joins in dialogue; the note follows when it closes
    event.register(tes3.event.loaded, this.check)       -- catch up a save that already joined without the note
    return true
end

return this
