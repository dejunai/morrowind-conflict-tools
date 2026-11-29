-- AFFresh (AFFresh.esm): Raflod the Braggart's "fetch a book" quest (journal
-- AF_BraggingRights) only accepts bk_Warehouse_log. Other mods place books with
-- the same name, Warehouse Shipping Log, under a different id (Animated Morrowind's
-- AM_Warehouse_log in the Census and Excise Office, for one), so a copy the player
-- reasonably brings him does not count. Here, AFFresh's files are not edited. Any
-- BOOK whose name is exactly "Warehouse Shipping Log" is treated as a copy: the
-- "Did you find it?" line is offered at stage 10 when the combined count is at
-- least one, and the aliases are converted to bk_Warehouse_log before the result
-- script so RemoveItem succeeds and the two-copy bonus uses that combined count.
-- By dej (dejunai).

local config = require("mwpluginpatches.config")

local this = {}
local ready = false
local aliases = nil

local TOPIC = "fetch a book"
local QUEST = "AF_BraggingRights"
local STAGE = 10
local CANONICAL = "bk_Warehouse_log"
local DISPLAY_NAME = "Warehouse Shipping Log"
local GIVE_BOOK = "Give him the book"
local REMOVE_ONE = "RemoveItem bk_Warehouse_log 1"
local REMOVE_TWO = "RemoveItem bk_Warehouse_log 2"

local function resultText(info)
    if not info then return "" end
    return tostring(info.result or info.command or info.script or "")
end

local function isFetchTopic(dialogue)
    return dialogue ~= nil and dialogue.id ~= nil and tostring(dialogue.id):lower() == TOPIC
end

function this.isPromptInfo(info)
    if not info then return false end
    local text = tostring(info.text or "")
    if not text:find("Did you find it?", 1, true) then return false end
    return resultText(info):find(GIVE_BOOK, 1, true) ~= nil
end

function this.isGiveTwoInfo(info)
    return resultText(info):find(REMOVE_TWO, 1, true) ~= nil
end

function this.isGiveOneInfo(info)
    if this.isGiveTwoInfo(info) then return false end
    return resultText(info):find(REMOVE_ONE, 1, true) ~= nil
end

local function collectAliases()
    local ids, seen = {}, {}
    if not (tes3 and tes3.iterateObjects and tes3.objectType and tes3.objectType.book) then
        aliases = ids
        return ids
    end
    for book in tes3.iterateObjects(tes3.objectType.book) do
        if book and book.name == DISPLAY_NAME and book.id then
            local key = tostring(book.id):lower()
            if not seen[key] then
                seen[key] = true
                ids[#ids + 1] = book.id
            end
        end
    end
    aliases = ids
    return ids
end

local function aliasList()
    if aliases == nil then collectAliases() end
    return aliases or {}
end

local function itemCount(id)
    if not (tes3 and tes3.player and tes3.getItemCount) then return 0 end
    return tes3.getItemCount({ reference = tes3.player, item = id }) or 0
end

function this.combinedCount()
    local n = 0
    local seen = {}
    for _, id in ipairs(aliasList()) do
        local key = tostring(id):lower()
        if not seen[key] then
            seen[key] = true
            n = n + itemCount(id)
        end
    end
    return n
end

function this.convertAliases()
    if not (tes3 and tes3.player and tes3.removeItem and tes3.addItem) then return 0 end
    if tes3.getObject and tes3.getObject(CANONICAL) == nil then return 0 end
    local moved = 0
    for _, id in ipairs(aliasList()) do
        if tostring(id):lower() ~= CANONICAL:lower() then
            local c = itemCount(id)
            if c > 0 then
                tes3.removeItem({ reference = tes3.player, item = id, count = c, playSound = false })
                tes3.addItem({ reference = tes3.player, item = CANONICAL, count = c, playSound = false })
                moved = moved + c
            end
        end
    end
    return moved
end

local function journalReady()
    if not (tes3 and tes3.getJournalIndex) then return false end
    return (tes3.getJournalIndex({ id = QUEST }) or 0) == STAGE
end

local function onInfoFilter(e)
    if not isFetchTopic(e.dialogue) then return end
    local info = e.info
    if not (this.isPromptInfo(info) or this.isGiveOneInfo(info) or this.isGiveTwoInfo(info)) then
        return
    end
    if not journalReady() then return end
    if this.combinedCount() >= 1 then
        this.convertAliases()
    end
    if e.passes then return end
    -- only the prompt: the give-one / give-two lines also require Choice == 1,
    -- which this handler does not test. After convert, those lines pass on their own.
    if this.isPromptInfo(info) and this.combinedCount() >= 1 then
        e.passes = true
    end
end

local function onInfoResponse(e)
    if not isFetchTopic(e.dialogue) then return end
    local info = e.info
    if not (this.isPromptInfo(info) or this.isGiveOneInfo(info) or this.isGiveTwoInfo(info)) then
        return
    end
    if not journalReady() then return end
    this.convertAliases()
end

local function onLoaded()
    aliases = nil
    collectAliases()
end

function this.init()
    if ready then return true end
    if not config.affreshShippingLogEnabled or not config.isAFFreshActive() then
        return false
    end
    event.register(tes3.event.infoFilter, onInfoFilter)
    event.register(tes3.event.infoResponse, onInfoResponse)
    event.register(tes3.event.loaded, onLoaded)
    if tes3.iterateObjects then collectAliases() end
    ready = true
    mwse.log("[mwpluginpatches] AFFresh: any Warehouse Shipping Log counts for Raflod's fetch-a-book quest.")
    return true
end

return this
