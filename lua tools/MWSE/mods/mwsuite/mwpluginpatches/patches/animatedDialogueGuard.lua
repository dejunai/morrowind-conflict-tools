-- Animated Dialogue: its particle, storm and flicker passes keep the particle controllers and lights they found
-- when a dialogue starts, and update them on every render frame of the dialogue, the opening camera move included.
-- A particle node the engine takes out of the scene while the menu is open (Samarys Tomb Guard, 2026-12-06: his
-- greeting runs StartCombat Player, so the torch flame in his hand, a SuperSpray particle node, is detached) keeps
-- living in that cache with no parent, and its next update reads the missing parent's transform and crashes
-- (Morrowind.exe+0x2e80ac). While MenuDialog is open, a render handler that runs before Animated Dialogue's drops
-- each cached particle controller whose target is gone or has no parent, each particle entry whose reference or
-- scene node is no longer live, and each flicker light with no parent; the same pass runs once right after
-- Animated Dialogue's dialogueStarted. Only property reads, each inside pcall; nothing runs outside dialogue.
-- If Animated Dialogue's tables are not where expected, one log line and nothing else. Animated Dialogue's files
-- are not edited. By MW Conflict Tools Team.
local config = require("mwpluginpatches.config")
local logInfo = require("suitelog").info

local this = {}
this.RENDER_PRIORITY = 1000        -- Animated Dialogue's render handlers use the default (0)
this.STARTED_PRIORITY = -1000      -- after Animated Dialogue's own dialogueStarted handlers have filled their tables
this.LOG_CAP = 50
this.STARTED_EVENT = "tauer.animatedDialogue.dialogueStarted"
this.MODULES = {
    particles = "tauer.animated-dialogue.services.particles.particleController",
    storms = "tauer.animated-dialogue.services.weather.weatherStormController",
    flicker = "tauer.animated-dialogue.services.lights.lightFlickerController",
}

local active, registered, failedLogged = false, false, false
this.logged = 0
this.dropped = 0

local function log(fmt, ...) logInfo("[mwpluginpatches] Animated Dialogue guard: " .. fmt, ...) end

local function drop(what, name)
    this.dropped = this.dropped + 1
    if this.logged < this.LOG_CAP then
        this.logged = this.logged + 1
        log("dropped %s %s before Animated Dialogue updated it%s", what, tostring(name),
            this.logged == this.LOG_CAP and " (further drops are not logged)" or "")
    end
end

local function get(t, k)
    if t == nil then return nil end
    local ok, v = pcall(function() return t[k] end)
    if ok then return v end
    return nil
end

local function refName(ref)
    local ok, id = pcall(function() return ref.id end)
    return ok and id or "?"
end

-- a reference with a scene node, not deleted or disabled; nil when it can't be read
function this.liveSceneNode(ref)
    if ref == nil then return nil end
    local ok, node = pcall(function()
        if ref.deleted or ref.disabled then return nil end
        return ref.sceneNode
    end)
    if ok then return node end
    return nil
end

-- a controller whose target is still in the scene: the target and its parent are there
function this.controllerOk(controller)
    local target = get(controller, "target")
    if target == nil then return false end
    return get(target, "parent") ~= nil
end

-- drops the bad controllers from a list in place; returns how many are left
function this.pruneControllers(list, owner)
    if type(list) ~= "table" then return 0 end
    for i = #list, 1, -1 do
        if not this.controllerOk(list[i]) then
            local target = get(list[i], "target")
            drop("a particle controller", (target and get(target, "name") or "with no target") .. " on " .. owner)
            table.remove(list, i)
        end
    end
    return #list
end

function this.modules()
    local m = {}
    for key, name in pairs(this.MODULES) do
        local mod = package.loaded[name]
        if type(mod) == "table" then m[key] = mod end
    end
    return m
end

-- false when Animated Dialogue's tables are not where expected
function this.validate()
    local m = this.modules()
    local particles, flicker = m.particles, m.flicker
    if (particles and type(particles.entries) ~= "table") or (flicker and type(flicker.lights) ~= "table")
        or (m.storms and m.storms.stormControllers ~= nil and type(m.storms.stormControllers) ~= "table")
        or not (particles or flicker or m.storms) then
        return false
    end
    if particles then
        local entries = particles.entries
        for i = #entries, 1, -1 do
            local entry = entries[i]
            local ref = get(entry, "reference")
            local node = this.liveSceneNode(ref)
            if node == nil then
                drop("a particle entry", refName(ref))
                table.remove(entries, i)
            elseif node == get(entry, "sceneNode") then
                -- a changed scene node is resolved again by Animated Dialogue from the live node
                if this.pruneControllers(get(entry, "controllers"), refName(ref)) == 0 then
                    table.remove(entries, i)
                end
            end
        end
    end
    if m.storms and type(m.storms.stormControllers) == "table" then
        this.pruneControllers(m.storms.stormControllers, "the storm")
    end
    if flicker then
        local lights = flicker.lights
        for i = #lights, 1, -1 do
            local entry = lights[i]
            local ref = get(entry, "reference")
            local light = get(entry, "light")
            if this.liveSceneNode(ref) == nil or light == nil or get(light, "parent") == nil then
                drop("a flicker light", refName(ref))
                table.remove(lights, i)
            end
        end
    end
    return true
end

local function failSafe()
    if not failedLogged then
        failedLogged = true
        log("Animated Dialogue's particle and light tables were not found; this guard does nothing.")
    end
    this.stopRender()
    active = false
end

function this.onRender()
    if not active then return end
    local ok, fine = pcall(this.validate)
    if not ok or not fine then failSafe() end
end

function this.onDialogueStarted()
    this.onRender()
end

function this.stopRender()
    if registered then
        registered = false
        event.unregister(tes3.event.render, this.onRender, { priority = this.RENDER_PRIORITY })
    end
end

function this.onMenuDialogClosed()
    this.stopRender()
end

function this.onMenuDialog(e)
    if not active then return end
    if not registered then
        registered = true
        event.register(tes3.event.render, this.onRender, { priority = this.RENDER_PRIORITY })
    end
    if e and e.newlyCreated and e.element then
        e.element:registerAfter(tes3.uiEvent.destroy, this.onMenuDialogClosed)
    end
end

function this.init()
    if active or not config.animatedDialogueGuardEnabled or not config.isAnimatedDialogueActive() then
        return false
    end
    active = true
    event.register(tes3.event.uiActivated, this.onMenuDialog, { filter = "MenuDialog" })
    event.register(tes3.event.loaded, this.stopRender)
    event.register(this.STARTED_EVENT, this.onDialogueStarted, { priority = this.STARTED_PRIORITY })
    log("particle controllers and flicker lights Animated Dialogue cached are checked each frame while MenuDialog is open.")
    return true
end

return this
