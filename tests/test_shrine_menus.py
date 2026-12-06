"""mwpluginpatches shrine menus: a blessing box without a way out gets a Cancel that resets the shrine's
QuestionState; blessing buttons named like a spell get that spell's tooltip; boxes that have Cancel/No, or shrines
without QuestionState, get no Cancel."""
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUAJIT = os.environ.get("MWMANAGER_LUAJIT", os.path.join(ROOT, "tools", "luajit", "luajit.exe"))
MOD = os.path.join(ROOT, "lua tools", "MWSE", "mods", "mwsuite", "mwpluginpatches").replace("\\", "/")
pytestmark = pytest.mark.skipif(not os.path.isfile(LUAJIT), reason="LuaJIT not available")

BOOT = r"""
handlers, left, tooltip = {}, false, nil
package.loaded["suitelog"] = { info = function() end }
package.loaded["mwpluginpatches.config"] = { enabled = true, shrineMenusEnabled = true }
local spell = { objectType = "spell", name = "Almsivi Restoration" }
tes3 = { player = {}, objectType = { spell = "spell" }, event = { activate = "activate", uiActivated = "ui" },
  uiEvent = { help = "help", mouseClick = "click" },
  getObject = function() return nil end,
  iterateObjects = function() local done = false return function() if not done then done = true return spell end end end }
tes3ui = { registerID = function(s) return s end, leaveMenuMode = function() left = true end,
  createTooltipMenu = function(p) tooltip = p.spell end }
event = { register = function(name, fn) handlers[name] = fn end }
function el(text) local e = { text = text, children = {}, ev = {} }
  function e:register(n, f) self.ev[n] = f end
  function e:createButton(p) local b = el(p.text) b.id = p.id table.insert(self.children, b) return b end
  return e end
function box(msg, buttons, layoutless)
  local row = el() for _, t in ipairs(buttons) do table.insert(row.children, el(t)) row.children[#row.children].parent = row end
  local m = { destroyed = false }
  function m:findChild(id) if id == "MenuMessage_message" then return { text = msg } end
    if id == "MenuMessage_button_layout" and not layoutless then return row end
    if id == "MenuMessage_button" then return row.children[1] end end
  function m:destroy() self.destroyed = true end
  function m:updateLayout() end
  return m, row
end
patch = assert(loadfile([[@@MOD@@/patches/shrineMenus.lua]]))()
assert(patch.init())
"""


def run(script):
    out = subprocess.run([LUAJIT, "-"], input=BOOT.replace("@@MOD@@", MOD) + script, capture_output=True, text=True,
                         cwd=ROOT)
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), out.stdout + out.stderr


def test_cancel_resets_shrine_and_spell_buttons_get_tooltips():
    run(r"""
local shrine = { context = { QuestionState = 20 } }
handlers.activate({ activator = tes3.player, target = shrine })
local m, row = box("What blessing do you ask for?", { "Cure Disease", "Almsivi Restoration" })
handlers.ui({ newlyCreated = true, element = m })
assert(#row.children == 3 and row.children[3].text == "Cancel", "cancel added")
row.children[2].ev.help() assert(tooltip and tooltip.name == "Almsivi Restoration", "spell tooltip")
assert(row.children[1].ev.help == nil, "no spell, no tooltip")
row.children[3].ev.click()
assert(shrine.context.QuestionState == 0 and m.destroyed and left, "cancel resets and closes")
print("ok")
""")


def test_no_cancel_when_one_exists_or_shrine_cannot_reset():
    run(r"""
handlers.activate({ activator = tes3.player, target = { context = { QuestionState = 20 } } })
local m, row = box("What blessing do you ask for?", { "Cure Disease", "Cancel" })
handlers.ui({ newlyCreated = true, element = m })
assert(#row.children == 2, "has cancel already")
local m2, row2 = box("Would you like to make a donation and receive a blessing?", { "Yes", "No" })
handlers.ui({ newlyCreated = true, element = m2 })
assert(#row2.children == 2, "donation box has No")
handlers.activate({ activator = tes3.player, target = { context = {} } })
local m3, row3 = box("What blessing do you ask for?", { "Cure Disease" })
handlers.ui({ newlyCreated = true, element = m3 })
assert(#row3.children == 1, "no QuestionState: no cancel")
print("ok")
""")


def test_finds_buttons_by_the_engines_ids_not_a_nonexistent_button_0():
    # Morrowind.exe has MenuMessage_button_layout and MenuMessage_button; MenuMessage_button_0 never exists, so a
    # lookup by it left every shrine box alone (Furn_shrineVelothcure_Elayne_U, 2026-12-06)
    run(r"""
local shrine = { context = { QuestionState = 20 } }
handlers.activate({ activator = tes3.player, target = shrine })
local m, row = box("What blessing do you ask for?", { "Cure Disease", "Almsivi Restoration" })
local ids = {}
local find = m.findChild
function m:findChild(id) ids[id] = true return find(self, id) end
handlers.ui({ newlyCreated = true, element = m })
assert(not ids["MenuMessage_button_0"], "does not look for MenuMessage_button_0")
assert(#row.children == 3 and row.children[3].text == "Cancel", "cancel added via the layout")
local m2, row2 = box("What blessing do you ask for?", { "Cure Disease", "Almsivi Restoration" }, true)
handlers.ui({ newlyCreated = true, element = m2 })
assert(#row2.children == 3 and row2.children[3].text == "Cancel", "cancel added via the button's parent")
print("ok")
""")