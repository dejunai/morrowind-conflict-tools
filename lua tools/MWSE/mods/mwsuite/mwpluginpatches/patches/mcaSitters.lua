-- Morrowind Comes Alive bar sitters (MCA.esm, script MCA_sitters).
--
-- 1. Facing. Small QoL Improvements ("faceMe") sets e.target.facing toward the
--    player in its activate handler. A seated pose is rooted off the actor's
--    origin (MCA's bar-drinker pelvis is about 24 units behind it), so turning
--    swings the body off its stool, and the new facing is saved. The facing is
--    remembered at activate priority 10000 and put back at -10000, after any
--    default-priority handler, and once more when the menu closes. Activation
--    is not blocked, so pickpocketing and other activate handlers still run.
--    Covered: MCA sitters, and any NPC with its own animation file that stays
--    put (Wander distance 0, or no AI package).
--
-- 2. Seat height. MCA places its eaters (AM\AM_Eater.nif) at floor height, a
--    few units from an MCA stool or bench, for the original Animated Morrowind
--    eater pose, which lifts the pelvis about 53 units above the origin and has
--    Idle2-Idle4. Animated Morrowind - Danae's Edits and Repopulated Morrowind
--    ship a different AM\xAM_Eater.kf under the same name: only Idle and Idle2,
--    with the pelvis about 11 units above the origin (the origin is the seat).
--    When that version wins, MCA's eaters sit on the floor with the stool
--    through them. An MCA eater whose own animation has Idle2 but neither Idle3
--    nor Idle4 is moved up onto the seat top of the nearest stool or bench
--    within SEAT_RADIUS, and its Wander idles are set to Idle2 only, the one
--    seated idle that animation has. If MCA's own eater is deployed (Idle3 or
--    Idle4 present), nothing is changed. Drinkers (MCA\MCA_AM_SitBar.nif) have
--    one version and are left alone.
--
-- Runs once per sitter, one frame after mobileActivated, and on loaded for
-- actors already in the active cells. Nothing runs per frame. MCA's files are
-- not edited. By dej (dejunai).

local config = require("mwpluginpatches.config")

local this = {}

this.SITTER_SCRIPT = "mca_sitters"
this.SEAT_MESHES = { ["am\\am_eater.nif"] = true }
this.SEAT_WORDS = { "stool", "bench", "chair", "seat" }
this.SEAT_RADIUS = 16      -- MCA eaters stand 2-15 units from their seat; drinkers about 19
this.SEAT_MIN_RISE = 8     -- a seat top less than this above the origin: already seated
this.SEAT_MAX_RISE = 70    -- a seat top higher than this above the origin is not a seat for it
this.CUSTOM_LAYER = 2      -- tes3animationData layer for an actor's own animation
this.PRIORITY_SAVE = 10000
this.PRIORITY_RESTORE = -10000

this.savedFacing = setmetatable({}, { __mode = "k" })
this.seatDone = setmetatable({}, { __mode = "k" })
this.logged = {}

local function logOnce(key, fmt, ...)
    if this.logged[key] then return end
    this.logged[key] = true
    mwse.log("[mwpluginpatches] " .. fmt, ...)
end

local function lower(s)
    if type(s) ~= "string" then return "" end
    return string.lower(s)
end

local function facingOn()
    return config.enabled == true and config.mcaSitterFacingEnabled == true
end

local function seatOn()
    return config.enabled == true and config.mcaSitterSeatEnabled == true
end

local function isNpc(ref)
    local obj = ref and ref.object
    return obj ~= nil and tes3.objectType ~= nil and obj.objectType == tes3.objectType.npc
end

local function baseOf(ref)
    if not ref then return nil end
    local ok, base = pcall(function() return ref.baseObject end)
    if ok and base then return base end
    return ref.object
end

function this.isMcaSitter(ref)
    if not isNpc(ref) then return false end
    local base = baseOf(ref)
    local script = base and base.script
    if not script then
        script = ref.object and ref.object.script
    end
    return script ~= nil and lower(script.id) == this.SITTER_SCRIPT
end

local function meshOf(ref)
    local base = baseOf(ref)
    local mesh = base and base.mesh
    if (mesh == nil or mesh == "") and ref and ref.object then mesh = ref.object.mesh end
    return lower(mesh):gsub("/", "\\")
end

local function activePackage(mobile)
    local planner = mobile and mobile.aiPlanner
    if not planner or type(planner.getActivePackage) ~= "function" then return nil end
    local ok, pkg = pcall(planner.getActivePackage, planner)
    if ok then return pkg end
    return nil
end

-- An NPC held in place by its own pose: MCA sitter, or own animation file and
-- Wander distance 0 (or no AI package).
function this.isPosed(ref)
    if not isNpc(ref) then return false end
    if this.isMcaSitter(ref) then return true end
    if meshOf(ref) == "" then return false end
    local mobile = ref.mobile
    if not mobile then return false end
    local pkg = activePackage(mobile)
    if pkg == nil then return true end
    local wander = tes3.aiPackage and tes3.aiPackage.wander
    return wander ~= nil and pkg.type == wander and (tonumber(pkg.distance) or 0) == 0
end

local function aliveTarget(e)
    if not e or e.activator ~= tes3.player then return nil end
    local ref = e.target
    if not ref or not ref.mobile or ref.mobile.isDead then return nil end
    return ref
end

function this.onActivateSave(e)
    if not facingOn() then return end
    local ref = aliveTarget(e)
    if ref and this.isPosed(ref) and type(ref.facing) == "number" then
        -- Track only the NPC just activated, so a later menu close cannot undo an
        -- unrelated turn of someone clicked earlier.
        for old in pairs(this.savedFacing) do this.savedFacing[old] = nil end
        this.savedFacing[ref] = ref.facing
    end
end

local function restore(ref, why)
    local f = this.savedFacing[ref]
    if f == nil then return false end
    if ref.facing ~= f then
        ref.facing = f
        logOnce("facing", "MCA sitters: put a seated NPC's facing back after it was turned (%s); "
            .. "further restores are not logged.", why)
        return true
    end
    return false
end

function this.onActivateRestore(e)
    if not facingOn() or not e then return end
    local ref = e.target
    if ref and this.savedFacing[ref] ~= nil then
        pcall(restore, ref, "activate")
    end
end

-- A dialogue window can turn the speaker too; check once when the menu closes.
function this.onMenuExit()
    for ref in pairs(this.savedFacing) do
        pcall(restore, ref, "menu closed")
        this.savedFacing[ref] = nil
    end
end

local function customHas(ad, group)
    local layers = ad and ad.animGroupLayerIndices
    if group == nil or layers == nil then return false end
    return layers[group + 1] == this.CUSTOM_LAYER
end

local function animData(ref)
    local ok, ad = pcall(function()
        return ref.animationData
            or (ref.mobile and ref.mobile.animationController and ref.mobile.animationController.animationData)
    end)
    if ok then return ad end
    return nil
end

local function isSeatId(id)
    id = lower(id)
    for _, word in ipairs(this.SEAT_WORDS) do
        if string.find(id, word, 1, true) then return true end
    end
    return false
end

local function seatTop(seat)
    local obj = seat.object
    local box = obj and obj.boundingBox
    if (not box or not box.max) and seat.sceneNode and type(seat.sceneNode.createBoundingBox) == "function" then
        local ok, b = pcall(seat.sceneNode.createBoundingBox, seat.sceneNode, 1)
        if ok then box = b end
    end
    if not box or not box.max or type(box.max.z) ~= "number" then return nil end
    return seat.position.z + box.max.z * (tonumber(seat.scale) or 1)
end

-- Nearest stool, bench or chair within SEAT_RADIUS whose top is at most
-- SEAT_MAX_RISE above the origin. Returns the reference and its top z.
function this.findSeat(ref)
    local cell, pos = ref.cell, ref.position
    if not cell or not pos or type(cell.iterateReferences) ~= "function" then return nil end
    local types = { tes3.objectType.static, tes3.objectType.activator }
    local best, bestTop, bestD
    local ok = pcall(function()
        for seat in cell:iterateReferences(types) do
            if seat ~= ref and not seat.disabled and not seat.deleted and seat.position
                and seat.object and isSeatId(seat.object.id) then
                local dx, dy = seat.position.x - pos.x, seat.position.y - pos.y
                local d = math.sqrt(dx * dx + dy * dy)
                if d <= this.SEAT_RADIUS and (bestD == nil or d < bestD) then
                    local top = seatTop(seat)
                    local rise = top and (top - pos.z)
                    -- a seat already level with the origin (actor seated on reload) still counts
                    if rise and rise >= -5 and rise <= this.SEAT_MAX_RISE then
                        best, bestTop, bestD = seat, top, d
                    end
                end
            end
        end
    end)
    if not ok then return nil end
    return best, bestTop
end

local function idleOnlyIdle2(ref, mobile)
    if type(tes3.setAIWander) ~= "function" then return false end
    local pkg = activePackage(mobile)
    local duration = (pkg and tonumber(pkg.duration)) or 5
    local ok = pcall(tes3.setAIWander, {
        reference = ref,
        range = 0,
        duration = duration,
        idles = { 100, 0, 0, 0, 0, 0, 0, 0 },
    })
    return ok
end

-- Returns a short status string (used by tests and the log).
function this.fixSeat(ref)
    if not seatOn() then return "off" end
    if not ref or ref.deleted or ref.disabled or not ref.mobile then return "invalid" end
    if this.seatDone[ref] then return "done" end
    if not this.isMcaSitter(ref) or not this.SEAT_MESHES[meshOf(ref)] then return "not an MCA eater" end
    local ad = animData(ref)
    local groups = tes3.animationGroup
    if not ad or not ad.animGroupLayerIndices or not groups then return "no animation data" end
    this.seatDone[ref] = true
    if customHas(ad, groups.idle3) or customHas(ad, groups.idle4) then
        logOnce("mcaEater", "MCA sitters: MCA's own eater animation is deployed; eaters are left as they are.")
        return "MCA eater animation"
    end
    if not customHas(ad, groups.idle2) then return "no seated idle" end
    idleOnlyIdle2(ref, ref.mobile)
    local seat, top = this.findSeat(ref)
    if not seat then return "no seat" end
    local pos = ref.position
    local x, y, z = pos.x, pos.y, pos.z
    if top - z < this.SEAT_MIN_RISE then return "already seated" end
    if tes3vector3 and type(tes3vector3.new) == "function" then
        ref.position = tes3vector3.new(x, y, top)
    else
        pos.z = top
    end
    logOnce("seat", "MCA sitters: the deployed AM\\xAM_Eater.kf is a seat-rooted version (Danae's Edits / "
        .. "Repopulated Morrowind); MCA eaters are lifted onto their stool (first: %s onto %s, +%.0f).",
        tostring(ref.id), tostring(seat.id), top - z)
    return "seated"
end

local function schedule(ref)
    if not ref or this.seatDone[ref] then return end
    local function run()
        local status = this.fixSeat(ref)
        if status == "no animation data" and timer and type(timer.start) == "function" then
            this.seatDone[ref] = nil
            timer.start({ duration = 0.5, iterations = 1, callback = function() pcall(this.fixSeat, ref) end })
        end
    end
    if timer and type(timer.delayOneFrame) == "function" then
        timer.delayOneFrame(function() pcall(run) end)
    else
        pcall(run)
    end
end

function this.onMobileActivated(e)
    if not seatOn() then return end
    local ref = e and e.reference
    if ref and this.isMcaSitter(ref) then schedule(ref) end
end

function this.onLoaded()
    if not seatOn() then return end
    local cells = type(tes3.getActiveCells) == "function" and tes3.getActiveCells() or {}
    for _, cell in ipairs(cells) do
        if cell and type(cell.iterateReferences) == "function" then
            pcall(function()
                for ref in cell:iterateReferences(tes3.objectType.npc) do
                    if ref.mobile and this.isMcaSitter(ref) then schedule(ref) end
                end
            end)
        end
    end
end

local started = false

function this.init()
    if started then return true end
    if not config.isMcaActive() then return false end
    started = true
    event.register(tes3.event.activate, this.onActivateSave, { priority = this.PRIORITY_SAVE })
    event.register(tes3.event.activate, this.onActivateRestore, { priority = this.PRIORITY_RESTORE })
    event.register(tes3.event.menuExit, this.onMenuExit)
    event.register(tes3.event.mobileActivated, this.onMobileActivated)
    event.register(tes3.event.loaded, this.onLoaded)
    mwse.log("[mwpluginpatches] Morrowind Comes Alive sitters: facing kept on activate (%s), eater seat height (%s).",
        facingOn() and "on" or "off", seatOn() and "on" or "off")
    return true
end

return this
