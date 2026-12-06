local logInfo = require("suitelog").info
-- Shrine blessing boxes ("What blessing do you ask for?") from any mod's shrine script:
--   * a box with no Cancel gets one; it closes the box and sets the shrine's QuestionState back to 0, the
--     variable every shrine script made from the vanilla template waits on (no QuestionState: no Cancel, since
--     the shrine could not be asked again);
--   * a button named like a spell (by name or ID) shows that spell's tooltip on hover.
-- No mod's files are edited. By MW Conflict Tools Team.

local config = require("mwpluginpatches.config")

local this = {}
local idMessage = tes3ui.registerID("MenuMessage_message")
-- the engine's ids (read from Morrowind.exe): the button row is MenuMessage_button_layout, each button is MenuMessage_button;
-- there is no MenuMessage_button_0
local idLayout = tes3ui.registerID("MenuMessage_button_layout")
local idButton = tes3ui.registerID("MenuMessage_button")
local idCancel = tes3ui.registerID("MenuMessage_CancelButton")   -- Right Click Menu Exit presses this one
local lastActivated
local spellsByName

local function spellFor(text)
    local obj = tes3.getObject(text)
    if obj and obj.objectType == tes3.objectType.spell then return obj end
    if not spellsByName then
        spellsByName = {}
        for spell in tes3.iterateObjects(tes3.objectType.spell) do
            if spell.name then spellsByName[spell.name:lower()] = spellsByName[spell.name:lower()] or spell end
        end
    end
    return spellsByName[text:lower()]
end

local function shrineState(ref)
    local ok, ctx = pcall(function() return ref.context end)
    if ok and ctx then
        local ok2, v = pcall(function() return ctx.QuestionState end)
        if ok2 and v ~= nil then return ctx end
    end
end

function this.onActivate(e)
    if e.activator == tes3.player then lastActivated = e.target end
end

function this.onMenuMessage(e)
    if not e.newlyCreated then return end
    local menu = e.element
    local msg = menu:findChild(idMessage)
    if not (msg and msg.text and msg.text:lower():find("blessing")) then return end
    local row = menu:findChild(idLayout)
    if not row then
        local first = menu:findChild(idButton)
        row = first and first.parent
    end
    if not row then return end
    local hasCancel = false
    for _, b in ipairs(row.children) do
        local text = b.text
        if text and text ~= "" then
            if text:lower() == "cancel" or text:lower() == "no" then hasCancel = true end   -- a way out already
            local spell = spellFor(text)
            if spell then
                b:register(tes3.uiEvent.help, function() tes3ui.createTooltipMenu({ spell = spell }) end)
            end
        end
    end
    local ref = lastActivated
    local ctx = ref and shrineState(ref)
    if not hasCancel and ctx then
        local cancel = row:createButton({ id = idCancel, text = "Cancel" })
        cancel:register(tes3.uiEvent.mouseClick, function()
            local c = shrineState(ref)
            if c then c.QuestionState = 0 end
            menu:destroy()
            tes3ui.leaveMenuMode()
        end)
    end
    menu:updateLayout()
end

function this.init()
    if not (config.enabled and config.shrineMenusEnabled) then return false end
    event.register(tes3.event.activate, this.onActivate, { priority = -1000 })
    event.register(tes3.event.uiActivated, this.onMenuMessage, { filter = "MenuMessage" })
    return true
end

return this
