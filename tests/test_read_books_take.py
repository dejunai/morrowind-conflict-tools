"""Read books go to the inventory without their window; notes join Book Worm's read list."""
import os
from pathlib import Path
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
LUAJIT = Path(os.environ.get("MWMANAGER_LUAJIT", ROOT / "tools/luajit/luajit.exe"))
PATCH = ROOT / "lua tools/MWSE/mods/mwsuite/mwpluginpatches/patches/readBooksTake.lua"
INTEROP = ROOT / "lua tools/MWSE/mods/mwsuite/mwcriminal/interop.lua"
CORE = ROOT / "lua tools/MWSE/mods/mwsuite/mwcriminal/core.lua"


def run(script):
    result = subprocess.run([str(LUAJIT), "-"], input=script, text=True, capture_output=True, timeout=30)
    assert result.returncode == 0 and result.stdout.strip() == "ok", result.stdout + result.stderr


@pytest.mark.skipif(not LUAJIT.is_file(), reason="LuaJIT not available")
def test_read_book_is_taken_and_notes_are_recorded():
    run(r"""
local handlers, taken, allow, keyDown = {}, {}, true, false
package.loaded["suitelog"] = { info = function() end }
package.loaded["mwpluginpatches.config"] = { enabled = true, readBooksTakeEnabled = true, readBooksOpenKey = { keyCode = 42 } }
package.loaded["mwcriminal.interop"] = { takeAsPaper = function(ref) if allow then taken[#taken + 1] = ref end return allow end }
lfs = { fileexists = function() return true end }
mwse = { log = function() end, loadConfig = function() return { prefixReadSkillBook = true } end }
event = { register = function(name, fn, opts) handlers[name .. (opts and opts.filter or "")] = fn end }
tes3 = {
    event = { activate = "activate", bookGetText = "bookGetText", uiActivated = "uiActivated" },
    objectType = { book = 1, miscItem = 2 }, bookType = { book = 0, scroll = 1 },
    worldController = { inputController = { isKeyDown = function(_, k) return keyDown and k == 42 end } },
}
tes3.player = { data = { bookIndicator = { booksRead = { { id = "bk_read", name = "Read" } } } } }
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
handlers.bookGetText({ book = { id = "note_a", name = "A Note", type = 1 } })
handlers.uiActivatedMenuScroll({})
handlers.uiActivatedMenuScroll({})
assert(#list == 2 and list[2].id == "note_a" and list[2].name == "A Note", "a note joins the list once")
handlers.bookGetText({ book = { id = "sc_magic", name = "Magic", type = 1, enchantment = {} } })
handlers.uiActivatedMenuScroll({})
handlers.bookGetText({ book = { id = "bk_long", name = "Long", type = 0 } })
handlers.uiActivatedMenuScroll({})
assert(#list == 2, "magic scrolls and books are not recorded from the scroll window")
print("ok")
""".replace("[[PATCH]]", "[[" + PATCH.as_posix() + "]]"))


@pytest.mark.skipif(not LUAJIT.is_file(), reason="LuaJIT not available")
def test_mwcriminal_interop_take_keeps_ownership():
    run(r"""
local cfg = { enabled = true, plainPaperRequireSneak = true, sneakToSteal = true }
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
""".replace("[[CORE]]", "[[" + CORE.as_posix() + "]]").replace("[[INTEROP]]", "[[" + INTEROP.as_posix() + "]]"))
