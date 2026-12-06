"""mwpluginpatches unlockNoCrime: a locked door or container the player may freely unlock gets a
tooltip line; owned locks, trapped-but-unlocked objects, and a door whose opposite side is owned
without access, get none."""
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUAJIT = os.environ.get("MWMANAGER_LUAJIT", os.path.join(ROOT, "tools", "luajit", "luajit.exe"))
MOD = os.path.join(ROOT, "lua tools", "MWSE", "mods", "mwsuite", "mwpluginpatches").replace("\\", "/")
pytestmark = pytest.mark.skipif(not os.path.isfile(LUAJIT), reason="LuaJIT not available")

BOOT = r"""
handlers, labels, denied, owners = {}, {}, {}, {}
package.loaded["suitelog"] = { info = function() end }
package.loaded["mwpluginpatches.config"] = { enabled = true, unlockNoCrimeTooltipEnabled = true }
tes3 = {
  objectType = { door = "door", container = "container", npc = "npc" },
  event = { uiObjectTooltip = "uiObjectTooltip" },
  hasOwnershipAccess = function(p) return denied[p.target] ~= true end,
  getOwner = function(p) return owners[p.reference] end,
}
tes3ui = { registerID = function(s) return s end }
event = { register = function(name, fn) handlers[name] = fn end }

function tooltip()
  local t = { children = {}, destroyed = false }
  function t:findChild(id)
    for _, c in ipairs(self.children) do if c.id == id then return c end end
  end
  function t:createLabel(p)
    local e = { id = p.id, text = p.text }
    table.insert(self.children, e)
    table.insert(labels, p.text)
    return e
  end
  function t:updateLayout() end
  return t
end

function door(opts)
  opts = opts or {}
  local cell = opts.cell or { name = "here" }
  local ref = {
    object = { objectType = tes3.objectType.door },
    cell = cell,
    lockNode = opts.lockNode,
    destination = opts.destination,
  }
  return ref
end

function container(opts)
  opts = opts or {}
  return {
    object = { objectType = tes3.objectType.container },
    lockNode = opts.lockNode,
  }
end

patch = assert(loadfile([[@@MOD@@/patches/unlockNoCrime.lua]]))()
assert(patch.init())
"""


def run(script):
    out = subprocess.run([LUAJIT, "-"], input=BOOT.replace("@@MOD@@", MOD) + script, capture_output=True, text=True,
                         cwd=ROOT)
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), out.stdout + out.stderr


def test_unowned_locked_door_gets_the_not_owned_line():
    run(r"""
local ref = door({ lockNode = { locked = true } })
local tip = tooltip()
handlers.uiObjectTooltip({ tooltip = tip, reference = ref, object = ref.object })
assert(patch.tooltipText(ref) == "Not owned: no crime to unlock")
assert(labels[1] == "Not owned: no crime to unlock")
assert(tip:findChild("MWCT_UnlockNoCrime"))
print("ok")
""")


def test_owned_with_access_gets_the_shorter_line():
    run(r"""
local ref = door({ lockNode = { locked = true } })
owners[ref] = { objectType = tes3.objectType.npc, name = "Fargoth" }
assert(patch.tooltipText(ref) == "No crime to unlock")
handlers.uiObjectTooltip({ tooltip = tooltip(), reference = ref, object = ref.object })
assert(labels[1] == "No crime to unlock")
print("ok")
""")


def test_owned_without_access_gets_no_line():
    run(r"""
local ref = container({ lockNode = { locked = true } })
owners[ref] = { name = "Arrille" }
denied[ref] = true
assert(patch.tooltipText(ref) == nil)
local tip = tooltip()
handlers.uiObjectTooltip({ tooltip = tip, reference = ref, object = ref.object })
assert(#labels == 0 and not tip:findChild("MWCT_UnlockNoCrime"))
print("ok")
""")


def test_trapped_but_unlocked_gets_no_line():
    run(r"""
local ref = door({ lockNode = { locked = false, trap = {} } })
assert(patch.tooltipText(ref) == nil)
local ref2 = container({})
assert(patch.tooltipText(ref2) == nil, "no lock node")
print("ok")
""")


def test_locked_unowned_container_gets_the_line():
    run(r"""
local ref = container({ lockNode = { locked = true } })
assert(patch.tooltipText(ref) == "Not owned: no crime to unlock")
print("ok")
""")


def test_inventory_or_non_door_gets_no_line():
    run(r"""
local tip = tooltip()
handlers.uiObjectTooltip({ tooltip = tip, reference = nil, object = { objectType = tes3.objectType.container } })
assert(#labels == 0, "inventory has no reference")
local misc = { object = { objectType = "misc" }, lockNode = { locked = true } }
assert(patch.tooltipText(misc) == nil)
print("ok")
""")


def test_opposite_owned_door_without_access_suppresses_the_line():
    run(r"""
local here = { name = "outside" }
local inside = { name = "Fargoth's House" }
local innerDoors = {}
function inside:iterateReferences(kind)
    local i = 0
    return function()
        i = i + 1
        return innerDoors[i]
    end
end
local inner = {
    object = { objectType = tes3.objectType.door },
    cell = inside,
    destination = { cell = here },
    lockNode = { locked = true },
}
owners[inner] = { name = "Fargoth" }
denied[inner] = true
innerDoors[1] = inner
local outer = door({
    cell = here,
    lockNode = { locked = true },
    destination = { cell = inside },
})
assert(patch.tooltipText(outer) == nil, "other side is owned without access")
-- if the player also has access to the inner door, the unowned outer door still gets the unowned line
denied[inner] = nil
assert(patch.tooltipText(outer) == "No crime to unlock", "inner door is owned but accessible")
print("ok")
""")


def test_toggle_off_adds_no_line_without_a_restart():
    run(r"""
local ref = door({ lockNode = { locked = true } })
assert(patch.tooltipText(ref) == "Not owned: no crime to unlock")
package.loaded["mwpluginpatches.config"].unlockNoCrimeTooltipEnabled = false
local tip = tooltip()
handlers.uiObjectTooltip({ tooltip = tip, reference = ref, object = ref.object })
assert(#labels == 0)
print("ok")
""")


def test_does_not_add_the_line_twice():
    run(r"""
local ref = door({ lockNode = { locked = true } })
local tip = tooltip()
handlers.uiObjectTooltip({ tooltip = tip, reference = ref, object = ref.object })
handlers.uiObjectTooltip({ tooltip = tip, reference = ref, object = ref.object })
assert(#labels == 1)
print("ok")
""")
