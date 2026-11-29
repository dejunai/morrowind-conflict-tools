-- Immersive Travel (rfuzzo) adds a "Take me to..." button on the
-- dialogue menu for caravaners, shipmasters, and other guides. That
-- button is added whenever the speaker has travel destinations, even
-- if a Service Refusal info would block vanilla travel -- Sorry We're
-- Closed night hours, and vanilla cases such as Blatta Hateria before
-- the Holamayan trip. Here, Immersive Travel's files are not edited.
-- If any Service Refusal info passes the engine filter for that NPC
-- in the travel-service context, the Take me to... button is removed
-- and a click, if one still happens, shows a generic refusal line
-- instead of the travel menu.
--
-- The refusal info's text is never read. Reading an info's text raises
-- MWSE's infoGetText, and Hide the Skooma answers that event for 16
-- Service Refusal infos by taking the player's skooma and moon sugar
-- for the rest of the conversation. Matching uses only the engine
-- filter (dialogue:getInfo, or info:filter), which does not read text.
-- By dej (dejunai).

local config = require("mwpluginpatches.config")

local this = {}
local active = false

this.BUTTON_ID = "rf_id_travel_button"
this.DIALOGUE_ID = "Service Refusal"
this.HOOK_PROPERTY = "mwpluginpatches_hoursHooked"
-- shown on a leftover click; %s is the speaker's name (the info's own text is never read, see above)
this.REFUSAL_TEXT = "%s won't take you anywhere right now."
this.FALLBACK_TEXT = "No one will take you anywhere right now."
this.MENU_PRIORITY = -100

function this.activeNow()
    return config.enabled == true
        and config.immersiveTravelHoursEnabled == true
        and config.isImmersiveTravelInstalled() == true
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
    -- never test .text here: on a real info that read raises infoGetText
    if type(list) == "table" and (list.filter or list.sourceMod or list.id) then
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

-- First Service Refusal info the engine would use for a Travel click,
-- from any plugin. dialogue:getInfo is preferred; a manual walk is the fallback.
function this.findRefusalInfo(mobileOrRef)
    local dialogue = this.getServiceRefusalDialogue()
    if not dialogue then return nil end
    local actor, reference = actorAndReference(mobileOrRef)
    local subject = reference or actor
    if not subject then return nil end
    if type(dialogue.getInfo) == "function" then
        local ok, info = pcall(function()
            return dialogue:getInfo({ actor = subject, context = this.serviceTravelContext() })
        end)
        if ok and info then return info end
    end
    local found
    eachInfo(dialogue, function(info)
        if this.infoApplies(info, actor, reference, dialogue) then
            found = info
            return true
        end
    end)
    return found
end

-- Older name, kept so earlier tests or callers still resolve.
this.findClosedInfo = this.findRefusalInfo

-- The line for a leftover click. Deliberately not the refusal info's text (see the header): the
-- speaker's name, read from the actor, never from the info.
function this.refusalText(mobileOrRef)
    local actor = actorAndReference(mobileOrRef)
    local ok, name = pcall(function() return actor and actor.name end)
    if ok and type(name) == "string" and name ~= "" then
        return string.format(this.REFUSAL_TEXT, name)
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
    local info = this.findRefusalInfo(mobileOrRef)
    if not info then return end
    this.showRefusal(this.refusalText(mobileOrRef))
    return false
end

local function hookClick(button, mobile)
    if not button or button.getPropertyBool and button:getPropertyBool(this.HOOK_PROPERTY) then
        return
    end
    if type(button.registerBefore) == "function" then
        button:registerBefore("mouseClick", function()
            return this.onTravelClick(mobile)
        end)
    end
    if type(button.setPropertyBool) == "function" then
        button:setPropertyBool(this.HOOK_PROPERTY, true)
    end
end

local function removeButton(menu, button)
    if not button then return end
    if type(button.destroy) == "function" then
        pcall(function() button:destroy() end)
        if type(menu.updateLayout) == "function" then
            pcall(function() menu:updateLayout() end)
        end
        return
    end
    button.visible = false
    button.disabled = true
end

function this.onMenuDialog(e)
    if not this.activeNow() then return end
    if not e or not e.element then return end
    local menu = e.element
    if type(menu.findChild) ~= "function" then return end
    local button = menu:findChild(this.BUTTON_ID)
    if not button then return end
    local mobile
    if type(menu.getPropertyObject) == "function" then
        mobile = menu:getPropertyObject("PartHyperText_actor")
    end
    hookClick(button, mobile)
    local info = this.findRefusalInfo(mobile)
    if not info then return end
    removeButton(menu, button)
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
    mwse.log("[mwpluginpatches] Immersive Travel: Take me to... is hidden when a Service Refusal info matches the speaker. Immersive Travel's files are not edited.")
    return true
end

return this