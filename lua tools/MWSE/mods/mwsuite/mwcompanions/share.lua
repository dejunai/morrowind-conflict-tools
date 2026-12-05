--[[
mwcompanions share: in a living NPC's inventory (Companion Share), what it wears is framed the way your own
inventory frames your equipped items (menu_icon_equip / menu_icon_magic_equip), so under a robe you can still tell
which cuirass of several it chose. An armor tooltip there gives the rating from the NPC's armor skill, not yours.
Pickpocketing is left alone.
]]
local config = require("mwcompanions.config")

local this = {}

local EQUIP = "Textures\\menu_icon_equip.dds"
local MAGIC_EQUIP = "Textures\\menu_icon_magic_equip.dds"

--- the NPC whose inventory the menu shows, if it's a living actor's share
function this.owner(menu)
    if not (config.enabled and config.shareEquipped and menu) then return nil end
    if menu:getPropertyInt("MenuContents_PickPocket") == 1 then return nil end
    local ref = menu:getPropertyObject("MenuContents_ObjectRefr")
    local mob = ref and ref.mobile
    if not mob or mob.isDead then return nil end
    return ref
end

local function find(el, prefix)
    if el.text and el.text:sub(1, #prefix) == prefix then return el end
    for _, child in ipairs(el.children or {}) do
        local hit = find(child, prefix)
        if hit then return hit end
    end
end

--- rewrites the tooltip's armor rating with the owner's; returns the rating written
function this.rateFor(tooltip, item, owner)
    if not (tooltip and item.objectType == tes3.objectType.armor) then return nil end
    local prefix = tes3.findGMST(tes3.gmst.sArmorRating).value
    local label = find(tooltip, prefix)
    if not label then return nil end
    local rating = math.floor(item:calculateArmorRating(owner.mobile))
    label.text = string.format("%s: %d", prefix, rating)
    return rating
end

function this.onTileUpdated(e)
    local owner = this.owner(e.menu)
    if not owner then return end
    if owner.object:hasItemEquipped(e.item, e.itemData) then
        e.element.contentPath = e.item.enchantment and MAGIC_EQUIP or EQUIP
    end
    if e.item.objectType == tes3.objectType.armor then
        local item = e.item
        e.element:registerAfter("help", function()
            local menu = tes3ui.findMenu("MenuContents")
            local who = this.owner(menu)
            if who then pcall(this.rateFor, tes3ui.findHelpLayerMenu("HelpMenu"), item, who) end
        end)
    end
end

function this.register()
    event.register(tes3.event.itemTileUpdated, this.onTileUpdated, { filter = "MenuContents" })
end

return this
