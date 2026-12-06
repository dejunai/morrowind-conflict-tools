"""Read books go to the inventory without their window; notes join Book Worm's read list."""
import os
from pathlib import Path
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
LUAJIT = Path(os.environ.get("MWMANAGER_LUAJIT", ROOT / "tools/luajit/luajit.exe"))
SUITE = ROOT / "lua tools/MWSE/mods/mwsuite"
PATCH = SUITE / "mwpluginpatches/patches/readBooksTake.lua"
INTEROP = SUITE / "mwcriminal/interop.lua"
CORE = SUITE / "mwcriminal/core.lua"
PLAIN = SUITE / "plainpaper.lua"


def run(script):
    result = subprocess.run([str(LUAJIT), "-", ], input=script, text=True, capture_output=True, timeout=30)
    assert result.returncode == 0 and result.stdout.strip() == "ok", result.stdout + result.stderr


STUBS = r"""
local handlers, taken, allow, keyDown = {}, {}, true, false
package.path = [[SUITE]] .. "/?.lua;" .. package.path
package.loaded["suitelog"] = { info = function() end }
package.loaded["mwpluginpatches.config"] = { enabled = true, readBooksTakeEnabled = true, readBooksOpenKey = { keyCode = 42 } }
package.loaded["mwcriminal.interop"] = { takeAsPaper = function(ref) if allow then taken[#taken + 1] = ref end return allow end }
lfs = { fileexists = function() return true end }
mwse = { log = function() end, loadConfig = function() return { prefixReadSkillBook = true } end }
event = { register = function(name, fn, opts) handlers[name .. (opts and opts.filter or "")] = fn end }
tes3ui = { registerID = function(id) return id end }
tes3 = {
    event = { activate = "activate", bookGetText = "bookGetText", uiActivated = "uiActivated" },
    objectType = { book = 1, miscItem = 2 }, bookType = { book = 0, scroll = 1 },
    worldController = { inputController = { isKeyDown = function(_, k) return keyDown and k == 42 end } },
    objects = {},
    getObject = function(id) return tes3.objects[id] end,
    iterateObjects = function(kind)
        local list, i = {}, 0
        for _, obj in pairs(tes3.objects) do
            if not kind or obj.objectType == kind then list[#list + 1] = obj end
        end
        return function() i = i + 1; return list[i] end
    end,
}
tes3.player = { data = { bookIndicator = { booksRead = { { id = "bk_read", name = "Read" } } } } }
"""


@pytest.mark.skipif(not LUAJIT.is_file(), reason="LuaJIT not available")
def test_read_book_is_taken_and_notes_are_recorded():
    run((STUBS + r"""
local patch = assert(loadfile([[PATCH]]))()
assert(patch.init())
local function book(id, extra)
    local b = { objectType = 1, id = id, name = id, type = 0 }
    for k, v in pairs(extra or {}) do b[k] = v end
    return { object = b }
end
local act = handlers.activate
local function activate(ref) return act({ activator = tes3.player, target = ref }) end

assert(activate(book("bk_read")) == false and #taken == 1, "a book on Book Worm's list is taken")
assert(activate(book("bk_new")) == nil and #taken == 1, "an unread book opens")
assert(activate(book("bk_skill", { name = "*Sithis" })) == false and #taken == 2, "abot's marker counts as read")
keyDown = true
assert(activate(book("bk_read")) == nil and #taken == 2, "the open key opens it")
keyDown = false
assert(activate(book("bk_read", { script = {} })) == nil, "a scripted book always opens")
assert(activate(book("bk_read", { enchantment = {} })) == nil, "a magic scroll always opens")
assert(act({ activator = {}, target = book("bk_read") }) == nil, "only the player")
allow = false
assert(activate(book("bk_read")) == nil, "not allowed to take it: it opens as usual")

local list = tes3.player.data.bookIndicator.booksRead
handlers.bookGetText({ book = { id = "note_a", name = "A Note", type = 1, text = "Dear friend," } })
handlers.uiActivatedMenuScroll({})
handlers.uiActivatedMenuScroll({})
assert(#list == 2 and list[2].id == "note_a" and list[2].name == "A Note", "a note joins the list once")
handlers.bookGetText({ book = { id = "sc_magic", name = "Magic", type = 1, enchantment = {} } })
handlers.uiActivatedMenuScroll({})
handlers.bookGetText({ book = { id = "bk_long", name = "Long", type = 0 } })
handlers.uiActivatedMenuScroll({})
assert(#list == 2, "magic scrolls and books are not recorded from the scroll window")
print("ok")
""").replace("[[PATCH]]", "[[" + PATCH.as_posix() + "]]").replace("[[SUITE]]", "[[" + SUITE.as_posix() + "]]"))


@pytest.mark.skipif(not LUAJIT.is_file(), reason="LuaJIT not available")
def test_plain_paper_never_gets_the_read_suffix():
    run((STUBS + r"""
local paper = require("plainpaper")
local function sheet(extra)
    local b = { objectType = tes3.objectType.book, type = tes3.bookType.scroll, id = "sc_paper", name = "Sheet of Paper", text = "" }
    for k, v in pairs(extra or {}) do b[k] = v end
    return b
end
assert(paper.isBlankSheet(sheet()) == true, "empty scroll is paper")
assert(paper.isBlankSheet(sheet({ text = "<BR>  \n\t" })) == true, "tags and whitespace only is paper")
assert(paper.isBlankSheet(sheet({ text = "<div align=\"left\"><BR><BR></div>" })) == true, "html wrapper only is paper")
assert(paper.isBlankSheet(sheet({ text = nil })) == true, "missing text is paper")
assert(paper.isBlankSheet(sheet({ text = "A warning." })) == false, "a note with words is not paper")
assert(paper.isBlankSheet(sheet({ text = "<img src=\"paper.tga\">" })) == false, "an image is not paper")
assert(paper.isBlankSheet(sheet({ type = tes3.bookType.book, text = "" })) == false, "a book is not paper")
assert(paper.isBlankSheet({ type = tes3.bookType.scroll, text = "x" }) == false, "text remains after tags")
assert(not paper.isBlankSheet(nil) and not paper.isBlankSheet({}), "missing book")

local patch = assert(loadfile([[PATCH]]))()
assert(patch.init())
local list = tes3.player.data.bookIndicator.booksRead

handlers.bookGetText({ book = sheet({ id = "sc_paper_plain", name = "Plain Paper" }) })
handlers.uiActivatedMenuScroll({})
handlers.bookGetText({ book = sheet({ id = "sc_paper_br", name = "Paper", text = "<BR>  " }) })
handlers.uiActivatedMenuScroll({})
handlers.bookGetText({ book = sheet({ id = "sc_paper_html", name = "Paper", text = "<div align=\"left\"></div>" }) })
handlers.uiActivatedMenuScroll({})
assert(#list == 1 and list[1].id == "bk_read", "plain paper in every form is not added to the list")

handlers.bookGetText({ book = sheet({ id = "note_keep", name = "A Note", text = "Meet me at dusk." }) })
handlers.uiActivatedMenuScroll({})
assert(#list == 2 and list[2].id == "note_keep", "a note with words still joins the list")

-- already on the list, and a renamed name still showing the suffix
local leftover = sheet({ id = "sc_paper_old", name = "Sheet of Paper (Read)", text = "  " })
tes3.objects["sc_paper_old"] = leftover
table.insert(list, { id = "sc_paper_old", name = leftover.name })
local other = { objectType = tes3.objectType.book, type = tes3.bookType.book, id = "bk_keep", name = "Sithis (Read)" }
tes3.objects["bk_keep"] = other
handlers.loaded()
assert(#list == 2 and list[1].id == "bk_read" and list[2].id == "note_keep", "leftover paper is dropped from the list")
assert(leftover.name == "Sheet of Paper", "a renamed paper name loses the suffix")
assert(other.name == "Sithis (Read)", "a real book's name is left alone")

local tipName = { name = "HelpMenu_name", text = "Sheet of Paper (Read)", children = {} }
function tipName:findChild() return nil end
local tip = { children = { tipName } }
function tip:findChild(id) if id == "HelpMenu_name" then return tipName end end
local shown = sheet({ id = "sc_paper_tip", name = "Sheet of Paper", text = "" })
handlers.uiObjectTooltip({ object = shown, tooltip = tip })
assert(tipName.text == "Sheet of Paper", "the tooltip suffix is stripped")

local renamed = sheet({ id = "sc_paper_ren", name = "Scrap (read)", text = "" })
handlers.uiObjectTooltip({ object = renamed, tooltip = { findChild = function() return nil end, text = "Scrap (read)", children = {} } })
assert(renamed.name == "Scrap", "a cached lowercase suffix is stripped from the name")

local tileName = { text = "Sheet of Paper (Read)", children = {} }
local tile = { text = nil, children = { tileName } }
handlers.itemTileUpdated({ item = sheet({ id = "sc_paper_tile", name = "Sheet of Paper", text = "" }), element = tile })
assert(tileName.text == "Sheet of Paper", "an inventory tile suffix is stripped")

-- a note's tooltip is not touched
local noteTip = { text = "A Note (Read)" }
function noteTip:findChild() return noteTip end
handlers.uiObjectTooltip({ object = { objectType = 1, type = 1, id = "note_keep", name = "A Note", text = "Meet me at dusk." }, tooltip = noteTip })
assert(noteTip.text == "A Note (Read)", "a real note keeps the suffix")
print("ok")
""").replace("[[PATCH]]", "[[" + PATCH.as_posix() + "]]").replace("[[SUITE]]", "[[" + SUITE.as_posix() + "]]"))


@pytest.mark.skipif(not LUAJIT.is_file(), reason="LuaJIT not available")
def test_mwcriminal_interop_take_keeps_ownership():
    run(r"""
local cfg = { enabled = true, plainPaperRequireSneak = true, sneakToSteal = true }
package.path = [[SUITE]] .. "/?.lua;" .. package.path
package.loaded["suitelog"] = { info = function() end }
package.loaded["mwcriminal.config"] = cfg
mwse = { log = function() end }
local owner, sneaking, added, crimes, stolen = { objectType = 9 }, false, {}, {}, {}
tes3 = {
    objectType = { faction = 8 }, crimeType = { theft = 5 },
    player = {}, mobilePlayer = {},
    hasOwnershipAccess = function(o) return o.target.owner == nil end,
    getOwner = function(o) return o.reference.owner end,
    addItem = function(o) added[#added + 1] = o end,
    setItemIsStolen = function(o) stolen[#stolen + 1] = o end,
    triggerCrime = function(o) crimes[#crimes + 1] = o end,
}
local core = assert(loadfile([[CORE]]))()
core.isSneaking = function() return sneaking end
package.loaded["mwcriminal.core"] = core
local interop = assert(loadfile([[INTEROP]]))()
local function ref(owner)
    local r = { object = { value = 10 }, owner = owner, stackSize = 2, itemData = "data" }
    function r:delete() self.deleted = true end
    return r
end
local free = ref(nil)
assert(interop.takeAsPaper(free) == true and free.deleted and added[1].itemData == "data" and added[1].count == 2)
assert(free.itemData == nil and #crimes == 0, "an unowned book is taken quietly")
local owned = ref(owner)
assert(interop.takeAsPaper(owned) == false and not owned.deleted and #added == 1, "owned: must sneak")
sneaking = true
assert(interop.takeAsPaper(owned) == true and crimes[1].value == 20 and stolen[1].from == owner, "theft when sneaking")
cfg.enabled, sneaking = false, false
assert(interop.takeAsPaper(ref(owner)) == true and #crimes == 2, "mwcriminal off: vanilla theft rules")
print("ok")
""".replace("[[CORE]]", "[[" + CORE.as_posix() + "]]").replace("[[INTEROP]]", "[[" + INTEROP.as_posix() + "]]").replace("[[SUITE]]", "[[" + SUITE.as_posix() + "]]"))


@pytest.mark.skipif(not LUAJIT.is_file(), reason="LuaJIT not available")
def test_luajit_loadfile_read_books_and_plainpaper():
    for path in (PLAIN, PATCH, CORE, INTEROP):
        out = subprocess.run(
            [str(LUAJIT), "-e", "assert(loadfile([[%s]]))" % path.as_posix()],
            capture_output=True, text=True, cwd=ROOT, timeout=30,
        )
        assert out.returncode == 0, path.name + "\n" + out.stdout + out.stderr
