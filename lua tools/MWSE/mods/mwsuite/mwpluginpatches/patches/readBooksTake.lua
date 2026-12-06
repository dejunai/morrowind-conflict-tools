-- Read books: a world book already read (on Book Worm's list, or carrying abot Tooltip's read-skill-book marker)
-- goes straight into the inventory like plain paper, through mwcriminal's take (ownership and theft kept). Hold the
-- open key to read it anyway. Notes and letters (scroll window, not enchanted) are added to Book Worm's list when
-- opened, since Book Worm only watches the book window. Neither mod's files are edited.
local logInfo = require("suitelog").info
local config = require("mwpluginpatches.config")

local this = {}

local interop
local abotMarker            -- "*" prefix or suffix as abot Tooltip is set, or nil when it isn't installed
local currentBook

local function readList()
    local data = tes3.player and tes3.player.data.bookIndicator
    return data and data.booksRead
end

local function onList(list, id)
    for _, book in ipairs(list) do
        if book.id == id then return true end                   -- exact, as Book Worm compares
    end
    return false
end

function this.isRead(book)
    local list = readList()
    if list and onList(list, book.id) then return true end
    local name = book.name or ""
    if abotMarker == "prefix" then return name:sub(1, 1) == "*" end
    if abotMarker == "suffix" then return name:sub(-1) == "*" end
    return false
end

local function openKeyDown()
    local key = config.readBooksOpenKey
    return key and key.keyCode and tes3.worldController.inputController:isKeyDown(key.keyCode) or false
end

function this.onActivate(e)
    if e.activator ~= tes3.player then return end
    local ref = e.target
    local book = ref and ref.object
    -- a script may want the window (a note that starts a quest); a magic scroll is never "read"
    if not book or book.objectType ~= tes3.objectType.book or book.script or book.enchantment then return end
    if not this.isRead(book) or openKeyDown() then return end
    if interop.takeAsPaper(ref) then return false end           -- not allowed to take it now: it opens as usual
end

function this.onBookGetText(e)
    currentBook = e.book
end

function this.onScrollMenu()
    local book = currentBook
    local list = readList()
    if not (book and list) or book.type ~= tes3.bookType.scroll or book.enchantment then return end
    if not onList(list, book.id) then
        table.insert(list, { id = book.id, name = book.name })  -- Book Worm's own format
    end
end

function this.init()
    if not (config.enabled and config.readBooksTakeEnabled) then return false end
    local ok, mod = pcall(require, "mwcriminal.interop")
    if not ok or type(mod) ~= "table" or type(mod.takeAsPaper) ~= "function" then
        mwse.log("[mwpluginpatches] Read books: mwcriminal's interop is missing, the patch is off.")
        return false
    end
    interop = mod
    -- shortcut: abot's prefix/suffix setting is read once, a change in its MCM counts after a restart
    if lfs.fileexists("Data Files/MWSE/mods/abot/Tooltip/main.lua") then
        local abot = mwse.loadConfig("abotTooltip") or {}
        if abot.prefixReadSkillBook ~= false then abotMarker = "prefix"
        elseif abot.suffixReadSkillBook then abotMarker = "suffix" end
    end
    event.register(tes3.event.activate, this.onActivate, { priority = 9400 })   -- before mwcriminal (9300)
    event.register(tes3.event.bookGetText, this.onBookGetText, { priority = 1000 })
    event.register(tes3.event.uiActivated, this.onScrollMenu, { filter = "MenuScroll" })
    logInfo("[mwpluginpatches] Read books: a read book goes to the inventory without its window.")
    return true
end

return this
