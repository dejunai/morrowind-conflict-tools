-- Dialogue typo fixes, applied through infoGetText: no plugin is edited.
-- Fixes are grouped by the plugin that owns the line. Each one names its topic, info id and the broken
-- passage; if the info now comes from another plugin, sits under another topic, or no longer holds that
-- passage, the line is left as it is.
local textFixes = {}

textFixes.fixes = {
    ["Clean Tales of Seyda Neen.esp"] = {
        -- Egg Hunt (Iyani), after the eggs are handed in
        { topic = "those eggs", info = "29832147911071617594",
          find = "loved the mea thatl I cooked", replace = "loved the meat that I cooked" },
    },
    ["AFFresh.esm"] = {
        -- The Not So Great Escape: journal entry, "fried" for "friend"
        { topic = "AF_NotSoGreatEscape", info = "158910408169132160",
          find = "his fried, Sky-Crest", replace = "his friend, Sky-Crest" },
        -- Fine-Mouth on Sky-Crest
        { topic = "Sky-Crest", info = "32580306162791019296",
          find = "He is true friend of", replace = "He is a true friend of" },
    },
}

local byInfo = {}
for plugin, list in pairs(textFixes.fixes) do
    for _, fix in ipairs(list) do
        byInfo[fix.info] = { plugin = plugin:lower(), topic = fix.topic:lower(), find = fix.find, replace = fix.replace }
    end
end

function textFixes.onInfoGetText(e)
    local fix = byInfo[e.info.id]
    if not fix then return end
    local mod = e.info.sourceMod
    if not mod or mod:lower() ~= fix.plugin then return end
    local dialogue = e.info:findDialogue()
    if not dialogue or dialogue.id:lower() ~= fix.topic then return end
    local text = e.text or e:loadOriginalText()
    local s, f = text:find(fix.find, 1, true)
    if not s then return end
    e.text = text:sub(1, s - 1) .. fix.replace .. text:sub(f + 1)
end

function textFixes.init()
    event.register("infoGetText", textFixes.onInfoGetText)
end

return textFixes
