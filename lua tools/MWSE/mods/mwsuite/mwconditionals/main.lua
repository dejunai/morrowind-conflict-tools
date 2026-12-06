--[[
    mwconditionals - the Mod Config page for --scriptfix's conditionals report (credit: dej (dejunai)).

    --scriptfix (and --fix) writes Data Files\MWSE\config\mwconditionals_data.json: scripts whose elseif was
    rewritten to if, an elseif after an endif that is reported only, and scripts left as they are. This page
    lists that file under Fixed, Reported and Left as is, 100 scripts to a page. It does not change any plugin
    or script. The file is read only when the page is opened. An older file with no reported list is fine.
]]

-- "line 32" or "lines 12, 40" (1-based source lines, already ascending)
local function formatLines(lines)
    local nums = {}
    if type(lines) == "table" then
        for _, n in ipairs(lines) do
            local v = tonumber(n)
            if v then nums[#nums + 1] = tostring(math.floor(v)) end
        end
    end
    if #nums == 0 then
        return "line ?"
    elseif #nums == 1 then
        return "line " .. nums[1]
    end
    return "lines " .. table.concat(nums, ", ")
end

-- "ScriptId (Plugin.esp)  -  line N: why" (ASCII spaces only; the plugin after the script)
local function formatRow(entry)
    entry = type(entry) == "table" and entry or {}
    local script = (type(entry.script) == "string" and entry.script ~= "") and entry.script or "?"
    local plugin = (type(entry.plugin) == "string" and entry.plugin ~= "") and entry.plugin or "?"
    local why = type(entry.why) == "string" and entry.why or ""
    return string.format("%s (%s)  -  %s: %s", script, plugin, formatLines(entry.lines), why)
end

-- Fixed, then Reported, then Left as is; each section keeps the file's order (not grouped by plugin)
-- An older file with no reported key is treated as an empty Reported section.
local function collectEntries(data)
    local out = {}
    local function add(section, list)
        if type(list) ~= "table" then return end
        for _, entry in ipairs(list) do
            if type(entry) == "table" then
                out[#out + 1] = { group = section, line = formatRow(entry) }
            end
        end
    end
    if type(data) == "table" then
        add("Fixed", data.fixed)
        add("Reported", data.reported)
        add("Left as is", data.left)
    end
    return out
end

local function countList(list)
    local n = 0
    if type(list) == "table" then
        for _ in ipairs(list) do n = n + 1 end
    end
    return n
end

local function registerMcm()
    local okList, listPages = pcall(require, "suitelistpages")
    if not okList then
        mwse.log("[mwconditionals] the list page is unavailable: %s", tostring(listPages))
        return
    end
    local template = mwse.mcm.createTemplate({ name = "Conditionals" })
    listPages.createListPage(template, {
        label = "Conditionals",
        configName = "mwconditionals_data",
        noun = "scripts",
        entries = collectEntries,
        summary = function(data)
            local counts = type(data.counts) == "table" and data.counts or {}
            local fixed = tonumber(counts.fixed) or countList(data.fixed)
            local reported = tonumber(counts.reported) or countList(data.reported)
            local left = tonumber(counts.left) or countList(data.left)
            return string.format("%d script(s) fixed, %d reported, %d left as is, listed %s. --scriptfix changes an "
                .. "elseif to if only when that elseif opens a conditional; an elseif that follows an endif is "
                .. "reported only and is not rewritten.",
                fixed, reported, left, tostring(data.generated or "?"))
        end,
        missing = "There is no MWSE\\config\\mwconditionals_data.json yet. Run conflict-tools --fix "
            .. "(or --scriptfix) to write it, and this page lists the scripts it fixed or left as is.",
        empty = "mwconditionals_data.json lists no scripts: nothing was fixed or left as is.",
    })
    template:register()
end

event.register(tes3.event.modConfigReady, registerMcm)

return {
    formatLines = formatLines,
    formatRow = formatRow,
    collectEntries = collectEntries,
}
