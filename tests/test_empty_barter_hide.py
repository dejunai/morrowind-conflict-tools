"""mwpluginpatches: hide Barter when the speaker has no gold and no stock
(patches/emptyBarterHide.lua).

Some NPCs offer Barter with no barter gold and nothing the engine would
put in the buy list, so the menu opens empty. This intercept removes
the Barter button in that case, without editing third-party Lua.
"""
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUAJIT = os.environ.get("MWMANAGER_LUAJIT", os.path.join(ROOT, "tools", "luajit", "luajit.exe"))
MOD = os.path.join(ROOT, "lua tools", "MWSE", "mods", "mwsuite", "mwpluginpatches").replace("\\", "/")
SUITE = os.path.join(ROOT, "lua tools", "MWSE", "mods", "mwsuite").replace("\\", "/")
pytestmark = pytest.mark.skipif(not os.path.isfile(LUAJIT), reason="LuaJIT not available")

BOOT = r"""
local handlers, logs, destroyed, cellRefs = {}, {}, 0, {}
event = {
  register = function(name, fn, opts)
    local n = tostring(name)
    handlers[n] = handlers[n] or {}
    for _, row in ipairs(handlers[n]) do if row.fn == fn then return end end
    handlers[n][#handlers[n] + 1] = { fn = fn, opts = opts }
  end,
}
function fire(name, e)
  e = e or {}
  for _, row in ipairs(handlers[tostring(name)] or {}) do row.fn(e) end
  return e
end
mwse = { log = function(fmt, ...) logs[#logs + 1] = string.format(fmt, ...) end, loadConfig = function() return nil end }
lfs = { fileexists = function() return false end }
tes3ui = { registerID = function(id) return id end }

local function iterateRefs(self, typ)
  local i, list = 0, self.refs or cellRefs
  return function()
    i = i + 1
    while list[i] do
      local ref = list[i]
      local obj = ref.object or ref.baseObject
      if typ == nil then return ref end
      local t = obj and obj.objectType
      if type(typ) == "table" and typ[1] == nil then
        if typ[t] then return ref end
      elseif type(typ) == "table" then
        for _, wanted in ipairs(typ) do if t == wanted then return ref end end
      elseif t == typ then
        return ref
      end
      i = i + 1
    end
  end
end

local OT = {
  npc = 1, creature = 2, container = 3, faction = 4,
  alchemy = 10, ammo = 11, apparatus = 12, armor = 13, book = 14,
  clothing = 15, ingredient = 16, leveledItem = 17, light = 18,
  lockpick = 19, miscItem = 20, probe = 21, repairItem = 22, weapon = 23,
}

tes3 = {
  event = setmetatable({}, { __index = function(_, k) return k end }),
  objectType = OT,
  isModActive = function() return false end,
  isInitialized = function() return false end,
  findGlobal = function() return nil end,
  findDialogue = function() return nil end,
  getObject = function() return nil end,
  getSound = function() return nil end,
  getScript = function() return nil end,
  getOwner = function(p)
    return p and p.reference and p.reference.owner or nil
  end,
  checkMerchantTradesItem = function(p)
    local item, ref = p.item, p.reference
    local actor = ref and (ref.object or ref.baseObject or ref) or p.actor
    if actor and actor.tradesItemType and item and item.objectType then
      return actor:tradesItemType(item.objectType)
    end
    return true
  end,
  player = { cell = nil },
}

package.path = [[SUITE/?.lua;]] .. package.path

local function check(ok, what) if not ok then error(what, 2) end end

package.loaded["mwpluginpatches.config"] = nil
package.loaded["mwpluginpatches.patches.emptyBarterHide"] = nil
local cfg = require("mwpluginpatches.config")
check(cfg.emptyBarterHideEnabled == true, "default on, not gated on a plugin")
cfg.enabled = true

local patch = require("mwpluginpatches.patches.emptyBarterHide")
check(patch.BUTTON_ID == "MenuDialog_service_barter", "hooks the vanilla Barter button")
check(patch.init() == true, "init")
local rows = handlers["uiActivated"] or {}
check(#rows == 1, "one MenuDialog hook")
check(rows[1].opts and rows[1].opts.filter == "MenuDialog", "filtered to MenuDialog")
check(rows[1].opts.priority == patch.MENU_PRIORITY, "runs after the button exists")
check(patch.init() == true and #(handlers["uiActivated"] or {}) == 1, "init is once-only")

local potion = { id = "p_restore_health_s", objectType = OT.alchemy, name = "Restore Health" }
local shirt = { id = "common_shirt_01", objectType = OT.clothing, name = "Common Shirt" }
local gold = { id = "gold_001", objectType = OT.miscItem, isGold = true, name = "Gold" }
local goldLoose = { id = "gold_100", objectType = OT.miscItem, name = "100 Gold" }
local boundSword = { id = "bound_longsword", objectType = OT.weapon, name = "Bound Longsword" }
local sword = { id = "iron longsword", objectType = OT.weapon, name = "Iron Longsword" }
local leveled = { id = "l_m_potion", objectType = OT.leveledItem, name = "Potion list" }

local function trader(opts)
  opts = opts or {}
  local actor = {
    id = opts.id or "saralis golmis",
    name = opts.name or "Saralis Golmis",
    inventory = opts.inventory or {},
    equipment = opts.equipment or {},
    barterGold = opts.baseGold,
    isInstance = opts.isInstance,
    tradesItemType = function(_, typ)
      local allow = opts.trades or { [OT.alchemy] = true, [OT.clothing] = true, [OT.miscItem] = true, [OT.weapon] = true, [OT.leveledItem] = true }
      return allow[typ] == true
    end,
  }
  if opts.baseObject then actor.baseObject = opts.baseObject end
  local cell = {
    refs = opts.cellRefs or {},
    iterateReferences = iterateRefs,
  }
  local ref = { object = actor, baseObject = opts.baseObject or actor, cell = cell, id = actor.id }
  local mobile = {
    reference = ref,
    object = actor,
    barterGold = opts.gold,
    inventory = opts.mobileInventory,
    readiedWeapon = opts.readiedWeapon,
    readiedShield = opts.readiedShield,
    readiedAmmo = opts.readiedAmmo,
    readiedAmmoCount = opts.readiedAmmoCount,
  }
  tes3.player.cell = cell
  return mobile, actor, ref, cell
end

local function makeMenu(mobile, existing)
  local updates, hookFlag = {}, existing and existing.hookFlag or false
  local button = existing and existing.button or {
    visible = true,
    disabled = false,
    destroy = function(self)
      destroyed = destroyed + 1
      self.destroyed = true
      self.visible = false
    end,
  }
  if existing and existing.resetButton then
    button.destroyed = nil
    button.visible = true
    button.disabled = false
  end
  local menu = {
    findChild = function(_, id)
      if (id == "MenuDialog_service_barter") and not button.destroyed then return button end
    end,
    getPropertyObject = function(_, key)
      if key == "PartHyperText_actor" then return mobile end
    end,
    getPropertyBool = function(_, key) return hookFlag and key == patch.HOOK_PROPERTY end,
    setPropertyBool = function(_, key, value)
      if key == patch.HOOK_PROPERTY then hookFlag = value and true or false end
    end,
    registerAfter = function(_, ev, fn)
      check(ev == "update", "hooks menu update")
      updates[#updates + 1] = fn
    end,
    updateLayout = function(self) self.laidOut = true end,
    button = button,
    updates = updates,
    hookFlag = function() return hookFlag end,
  }
  return menu
end

-- Empty like Saralis: no gold, no stock, only (or no) equipped clothes.
local mobile = trader({ gold = 0, inventory = {}, equipment = { { object = shirt } } })
-- The shirt is not also sitting as an unequipped stack.
local menu = makeMenu(mobile)
destroyed = 0
fire("uiActivated", { element = menu })
check(destroyed == 1 and menu.button.destroyed == true, "hides Barter when gold and stock are both zero")
check(menu.laidOut == true, "layout is updated after destroy")
check(#menu.updates == 1, "update hook installed")
check(menu.hookFlag() == true, "update hook marked")

-- Gold but no items: keep Barter (the player can sell).
destroyed = 0
mobile = trader({ gold = 50, inventory = {} })
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 0 and menu.button.visible == true, "keeps Barter when the merchant has gold but no stock")

-- Items but no gold: keep Barter (the player can buy).
destroyed = 0
mobile = trader({ gold = 0, inventory = { { object = potion, count = 3 } } })
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 0, "keeps Barter when there is stock but no gold")

-- Both: keep.
destroyed = 0
mobile = trader({ gold = 10, inventory = { { object = potion, count = 1 } } })
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 0, "keeps Barter when both gold and stock are present")

-- Equipped-only copy is not sold; extras beyond the equipped one are.
destroyed = 0
mobile = trader({
  gold = 0,
  inventory = { { object = shirt, count = 1 } },
  equipment = { { object = shirt } },
})
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 1, "hides Barter when the only item is equipped")

destroyed = 0
mobile = trader({
  gold = 0,
  inventory = { { object = shirt, count = 2 } },
  equipment = { { object = shirt } },
})
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 0, "keeps Barter when an extra unequipped copy exists")

-- Gold coins are currency, not stock.
destroyed = 0
mobile = trader({ gold = 0, inventory = { { object = gold, count = 12 } } })
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 1, "gold_001 does not count as stock")

destroyed = 0
mobile = trader({ gold = 0, inventory = { { object = goldLoose, count = 1 } } })
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 1 and patch.isGoldItem(goldLoose) == true, "gold_100 does not count as stock")

-- Bound items are not bought.
destroyed = 0
mobile = trader({ gold = 0, inventory = { { object = boundSword, count = 1 } } })
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 1, "bound items do not count as stock")

-- A type the merchant does not trade is skipped.
destroyed = 0
mobile = trader({
  gold = 0,
  inventory = { { object = sword, count = 1 } },
  trades = { [OT.alchemy] = true },
})
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 1, "items of a type the merchant does not trade are skipped")

-- Sold-out restock slot (count 0) is not current stock.
destroyed = 0
mobile = trader({
  gold = 0,
  inventory = { { object = potion, count = 0 } },
  isInstance = true,
})
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 1, "a sold-out restock slot is not current stock")

-- Unopened (uninstanced) chest with a negative restock count is full stock.
destroyed = 0
local chestObj = { objectType = OT.container, inventory = { { object = potion, count = -5 } }, isInstance = false }
local chestRef = { object = chestObj, owner = { id = "saralis golmis" } }
mobile = trader({ gold = 0, inventory = {}, cellRefs = { chestRef } })
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 0, "an unopened owned chest with restock counts as stock")

-- Instanced owned chest that is empty does not count; same-cell only.
destroyed = 0
local emptyChest = { objectType = OT.container, inventory = { { object = potion, count = 0 } }, isInstance = true }
chestRef = { object = emptyChest, owner = { id = "saralis golmis" } }
mobile = trader({ gold = 0, inventory = {}, cellRefs = { chestRef } })
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 1, "an empty instanced owned chest is not stock")

-- A chest in another cell is ignored.
destroyed = 0
local otherChestObj = { objectType = OT.container, inventory = { { object = potion, count = 4 } }, isInstance = true }
local foreign = { object = otherChestObj, owner = { id = "saralis golmis" }, foreign = true }
mobile = trader({ gold = 0, inventory = {}, cellRefs = {} })
-- The foreign chest is not in this cell's refs.
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 1, "stock in another cell does not keep Barter")

-- Faction-owned container is not this merchant's stock.
destroyed = 0
local facChest = {
  objectType = OT.container,
  inventory = { { object = potion, count = 4 } },
  isInstance = true,
}
chestRef = { object = facChest, owner = { id = "hlaalu", objectType = OT.faction, isFaction = true } }
mobile = trader({ gold = 0, inventory = {}, cellRefs = { chestRef } })
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 1, "a faction-owned container is not this merchant's stock")

-- A loose owned item in the same cell counts.
destroyed = 0
local loose = { object = potion, owner = { id = "saralis golmis" }, count = 1 }
mobile = trader({ gold = 0, inventory = {}, cellRefs = { loose } })
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 0, "a loose owned item in the same cell counts as stock")

-- A leveled item in current inventory counts (unresolved merchant stock).
destroyed = 0
mobile = trader({ gold = 0, inventory = { { object = leveled, count = 1 } } })
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 0, "a leveled item counts as current stock")

-- Nil gold is not treated as zero: keep Barter.
destroyed = 0
mobile = trader({ gold = nil, inventory = {} })
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 0, "missing barterGold does not hide Barter")

-- Toggle off leaves the button.
cfg.emptyBarterHideEnabled = false
destroyed = 0
mobile = trader({ gold = 0, inventory = {} })
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 0 and #menu.updates == 0, "toggle off leaves the Barter button alone")
cfg.emptyBarterHideEnabled = true

-- A later dialogue update re-checks, for example after the service list is rebuilt.
destroyed = 0
mobile = trader({ gold = 20, inventory = {} })
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 0, "button kept while the merchant still has gold")
check(#menu.updates == 1, "update hook is in place")
mobile.barterGold = 0
-- Recreate the button as if the service list was rebuilt, then fire update.
menu.button.destroyed = nil
menu.button.visible = true
menu.updates[1]()
check(destroyed == 1, "a later update hides Barter once gold and stock are both zero")

-- A second update does not hook twice.
local hooksBefore = #menu.updates
fire("uiActivated", { element = menu })
check(#menu.updates == hooksBefore, "the update hook is not registered twice")

-- Nil-safe on a half-built menu.
patch.onMenuDialog(nil)
patch.onMenuDialog({})
patch.onMenuDialog({ element = { findChild = function() return nil end } })
check(patch.shouldHideBarter(nil) == false, "nil speaker does not hide")
check(patch.hasSellableItems(nil) == false, "nil speaker has no stock")

-- Use the instance inventory, not a restocking base, for current stock.
destroyed = 0
local base = { inventory = { { object = potion, count = -5 } }, isInstance = false }
mobile = trader({
  gold = 0,
  inventory = { { object = potion, count = 0 } },
  isInstance = true,
  baseObject = base,
})
menu = makeMenu(mobile)
fire("uiActivated", { element = menu })
check(destroyed == 1, "sold-out instance stock is used instead of the base restock amount")

local src = assert(io.open([[MOD/patches/emptyBarterHide.lua]], "r")):read("*a")
check(not src:find("simulate", 1, true), "no per-frame simulate handler")
check(src:find("MenuDialog_service_barter", 1, true), "targets the vanilla Barter button")
check(src:find("barterGold", 1, true) and src:find("getOwner", 1, true), "uses barter gold and owned containers")
check(src:find("registerAfter", 1, true) and src:find("update", 1, true), "rechecks on a dialogue update")
check(src:find("emptyBarterHideEnabled", 1, true), "respects the MCM toggle")

print("ok")
"""


def test_empty_barter_hide(tmp_path):
    script = BOOT.replace("SUITE", SUITE).replace("MOD", MOD)
    out = subprocess.run([LUAJIT, "-"], input=script, capture_output=True, text=True, cwd=str(tmp_path), timeout=60)
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), out.stdout + out.stderr


def test_wired_into_main_mcm_and_metadata():
    def read(*parts):
        with open(os.path.join(*parts), encoding="utf-8") as f:
            return f.read()
    main = read(MOD, "main.lua")
    before, after = main.split("local function onInitialized", 1)
    assert 'require("mwpluginpatches.patches.emptyBarterHide")' in before
    assert "emptyBarterHide.init" in after
    early_loop = before.split("for _, patch in ipairs", 1)[1]
    assert "emptyBarterHide" not in early_loop
    mcm = read(MOD, "mcm.lua")
    assert 'id = "emptyBarterHideEnabled"' in mcm
    assert "Barter" in mcm
    assert "emptyBarterHideEnabled = true" in read(MOD, "config.lua")
    meta = read(ROOT, "lua tools", "mwpluginpatches-metadata.toml")
    assert "emptyBarterHide" in meta or "no barter gold" in meta
    more = read(ROOT, "docs", "MORE_INFO.md")
    assert "emptyBarterHide" in more


def test_files_are_utf8_lf_without_bom():
    for rel in ("patches/emptyBarterHide.lua", "config.lua", "main.lua", "mcm.lua"):
        with open(os.path.join(MOD, rel), "rb") as f:
            data = f.read()
        assert not data.startswith(b"\xef\xbb\xbf") and b"\r\n" not in data, rel
        data.decode("utf-8")
    for rel in (os.path.join(ROOT, "lua tools", "mwpluginpatches-metadata.toml"),
                os.path.join(ROOT, "docs", "MORE_INFO.md"),
                os.path.join(ROOT, "tests", "test_empty_barter_hide.py")):
        with open(rel, "rb") as f:
            data = f.read()
        assert not data.startswith(b"\xef\xbb\xbf") and b"\r\n" not in data, rel


def test_luajit_loadfile_patch():
    path = os.path.join(MOD, "patches", "emptyBarterHide.lua")
    out = subprocess.run([LUAJIT, "-e", "assert(loadfile([[%s]]))" % path.replace("\\", "/")],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stdout + out.stderr
