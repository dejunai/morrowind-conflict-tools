"""mwsuite's suitelistpages: the read-only Mod Config pages that list mwfloatfix_data.json, mwcollide_data.json and
mwperformers_data.json by plugin (header), cell (bulleted, indented) and object (indented further, no bullet), 100 objects to a page
with Previous/Next and Page X of Y, as mwsoundfix's page does. The file is read only when the page is opened,
and the parse is kept until the file changes. mwfloatfix, mwcollide and mwperformers each add one; the
performers page opens with a note that one bard per place is picked at random each playthrough."""
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LUAJIT = os.environ.get("MWMANAGER_LUAJIT", os.path.join(ROOT, "tools", "luajit", "luajit.exe"))
SUITE = os.path.join(ROOT, "lua tools", "MWSE", "mods", "mwsuite")
HELPER = os.path.join(SUITE, "suitelistpages.lua")
pytestmark = pytest.mark.skipif(not os.path.isfile(LUAJIT), reason="LuaJIT not available")

PRELUDE = r"""
package.path = "SUITE/?.lua;" .. package.path
local NB = "\194\160"
"""


def run_lua(body, tmp_path):
    f = tmp_path / "t.lua"
    suite = SUITE.replace("\\", "/")
    f.write_text((PRELUDE + body).replace("SUITE", suite), encoding="utf-8")
    r = subprocess.run([LUAJIT, str(f)], capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip().endswith("ok"), r.stderr + r.stdout


def test_paginate_boundaries(tmp_path):
    run_lua(r"""
local m = require("suitelistpages")
assert(m.PAGE_SIZE == 100)
local function check(total, page, want)
  local n = m.paginate(total, page)
  for k, v in pairs(want) do
    assert(n[k] == v, string.format("%s: total=%s page=%s got %s want %s", k, total, page, tostring(n[k]), tostring(v)))
  end
end
check(0, 1, { page = 1, pages = 1, first = 0, last = 0, hasPrev = false, hasNext = false, label = "Page 1 of 1" })
check(100, 1, { pages = 1, first = 1, last = 100, hasNext = false })
check(101, 1, { pages = 2, first = 1, last = 100, hasNext = true, label = "Page 1 of 2" })
check(101, 2, { page = 2, first = 101, last = 101, hasPrev = true, hasNext = false, label = "Page 2 of 2" })
check(101, 0, { page = 1 })
check(101, 99, { page = 2 })
print("ok")
""", tmp_path)


def test_groups_plugin_header_bulleted_cell_and_indented_objects(tmp_path):
    run_lua(r"""
local m = require("suitelistpages")
assert(m.CELL_INDENT == NB:rep(4) .. "- ", "cells: indented and bulleted")
assert(m.OBJECT_INDENT == NB:rep(10) and not m.OBJECT_INDENT:find("-", 1, true), "objects: indented further, no bullet")
local cells = {
  ["balmora, guild"] = { { id = "b_book", pos = { 1, 2, 3 }, from = "B.esp" }, { id = "a_cup", pos = { 4, 5, 6 }, from = "B.esp" } },
  ["#-2,-9"] = { { id = "crate", pos = { 0, 0, 0 }, from = "A.esp" }, { id = "lamp", pos = { 0, 0, 0 }, from = "B.esp" } },
  bad = { "not a table", { pos = { 1, 2, 3 } } },
}
local entries, nMods, nCells = m.collect(cells, function(e) return e.id end,
  function(k) return k == "#-2,-9" and "Seyda Neen (-2, -9)" or ("Balmora, Guild") end)
assert(#entries == 4 and nMods == 2 and nCells == 2, #entries .. " " .. nMods .. " " .. nCells)
local text = m.formatPageText(entries, m.paginate(#entries, 1))
local C, O = m.CELL_INDENT, m.OBJECT_INDENT
local want = table.concat({
  "A.esp (1)",
  C .. "Seyda Neen (-2, -9) (1)",
  O .. "crate",
  "",
  "B.esp (3)",
  C .. "Balmora, Guild (2)",
  O .. "a_cup",
  O .. "b_book",
  C .. "Seyda Neen (-2, -9) (1)",
  O .. "lamp",
}, "\n")
assert(text == want, "got:\n" .. text)
-- a describe or cell name that fails falls back to the id / key
local e2 = m.collect({ k = { { id = "x", from = "P.esp" } } }, function() error("boom") end, function() error("boom") end)
assert(e2[1].line == "x" and e2[1].cell == "k")
-- position and missing plugin
assert(m.position({ pos = { 1.6, -2.4, 3 } }) == "  [2, -2, 3]")
assert(m.position({}) == "")
local e3 = m.collect({ k = { { id = "x" } } })
assert(e3[1].mod == "(unknown plugin)")
print("ok")
""", tmp_path)


def test_continued_plugin_and_cell_across_pages(tmp_path):
    run_lua(r"""
local m = require("suitelistpages")
local list = {}
for i = 1, 150 do list[i] = { id = string.format("obj%03d", i), from = "Big.esp" } end
local entries = m.collect({ hall = list, ["#1,1"] = { { id = "z", from = "Zed.esp" } } }, function(e) return e.id end,
  function(k) return k == "hall" and "Hall" or "Out (1, 1)" end)
local g1 = m.pageGroups(entries, m.paginate(#entries, 1))
assert(#g1 == 1 and g1[1].title == "Big.esp (150)" and not g1[1].continued)
local objects = 0
for _, l in ipairs(g1[1].lines) do if l:find("obj", 1, true) then objects = objects + 1 end end
assert(objects == 100, "100 objects on a page, headers don't count")
assert(g1[1].lines[1] == m.CELL_INDENT .. "Hall (150)")
local g2 = m.pageGroups(entries, m.paginate(#entries, 2))
assert(#g2 == 2 and g2[1].title == "Big.esp (cont.)" and g2[1].continued, g2[1].title)
assert(g2[1].lines[1] == m.CELL_INDENT .. "Hall (cont.)", g2[1].lines[1])
assert(g2[1].lines[2] == m.OBJECT_INDENT .. "obj101")
assert(g2[2].title == "Zed.esp (1)" and g2[2].lines[1] == m.CELL_INDENT .. "Out (1, 1) (1)")
print("ok")
""", tmp_path)


MCM = r"""
local hosts, buttons, pageInfos, reads = {}, {}, {}, 0
STAMP = 1
lfs = { attributes = function(path)
  assert(path == "Data Files\\MWSE\\config\\thing_data.json", path)
  if DATA == nil then return nil end
  return { modification = STAMP, size = 10 }
end }
mwse = { log = function() end, loadConfig = function(name) assert(name == "thing_data"); reads = reads + 1; return DATA end }
tes3 = { palette = { headerColor = "hc" },
  getCell = function(o) if o.id then return { id = "Real " .. o.id } end return { name = "", region = { name = "Bitter Coast Region" } } end,
  getObject = function(id) if id == "named" then return { name = "A Name" } end end }
tes3ui = { getPalette = function(p) return p end }
local function info(text) return { text = text, elements = { info = { text = text } } } end
local function category(d)
  local cat = { label = d and d.label, postCreate = d and d.postCreate, components = {}, infos = {},
    elements = { label = {}, subcomponentsContainer = { children = {} } } }
  function cat:createInfo(o) local c = info(o.text); c.postCreate = o.postCreate; self.infos[#self.infos + 1] = c; return c end
  function cat:createCategory(o) local c = category(o); self.components[#self.components + 1] = c; return c end
  function cat:create() if self.postCreate then self:postCreate() end
    for _, c in ipairs(self.infos) do if c.postCreate then c:postCreate() end end end
  return cat
end
local page = {}
function page:createInfo(o) local c = info(o.text); pageInfos[#pageInfos + 1] = c; return c end
function page:createCategory(o) local c = category(o); hosts[#hosts + 1] = c; return c end
function page:createButton(o)
  assert(o.description and o.description ~= "")
  local b = { buttonText = o.buttonText, callback = o.callback }
  function b:enable() self.disabled = false end
  function b:disable() self.disabled = true end
  buttons[o.buttonText] = b
  return b
end
local template = { createPage = function(_, o) page.label = o.label; return page end }
local m = require("suitelistpages")
local _, state = m.createListPage(template, { label = "Things", configName = "thing_data", noun = "things",
  summary = function(data, total, nMods, nCells) return string.format("%d in %d cells from %d", total, nCells, nMods) end,
  missing = "MISSING", empty = "EMPTY" })
local function open() hosts[1]:postCreate() end
local function summary() return pageInfos[1].elements.info.text end
local function label() return pageInfos[2].elements.info.text end
local function groups() return hosts[1].components end
"""


def test_page_reads_lazily_caches_and_pages(tmp_path):
    run_lua(r"""
local list = {}
for i = 1, 101 do list[i] = { id = string.format("o%03d", i), pos = { i, 0, 0 }, from = "P.esp" } end
list[#list + 1] = { id = "named", pos = { 0, 0, 0 }, from = "A.esp" }
DATA = { generated = "now", cells = { ["inside"] = list, ["#3,-4"] = { { id = "rock", pos = { 1, 1, 1 }, from = "A.esp" } } } }
""" + MCM + r"""
assert(page.label == "Things")
assert(reads == 0, "nothing is read until the page is opened")
open()
assert(reads == 1)
assert(summary() == "103 in 2 cells from 2", summary())
assert(label() == "Page 1 of 2")
assert(buttons.Previous.disabled and not buttons.Next.disabled)
local g = groups()
assert(#g == 2 and g[1].label == "A.esp (2)" and g[2].label == "P.esp (101)", g[1].label)
assert(g[1].elements.label.font == m.HEADER_FONT and g[1].elements.label.color == "hc", "header colour, font 1")
local t1 = g[1].infos[1].text
assert(t1:find(m.CELL_INDENT .. "Bitter Coast Region (3, -4) (1)", 1, true), t1)
assert(t1:find(m.CELL_INDENT .. "Real inside (1)", 1, true), t1)
assert(t1:find(m.OBJECT_INDENT .. "A Name (named)  [0, 0, 0]", 1, true), t1)
assert(t1:find(m.OBJECT_INDENT .. "rock  [1, 1, 1]", 1, true), t1)
assert(t1:sub(-1) == "\n", "blank line before the next plugin")
assert(g[2].infos[1].text:sub(-1) ~= "\n", "none after the last")
assert(g[2].infos[1].elements.info.borderLeft == 16)
buttons.Next.callback()
assert(label() == "Page 2 of 2" and not buttons.Previous.disabled and buttons.Next.disabled)
g = groups()
assert(#g == 1 and g[1].label == "P.esp (cont.)" and g[1].infos[1].text:find("Real inside (cont.)", 1, true))
assert(g[1].infos[1].text:find("o100", 1, true) and g[1].infos[1].text:find("o101", 1, true))
buttons.Next.callback()
assert(label() == "Page 2 of 2", "next on the last page does nothing")
open()
assert(reads == 1 and label() == "Page 2 of 2", "opened again: the kept parse and page")
STAMP = 2
open()
assert(reads == 2 and label() == "Page 1 of 2", "the file changed: read again, back to page one")
print("ok")
""", tmp_path)


@pytest.mark.parametrize("data, want", [("nil", "MISSING"), ("{ cells = {} }", "EMPTY"), ("{ nocells = 1 }", "MISSING")])
def test_page_without_a_list(tmp_path, data, want):
    run_lua(f"DATA = {data}\n" + MCM + r"""
open()
assert(summary() == "WANT", summary())
assert(label() == "" and #groups() == 0)
assert(buttons.Previous.disabled and buttons.Next.disabled)
print("ok")
""".replace("WANT", want), tmp_path)


def test_collide_page_describes_the_kept_copy(tmp_path):
    main = os.path.join(SUITE, "mwcollide", "main.lua").replace("\\", "/")
    run_lua(r"""
local handlers, pages, hosts = {}, {}, {}
event = { register = function(n, f) handlers[n] = f end }
lfs = { attributes = function() return { modification = 1, size = 1 } end }
local DATA = { generated = "g", cells = { hall = {
  { id = "crate", pos = { 1, 2, 3 }, from = "Early.esp", kept = "Late.esp", keptObject = "Crate" },
  { id = "ivy", pos = { 1, 2, 3 }, from = "Early.esp", kept = "Late.esp", keptObject = "lantern" } } } }
local function stubPage(o)
  local p = { label = o.label, infos = {} }
  function p:createInfo(x) local c = { text = x.text, elements = { info = {} } }; self.infos[#self.infos + 1] = c; return c end
  function p:createCategory(d)
    local c = { postCreate = d.postCreate, components = {}, elements = { subcomponentsContainer = { children = {} } } }
    function c:createCategory(x) local k = { label = x.label, infos = {}, elements = { label = {} } }
      function k:createInfo(y) self.infos[#self.infos + 1] = { text = y.text }; return self.infos[#self.infos] end
      function k:create() end
      self.components[#self.components + 1] = k; return k end
    hosts[#hosts + 1] = c; return c
  end
  function p:createButton() return { enable = function() end, disable = function() end } end
  function p:createOnOffButton() end
  pages[#pages + 1] = p; return p
end
local template = { saveOnClose = function() end, register = function() end,
  createPage = function(_, o) return stubPage(o) end, createSideBarPage = function(_, o) return stubPage(o) end }
mwse = { log = function() end, loadConfig = function(name, d) if name == "mwcollide_data" then return DATA end return d end,
  mcm = { createTemplate = function() return template end, createTableVariable = function() return {} end } }
tes3 = { event = setmetatable({}, { __index = function(_, k) return k end }), palette = {},
  getCell = function(o) return { id = o.id } end, getObject = function() return nil end }
assert(loadfile("MAIN"))()
handlers.modConfigReady()
assert(pages[2] and pages[2].label == "Doubled Objects List", "the list page follows Settings")
hosts[1]:postCreate()
assert(pages[2].infos[1].text:find("2 doubled object%(s%) in 1 cell%(s%), from 1 plugin%(s%)"), pages[2].infos[1].text)
local body = hosts[1].components[1].infos[1].text
assert(hosts[1].components[1].label == "Early.esp (2)")
assert(body:find(m_OBJ .. "crate  -  doubled with Late.esp  [1, 2, 3]", 1, true), body)
assert(body:find(m_OBJ .. "ivy  -  doubled with Late.esp's lantern  [1, 2, 3]", 1, true), body)
print("ok")
""".replace("MAIN", main).replace("m_OBJ", "NB:rep(10)"), tmp_path)


def test_floatfix_and_collide_add_their_list_pages():
    for leaf, cfg, label in (("mwfloatfix", "mwfloatfix_data", "Listed Items"),
                             ("mwcollide", "mwcollide_data", "Doubled Objects List"),
                             ("mwperformers", "mwperformers_data", "Listed Performers"),
                             ("mwstranded", "mwstranded_data", "Listed Objects")):
        with open(os.path.join(SUITE, leaf, "main.lua"), encoding="utf-8") as f:
            src = f.read()
        assert 'pcall(require, "suitelistpages")' in src, leaf
        assert f'configName = "{cfg}"' in src and f'label = "{label}"' in src, leaf
        # added before the menu is registered, and the list is not read at load time by the page
        assert src.index("createListPage") < src.rindex("template:register()"), leaf


def test_helper_is_lf_utf8_without_bom():
    with open(HELPER, "rb") as f:
        raw = f.read()
    assert not raw.startswith(b"\xef\xbb\xbf") and b"\r\n" not in raw
    raw.decode("utf-8")


def test_performers_page_opens_with_the_random_bard_note(tmp_path):
    main = os.path.join(SUITE, "mwperformers", "main.lua").replace("\\", "/")
    with open(os.path.join(SUITE, "mwperformers", "main.lua"), encoding="utf-8") as f:
        src = f.read()
    assert "picked at random" in src and "playthrough" in src
    run_lua(r"""
local DATA = { generated = "g", cells = {
  ["inn"] = { { id = "bard_a", pos = { 1, 2, 3 }, from = "A.esp" }, { id = "bard_b", pos = { 4, 5, 6 }, from = "B.esp" } },
  ["hut"] = { { id = "drummer", pos = { 0, 0, 0 }, from = "A.esp" } } } }
""" + MCM.replace("assert(name == \"thing_data\"); ", "").replace(
        'assert(path == "Data Files\\\\MWSE\\\\config\\\\thing_data.json", path)', "") + r"""
-- the helper alone: a note goes first, in the header colour, and wraps
local notePage = { infos = {} }
function notePage:createInfo(o) local c = { text = o.text, postCreate = o.postCreate, elements = { info = {} } }
  self.infos[#self.infos + 1] = c; return c end
function notePage:createCategory() return { } end
function notePage:createButton() return { } end
m.createListPage({ createPage = function() return notePage end }, { label = "N", configName = "x", note = "NOTE" })
assert(notePage.infos[1].text == "NOTE")
notePage.infos[1]:postCreate()
assert(notePage.infos[1].elements.info.color == "hc" and notePage.infos[1].elements.info.wrapText)
-- the real page
local handlers, pages = {}, {}
event = { register = function(n, f) handlers[n] = f end }
mwse.loadConfig = function(name, d) if name == "mwperformers_data" then return DATA end return d end
local function stub(o)
  local p = { label = o.label, infos = {}, cats = {} }
  function p:createInfo(x) local c = { text = x.text, elements = { info = {} } }; self.infos[#self.infos + 1] = c; return c end
  function p:createCategory(d)
    local c = { postCreate = d.postCreate, components = {}, elements = { subcomponentsContainer = { children = {} } } }
    function c:createCategory(x) local k = { label = x.label, infos = {}, elements = { label = {} } }
      function k:createInfo(y) self.infos[#self.infos + 1] = { text = y.text }; return self.infos[#self.infos] end
      function k:create() end
      self.components[#self.components + 1] = k; return k end
    self.cats[#self.cats + 1] = c; return c
  end
  function p:createButton() return { enable = function() end, disable = function() end } end
  function p:createOnOffButton() end
  function p:createSlider() end
  pages[#pages + 1] = p; return p
end
mwse.mcm = { createTemplate = function() return { saveOnClose = function() end, register = function() end,
  createPage = function(_, o) return stub(o) end, createSideBarPage = function(_, o) return stub(o) end } end,
  createTableVariable = function() return {} end }
local any = {}
setmetatable(any, { __index = function() return any end, __call = function() return any end })
setmetatable(tes3, { __index = function() return any end })
tes3.event = setmetatable({}, { __index = function(_, k) return k end })
setmetatable(_G, { __index = function() return any end })
assert(loadfile("MAIN"))()
handlers.modConfigReady()
local p = pages[#pages]
assert(p.label == "Listed Performers")
assert(p.infos[1].text:find("picked at random", 1, true) and p.infos[1].text:find("playthrough", 1, true),
  "the note is the first thing on the page")
p.cats[1]:postCreate()
assert(p.infos[2].text:find("3 performer%(s%) in 2 place%(s%), from 2 plugin%(s%)"), p.infos[2].text)
local a = p.cats[1].components[1]
assert(a.label == "A.esp (2)", a.label)
assert(a.infos[1].text:find(NB:rep(10) .. "bard_a  -  one of 2 performers here  [1, 2, 3]", 1, true), a.infos[1].text)
assert(a.infos[1].text:find(NB:rep(10) .. "drummer  [0, 0, 0]", 1, true), a.infos[1].text)
print("ok")
""".replace("MAIN", main), tmp_path)


def test_stranded_page_lists_objects_by_plugin_and_interior(tmp_path):
    main = os.path.join(SUITE, "mwstranded", "main.lua").replace("\\", "/")
    run_lua(r"""
local handlers, pages = {}, {}
event = { register = function(n, f) handlers[n] = f end }
lfs = { attributes = function() return { modification = 1, size = 1 } end }
local DATA = { version = 1, generated = "g", cells = {
  ["old keep"] = { arrival = { 1, 2, 3, 0 }, objects = {
    { id = "guard", pos = { 10, 20, 30 }, from = "Early.esp", type = "NPC_", action = "move" },
    { id = "wall", pos = { 1, 1, 1 }, from = "Early.esp", type = "STAT", action = "hide" },
    { id = "odd", pos = { 2, 2, 2 }, from = "Other.esp", type = "XXXX", action = "leave" } } },
  ["no list"] = { arrival = nil } } }
local function stub(o)
  local p = { label = o.label, infos = {}, cats = {} }
  function p:createInfo(x) local c = { text = x.text, elements = { info = {} } }; self.infos[#self.infos + 1] = c; return c end
  function p:createCategory(d)
    local c = { postCreate = d.postCreate, components = {}, elements = { subcomponentsContainer = { children = {} } } }
    function c:createCategory(x) local k = { label = x.label, infos = {}, elements = { label = {} } }
      function k:createInfo(y) self.infos[#self.infos + 1] = { text = y.text }; return self.infos[#self.infos] end
      function k:create() end
      self.components[#self.components + 1] = k; return k end
    self.cats[#self.cats + 1] = c; return c
  end
  function p:createButton() return { enable = function() end, disable = function() end } end
  function p:createOnOffButton() end
  pages[#pages + 1] = p; return p
end
local reads = 0
mwse = { log = function() end,
  loadConfig = function(name, d) if name == "mwstranded_data" then reads = reads + 1; return DATA end return d end,
  mcm = { createTemplate = function() return { saveOnClose = function() end, register = function() end,
    createPage = function(_, o) return stub(o) end, createSideBarPage = function(_, o) return stub(o) end } end,
    createTableVariable = function() return {} end } }
local any = {}
setmetatable(any, { __index = function() return any end, __call = function() return any end })
tes3 = { event = setmetatable({}, { __index = function(_, k) return k end }), palette = {},
  getCell = function(o) return { id = o.id:gsub("^%l", string.upper) } end, getObject = function() return nil end }
setmetatable(tes3, { __index = function() return any end })
setmetatable(_G, { __index = function() return any end })
assert(loadfile("MAIN"))()
local loadsAtStart = reads
handlers.modConfigReady()
assert(reads == loadsAtStart, "building the menu doesn't read the list")
local p = pages[#pages]
assert(p.label == "Listed Objects")
p.cats[1]:postCreate()
assert(reads == loadsAtStart + 1)
assert(p.infos[1].text:find("3 stranded object%(s%) in 1 rebuilt interior%(s%), from 2 plugin%(s%)"), p.infos[1].text)
assert(p.infos[1].text:find("1 to bring into the rebuilt layout, 1 to hide, 1 left", 1, true), p.infos[1].text)
assert(p.infos[2].text == "Page 1 of 1")
local g = p.cats[1].components
assert(#g == 2 and g[1].label == "Early.esp (2)" and g[2].label == "Other.esp (1)", g[1].label)
local t = g[1].infos[1].text
local C, O = NB:rep(4) .. "- ", NB:rep(10)
assert(t:find(C .. "Old keep (2)", 1, true), t)
assert(t:find(O .. "guard  -  person, brought into the rebuilt layout  [10, 20, 30]", 1, true), t)
assert(t:find(O .. "wall  -  scenery, hidden  [1, 1, 1]", 1, true), t)
assert(g[2].infos[1].text:find(O .. "odd  -  xxxx, left where it is (no way into the rebuilt layout)  [2, 2, 2]", 1, true),
  g[2].infos[1].text)
print("ok")
""".replace("MAIN", main), tmp_path)
