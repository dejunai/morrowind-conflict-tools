local logInfo = require("suitelog").info
-- Abot's Water Life + More QuickLoot: a dead fish is lootable in More QuickLoot's menu, but the menu
-- shows an empty corpse. Abot's fish scripts (ab01wlcrFishFreshScript, ab01wlcrFishSaltScript and
-- ab01wlcrSlaughterFishScript, which also drives the slaughterfish) hand out the fish ingredient when
-- the corpse is activated normally, so More QuickLoot has to stay out of the way. More QuickLoot
-- asks every mod, through its own "herbert:MQL.pick_container" event, which menu to build for the
-- target. A handler at a higher priority than More QuickLoot's own sets block and claim on a dead
-- creature whose script is one of those three, so no menu is built, the tooltip is left alone, and
-- the plain activation reaches Abot's script. Live creatures and every other corpse are untouched.
-- The match is on the creature's script, not its id, because Abot's plugin also puts its script on
-- vanilla slaughterfish. Event driven only (nothing per frame, no logging while playing); neither
-- mod's files are edited. By MW Conflict Tools Team.

local config = require("mwpluginpatches.config")

local this = {}
local registered = false

this.EVENT = "herbert:MQL.pick_container"
this.PRIORITY = 1000
this.SCRIPTS = {
    ab01wlcrfishfreshscript = true,
    ab01wlcrfishsaltscript = true,
    ab01wlcrslaughterfishscript = true,
}

local function get(t, k)
    if t == nil then return nil end
    local ok, v = pcall(function() return t[k] end)
    if ok then return v end
    return nil
end

local function scriptId(obj)
    local script = get(obj, "script")
    local id = get(script, "id")
    if type(id) == "string" then return id:lower() end
    return nil
end

function this.isFishCorpse(ref)
    if get(ref, "isDead") ~= true then return false end
    local id = scriptId(get(ref, "baseObject")) or scriptId(get(ref, "object"))
    return id ~= nil and this.SCRIPTS[id] == true
end

function this.activeNow()
    return config.enabled == true and config.abotFishQuickLootEnabled == true
end

function this.onPickContainer(e)
    if not this.activeNow() then return end
    if not e or not this.isFishCorpse(e.ref) then return end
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
