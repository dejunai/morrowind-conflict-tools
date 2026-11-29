-- Immersive Travel (rfuzzo) adds a "Take me to..." button on the
-- dialogue menu for caravaners, shipmasters, and other guides. Sorry
-- We're Closed (Povuh) makes vanilla travel follow night hours through
-- Service Refusal dialogue, but that button stays available. Here,
-- neither mod's files are edited. When both are installed and Sorry
-- We're Closed would refuse service for that NPC at the current hour,
-- a click on Take me to... shows that refusal line instead of the
-- travel menu. The hours, exceptions, and any Night Travel switch
-- come from Sorry We're Closed's own dialogue. By dej (dejunai).

local config = require("mwpluginpatches.config")

local this = {}
local active = false

this.BUTTON_ID = "rf_id_travel_button"
this.DIALOGUE_ID = "Service Refusal"
this.PLUGIN_NEEDLE = "sorry we're closed"
this.HOOK_PROPERTY = "mwpluginpatches_hoursHooked"
this.FALLBACK_TEXT = "It's too late for that. Come back in the morning."
this.MENU_PRIORITY = -100

function this.pluginNameMatches(name)
    if type(name) ~= "string" then return false end
    return string.find(string.lower(name), this.PLUGIN_NEEDLE, 1, true) ~= nil
end

function this.isFromSorryWereClosed(info)
    return info ~= nil and this.pluginNameMatches(info.sourceMod)
end

function this.activeNow()
    return config.enabled == true
        and config.immersiveTravelHoursEnabled == true
        and config.isImmersiveTravelInstalled() == true
        and config.isSorryWereClosedActive() == true
end

function this.serviceTravelContext()
    local ctx = tes3 and tes3.dialogueFilterContext
    if type(ctx) == "table" and type(ctx.serviceTravel) == "number" then
        return ctx.serviceTravel
    end
    return 14
end

function this.getServiceRefusalDialogue()
    if not (tes3 and tes3.findDialogue) then return nil end
    local typ = tes3.dialogueType and tes3.dialogueType.service
    local page = tes3.dialoguePage and tes3.dialoguePage.service and tes3.dialoguePage.service.serviceRefusal
    local ok, dialogue = pcall(tes3.findDialogue, {
        topic = this.DIALOGUE_ID,
        type = typ,
        page = page,
    })
    if ok and dialogue then return dialogue end
    ok, dialogue = pcall(tes3.findDialogue, { topic = this.DIALOGUE_ID })
    if ok then return dialogue end
    return nil
end

local function eachInfo(dialogue, fn)
    if not dialogue or not dialogue.info then return end
    local list = dialogue.info
    local ok, n = pcall(function() return #list end)
    if ok and type(n) == "number" and n > 0 then
        for i = 1, n do
            local info = list[i]
            if info and fn(info) then return end
        end
        return
    end
    if type(tes3) == "table" and type(tes3.iterate) == "function" then
        local iterOk, stopped = pcall(function()
            for info in tes3.iterate(list) do
                if info and fn(info) then return true end
            end
        end)
        if iterOk and stopped then return end
    end
    if type(list) == "table" and (list.filter or list.sourceMod or list.text) then
        local node = list
        local seen = 0
        while node and seen < 10000 do
            seen = seen + 1
            if fn(node) then return end
            node = node.nextIn or node.next
        end
    end
end

local function actorAndReference(mobileOrRef)
    if not mobileOrRef then return nil, nil end
    if mobileOrRef.reference then
        local ref = mobileOrRef.reference
        local npc = ref.baseObject or ref.object or mobileOrRef.object
        return npc, ref
    end
    if mobileOrRef.object or mobileOrRef.baseObject then
        local npc = mobileOrRef.baseObject or mobileOrRef.object
        return npc, mobileOrRef
    end
    return mobileOrRef, mobileOrRef
end

function this.infoApplies(info, actor, reference, dialogue)
    if not info or type(info.filter) ~= "function" then return false end
    local source = this.serviceTravelContext()
    local ok, passes = pcall(function()
        return info:filter(actor, reference, source, dialogue)
    end)
    return ok and passes == true
end

function this.findClosedInfo(mobileOrRef)
    local dialogue = this.getServiceRefusalDialogue()
    if not dialogue then return nil end
    local actor, reference = actorAndReference(mobileOrRef)
    if not actor then return nil end
    local found
    eachInfo(dialogue, function(info)
        if this.isFromSorryWereClosed(info) and this.infoApplies(info, actor, reference, dialogue) then
            found = info
            return true
        end
    end)
    return found
end

function this.refusalText(info)
    if info and type(info.text) == "string" and info.text ~= "" then
        return info.text
    end
    return this.FALLBACK_TEXT
end

function this.showRefusal(text)
    if type(text) ~= "string" or text == "" then
        text = this.FALLBACK_TEXT
    end
    if tes3 and tes3.messageBox then
        tes3.messageBox(text)
    end
end

function this.onTravelClick(mobileOrRef)
    if not this.activeNow() then return end
    local info = this.findClosedInfo(mobileOrRef)
    if not info then return end
    this.showRefusal(this.refusalText(info))
    return false
end

local function hookButton(menu, mobile)
    if not menu or type(menu.findChild) ~= "function" then return false end
    local button = menu:findChild(this.BUTTON_ID)
    if not button then return false end
    if button.getPropertyBool and button:getPropertyBool(this.HOOK_PROPERTY) then
        return true
    end
    if type(button.registerBefore) == "function" then
        button:registerBefore("mouseClick", function()
            return this.onTravelClick(mobile)
        end)
    end
    if type(button.setPropertyBool) == "function" then
        button:setPropertyBool(this.HOOK_PROPERTY, true)
    end
    return true
end

function this.onMenuDialog(e)
    if not this.activeNow() then return end
    if not e or not e.element then return end
    local menu = e.element
    local mobile
    if type(menu.getPropertyObject) == "function" then
        mobile = menu:getPropertyObject("PartHyperText_actor")
    end
    hookButton(menu, mobile)
end

function this.init()
    if active then
        return true
    end
    if not this.activeNow() then
        return false
    end
    if type(event) ~= "table" or type(event.register) ~= "function" then
        return false
    end
    event.register("uiActivated", this.onMenuDialog, { filter = "MenuDialog", priority = this.MENU_PRIORITY })
    active = true
    mwse.log("[mwpluginpatches] Immersive Travel: Take me to... follows Sorry We're Closed service hours. Neither mod's files are edited.")
    return true
end

return this
