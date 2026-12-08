local logInfo = require("suitelog").info
-- Companion Leveler's Ability List shows only the class abilities it teaches (kl_ab_* spells it tracks in its own
-- data), so a companion whose NPC or creature record already carries powers and abilities shows none. This wraps
-- the menu from outside (companionLeveler\menus\abilityList.lua stays as released) and lists the actor's own
-- abilities and powers under an "Innate" heading below Companion Leveler's list, for every companion. Read only:
-- the entries can't be forgotten from this menu. By MW Conflict Tools Team.

local config = require("mwpluginpatches.config")

local this = {}
local MENU = "kl_abList_menu"
local wrapped = false

--- The actor's own abilities and powers (not Companion Leveler's kl_* spells), sorted by name.
function this.innate(reference)
    local out = {}
    local obj = reference and reference.object
    local list = obj and obj.spells
    if not list then return out end
    local kinds = { [tes3.spellType.ability] = "Ability", [tes3.spellType.power] = "Power" }
    pcall(function()
        for _, spell in pairs(list) do
            local kind = spell and kinds[spell.castType]
            if kind and not spell.id:lower():find("^kl_") then
                out[#out + 1] = { name = spell.name or spell.id, kind = kind }
            end
        end
    end)
    table.sort(out, function(a, b) return a.name < b.name end)
    return out
end

-- Adds the Innate section to the open Ability List; the menu is rebuilt each time it opens, so no duplicate check.
function this.addSection(reference)
    local menu = tes3ui.findMenu(tes3ui.registerID(MENU))
    if not menu then return false end
    local block = menu:findChild(tes3ui.registerID("kl_abList_block"))
    local pane = block and block.children[1] and block.children[1].children[1]
    local content = pane and pane.getContentElement and pane:getContentElement()
    if not content then return false end
    local spells = this.innate(reference)
    local heading = content:createLabel({ text = "Innate:" })
    heading.color = tes3ui.getPalette(tes3.palette.headerColor)
    heading.borderTop = 8
    if #spells == 0 then
        content:createLabel({ text = "None" }).color = tes3ui.getPalette(tes3.palette.disabledColor)
    end
    for _, s in ipairs(spells) do
        content:createLabel({ text = string.format("%s (%s)", s.name, s.kind) })
    end
    menu:updateLayout()
    return true
end

function this.init()
    if wrapped then return true end
    if not (config.enabled and config.companionLevelerInnateEnabled and config.isCompanionLevelerInstalled()) then
        return false
    end
    local ok, abList = pcall(require, "companionLeveler.menus.abilityList")
    if not ok or type(abList) ~= "table" or type(abList.createWindow) ~= "function" then
        logInfo("[mwpluginpatches] Companion Leveler: Ability List not found, innate abilities not shown.")
        return false
    end
    local original = abList.createWindow
    abList.createWindow = function(reference, ...)
        local results = { original(reference, ...) }
        local added, err = pcall(this.addSection, reference)
        if not added then logInfo("[mwpluginpatches] Companion Leveler: innate abilities not shown: %s", tostring(err)) end
        return unpack(results)
    end
    wrapped = true
    logInfo("[mwpluginpatches] Companion Leveler: Ability List also shows innate abilities and powers.")
    return true
end

return this
