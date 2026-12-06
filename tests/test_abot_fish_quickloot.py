"""mwpluginpatches Abot's Water Life + More QuickLoot: a dead Water Life creature
gets no More QuickLoot menu, so a normal activation reaches Abot's script. Done
by blocking and claiming More QuickLoot's pick_container event at a higher
priority. Neither mod is edited."""
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUAJIT = os.environ.get("MWMANAGER_LUAJIT", os.path.join(ROOT, "tools", "luajit", "luajit.exe"))
MOD = os.path.join(ROOT, "lua tools", "MWSE", "mods", "mwsuite", "mwpluginpatches").replace("\\", "/")
pytestmark = pytest.mark.skipif(not os.path.isfile(LUAJIT), reason="LuaJIT not available")

BOOT = r"""
registered, logs = {}, {}
package.loaded["suitelog"] = { info = function(fmt, ...) logs[#logs + 1] = string.format(fmt, ...) end }
cfg = {
  enabled = true, abotFishQuickLootEnabled = true,
  abot = true, mql = true,
  isAbotFishQuickLootActive = function() return cfg.abot and cfg.mql end,
}
package.loaded["mwpluginpatches.config"] = cfg
tes3 = { objectType = { creature = 1, npc = 2 } }
-- a small event bus that honours priority and filter like MWSE does
event = {
  register = function(name, fn, opts)
    registered[name] = registered[name] or {}
    local list = registered[name]
    list[#list + 1] = { fn = fn, priority = (opts and opts.priority) or 0, filter = opts and opts.filter }
    table.sort(list, function(a, b) return a.priority > b.priority end)
  end,
}
function trigger(name, payload, opts)
  for _, h in ipairs(registered[name] or {}) do
    if h.filter == nil or (opts and opts.filter == h.filter) then h.fn(payload) end
  end
  return payload
end
-- More QuickLoot's own Dead handler (default priority 0), as in containers/Dead.lua
deadPicked = 0
event.register("herbert:MQL.pick_container", function(e)
  if e.claim or e.container_cls or e.is_organic or e.ref.isDead ~= true then return end
  e.container_cls = "Dead"
  deadPicked = deadPicked + 1
end, { filter = 1 })
function ref(script, dead, baseOnly, opts)
  opts = opts or {}
  local obj = { id = opts.id or "x", script = script and { id = script } or nil, sourceMod = opts.sourceMod }
  local r = { isDead = dead }
  if baseOnly then r.baseObject = obj else r.baseObject = obj; r.object = obj end
  return r
end
function pick(r)
  local e = { ref = r, is_organic = false, block = false, claim = false }
  trigger("herbert:MQL.pick_container", e, { filter = 1 })
  return e
end
local patch = assert(loadfile([[@@MOD@@/patches/abotFishQuickLoot.lua]]))()
"""


def run(script):
    out = subprocess.run(
        [LUAJIT, "-"],
        input=(BOOT + script).replace("@@MOD@@", MOD),
        capture_output=True,
        text=True,
        cwd=ROOT,
        timeout=30,
    )
    assert out.returncode == 0 and out.stdout.strip().endswith("ok"), out.stdout + out.stderr


def test_luajit_loadfile_patch_and_wiring_files():
    for rel in ("patches/abotFishQuickLoot.lua", "main.lua", "mcm.lua", "config.lua"):
        path = os.path.join(MOD, rel)
        out = subprocess.run(
            [LUAJIT, "-e", "assert(loadfile([[%s]]))" % path.replace("\\", "/")],
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert out.returncode == 0, rel + out.stdout + out.stderr


def test_init_registers_only_with_both_mods_and_the_suite_on():
    run(r"""
cfg.abot = false
assert(patch.init() == false and not patch.isRegistered())
cfg.abot, cfg.mql = true, false
assert(patch.init() == false and not patch.isRegistered())
cfg.mql = true
cfg.enabled = false
assert(patch.init() == false and not patch.isRegistered())
cfg.enabled = true
assert(patch.init() == true and patch.isRegistered())
local list = registered["herbert:MQL.pick_container"]
-- ours is the first handler, above More QuickLoot's own at priority 0, and only for creatures
assert(list[1].fn == patch.onPickContainer and list[1].priority > 0 and list[1].filter == 1)
-- a second init adds nothing
local n = #list
patch.init()
assert(#registered["herbert:MQL.pick_container"] == n)
print("ok")
""")


def test_dead_water_life_creatures_get_no_quickloot_container():
    run(r"""
assert(patch.init())
-- fish scripts still match (including vanilla slaughterfish and case folding)
for _, script in ipairs({ "ab01wlcrFishFreshScript", "ab01wlcrFishSaltScript", "ab01wlcrSlaughterFishScript",
                          "AB01WLCRFISHFRESHSCRIPT" }) do
  local e = pick(ref(script, true))
  assert(e.block == true and e.claim == true and e.container_cls == nil, script)
end
-- other Water Life scripts (crabs, predators, dreugh, drowned corpses) also match
for _, script in ipairs({ "ab01wlcrCrabScript", "ab01wlcrPredatorScript", "ab01wlcrCorpseDeadScript",
                          "ab01wlcrDreughScript" }) do
  local e = pick(ref(script, true))
  assert(e.block == true and e.claim == true and e.container_cls == nil, script)
end
assert(deadPicked == 0)
-- only the base object carries the script (a cloned object without its own) still matches
local e = pick(ref("ab01wlcrSaltScript", true, true))
assert(e.block and e.claim and e.container_cls == nil)
-- sourceMod of the creature record (abotWaterLife.esm or its TR addon), even with no script
e = pick(ref(nil, true, false, { id = "dreugh", sourceMod = "abotWaterLife.esm" }))
assert(e.block and e.claim and e.container_cls == nil)
e = pick(ref(nil, true, false, { id = "ab01TRseatroll", sourceMod = "ABOTWATERLIFETRADDON.ESP" }))
assert(e.block and e.claim and e.container_cls == nil)
-- id prefix ab01wl or ab01TR when a later patch won the record (sourceMod is not Water Life, no script)
e = pick(ref(nil, true, false, { id = "ab01wlCorpse", sourceMod = "avp BTBGI-NE - Creature Buffs - abotWaterLife.esp" }))
assert(e.block and e.claim and e.container_cls == nil)
e = pick(ref(nil, true, false, { id = "AB01TRSEATROLL" }))
assert(e.block and e.claim and e.container_cls == nil)
print("ok")
""")


def test_everything_else_keeps_the_quickloot_menu():
    run(r"""
assert(patch.init())
-- a live Water Life creature
local e = pick(ref("ab01wlcrFishFreshScript", false))
assert(e.block == false and e.claim == false)
e = pick(ref("ab01wlcrCrabScript", false, false, { id = "ab01crab01", sourceMod = "abotWaterLife.esm" }))
assert(e.block == false and e.claim == false)
-- other scripts, no script, an unknown isDead
for _, r in ipairs({ ref("someOtherScript", true), ref(nil, true),
                     ref("ab01wlcrFishFreshScript", nil) }) do
  local e2 = pick(r)
  assert(e2.block == false and e2.claim == false)
end
-- Abot's birds and guars share the ab01 id prefix but are not Water Life
e = pick(ref(nil, true, false, { id = "ab01bird01", sourceMod = "abotWhereAreAllBirdsGoing.esp" }))
assert(e.block == false and e.claim == false)
e = pick(ref(nil, true, false, { id = "ab01guGuarPackMount", sourceMod = "abotGuars.esp" }))
assert(e.block == false and e.claim == false)
-- vanilla slaughterfish or dreugh not last-modified by Water Life and without Abot's script
e = pick(ref(nil, true, false, { id = "slaughterfish", sourceMod = "Morrowind.esm" }))
assert(e.block == false and e.claim == false)
e = pick(ref(nil, true, false, { id = "dreugh", sourceMod = "Morrowind.esm" }))
assert(e.block == false and e.claim == false)
assert(deadPicked == 6)
-- a bad reference or payload never raises
patch.onPickContainer(nil)
patch.onPickContainer({})
patch.onPickContainer({ ref = setmetatable({}, { __index = function() error("dead ref") end }) })
print("ok")
""")


def test_toggle_is_read_at_event_time_and_nothing_is_logged_while_playing():
    run(r"""
assert(patch.init())
cfg.abotFishQuickLootEnabled = false
local e = pick(ref("ab01wlcrFishFreshScript", true))
assert(e.block == false and e.claim == false and e.container_cls == "Dead")
cfg.abotFishQuickLootEnabled = true
e = pick(ref("ab01wlcrFishFreshScript", true))
assert(e.block == true and e.container_cls == nil)
assert(#logs == 0)
-- toggle off at start: registered, but init reports it is not active
cfg.abotFishQuickLootEnabled = false
package.loaded["mwpluginpatches.patches.abotFishQuickLoot"] = nil
registered = {}
local p2 = assert(loadfile([[@@MOD@@/patches/abotFishQuickLoot.lua]]))()
assert(p2.init() == false and p2.isRegistered())
print("ok")
""")


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


def test_wired_into_main_mcm_config_and_docs():
    main = read(MOD, "main.lua")
    assert 'require("mwpluginpatches.patches.abotFishQuickLoot")' in main
    assert "abotFishQuickLoot.init()" in main
    assert 'id = "abotFishQuickLootEnabled"' in read(MOD, "mcm.lua")
    config = read(MOD, "config.lua")
    assert "abotFishQuickLootEnabled = config.isAbotFishQuickLootActive()" in config
    assert 'tes3.isModActive("abotWaterLife.esm")' in config
    assert "herbert100/more quickloot/main.lua" in config
    assert "dead Water Life creature" in read(ROOT, "docs", "MORE_INFO.md")
    assert "Abot's Water Life: Dead Creatures and QuickLoot" in read(ROOT, "docs", "MWSUITE-README.md")
    assert "abotFishQuickLoot" in read(ROOT, "docs", "dev", "CHANGELOG.md")
    assert "When Abot's Water Life and More QuickLoot are detected" in read(ROOT, "docs", "dev", "CHANGELOG.md")
    assert "More QuickLoot" in read(ROOT, "lua tools", "mwpluginpatches-metadata.toml")


def test_files_are_utf8_lf_without_bom():
    for rel in ("patches/abotFishQuickLoot.lua",):
        with open(os.path.join(MOD, rel), "rb") as f:
            data = f.read()
        assert not data.startswith(b"\xef\xbb\xbf") and b"\r\n" not in data
        data.decode("ascii")
