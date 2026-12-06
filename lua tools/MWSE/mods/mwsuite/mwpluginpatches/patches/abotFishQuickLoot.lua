local logInfo = require("suitelog").info
-- Abot's Water Life + More QuickLoot: a dead Water Life creature is lootable in More QuickLoot's
-- menu, but the menu shows an empty corpse (fish, crabs, dreugh, ducks, the TR addon's sea life,
-- drowned corpses, and the rest). Abot's scripts hand out the loot when the corpse is activated
-- normally, so More QuickLoot has to stay out of the way. More QuickLoot asks every mod, through
-- its own "herbert:MQL.pick_container" event, which menu to build for the target. A handler at a
-- higher priority than More QuickLoot's own sets block and claim on a dead creature defined by
-- Abot's Water Life, so no menu is built, the tooltip is left alone, and the plain activation
-- reaches Abot's script. The match is on the creature record, not a filename: its sourceMod is
-- abotWaterLife.esm or abotWaterLifeTRaddon.esp (case-insensitive), or its id starts with ab01wl
-- or ab01TR, or its script id starts with ab01wl (the last covers vanilla slaughterfish and dreugh
-- that Abot overwrites, and a Water Life creature a later patch last-modified, because sourceMod
-- names the last plugin to change the record). The bare ab01 prefix is not used: Abot's birds and
-- guars share it. Live creatures and every other corpse are untouched. Event driven only (nothing
-- per frame, no logging while playing); neither mod's files are edited. By MW Conflict Tools Team.

local config = require("mwpluginpatches.config")

local this = {}
local registered = false

this.EVENT = "herbert:MQL.pick_container"
this.PRIORITY = 1000
this.MODS = {
    ["abotwaterlife.esm"] = true,
    ["abotwaterlifetraddon.esp"] = true,
}

local function get(t, k)
    if t == nil then return nil end
    local ok, v = pcall(function() return t[k] end)
    if ok then return v end
    return nil
end

local function lower(s)
    if type(s) ~= "string" then return nil end
    return s:lower()
end

local function scriptId(obj)
    local id = get(get(obj, "script"), "id")
    return lower(id)
end

local function objectId(obj)
    return lower(get(obj, "id"))
end

local function sourceMod(obj)
    return lower(get(obj, "sourceMod"))
end

function this.isWaterLifeCreature(obj)
    local src = sourceMod(obj)
    if src and this.MODS[src] == true then return true end
    local id = objectId(obj)
    if id and (id:sub(1, 6) == "ab01wl" or id:sub(1, 6) == "ab01tr") then return true end
    local sid = scriptId(obj)
    if sid and sid:sub(1, 6) == "ab01wl" then return true end
    return false
end

function this.isWaterLifeCorpse(ref)
    if get(ref, "isDead") ~= true then return false end
    return this.isWaterLifeCreature(get(ref, "baseObject"))
        or this.isWaterLifeCreature(get(ref, "object"))
end

function this.activeNow()
    return config.enabled == true and config.abotFishQuickLootEnabled == true
end

function this.onPickContainer(e)
    if not this.activeNow() then return end
    if not e or not this.isWaterLifeCorpse(e.ref) then return end
    e.block = true
    e.claim = true
end

function this.isRegistered()
    return registered
end

function this.init()
    if registered then return this.activeNow() end
    if not config.enabled then return false end
    if type(config.isAbotFishQuickLootActive) == "function" and not config.isAbotFishQuickLootActive() then
        return false
    end
    if type(event) ~= "table" or type(event.register) ~= "function" then
        return false
    end
    local filter = tes3 and tes3.objectType and tes3.objectType.creature
    event.register(this.EVENT, this.onPickContainer, { filter = filter, priority = this.PRIORITY })
    registered = true
    return this.activeNow()
end

return this
