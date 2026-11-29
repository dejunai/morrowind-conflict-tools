-- Glow in the Dahrk (Melchior Dahrk / NullCascade) attaches a dynamic light to
-- interior windows. If the Light attachment is cleared while the scene node is
-- kept (a cell left and re-entered while it is still in memory),
-- getOrCreateAttachedDynamicLight attachChilds a new niPointLight under
-- AttachLight and leaves the old one, so the window and its sunrays get
-- brighter on every visit. Glow in the Dahrk's files are not edited.
-- resetConfigurableState is wrapped on GlowInTheDahrk.interop (the module
-- table only). A pre-pass on referenceActivated and simulate (priority 10)
-- and a post-pass (priority -10) cover GITD's own update path as well.
-- Before a new light is created, an existing niLight under AttachLight is
-- rebound to the attachment so getOrCreate reuses it. Extra niLight children
-- are detached, leaving one. On referenceDeactivated, and when leaving a
-- cell, deleteDynamicLightAttachment(true) removes the attachment and the
-- light from the node. By dej (dejunai).

local config = require("mwpluginpatches.config")

local this = {}
local active = false

this.PRIO_BEFORE = 10
this.PRIO_AFTER = -10
this.FILE = "GlowInTheDahrk/interop.lua"

local function get(t, k)
    if t == nil then return nil end
    local ok, v = pcall(function() return t[k] end)
    if ok then return v end
    return nil
end

function this.activeNow()
    return active == true
        and config.enabled == true
        and config.gitdWindowLightsEnabled == true
end

function this.loadGitd()
    local ok, interop = pcall(require, "GlowInTheDahrk.interop")
    if ok and type(interop) == "table" then
        this.gitd = interop
        return interop
    end
    this.gitd = nil
    return nil
end

function this.isGitdWindow(ref)
    if ref == nil then return false end
    local gitd = this.gitd
    if type(gitd) ~= "table" then return false end
    local tracked = get(gitd, "trackedReferences")
    local data = tracked and tracked[ref]
    if data and data ~= false then return true end
    if type(gitd.checkSupport) == "function" then
        local ok, supported = pcall(gitd.checkSupport, ref)
        if ok and supported then return true end
    end
    return false
end

local function isNiLight(node)
    if node == nil then return false end
    local niType = tes3 and tes3.niType
    local typ = niType and (niType.NiLight or niType.NiPointLight)
    if typ and type(node.isInstanceOfType) == "function" then
        local ok, yes = pcall(function() return node:isInstanceOfType(typ) end)
        if ok and yes then return true end
    end
    if typ and type(node.isOfType) == "function" then
        local ok, yes = pcall(function() return node:isOfType(typ) end)
        if ok and yes then return true end
    end
    if get(node, "diffuse") ~= nil and (get(node, "dimmer") ~= nil or type(node.setRadius) == "function") then
        return true
    end
    return false
end

local function namedChild(node, name)
    if node == nil or type(name) ~= "string" then return nil end
    if type(node.getObjectByName) == "function" then
        local ok, found = pcall(function() return node:getObjectByName(name) end)
        if ok and found then return found end
    end
    local children = get(node, "children")
    if type(children) ~= "table" then return nil end
    local want = name:lower()
    for i = 1, #children do
        local child = children[i]
        local childName = get(child, "name")
        if type(childName) == "string" and childName:lower() == want then
            return child
        end
    end
    return nil
end

function this.attachLightNode(ref)
    local scene = get(ref, "sceneNode")
    if scene == nil then return nil end
    return namedChild(scene, "AttachLight")
end

local function lightChildren(node)
    local found = {}
    local children = get(node, "children")
    if type(children) ~= "table" then return found end
    for i = 1, #children do
        local child = children[i]
        if isNiLight(child) then
            found[#found + 1] = child
        end
    end
    return found
end

local function detachChild(parent, child)
    if parent == nil or child == nil then return end
    if type(parent.detachChild) == "function" then
        pcall(function() parent:detachChild(child) end)
        return
    end
    local children = get(parent, "children")
    if type(children) ~= "table" then return end
    for i = #children, 1, -1 do
        if children[i] == child then
            table.remove(children, i)
            if type(child) == "table" then child.parentNode = nil end
        end
    end
end

function this.attachedLight(ref)
    if ref == nil then return nil end
    if type(ref.getAttachedDynamicLight) == "function" then
        local ok, att = pcall(function() return ref:getAttachedDynamicLight() end)
        if ok and att then
            return get(att, "light") or att
        end
    end
    return get(ref, "light")
end

local function chooseKeep(lights, current)
    if current then
        for i = 1, #lights do
            if lights[i] == current then return current end
        end
    end
    return lights[1]
end

local function rebind(ref, light)
    if ref == nil or light == nil then return end
    if type(ref.getOrCreateAttachedDynamicLight) == "function" then
        pcall(function() ref:getOrCreateAttachedDynamicLight(light) end)
    end
end

-- Leave zero lights alone (GITD will create the first). If any exist, keep one
-- and put the attachment on it so a later getOrCreate does not attach another.
function this.prepareLight(ref)
    if not this.activeNow() or not this.isGitdWindow(ref) then return end
    local attach = this.attachLightNode(ref)
    if attach == nil then return end
    local lights = lightChildren(attach)
    if #lights == 0 then return end
    local keep = chooseKeep(lights, this.attachedLight(ref))
    for i = 1, #lights do
        if lights[i] ~= keep then detachChild(attach, lights[i]) end
    end
    if this.attachedLight(ref) ~= keep then
        rebind(ref, keep)
    end
end

function this.dedupeLights(ref)
    this.prepareLight(ref)
end

function this.cleanup(ref)
    if ref == nil then return end
    if type(ref.deleteDynamicLightAttachment) == "function" then
        pcall(function() ref:deleteDynamicLightAttachment(true) end)
    end
    local attach = this.attachLightNode(ref)
    if attach == nil then return end
    local leftover = lightChildren(attach)
    for i = 1, #leftover do
        detachChild(attach, leftover[i])
    end
end

function this.forTracked(fn)
    if type(fn) ~= "function" then return end
    local tracked = this.gitd and get(this.gitd, "trackedReferences")
    if type(tracked) ~= "table" then return end
    for ref, data in pairs(tracked) do
        if data and data ~= false then
            fn(ref)
        end
    end
end

function this.wrapReset()
    local gitd = this.gitd
    if type(gitd) ~= "table" or type(gitd.resetConfigurableState) ~= "function" then
        return false
    end
    if this.wrappedReset and gitd.resetConfigurableState == this.wrappedReset then
        return true
    end
    local original = gitd.resetConfigurableState
    this.originalReset = original
    this.wrappedReset = function(reference)
        this.prepareLight(reference)
        local a, b, c, d, e = original(reference)
        this.dedupeLights(reference)
        return a, b, c, d, e
    end
    gitd.resetConfigurableState = this.wrappedReset
    return true
end

function this.onReferenceActivated(e)
    if not this.activeNow() then return end
    this.prepareLight(e and e.reference)
end

function this.onReferenceActivatedAfter(e)
    if not this.activeNow() then return end
    this.dedupeLights(e and e.reference)
end

function this.onSimulate(e)
    if not this.activeNow() then return end
    if e and e.menuMode then return end
    this.forTracked(this.prepareLight)
end

function this.onSimulateAfter(e)
    if not this.activeNow() then return end
    if e and e.menuMode then return end
    this.forTracked(this.dedupeLights)
end

function this.onReferenceDeactivated(e)
    if not this.activeNow() then return end
    local ref = e and e.reference
    -- Higher priority than GITD's own deactivate, so trackedReferences still names the window.
    if this.isGitdWindow(ref) then
        this.cleanup(ref)
    end
end

function this.onCellChanged(e)
    if not this.activeNow() then return end
    local newCell = e and e.cell
    this.forTracked(function(ref)
        local cell = get(ref, "cell")
        if newCell ~= nil and cell ~= nil and cell ~= newCell then
            this.cleanup(ref)
        else
            this.dedupeLights(ref)
        end
    end)
end

function this.init()
    if active then return true end
    if not (config.enabled and config.gitdWindowLightsEnabled and config.isGlowInTheDahrkInstalled()) then
        return false
    end
    if not this.loadGitd() then return false end
    this.wrapReset()
    if type(event) ~= "table" or type(event.register) ~= "function" then return false end
    local ev = (tes3 and tes3.event) or {}
    event.register(ev.referenceActivated or "referenceActivated", this.onReferenceActivated, { priority = this.PRIO_BEFORE })
    event.register(ev.referenceActivated or "referenceActivated", this.onReferenceActivatedAfter, { priority = this.PRIO_AFTER })
    event.register(ev.simulate or "simulate", this.onSimulate, { priority = this.PRIO_BEFORE })
    event.register(ev.simulate or "simulate", this.onSimulateAfter, { priority = this.PRIO_AFTER })
    event.register(ev.referenceDeactivated or "referenceDeactivated", this.onReferenceDeactivated, { priority = this.PRIO_BEFORE })
    event.register(ev.cellChanged or "cellChanged", this.onCellChanged, { priority = this.PRIO_AFTER })
    active = true
    mwse.log("[mwpluginpatches] Glow in the Dahrk: interior window lights are kept to one per window. Glow in the Dahrk's files are not edited.")
    return true
end

return this
