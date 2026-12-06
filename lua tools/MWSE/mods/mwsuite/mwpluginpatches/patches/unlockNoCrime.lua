local logInfo = require("suitelog").info
-- Locked doors and containers the player may freely unlock: a short tooltip line says unlocking is not a crime.
-- Owned locks are left alone (MCP may already name the owner; Essential Indicators may colour the crosshair).
-- No mod's files are edited. By MW Conflict Tools Team.

local config = require("mwpluginpatches.config")

local this = {}
local idLine = tes3ui.registerID("MWCT_UnlockNoCrime")
local TEXT_UNOWNED = "Not owned: no crime to unlock"
local TEXT_ACCESS = "No crime to unlock"

local function isDoorOrContainer(obj)
    if not obj then return false end
    local t = obj.objectType
    return t == tes3.objectType.door or t == tes3.objectType.container
end

local function isLocked(ref)
    local node = ref and ref.lockNode
    -- lockNode is also present on a trapped but unlocked object; only a locked one counts
    return node and node.locked == true
end

local function hasAccess(ref)
    local ok, allowed = pcall(function()
        return tes3.hasOwnershipAccess({ target = ref })
    end)
    return ok and allowed == true
end

local function getOwner(ref)
    local ok, owner = pcall(function()
        return tes3.getOwner({ reference = ref })
    end)
    if ok then return owner end
end

-- the paired door in the destination cell, if that cell can be read without loading it
local function oppositeDoor(ref)
    local dest = ref.destination
    local cell = dest and dest.cell
    if not cell then return end
    local found
    local ok = pcall(function()
        for door in cell:iterateReferences(tes3.objectType.door) do
            local back = door.destination
            if back and back.cell == ref.cell then
                found = door
                break
            end
        end
    end)
    if ok then return found end
end

-- nil if the line should not be shown; otherwise the tooltip text
function this.tooltipText(ref)
    if not ref or not isDoorOrContainer(ref.object) or not isLocked(ref) then
        return
    end
    if not hasAccess(ref) then
        return
    end
    local other = oppositeDoor(ref)
    if other and not hasAccess(other) then
        return
    end
    if getOwner(ref) or (other and getOwner(other)) then
        return TEXT_ACCESS
    end
    return TEXT_UNOWNED
end

function this.onTooltip(e)
    if not (config.enabled and config.unlockNoCrimeTooltipEnabled) then return end
    if not e.tooltip or not e.reference then return end
    local text = this.tooltipText(e.reference)
    if not text then return end
    if e.tooltip:findChild(idLine) then return end
    local label = e.tooltip:createLabel({ id = idLine, text = text })
    if label then label.wrapText = true end
    if e.tooltip.updateLayout then e.tooltip:updateLayout() end
end

function this.init()
    event.register(tes3.event.uiObjectTooltip, this.onTooltip)
    return true
end

return this
