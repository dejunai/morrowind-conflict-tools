--[[
    suitelistpages - a read-only Mod Config page that lists a --cell-conflicts data file (credit: dej (dejunai)).

    mwfloatfix, mwcollide, mwperformers and mwstranded each add one: the objects their MWSE\config\<name>.json lists, grouped as
        Plugin.esp (objects)                     <- header (header colour, font 1), the plugin that placed them
            - Cell name (objects)                <- bulleted, indented
                  object id  -  why  [x, y, z]   <- indented further, no bullet
    100 objects to a page (headers don't count), Previous / Next and "Page X of Y", as on mwsoundfix's page.
    A group or cell that runs on from the page before repeats its line as "Name (cont.)".

    The file is read only when the page is opened, never while playing, and the result is kept: opening the
    page again costs one file-attribute check (it is read again only if mwdialog_check rewrote it).
    It is not a mod of its own (no main.lua): the suite root main.lua puts this folder on package.path.
]]

local M = {}

M.PAGE_SIZE = 100
local NBSP = "\194\160"            -- tes3ui Info labels trim ordinary leading spaces
M.CELL_INDENT = string.rep(NBSP, 4) .. "- "
M.OBJECT_INDENT = string.rep(NBSP, 10)
M.HEADER_FONT = 1                  -- as mwsoundfix: plugin headers in font 1 and the header colour

-- Page X of Y for `total` objects, `size` to a page (page clamped to 1..pages)
function M.paginate(total, page, size)
    size = size or M.PAGE_SIZE
    total = tonumber(total) or 0
    if total < 0 then total = 0 end
    local pages = 1
    if total > 0 then pages = math.ceil(total / size) end
    page = math.floor(tonumber(page) or 1)
    if page < 1 then page = 1 end
    if page > pages then page = pages end
    local first, last = 0, 0
    if total > 0 then
        first = (page - 1) * size + 1
        last = math.min(total, page * size)
    end
    return {
        page = page, pages = pages, first = first, last = last, total = total,
        hasPrev = page > 1, hasNext = page < pages,
        label = string.format("Page %d of %d", page, pages),
    }
end

local function lower(s) return string.lower(tostring(s or "")) end

-- cells: { cellKey = { { id =, pos =, from =, ... }, ... } } -> entries sorted by plugin, cell, object;
-- each { mod, cell (display name), line }, plus how many plugins and how many cells
-- describe(e, cellKey, cellList) -> the object's line; cellName(key) -> the cell's display name (both optional)
function M.collect(cells, describe, cellName)
    local entries, mods, cellSet = {}, {}, {}
    if type(cells) ~= "table" then return entries, 0, 0 end
    local names = {}
    for key, list in pairs(cells) do
        if type(key) == "string" and type(list) == "table" then
            local name = names[key]
            if not name then
                local ok, n = true, key
                if cellName then ok, n = pcall(cellName, key) end
                name = (ok and type(n) == "string" and n ~= "") and n or key
                names[key] = name
            end
            for _, e in ipairs(list) do
                if type(e) == "table" and type(e.id) == "string" then
                    local mod = (type(e.from) == "string" and e.from ~= "") and e.from or "(unknown plugin)"
                    local ok, line = true, e.id
                    if describe then ok, line = pcall(describe, e, key, list) end
                    if not ok or type(line) ~= "string" or line == "" then line = e.id end
                    entries[#entries + 1] = { mod = mod, cell = name, line = line, n = #entries + 1 }
                    mods[lower(mod)] = true
                    cellSet[lower(key)] = true
                end
            end
        end
    end
    table.sort(entries, function(a, b)
        local am, bm = lower(a.mod), lower(b.mod)
        if am ~= bm then return am < bm end
        local ac, bc = lower(a.cell), lower(b.cell)
        if ac ~= bc then return ac < bc end
        local al, bl = lower(a.line), lower(b.line)
        if al ~= bl then return al < bl end
        return a.n < b.n
    end)
    local nMods, nCells = 0, 0
    for _ in pairs(mods) do nMods = nMods + 1 end
    for _ in pairs(cellSet) do nCells = nCells + 1 end
    return entries, nMods, nCells
end

local function counts(entries)
    local byMod, byCell = {}, {}
    for _, e in ipairs(entries) do
        byMod[e.mod] = (byMod[e.mod] or 0) + 1
        local k = e.mod .. "\0" .. e.cell
        byCell[k] = (byCell[k] or 0) + 1
    end
    return byMod, byCell
end

-- the plugin groups on one page: { mod, title, continued, lines }; lines hold the cell (bulleted) and object
-- lines. Headers don't count toward the page size.
function M.pageGroups(entries, nav)
    local groups = {}
    if nav.total == 0 or nav.first == 0 then return groups end
    local byMod, byCell = entries.byMod, entries.byCell
    if not byMod then byMod, byCell = counts(entries) end
    local current, lastCell
    for i = nav.first, nav.last do
        local e = entries[i]
        local prev = entries[i - 1]
        if not current or current.mod ~= e.mod then
            local continued = prev ~= nil and prev.mod == e.mod
            current = {
                mod = e.mod,
                continued = continued,
                title = continued and (e.mod .. " (cont.)") or string.format("%s (%d)", e.mod, byMod[e.mod] or 0),
                lines = {},
            }
            groups[#groups + 1] = current
            lastCell = nil
        end
        if lastCell ~= e.cell then
            local continued = prev ~= nil and prev.mod == e.mod and prev.cell == e.cell
            current.lines[#current.lines + 1] = M.CELL_INDENT .. (continued and (e.cell .. " (cont.)")
                or string.format("%s (%d)", e.cell, byCell[e.mod .. "\0" .. e.cell] or 0))
            lastCell = e.cell
        end
        current.lines[#current.lines + 1] = M.OBJECT_INDENT .. e.line
    end
    return groups
end

function M.formatPageText(entries, nav)
    local parts = {}
    for i, g in ipairs(M.pageGroups(entries, nav)) do
        if i > 1 then parts[#parts + 1] = "" end
        parts[#parts + 1] = g.title
        for _, line in ipairs(g.lines) do parts[#parts + 1] = line end
    end
    return table.concat(parts, "\n")
end

-- names, for the game; each guarded (the page falls back to ids) -------------------------------------
-- "#x,y" -> "Seyda Neen (-2, -9)" (or the region's name, or Wilderness); an interior key -> its real id
function M.cellName(key)
    local x, y = string.match(key, "^#(%-?%d+),(%-?%d+)$")
    if x then
        x, y = tonumber(x), tonumber(y)
        local name
        local cell = tes3.getCell({ x = x, y = y })
        if cell then
            name = cell.name
            if (not name or name == "") and cell.region then name = cell.region.name end
        end
        if not name or name == "" then name = "Wilderness" end
        return string.format("%s (%d, %d)", name, x, y)
    end
    local cell = tes3.getCell({ id = key })
    return cell and cell.id or key
end

-- "Basket (misc_com_basket_01)", or the id alone when the object has no name (or isn't loaded)
function M.objectName(id)
    local ok, obj = pcall(tes3.getObject, id)
    local name = ok and obj and obj.name
    if type(name) == "string" and name ~= "" then
        if lower(name) == lower(id) then return name end      -- an id that is the name: its proper case
        return string.format("%s (%s)", name, id)
    end
    return id
end

function M.position(e)
    local p = e.pos
    if type(p) == "table" and #p >= 3 then
        return string.format("  [%d, %d, %d]", math.floor(p[1] + 0.5), math.floor(p[2] + 0.5), math.floor(p[3] + 0.5))
    end
    return ""
end

-- the data file, read when the page opens and kept until mwdialog_check rewrites it ---------------------
local function fileStamp(name)
    local path = "Data Files\\MWSE\\config\\" .. name .. ".json"
    local ok, attr = pcall(function() return lfs and lfs.attributes(path) end)
    if ok and type(attr) == "table" then
        return tostring(attr.modification) .. ":" .. tostring(attr.size)
    end
    return "none"
end
M.fileStamp = fileStamp

-- MCM helpers, as mwsoundfix's ------------------------------------------------------------------------
local function setInfoText(comp, text)
    if not comp then return end
    comp.text = text
    local el = comp.elements and comp.elements.info
    if el then
        el.text = text
        pcall(function()
            local menu = el.getTopLevelMenu and el:getTopLevelMenu()
            if menu and menu.updateLayout then menu:updateLayout() end
        end)
    end
end

local function setButtonOn(btn, on)
    if not btn then return end
    if on then
        pcall(function() if btn.enable then btn:enable() end end)
    else
        pcall(function() if btn.disable then btn:disable() end end)
    end
end

local function styleHeader(self)
    local label = self.elements and self.elements.label
    if not label then return end
    pcall(function()
        if tes3ui and tes3ui.getPalette then
            local pal = tes3.palette and tes3.palette.headerColor or "header_color"
            label.color = tes3ui.getPalette(pal)
        end
        label.font = M.HEADER_FONT
    end)
end

local function styleNote(self)
    local el = self.elements and self.elements.info
    if not el then return end
    pcall(function()
        if tes3ui and tes3ui.getPalette then
            el.color = tes3ui.getPalette(tes3.palette and tes3.palette.headerColor or "header_color")
        end
        el.wrapText = true
    end)
end

local function styleList(self)
    local el = self.elements and self.elements.info
    if not el then return end
    el.borderLeft = 16             -- Info labels may still collapse leading spaces: a left border as well
    el.wrapText = true
end

local function destroyChildren(box)
    if not (box and box.children) then return end
    for i = #box.children, 1, -1 do
        local child = box.children[i]
        if child and child.destroy then pcall(function() child:destroy() end) end
    end
end

--[[ adds the list page to `template`. opts:
    label       the page's tab label
    configName  the data file in MWSE\config, without .json
    cells       optional function(data) -> { cellKey = { entry, ... } } when data.cells isn't that already
    describe    function(entry, cellKey, cellList) -> the object's line (default: its name and id)
    note        optional text shown first, at the top of the page (a header for the list)
    summary     function(data, total, nMods, nCells) -> the text above the list
    missing     text when the file isn't there or can't be read
    empty       text when it lists nothing
    noun        what an object is called on the buttons ("objects")
]]
function M.createListPage(template, opts)
    local page = template:createPage({ label = opts.label })
    local noun = opts.noun or "objects"
    local state = { page = 1, stamp = nil, entries = {}, data = nil, nMods = 0, nCells = 0 }
    local summaryInfo, pageInfo, prevBtn, nextBtn, listHost

    local function load()
        local stamp = fileStamp(opts.configName)
        if state.stamp ~= nil and state.stamp == stamp then return end
        state.stamp, state.page = stamp, 1
        local ok, data = pcall(mwse.loadConfig, opts.configName)
        if not (ok and type(data) == "table" and type(data.cells) == "table") then
            state.data, state.entries, state.nMods, state.nCells = nil, {}, 0, 0
            if not ok then mwse.log("[suitelistpages] %s.json could not be read: %s", opts.configName, tostring(data)) end
            return
        end
        local describe = opts.describe or function(e) return M.objectName(e.id) .. M.position(e) end
        local cells = data.cells
        if opts.cells then                 -- a file whose cells aren't plain lists (mwstranded: { objects = {...} })
            local okCells, c = pcall(opts.cells, data)
            cells = (okCells and type(c) == "table") and c or {}
        end
        local entries, nMods, nCells = M.collect(cells, describe, M.cellName)
        entries.byMod, entries.byCell = counts(entries)
        state.data, state.entries, state.nMods, state.nCells = data, entries, nMods, nCells
    end

    local function nav()
        return M.paginate(#state.entries, state.page, M.PAGE_SIZE)
    end

    local function apply()
        local n = nav()
        state.page = n.page
        local text
        if not state.data then
            text = opts.missing
        elseif n.total == 0 then
            text = opts.empty
        else
            local ok, s = pcall(opts.summary, state.data, n.total, state.nMods, state.nCells)
            text = ok and s or string.format("%d object(s) in %d cell(s), from %d plugin(s).", n.total, state.nCells,
                state.nMods)
        end
        setInfoText(summaryInfo, text or "")
        setInfoText(pageInfo, n.total > 0 and n.label or "")
        setButtonOn(prevBtn, n.hasPrev)
        setButtonOn(nextBtn, n.hasNext)
        if not listHost then return end
        local box = listHost.elements and listHost.elements.subcomponentsContainer
        destroyChildren(box)
        listHost.components = {}
        local groups = M.pageGroups(state.entries, n)
        for i, g in ipairs(groups) do
            local cat = listHost:createCategory({ label = g.title, postCreate = styleHeader })
            local body = table.concat(g.lines, "\n")
            if i < #groups then body = body .. "\n" end      -- a blank line before the next plugin, not after the last
            cat:createInfo({ text = body, postCreate = styleList })
            if box then pcall(function() cat:create(box) end) end
        end
        pcall(function()
            local root = box or (listHost.elements and listHost.elements.outerContainer)
            local menu = root and root.getTopLevelMenu and root:getTopLevelMenu()
            if menu and menu.updateLayout then menu:updateLayout() end
        end)
    end

    if opts.note then                -- an Info (it wraps, a Category label doesn't), in the header colour
        page:createInfo({ text = opts.note, postCreate = styleNote })
    end
    summaryInfo = page:createInfo({ text = "" })
    pageInfo = page:createInfo({ text = "" })
    prevBtn = page:createButton({
        buttonText = "Previous",
        description = string.format("Go back one page (up to %d %s per page). Available after page one.", M.PAGE_SIZE,
            noun),
        callback = function()
            if state.page > 1 then state.page = state.page - 1; apply() end
        end,
    })
    nextBtn = page:createButton({
        buttonText = "Next",
        description = string.format("Show the next %d %s. Disabled on the last page.", M.PAGE_SIZE, noun),
        callback = function()
            if state.page < nav().pages then state.page = state.page + 1; apply() end
        end,
    })
    -- unlabeled host: each plugin on the page is a Category (header colour, font 1) with its cells and objects
    -- under it. The file is read here, when the page is opened.
    listHost = page:createCategory({
        postCreate = function()
            local ok, err = pcall(load)
            if not ok then
                mwse.log("[suitelistpages] reading %s failed: %s", opts.configName, tostring(err))
                state.data, state.entries = nil, {}
            end
            apply()
        end,
    })
    return page, state
end

return M
