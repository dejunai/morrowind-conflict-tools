--[[
Friends & Frens: Jiub's quest (aa_FF_jiub) stays at "I should talk to him" from the rumor until twenty cliff racers
are dead and he is asked about cliff racers (his count, the global aacliffkilled, is only taken when asked), and
nothing says so. Once he follows (his `companion` local is 1) while the quest is still at 1, one journal entry
hints at it. A plugin's quest stage can't be added from Lua, so this is a dated entry of its own, not a stage
under the quest. Written once per save (tes3.player.data).
]]

local logInfo = require("suitelog").info
local config = require("mwpluginpatches.config")

local this = {}

this.QUEST = "aa_FF_jiub"
this.JIUB = "aa_comp_jiub"
this.FLAG = "mwpluginpatches_jiubJoinedNote"
this.TEXT = "Jiub has thrown in with me. Old habits from the prison ship die hard: his eyes follow every shadow that "
    .. "crosses the sun, and at the first shriek of a cliff racer his blades are out before I can blink. He swears "
    .. "the beasts remember him, and that he means to give them reason to. He keeps a tally of every one we bring "
    .. "down together, and only the common kind counts; the sickly ones, he says, are beneath his notice. Once we "
    .. "have put a score of them in the dirt, I should ask him about cliff racers."

function this.check()
    local data = tes3.player and tes3.player.data
    if not data or data[this.FLAG] then return end
    if tes3.getJournalIndex({ id = this.QUEST }) ~= 1 then return end
    local ref = tes3.getReference(this.JIUB)
    local ok, companion = pcall(function() return ref and ref.context and ref.context.companion end)
    if not (ok and companion == 1) then return end
    data[this.FLAG] = true
    tes3.addJournalEntry({ text = this.TEXT })
end

function this.init()
    if not (config.enabled and config.jiubJoinedNoteEnabled and config.isFriendsAndFrensActive()) then return false end
    event.register(tes3.event.menuExit, this.check)     -- he joins in dialogue; the note follows when it closes
    return true
end

return this
