
local logInfo = require("suitelog").info
-- Dialogue and journal typo fixes, applied through infoGetText (and, for a journal quest, to the journal's pages
-- as they are shown): no plugin is edited.
-- The fixes are plain text, one per line:   plugin | topic | wrong text | right text
--   typos.txt beside this mod: the suite's own list (replaced when the suite is updated);
--   MWSE\config\mwpluginpatches_typos.txt: yours, made with these notes the first time, never shipped or
--   overwritten. The topic is the dialogue topic, greeting or service-refusal group, or the quest id of a
--   journal entry; * matches any. A fix only touches a line that still comes from that plugin and still holds
--   the wrong text exactly, so a mod update that fixes or rewrites the line leaves it alone.
-- Switched off with "Fix dialogue and journal typos" (Plugin Patches, Quests page). By MW Conflict Tools Team.

local config = require("mwpluginpatches.config")

local textFixes = {}

textFixes.SHIPPED = "Data Files\\MWSE\\mods\\mwsuite\\mwpluginpatches\\typos.txt"
textFixes.USER = "Data Files\\MWSE\\config\\mwpluginpatches_typos.txt"
textFixes.USER_NOTES = [[
# Your own dialogue and journal typo fixes, read by the suite's Plugin Patches (mwpluginpatches) at startup.
# One fix per line:   plugin | topic | wrong text | right text
#   plugin      the plugin the line comes from, e.g. Service_Requirements.esp
#   topic       its dialogue topic, greeting or service-refusal group (e.g. Service Refusal), or the quest id
#               of a journal entry; * for any
#   wrong text  the exact passage as the game shows it (case matters); keep it long enough to be unique
#   right text  what it should say
# Lines starting with # are notes. Restart the game after editing. The suite never overwrites this file.
# Example:
# Service_Requirements.esp | Service Refusal | obligated to server you | obligated to serve you
]]

local byPlugin = {}         -- plugin (lower case) -> { { topic (lower case or "*"), wrong, right } }
local count = 0

local function trim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end

--- adds every fix in `text` (the file format above); returns how many, and the line numbers it couldn't read
function textFixes.parse(text)
    local added, bad, n = 0, {}, 0
    for line in (text .. "\n"):gmatch("([^\n]*)\n") do
        n = n + 1
        local t = trim(line)
        if t ~= "" and t:sub(1, 1) ~= "#" then
            local plugin, topic, wrong, right = t:match("^([^|]+)|([^|]+)|([^|]+)|(.*)$")
            if plugin and trim(wrong) ~= "" then
                local key = trim(plugin):lower()
                byPlugin[key] = byPlugin[key] or {}
                table.insert(byPlugin[key], { trim(topic):lower(), trim(wrong), trim(right) })
                added = added + 1
            else
                bad[#bad + 1] = n
            end
        end
    end
    count = count + added
    return added, bad
end

local function readFile(path)
    local f = io.open(path, "rb")
    if not f then return nil end
    local text = f:read("*a")
    f:close()
    return text
end

--- (re)reads both lists; the user's file is created with its notes when it isn't there. Returns the count.
function textFixes.load()
    byPlugin, count = {}, 0
    for _, path in ipairs({ textFixes.SHIPPED, textFixes.USER }) do
        local text = readFile(path)
        if text == nil and path == textFixes.USER then
            local f = io.open(path, "wb")
            if f then f:write(textFixes.USER_NOTES); f:close() end
        elseif text then
            local _, bad = textFixes.parse(text)
            if #bad > 0 then
                mwse.log("[mwpluginpatches] typo fixes: %s: line(s) %s are not 'plugin | topic | wrong text | right "
                    .. "text'; left out", path, table.concat(bad, ", "))
            end
        end
    end
    return count
end

function textFixes.onInfoGetText(e)
    local info = e.info
    local mod = info and info.sourceMod
    local list = mod and byPlugin[mod:lower()]
    if not list then return end
    local topic, text, changed
    for _, fix in ipairs(list) do
        if fix[1] ~= "*" and topic == nil then
            local d = info:findDialogue()
            topic = d and d.id and d.id:lower() or ""
        end
        if fix[1] == "*" or fix[1] == topic then
            text = text or e.text or e:loadOriginalText()
            local s, f = text:find(fix[2], 1, true)
            if s then
                text = text:sub(1, s - 1) .. fix[3] .. text:sub(f + 1)
                changed = true
            end
        end
    end
    if changed then e.text = text end
end

-- The journal book shows the journal text the game stored when each entry was added, not the info's text, so
-- infoGetText never reaches it: fixes for a journal quest are also applied to the journal's pages as they are
-- shown. Only the part that differs is replaced, and a link's @ or #, or a wrap's space or newline, may stand
-- around words.
local journalFixes = {}     -- { pattern with two position captures around the wrong part, right part }

local function loose(s)     -- s as a pattern, letting @, #, or whitespace stand between any two characters
    return (s:gsub(".", function(c)
        if c:match("%s") then
            return "%s*"
        end
        return (c:gsub("%p", "%%%0")) .. "[@#%s]*"
    end))
end

function textFixes.journalPattern(wrong, right)
    local p = 0
    while p < #wrong and p < #right and wrong:byte(p + 1) == right:byte(p + 1) do p = p + 1 end
    local s = 0
    while s < #wrong - p and s < #right - p and wrong:byte(#wrong - s) == right:byte(#right - s) do s = s + 1 end
    local pat = loose(wrong:sub(1, p)) .. "()" .. loose(wrong:sub(p + 1, #wrong - s)) .. "()"
        .. loose(wrong:sub(#wrong - s + 1))
    return { pat, right:sub(p + 1, #right - s) }
end

function textFixes.fixJournalText(text)
    local changed = false
    for _, jf in ipairs(journalFixes) do
        local a, _b, p1, p2 = text:find(jf[1])
        if a then
            text = text:sub(1, p1 - 1) .. jf[2] .. text:sub(p2)
            changed = true
        end
    end
    return changed and text or nil
end

local idPages, idHypertext
local updating = false

local function onJournalUpdate(e)
    local menu = e.source:getTopLevelMenu()
    local changed = false
    for _, id in ipairs(idPages) do
        local page = menu:findChild(id)
        for _, el in ipairs(page and page.children or {}) do
            if el.id == idHypertext and el.text then
                local fixed = textFixes.fixJournalText(el.text)
                if fixed then
                    el.text = fixed
                    changed = true
                end
            end
        end
    end
    -- Layout the pages only, not the journal menu, so vanilla and Smart Journal are not run again
    -- (their update would restore the stored typo). The re-entry guard covers a nested update.
    if changed and not updating then
        updating = true
        for _, id in ipairs(idPages) do
            local page = menu:findChild(id)
            if page and page.updateLayout then
                page:updateLayout()
            end
        end
        updating = false
    end
end

local function onJournalMenu(e)
    if e.newlyCreated then e.element:registerAfter("update", onJournalUpdate) end
end

local function buildJournalFixes()
    journalFixes = {}
    local active = {}
    for _, m in ipairs(tes3.getModList()) do active[m:lower()] = true end
    for plugin, list in pairs(byPlugin) do
        if active[plugin] then
            for _, fix in ipairs(list) do
                local d = fix[1] ~= "*" and tes3.findDialogue({ topic = fix[1] })
                if d and d.type == tes3.dialogueType.journal then
                    journalFixes[#journalFixes + 1] = textFixes.journalPattern(fix[2], fix[3])
                end
            end
        end
    end
    return #journalFixes
end

function textFixes.init()
    if config.textFixesEnabled == false then return false end
    local n = textFixes.load()
    event.register("infoGetText", textFixes.onInfoGetText)
    idPages = { tes3ui.registerID("MenuBook_page_1"), tes3ui.registerID("MenuBook_page_2") }
    idHypertext = tes3ui.registerID("MenuBook_hypertext")
    local j = buildJournalFixes()
    if j > 0 then
        event.register("uiActivated", onJournalMenu, { filter = "MenuJournal" })
    end
    logInfo("[mwpluginpatches] typo fixes: %d loaded (typos.txt, and yours in MWSE\\config\\mwpluginpatches_typos.txt), %d for the journal book", n, j)
    return true
end

return textFixes
