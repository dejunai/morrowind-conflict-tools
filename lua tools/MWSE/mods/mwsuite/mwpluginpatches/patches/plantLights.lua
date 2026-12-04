local logInfo = require("suitelog").info
-- Plant lights: the level designers lit groups of glowing plants (bc mushrooms, kwama eggs, TR's glowshrooms, ...)
-- with one invisible light each. Graphic Herbalism (GH) shows a picked plant as picked but leaves that light on.
-- Harvest Lights turns a light off only once every plant within 160 units of it is picked, so picking 1 of 3
-- changes nothing, and a plant that can't be reached (inside a big tree) keeps it on for good.
--
-- Here each such light is dimmed by the share of its plants still unpicked: 1 of 3 picked leaves it at 2/3, all
-- picked turns it off, and it comes back as GH regrows them. No light is added, so it costs no frame rate. Only the
-- light's dimmer is changed, in memory: nothing goes into the save.
--
-- Which plants glow is worked out from the game data, not a list: an organic, unscripted container (a GH herb) glows
-- when at least 3 are placed and at least half of them have a light with no mesh and a radius of at most 256
-- (the designers' kind; the big region lights are left alone) within 160 units. The scan of every cell runs once
-- per load order and is kept in MWSE\config\mwpluginpatches_plantlights.json. Harvest Lights should be off: while
-- it is on, this patch doesn't start. No mod's files are edited. By dej (dejunai).

local config = require("mwpluginpatches.config")

local this = {}
this.RADIUS = 160
this.MAX_LIGHT_RADIUS = 256
this.CACHE = "mwpluginpatches_plantlights"

this.glowing = {}                                   -- herb id (lower case) -> true
local lightsOf = setmetatable({}, { __mode = "k" }) -- plant ref -> { light ref, ... } in the loaded cells
local plantsOf = setmetatable({}, { __mode = "k" }) -- light ref -> { plant ref, ... }
local baseDimmer = setmetatable({}, { __mode = "k" }) -- light ref -> its dimmer before we touched it
local active = false

local function log(fmt, ...) logInfo("[mwpluginpatches] " .. fmt, ...) end

local function isHerb(ref)
    local obj = ref.object
    return obj.objectType == tes3.objectType.container and obj.organic == true and obj.script == nil
end

function this.isClusterLight(ref)
    local obj = ref.object
    return obj.objectType == tes3.objectType.light and (obj.mesh == nil or obj.mesh == "")
        and (obj.radius or 0) <= this.MAX_LIGHT_RADIUS and not obj.isNegative and not obj.canCarry
end

local function signature()
    local mods = tes3.getModList and tes3.getModList() or {}
    return string.format("%d:%s", #mods, table.concat(mods, "|"):lower())
end

-- per herb id: how many are placed, and how many of those have a cluster light within RADIUS
function this.scan(cells)
    local placed, lit = {}, {}
    local r2 = this.RADIUS * this.RADIUS
    for _, cell in pairs(cells) do
        local lights, herbs = {}, {}
        for ref in cell:iterateReferences({ tes3.objectType.container, tes3.objectType.light }) do
            if not ref.deleted then
                if isHerb(ref) then herbs[#herbs + 1] = ref
                elseif this.isClusterLight(ref) then lights[#lights + 1] = ref.position end
            end
        end
        for _, h in ipairs(herbs) do
            local id = h.baseObject.id:lower()
            placed[id] = (placed[id] or 0) + 1
            local p = h.position
            for _, l in ipairs(lights) do
                local dx, dy, dz = p.x - l.x, p.y - l.y, p.z - l.z
                if dx * dx + dy * dy + dz * dz <= r2 then
                    lit[id] = (lit[id] or 0) + 1
                    break
                end
            end
        end
    end
    local glowing = {}
    for id, n in pairs(placed) do
        if n >= 3 and (lit[id] or 0) / n >= 0.5 then glowing[id] = true end
    end
    return glowing
end

local function loadGlowing()
    local sig = signature()
    local cached = mwse.loadConfig(this.CACHE)
    if cached and cached.signature == sig and type(cached.glowing) == "table" then
        this.glowing = cached.glowing
        return
    end
    local t0 = os.clock()
    this.glowing = this.scan(tes3.dataHandler.nonDynamicData.cells)
    mwse.saveConfig(this.CACHE, { signature = sig, glowing = this.glowing })
    local n = 0
    for _ in pairs(this.glowing) do n = n + 1 end
    log("Plant lights: %d glowing plant kinds found in %.1f s (kept until the load order changes).", n,
        os.clock() - t0)
end

local function picked(ref)
    return ref.disabled or ref.deleted or (ref.data and ref.data.GH ~= nil) or false
end

function this.dim(light)
    local plants = plantsOf[light]
    local node = light.light
    if not (plants and node) then return end
    local left = 0
    for _, p in ipairs(plants) do
        if not picked(p) then left = left + 1 end
    end
    if baseDimmer[light] == nil then baseDimmer[light] = node.dimmer end
    node.dimmer = baseDimmer[light] * left / #plants
end

-- pair every cluster light in the loaded cells with the glowing plants near it, then dim each
function this.rebuild()
    for k in pairs(lightsOf) do lightsOf[k] = nil end
    for k in pairs(plantsOf) do plantsOf[k] = nil end
    local lights, herbs = {}, {}
    for _, cell in ipairs(tes3.getActiveCells()) do
        for ref in cell:iterateReferences({ tes3.objectType.container, tes3.objectType.light }) do
            if not ref.deleted then
                if isHerb(ref) then
                    if this.glowing[ref.baseObject.id:lower()] then herbs[#herbs + 1] = ref end
                elseif this.isClusterLight(ref) and not ref.disabled then
                    lights[#lights + 1] = ref
                end
            end
        end
    end
    for _, l in ipairs(lights) do
        for _, h in ipairs(herbs) do
            if l.position:distance(h.position) <= this.RADIUS then
                plantsOf[l] = plantsOf[l] or {}
                table.insert(plantsOf[l], h)
                lightsOf[h] = lightsOf[h] or {}
                table.insert(lightsOf[h], l)
            end
        end
    end
    for l in pairs(plantsOf) do this.dim(l) end
end

-- GH reports a pick with containerClosed
function this.onPicked(e)
    for _, l in ipairs(lightsOf[e.reference] or {}) do this.dim(l) end
end

function this.harvestLightsOn()
    if not (lfs and lfs.fileexists and lfs.fileexists("Data Files/MWSE/mods/HarvestLights/main.lua")) then
        return false
    end
    local hl = mwse.loadConfig("HarvestLights")
    return hl == nil or hl.enabled ~= false
end

function this.init()
    if active or not (config.enabled and config.plantLightsEnabled) or not config.isGraphicHerbalismActive() then
        return false
    end
    if this.harvestLightsOn() then
        log("Plant lights: not started, as Harvest Lights is on (turn it off in its Mod Config page, then restart).")
        return false
    end
    active = true
    loadGlowing()
    -- after GH (priority 0) has set its picked and regrown state
    event.register(tes3.event.cellChanged, this.rebuild, { priority = -10 })
    event.register(tes3.event.loaded, this.rebuild, { priority = -10 })
    event.register(tes3.event.calcRestInterrupt, this.rebuild, { priority = -10 })
    event.register(tes3.event.containerClosed, this.onPicked, { priority = -10 })
    return true
end

return this
