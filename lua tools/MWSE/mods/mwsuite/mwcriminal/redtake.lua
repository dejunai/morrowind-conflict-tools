--[[
mwcriminal red Take: the Take button of someone else's book reads red whatever image the button uses (the vanilla
outlined "Take", Kezyma's UI Remastered hand, any other mod's). Tinting multiplies, so a dark image stays dark; instead
the image's own file is read once (a loose file or a BSA), its shape and alpha kept, and its shading laid over the
palette's negative colour scaled so the brightest pixel is full red. The red copy is cached per file and swapped in
only while the book is owned and the player is standing; the original texture goes back on the next book.
An image that can't be read (an unknown format, a size the UI can't take) gets the plain tint as before.
Credit: MW Conflict Tools Team.
]]
local logInfo = require("suitelog").info

local this = {}

local byte, sub, lower, gsub, floor = string.byte, string.sub, string.lower, string.gsub, math.floor
local band, rshift, lshift = bit.band, bit.rshift, bit.lshift

local cache = {}                                        -- file key -> red niSourceTexture, or false when unreadable
local swapped = setmetatable({}, { __mode = "k" })      -- image element -> { map, its own texture }
local tinted = setmetatable({}, { __mode = "k" })       -- image element -> true when only the tint was set
local built = 0

local function u16(s, i) local a, b = byte(s, i, i + 1) return a + b * 256 end
local function u32(s, i) local a, b, c, d = byte(s, i, i + 3) return a + b * 256 + c * 65536 + d * 16777216 end

local function isPow2(n) return n > 0 and band(n, n - 1) == 0 end

local function readFile(path)
    local f = io.open(path, "rb")
    if not f then return nil end
    local data = f:read("*a")
    f:close()
    return data
end

-- Morrowind BSA: header, sizes/offsets, name offsets, names, hashes, data
local function readFromArchive(archive, inner)
    local f = io.open(archive, "rb")
    if not f then return nil end
    local head = f:read(12)
    if not head or #head < 12 or u32(head, 1) ~= 0x100 then f:close() return nil end
    local hashOffset, count = u32(head, 5), u32(head, 9)
    local index = f:read(hashOffset)
    if not index or #index < hashOffset then f:close() return nil end
    local namesAt = count * 12                          -- after sizes/offsets and name offsets
    for i = 0, count - 1 do
        local nameOff = u32(index, count * 8 + i * 4 + 1)
        local s = namesAt + nameOff + 1
        local e = index:find("\0", s, true)
        if e and lower(sub(index, s, e - 1)) == inner then
            local size, offset = u32(index, i * 8 + 1), u32(index, i * 8 + 5)
            f:seek("set", 12 + hashOffset + count * 8 + offset)
            local data = f:read(size)
            f:close()
            return data
        end
    end
    f:close()
    return nil
end

local function readFromArchives(inner)
    local list = tes3.getArchiveList and tes3.getArchiveList() or {}
    for i = #list, 1, -1 do                             -- a later archive wins
        local data = readFromArchive(list[i], inner)
        if data then return data end
    end
    return nil
end

local function normalise(path)
    local p = lower(gsub(path, "/", "\\"))
    p = gsub(p, "^data files\\", "")
    if not p:find("^textures\\") and not p:find("^icons\\") then p = "textures\\" .. p end
    return p
end

--- the bytes of the file the game shows for this path: a .dds stands in for any extension, as the game does
function this.readImage(path)
    local p = normalise(path)
    local candidates = { (gsub(p, "%.%w+$", ".dds")), p }
    for _, cand in ipairs(candidates) do
        local source, where = tes3.getFileSource(cand)
        if source == "file" then
            local data = readFile(where) or readFile("Data Files\\" .. cand)
            if data then return data, cand end
        elseif source == "bsa" then
            local data = readFromArchives(lower(gsub(where or cand, "/", "\\")))
            if data then return data, cand end
        end
    end
    return nil
end

local function rgb565(c)
    local r, g, b = band(rshift(c, 11), 31), band(rshift(c, 5), 63), band(c, 31)
    return floor(r * 255 / 31), floor(g * 255 / 63), floor(b * 255 / 31)
end

local function decodeDXT(s, w, h, kind)
    local px = {}
    local blockSize = kind == "DXT1" and 8 or 16
    local off = 129
    for by = 0, floor((h + 3) / 4) - 1 do
        for bx = 0, floor((w + 3) / 4) - 1 do
            local alpha
            local cOff = off
            if kind == "DXT5" then
                local a0, a1 = byte(s, off, off + 1)
                local al = { a0, a1 }
                if a0 > a1 then
                    for i = 1, 6 do al[i + 2] = floor(((7 - i) * a0 + i * a1) / 7) end
                else
                    for i = 1, 4 do al[i + 2] = floor(((5 - i) * a0 + i * a1) / 5) end
                    al[7], al[8] = 0, 255
                end
                local lo, hi = u32(s, off + 2), u16(s, off + 6)
                alpha = function(i)
                    local shift = 3 * i
                    local v
                    if shift < 30 then v = band(rshift(lo, shift), 7)
                    elseif shift == 30 then v = band(rshift(lo, 30), 3) + lshift(band(hi, 1), 2)
                    else v = band(rshift(hi, shift - 32), 7) end
                    return al[v + 1]
                end
                cOff = off + 8
            elseif kind == "DXT3" then
                local base = off
                alpha = function(i)
                    local b = byte(s, base + floor(i / 2))
                    return (i % 2 == 0 and band(b, 15) or rshift(b, 4)) * 17
                end
                cOff = off + 8
            end
            local c0, c1 = u16(s, cOff), u16(s, cOff + 2)
            local idx = u32(s, cOff + 4)
            local r0, g0, b0 = rgb565(c0)
            local r1, g1, b1 = rgb565(c1)
            local cols
            if kind == "DXT1" and c0 <= c1 then
                cols = { { r0, g0, b0, 255 }, { r1, g1, b1, 255 },
                    { floor((r0 + r1) / 2), floor((g0 + g1) / 2), floor((b0 + b1) / 2), 255 }, { 0, 0, 0, 0 } }
            else
                cols = { { r0, g0, b0, 255 }, { r1, g1, b1, 255 },
                    { floor((2 * r0 + r1) / 3), floor((2 * g0 + g1) / 3), floor((2 * b0 + b1) / 3), 255 },
                    { floor((r0 + 2 * r1) / 3), floor((g0 + 2 * g1) / 3), floor((b0 + 2 * b1) / 3), 255 } }
            end
            for i = 0, 15 do
                local x, y = bx * 4 + i % 4, by * 4 + floor(i / 4)
                if x < w and y < h then
                    local c = cols[band(rshift(idx, 2 * i), 3) + 1]
                    local k = (y * w + x) * 4
                    px[k + 1], px[k + 2], px[k + 3] = c[1], c[2], c[3]
                    px[k + 4] = alpha and alpha(i) or c[4]
                end
            end
            off = off + blockSize
        end
    end
    return px
end

local function maskShift(mask)
    if mask == 0 then return 0, 0 end
    local shift = 0
    while band(rshift(mask, shift), 1) == 0 do shift = shift + 1 end
    local bits = 0
    while band(rshift(mask, shift + bits), 1) == 1 do bits = bits + 1 end
    return shift, bits
end

local function decodeDDS(s)
    if #s < 128 or sub(s, 1, 4) ~= "DDS " then return nil end
    local h, w = u32(s, 13), u32(s, 17)
    local flags, fourcc, bpp = u32(s, 81), sub(s, 85, 88), u32(s, 89)
    if band(flags, 4) ~= 0 then
        if fourcc == "DXT1" or fourcc == "DXT3" or fourcc == "DXT5" then
            return w, h, decodeDXT(s, w, h, fourcc)
        end
        return nil
    end
    if bpp ~= 32 and bpp ~= 24 then return nil end
    local masks = { u32(s, 93), u32(s, 97), u32(s, 101), band(flags, 1) ~= 0 and u32(s, 105) or 0 }
    local shifts = {}
    for i = 1, 4 do shifts[i] = { maskShift(masks[i]) } end
    local step, px, off = bpp / 8, {}, 129
    for p = 0, w * h - 1 do
        local v = byte(s, off) + byte(s, off + 1) * 256 + byte(s, off + 2) * 65536
        if step == 4 then v = v + byte(s, off + 3) * 16777216 end
        for c = 1, 4 do
            local shift, bits = shifts[c][1], shifts[c][2]
            if bits == 0 then px[p * 4 + c] = 255
            else px[p * 4 + c] = floor(band(rshift(v, shift), lshift(1, bits) - 1) * 255 / (lshift(1, bits) - 1)) end
        end
        off = off + step
    end
    return w, h, px
end

local function decodeTGA(s)
    if #s < 18 then return nil end
    local idLen, mapType, kind = byte(s, 1, 3)
    local w, h, bpp, desc = u16(s, 13), u16(s, 15), byte(s, 17), byte(s, 18)
    if mapType ~= 0 or (kind ~= 2 and kind ~= 10) or (bpp ~= 24 and bpp ~= 32) then return nil end
    local step, off, n = bpp / 8, 19 + idLen, w * h
    local raw, p = {}, 0
    local function put(o)
        local b, g, r = byte(s, o, o + 2)
        raw[p * 4 + 1], raw[p * 4 + 2], raw[p * 4 + 3] = r, g, b
        raw[p * 4 + 4] = step == 4 and byte(s, o + 3) or 255
        p = p + 1
    end
    if kind == 2 then
        for _ = 1, n do put(off) off = off + step end
    else
        while p < n do
            local head = byte(s, off)
            if not head then return nil end
            off = off + 1
            local count = band(head, 127) + 1
            if head >= 128 then
                for _ = 1, count do put(off) end
                off = off + step
            else
                for _ = 1, count do put(off) off = off + step end
            end
        end
    end
    if band(desc, 0x20) ~= 0 then return w, h, raw end  -- already top-down
    local px = {}
    for y = 0, h - 1 do
        local from, to = (h - 1 - y) * w * 4, y * w * 4
        for i = 1, w * 4 do px[to + i] = raw[from + i] end
    end
    return w, h, px
end

function this.decode(data)
    if sub(data, 1, 4) == "DDS " then return decodeDDS(data) end
    return decodeTGA(data)
end

--- shape and alpha kept, shading laid over the red: the brightest visible pixel becomes full red
function this.recolour(px, red)
    local top = 0
    local lum = {}
    for i = 1, #px, 4 do
        local l = 0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2]
        lum[#lum + 1] = l
        if px[i + 3] > 8 and l > top then top = l end
    end
    local peak = math.max(red[1], red[2], red[3], 1e-6)
    local r, g, b = red[1] / peak, red[2] / peak, red[3] / peak
    local out = {}
    for i = 1, #px, 4 do
        local shade = top > 0 and (0.45 + 0.55 * lum[(i + 3) / 4] / top) or 1
        out[i] = floor(255 * r * shade + 0.5)
        out[i + 1] = floor(255 * g * shade + 0.5)
        out[i + 2] = floor(255 * b * shade + 0.5)
        out[i + 3] = px[i + 3]
    end
    return out
end

local byPath = {}                                       -- the button's own path -> what redTexture gave it

local function redTexture(path, red)
    local asked = lower(path)
    if byPath[asked] ~= nil then return byPath[asked] end
    byPath[asked] = this.build(path, red)
    return byPath[asked]
end

function this.build(path, red)
    local data, key = this.readImage(path)
    if not data then return false end
    if cache[key] ~= nil then return cache[key] end
    local ok, tex = pcall(function()
        local w, h, px = this.decode(data)
        if not w or not isPow2(w) or not isPow2(h) or #px ~= w * h * 4 then return false end
        -- as MWSE's own colour picker does: the texture made first and marked dynamic, then its pixels written, so
        -- the renderer uploads them (pixels written before the texture exists drew as a blank white button)
        local tex = niPixelData.new(w, h):createSourceTexture()
        tex.isStatic = false
        tex.pixelData:setPixelsByte(this.recolour(px, red))
        return tex    end)
    cache[key] = ok and tex or false
    if cache[key] then
        built = built + 1
        if built == 1 then logInfo("[mwcriminal] The owned book's Take button is drawn red from its own image.") end
    end
    return cache[key]
end

local function images(take)
    local list = {}
    for _, child in ipairs(take.children or {}) do list[#list + 1] = child end
    if #list == 0 then list[1] = take end
    return list
end

-- the drawn material's base map. Not element.texture: its setter first clears the image's own path (the engine's
-- setIcon("")), and the image then redraws as a blank white quad. This is the map that setter writes, reached
-- directly, so the element keeps its path and its idle/over/pressed switching.
local function baseMapOf(img)
    local ok, map = pcall(function()
        local node = img.sceneNode
        local shape = node and node.children and node.children[1]
        local prop = shape and shape.texturingProperty
        return prop and prop.baseMap
    end)
    return ok and map or nil
end

local function sourcePath(img, original)
    local path = img.contentPath
    if (not path or path == "") and original then
        local ok, name = pcall(function() return original.fileName end)
        if ok then path = name end
    end
    return path
end

--- puts back what an earlier owned book changed on this button
function this.restore(take)
    if not take then return end
    for _, img in ipairs(images(take)) do
        local saved = swapped[img]
        if saved then
            swapped[img] = nil
            if saved.map then pcall(function() saved.map.texture = saved.texture end) end
            img.color = { 1, 1, 1 }
        elseif tinted[img] then
            tinted[img] = nil
            img.color = { 1, 1, 1 }
        end
    end
    if tinted[take] then tinted[take] = nil take.color = { 1, 1, 1 } end
end

--- the button red: each image's drawn texture swapped for its red copy, or tinted when that can't be done
function this.apply(take, red)
    local plain = type(red) ~= "table"
    local all = true
    for _, img in ipairs(images(take)) do
        local done = false
        local map = not plain and baseMapOf(img)
        if map then
            local saved = swapped[img]
            local original = saved and saved.texture or map.texture
            local path = sourcePath(img, original)
            local tex = path and path ~= "" and original and redTexture(path, red)
            if tex then
                swapped[img] = saved or { map = map, texture = original }
                map.texture = tex
                img.color = { 1, 1, 1 }
                done = true
            end
        end
        if not done then
            all = false
            img.color = red
            tinted[img] = true
        end
    end
    if not all then take.color = red tinted[take] = true end
end
return this