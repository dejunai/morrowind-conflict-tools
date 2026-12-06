"""mwcompanions share: in a living NPC's share, worn items get the equipped frame and armor tooltips give the rating
from the NPC's skill; off by default, pickpocketing and corpses left alone."""
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUAJIT = os.environ.get("MWMANAGER_LUAJIT", os.path.join(ROOT, "tools", "luajit", "luajit.exe"))
MOD = os.path.join(ROOT, "lua tools", "MWSE", "mods", "mwsuite", "mwcompanions").replace("\\", "/")
pytestmark = pytest.mark.skipif(not os.path.isfile(LUAJIT), reason="LuaJIT not available")

SCRIPT = r"""
cfg = { enabled = true, shareEquipped = true }
package.loaded["mwcompanions.config"] = cfg
package.loaded["suitelog"] = { info = function() end }
local helpAfter
local contents
tes3 = { objectType = { armor = "armo" }, gmst = { sArmorRating = 1 },
  findGMST = function() return { value = "Armor Rating" } end }
local label = { text = "Armor Rating: 41" }
local tooltip = { children = { { text = "Steel Cuirass", children = {} }, { children = { label } } } }
tes3ui = { findMenu = function() return contents end, findHelpLayerMenu = function() return tooltip end }
local share = assert(loadfile([[@@MOD@@/share.lua]]))()
local jiub = { mobile = { skill = 15 }, object = { hasItemEquipped = function(_, item) return item.worn end } }
local pick = 0
local viaActor = false
contents = { getPropertyInt = function() return pick end, getPropertyObject = function(_, prop)
  if viaActor then return prop == "MenuContents_Actor" and { reference = jiub } or nil end
  return jiub end }
local function tile(item)
  local el = { contentPath = "Textures\\menu_icon_none.tga", registerAfter = function(s, _, f) helpAfter = f end }
  share.onTileUpdated({ menu = contents, item = item, element = el })
  return el
end
local cuirass = { objectType = "armo", worn = true,
  calculateArmorRating = function(_, mob) return 41 * mob.skill / 30 end }
local spare = { objectType = "armo", worn = false, calculateArmorRating = cuirass.calculateArmorRating }
local ring = { objectType = "clot", worn = true, enchantment = {} }
assert(tile(cuirass).contentPath == "Textures\\mwsuite\\menu_icon_equip_gold.dds", "worn cuirass framed")
helpAfter()
assert(label.text == "Armor Rating: 20", label.text)
assert(tile(spare).contentPath == "Textures\\menu_icon_none.tga", "spare cuirass not framed")
assert(tile(ring).contentPath == "Textures\\mwsuite\\menu_icon_magic_equip_gold.dds", "enchanted and worn")
pick = 1
assert(tile(cuirass).contentPath == "Textures\\menu_icon_none.tga", "pickpocketing: nothing")
pick = 0 jiub.mobile.isDead = true
assert(tile(cuirass).contentPath == "Textures\\menu_icon_none.tga", "a corpse: nothing")
jiub.mobile.isDead = nil viaActor = true
assert(tile(cuirass).contentPath == "Textures\\mwsuite\\menu_icon_equip_gold.dds", "owner found through MenuContents_Actor")
viaActor = false cfg.shareEquipped = false
assert(tile(cuirass).contentPath == "Textures\\menu_icon_none.tga", "off")
print("ok")
"""


def test_share_frames_worn_items_and_rates_armor_by_the_companion():
    out = subprocess.run([LUAJIT, "-"], input=SCRIPT.replace("@@MOD@@", MOD), capture_output=True, text=True, cwd=ROOT)
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), out.stdout + out.stderr


def test_share_does_not_load_the_vanilla_equip_texture_name():
    text = open(os.path.join(MOD, "share.lua"), encoding="utf-8").read()
    # Lua source writes game paths as Textures\\name (two backslashes); the comment may mention the old name once
    assert r"Textures\\menu_icon_equip." not in text
    assert r"Textures\\menu_icon_magic_equip." not in text
    assert r"MWSE\\mods\\mwsuite\\mwcompanions\\textures\\" not in text
    assert r"Textures\\mwsuite\\menu_icon_equip_gold.dds" in text
    tex = os.path.join(ROOT, "lua tools", "Textures", "mwsuite")
    gold = os.path.join(tex, "menu_icon_equip_gold.dds")
    magic = os.path.join(tex, "menu_icon_magic_equip_gold.dds")
    assert os.path.isfile(gold) and os.path.getsize(gold) == 2176
    assert os.path.isfile(magic) and os.path.getsize(magic) == 4224
