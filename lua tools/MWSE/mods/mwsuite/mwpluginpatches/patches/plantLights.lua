local logInfo = require("suitelog").info
-- Plant lights: the level designers lit groups of glowing plants (bc mushrooms, kwama eggs, TR's glowshrooms, ...)
-- with one invisible light each. Graphic Herbalism (GH) shows a picked plant as picked but leaves that light on.
-- Harvest Lights turns a light off only once every plant within 160 units of it is picked, so picking 1 of 3
-- changes nothing, and a plant that can't be reached (inside a big tree) keeps it on for good.
--
-- Here, in a cell with at most PLANT_LIMIT such plants, each unpicked plant gets its own small light (the colour of
-- the designers' light over it, which is turned off); picking it puts that light out, regrowing brings it back.
-- A busier cell (egg mines, crowded caves: hundreds of plants, too many lights) keeps the designers' lights, each
-- dimmed by the share of its plants still unpicked: 1 of 3 picked leaves it at 2/3, all picked turns it off. Lights
-- are attached and dimmed in memory only: nothing goes into the save.
--
-- Which lights belong to plants is worked out in the loaded cells, not from a list: a light with no mesh and a
-- radius under 512 (the designers' kind; the big region lights, 512 and up, are left alone) goes with the organic,
-- unscripted containers (GH herbs) within 160 units of it. (Judging plant kinds once over every cell found none:
-- a cell's herbs aren't loaded until the cell is.) GH harvests on activate and blocks it, so no container opens:
-- a light is dimmed again one frame after one of its plants is activated. Harvest Lights should be off: while it
-- is on, this patch doesn't start. No mod's files are edited. By MW Conflict Tools Team.

local config = require("mwpluginpatches.config")

local this = {}
this.RADIUS = 160
this.MAX_LIGHT_RADIUS = 511   -- under the coast lights (512, 1024); lighting mods raise bc mushrooms' 256 to 300
this.ACTIVATE_PRIORITY = 300                         -- before GH's activate (200), which blocks the event
this.PLANT_LIMIT = 40     -- most lit plants in a cell for one light each (84% of cells in an 833-plugin load order)
this.MIN_PLANT_RADIUS = 72    -- was 48; each plant light is 1.5x its former reach

local lightsOf = setmetatable({}, { __mode = "k" }) -- plant ref -> { light ref, ... } in the loaded cells
local plantsOf = setmetatable({}, { __mode = "k" }) -- light ref -> { plant ref, ... }
local baseDimmer = setmetatable({}, { __mode = "k" }) -- light ref -> its dimmer before we touched it
local perPlant = setmetatable({}, { __mode = "k" })   -- light ref -> true in a quiet cell: its plants carry lights
local lit = setmetatable({}, { __mode = "k" })        -- plant ref -> true while it carries our light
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

local function picked(ref)
    return ref.disabled or ref.deleted or (ref.data and ref.data.GH ~= nil) or false
end

function this.dim(light, why)
    local plants = plantsOf[light]
    local node = light.light
    if not (plants and node) then
        -- diagnostic (2026-12-05: the glow didn't fade in game): a light we can't change says so
        if why then log("Plant lights: %s %s: no light node to dim", why, tostring(light.id)) end
        return
    end
    local left = 0
    for _, p in ipairs(plants) do
        if not picked(p) then left = left + 1 end
    end
    if baseDimmer[light] == nil then baseDimmer[light] = node.dimmer end
    local before = node.dimmer
    if perPlant[light] then
        node.dimmer = 0
        for _, p in ipairs(plants) do this.plantLight(p, light, not picked(p)) end
    else
        node.dimmer = baseDimmer[light] * left / #plants
    end
    if why then
        log("Plant lights: %s %s: %d of %d plants left, dimmer %.2f -> %.2f (radius %s)", why, tostring(light.id), left, #plants,
            before, node.dimmer, tostring(light.object.radius))
    end
end

-- a plant's own light: the designers' light's colour, three-quarters of its reach (1.5x the former half)
function this.plantLight(plant, light, on)
    if not on then
        if lit[plant] then
            if plant.sceneNode then plant:deleteDynamicLightAttachment(true) end   -- an unloaded one took it along
            lit[plant] = nil
        end
        return
    end
    if lit[plant] or not plant.sceneNode then return end
    local src = light.light
    local node = niPointLight.new()
    node.diffuse = src.diffuse
    node.ambient = src.ambient
    node:setRadius(math.max(this.MIN_PLANT_RADIUS, (light.object.radius or 128) * 0.75))
    node.dimmer = baseDimmer[light] or 1
    plant:getOrCreateAttachedDynamicLight(node)
    lit[plant] = true
end

-- pair every cluster light in the loaded cells with the glowing plants near it, then dim each
function this.rebuild()
    for p in pairs(lit) do this.plantLight(p, nil, false) end       -- the quiet cells may have changed
    for k in pairs(lightsOf) do lightsOf[k] = nil end
    for k in pairs(plantsOf) do plantsOf[k] = nil end
    for k in pairs(perPlant) do perPlant[k] = nil end
    local lights, herbs, cellOf = {}, {}, {}
    for _, cell in ipairs(tes3.getActiveCells()) do
        for ref in cell:iterateReferences({ tes3.objectType.container, tes3.objectType.light }) do
            if not ref.deleted then
                if isHerb(ref) then
                    herbs[#herbs + 1] = ref
                    cellOf[ref] = cell
                elseif this.isClusterLight(ref) and not ref.disabled then
                    lights[#lights + 1] = ref
                    cellOf[ref] = cell
                end
            end
        end
    end
    -- herbs in grid squares as wide as the radius, so a light looks only at the nine squares around it
    -- (the same pairs as testing every light against every herb, without the product of the two counts)
    local R = this.RADIUS
    local grid = {}
    for _, h in ipairs(herbs) do
        local p = h.position
        local gx, gy = math.floor(p.x / R), math.floor(p.y / R)
        local row = grid[gx]
        if not row then row = {} grid[gx] = row end
        local sq = row[gy]
        if not sq then sq = {} row[gy] = sq end
        sq[#sq + 1] = h
    end
    for _, l in ipairs(lights) do
        local lp = l.position
        local gx, gy = math.floor(lp.x / R), math.floor(lp.y / R)
        for ax = gx - 1, gx + 1 do
            local row = grid[ax]
            if row then
                for ay = gy - 1, gy + 1 do
                    for _, h in ipairs(row[ay] or {}) do
                        if lp:distance(h.position) <= R then
                            plantsOf[l] = plantsOf[l] or {}
                            table.insert(plantsOf[l], h)
                            lightsOf[h] = lightsOf[h] or {}
                            table.insert(lightsOf[h], l)
                        end
                    end
                end
            end
        end
    end
    -- lit plants per cell: a quiet cell's plants carry their own lights
    local count = {}
    for h in pairs(lightsOf) do count[cellOf[h]] = (count[cellOf[h]] or 0) + 1 end
    local paired, plants, quiet = 0, 0, 0
    for l in pairs(plantsOf) do
        if (count[cellOf[l]] or 0) <= this.PLANT_LIMIT then
            perPlant[l] = true
            quiet = quiet + 1
        end
        this.dim(l)
        paired, plants = paired + 1, plants + #plantsOf[l]
    end
    if not this.pairingLogged then                 -- the same line on every cell change fills the log: once a session
        this.pairingLogged = true
        log("Plant lights: %d cluster light(s) and %d herb(s) in the loaded cells; %d light(s) paired with %d plant(s); "
            .. "%d in quiet cells give each plant its own light (further pairings are not logged)",
            #lights, #herbs, paired, plants, quiet)
    end
end

-- a rest or wait: the pairing of the loaded cells has not changed (it is rebuilt when the cells do), only which
-- plants are picked or regrown, so each paired light is dimmed again from the cached pairs
function this.redim()
    for l in pairs(plantsOf) do this.dim(l) end
end

function this.onPicked(e)
    for _, l in ipairs(lightsOf[e.reference] or {}) do this.dim(l, "picked " .. tostring(e.reference.id) .. ":") end
end

-- GH picks on activate (and blocks it): look again once its state is set
function this.onActivate(e)
    if lightsOf[e.target] then
        local ref = e.target
        timer.delayOneFrame(function() this.onPicked({ reference = ref }) end)
    end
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
    -- after GH (priority 0) has set its picked and regrown state
    event.register(tes3.event.cellChanged, this.rebuild, { priority = -10 })
    event.register(tes3.event.loaded, this.rebuild, { priority = -10 })
    event.register(tes3.event.calcRestInterrupt, this.redim, { priority = -10 })
    event.register(tes3.event.containerClosed, this.onPicked, { priority = -10 })
    event.register(tes3.event.activate, this.onActivate, { priority = this.ACTIVATE_PRIORITY })
    return true
end

return this
