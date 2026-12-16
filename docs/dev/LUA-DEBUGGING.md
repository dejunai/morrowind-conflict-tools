# Morrowind MWSE Lua Debugging & Repair Guide

A short guide to the common MWSE Lua errors and freezes. Each section gives the symptom, the cause,
and the fix or tool that handles it.

## 1. Where to look

| File | Location | What it shows |
| :--- | :--- | :--- |
| `MWSE.log` | `Morrowind\` | Lua stack traces, runtime errors, MCM and mod start-up lines. |
| `Warnings.txt` | `Morrowind\` | Engine warnings: missing meshes or textures, script errors, animation notes. |
| `mwhangwatch.log` | `Data Files\MWSE\logs\` | Memory use, frame rate, and the open menus at the moment of a freeze. |
| `mwsoundguard.log` | `Data Files\MWSE\logs\` | Repeated 3D loop starts and blocked restarts. |
| Mod logs | `Data Files\MWSE\logs\<mod>.log` | Extra detail from mods that log a lot. The previous session is kept as `<mod>.old.log`. |

Start with `MWSE.log`. Copy it before you start the game again, because a new session overwrites it.

## 2. Error categories

### A. Nil access and unsafe reference data

**Symptom:** `attempt to index field 'data' (a nil value)`, `attempt to index a nil value (field 'keyCode')`,
or `sol: received nil for self`.

**Cause:**
- `ref.data` exists only on references that can store Lua data (actors, containers, items). Static and plain references cannot hold it.
- Code reads a lookup result (`getObject`, `getReference`, `getCurrentWeather`) without a nil check.
- Event fields such as `e.attacker`, `e.target` or `e.reference` can be nil. So can `cell.region`, an NPC's `head` or `hair`, and `mobile.animationController`.
- Keybind tables have nil fields when no key is set.

**Fix:** Check before use. Test `supportsLuaData` before `ref.data`. Check `e.passes` or the target before using it.

```lua
if ref and ref.supportsLuaData and ref.data then
    local value = ref.data.myKey
end

local function isBound(key)
    if not key then return false end
    return key.keyCode ~= nil or key.mouseButton ~= nil or key.mouseWheel ~= nil
end
```

**Handled by:** luafix rules `A1`-`A8` add nil guards.
Rule `F3` wraps booleans in `tostring` for log text.
Rule `R1` adds safe handles for references held by timers.
Known Bugs `KB1`, `KB8`-`KB17`, `KB19`, `KB23`, `KB29`-`KB50`, `KB52`, `KR1`-`KR3` cover specific mod bugs (see [LUA_MOD_BUGS.md](LUA_MOD_BUGS.md)).

### B. UI lifecycle and destroyed elements

**Symptom:** `sol: 'self' argument is lua_nil` after closing, rebuilding or filtering a menu.

**Cause:** Destroying a UI element frees its pointer at once. Any later read of the element or its `.parent` fails.
The same happens when a handler updates a menu that is already gone.

**Fix:** Cache parent or other elements before destroying children. Unregister handlers in the element's destroy callback.

```lua
local parent = element.parent
element:destroy()
if parent then parent:updateLayout() end

element:registerAfter(tes3.uiEvent.destroy, function()
    event.unregister(tes3.event.preUpdate, onPreUpdate)
end)
```

**Handled by:** luafix rule `B1` reports use after destroy. `KB3` fixes the MWSE ExclusionsPage crash.

### C. Engine console commands sent as legacy scripts

**Symptom:** `Script command "TogglePOV" not found on line 1` from `runLegacyScript`.

**Cause:** `tes3.runLegacyScript` goes to the Morrowind script compiler. Console commands such as `TogglePOV` or `TCL` are not script commands.

**Fix:** Use the MWSE API instead.

| Instead of this | Use this |
| :--- | :--- |
| `runLegacyScript({ command = "TogglePOV" })` | `tes3.setThirdPerson({ enabled = not tes3.is3rdPerson() })` |
| `runLegacyScript({ command = "MenuMode 1" })` | `tes3ui.enterMenuMode()` |
| `runLegacyScript({ command = "EnableInventoryMenu" })` | `tes3.enableInventoryMenu()` |

**Handled by:** luafix rule `C1` reports it.

### D. Dialogue freezes: a real loop or a slow search

**Symptom:** The game freezes when you talk to an NPC. Only one CPU core is busy. `MWSE.log` stops at
`MenuDialog`, and `mwhangwatch.log` ends with the menu open.

**Cause 1: a PNAM/NNAM loop.** Each topic has a linked list of responses: `INAM` (id), `PNAM` (previous) and `NNAM` (next).
Mods that edit the same greetings can form a circle in the links. The engine then walks the list forever.

**Check:** Look for conflicting plugins on that topic's `DIAL` and `INFO` records.
`mwdialog_check.py --fix` breaks loops made of one plugin's own `PNAM` links. It also relinks links that point to deleted or missing responses.
`mwinfoloop` checks every topic at start-up and logs real loops. `mwdialogtrace` shows which response the game picks and why.

**Cause 2: a slow `infoFilter`.** The list is fine, but an `infoFilter` handler reads `e.info.text` for every response the engine tries.
Each read loads text from the plugin file. Thousands of reads in one frame look like a freeze.
The same happens with other costly work in `infoFilter`.

**Fix:** Return early until the response has passed your handler.

```lua
local function onInfoFilter(e)
    if not e.passes then return end
    -- Check ids or types before reading text.
    local text = e.info.text
end
```

**Handled by:** luafix rule `D1` adds the `e.passes` guard. `mwinfoloop` also stops loops at run time.

### E. Base record changes and dummy models

**Symptom:** A world object (for example a ship) is invisible and has no collision.

**Cause:** A mod points a shared base record at a dummy model. Every placed copy then uses the dummy.
Merge tools can copy that change into the Multipatch.

**Fix:** Give the dummy its own record id and point only the local placed reference at it.
Keep dummy models out of merged base records.

### F. Log spam

**Symptom:** `MWSE.log` fills with hundreds of lines and real errors are pushed out.

**Fix:** Write verbose detail to a mod log and send one summary line to `MWSE.log`.
Open the mod log with `"w"`, not `"a"`, so it stays one session long. Copy that pattern from `suitelog.lua`.

**Handled by:** luafix rule `F1` adds a log shim. Lines past the allowance go to `Data Files\MWSE\logs\<mod>.log`, with rotation.
Errors and lifecycle lines still reach `MWSE.log`. Rule `F2` lowers a logger created at DEBUG level to INFO.

### G. Per-frame work, odd priorities and jobs that never stop

**Symptom:** Low or uneven FPS, stutter that grows over a session, or Lua memory that climbs.

**Cause:**
- Work runs in `simulate`, `enterFrame`, `update` or `preUpdate`, more than 60 times a second.
- A timer repeats every 0.01 seconds, which is every frame in disguise.
- A priority such as `1000000` or `-1000000` fights other mods for no reason.
- A one-time job never unregisters its handler or cancels its timer.

**Fix:** Do the work at most every 0.35 seconds unless it must be smooth.
Keep per-frame work for camera, movement, drag, animation and input.
Use small priorities, and stop the job when it is done.

```lua
-- Throttle inside a per-frame handler.
local acc = 0
event.register(tes3.event.simulate, function(e)
    acc = acc + e.delta
    if acc < 0.35 then return end
    acc = 0
    checkStuff()
end)

-- Stop a one-time job.
local function waitForQuest()
    if tes3.getGlobal("SomeQuest") >= 50 then
        fixThing()
        event.unregister(tes3.event.simulate, waitForQuest)
    end
end
```

**Handled by:** luafix rules `G2`, `G2S`, `H2`, `M1`, `HK1`, `U1`, `T1` and `P1` cover many cases.
Luafix also compresses very large priorities and keeps their order.
For measurements, use the `mwguard` Lua profiler and `mwhangwatch` memory log.

### H. Images, splash screens and loading-screen crashes

**Symptom:** `Unable to dereference` for a splash image, blank icons, or a crash during a cell change.

**Cause:**
- `tes3.loadTexture`, `element:createImage{ path = ... }` and `contentPath` use the exact file name.
  A `.tga` path does not find a `.dds` file.
- Hard-coded `%.tga$` filters skip `.dds` files when both formats are used.
- TGA stores width at bytes 13-14 and height at 15-16. DDS starts with `DDS ` and stores height at 13-16 and width at 17-20.
  Reading one format as the other gives wrong sizes.
- On 32-bit Morrowind, a large splash during a nearly full address space can fail to allocate.
  A hardware access violation is not catchable by `pcall`.
- Calling `menu:updateLayout()` inside `uiActivated` or from a fast repeating timer can lock the renderer.

**Fix:** Support both `.dds` and `.tga`, and check the header by format.
Do splash layout once, not in a timer. Skip custom splash work when memory is nearly full
(`mwse.getVirtualMemoryUsage()`).

**Handled by:** asset checks in `vortex_tidy` and `mwdialog_check`, plus the history notes in [LUA_MOD_BUGS.md](LUA_MOD_BUGS.md).

### I. 3D sound loops on non-actors

**Symptom:** Audio crackle, lost channels or stutter. `mwsoundguard.log` shows `RUNAWAY loop` entries such as:

```text
RUNAWAY loop: Cave Drip (3 restarts within 1.0 s) on Sound_Cave_Drip00 in cell Addamasartus
```

**Cause:** Morrowind often answers "not playing" from `GetSoundPlaying` or `tes3.getSoundPlaying` for a 3D loop on a door, activator, light or container.
Code that restarts the loop when that answer is false starts a new copy on every tick.

**Fix:** Track the loops you start, or use a flag, and do not ask the engine about non-actors.

```lua
local loops = setmetatable({}, { __mode = "k" })

local function startLoop(ref, sound)
    if loops[ref] == sound then return end
    loops[ref] = sound
    tes3.playLoopSound3D({ sound = sound, reference = ref })
end
```

For MWScript plans that poll `GetSoundPlaying`, `--scriptfix` adds a state flag and recompiles the script into the MWScriptFix patch.

**Handled by:** luafix rule `S1` reports this pattern. It does not patch it, because only the mod knows where it stops the sound.
`mwsoundguard` limits repeated starts at run time. `KB14`-`KB17` and `KB19` fix specific mods.

### J. Long UI lists drawn all at once

**Symptom:** Opening a mod's menu or window freezes for seconds on a large load order. No error is logged.

**Cause:** The mod builds one UI element per object of a kind (cells, items, classes) the moment the page opens.
Each element is a native C++ object. A few thousand of them can exhaust the 32-bit heap.

**Fix:** Draw a page at a time, with a "show the next N" entry or Previous/Next buttons.
Filter and search over the full list, not over the drawn elements.

**Handled by:** `KB4` pages MWSE's ExclusionsPage (100 items per column).
Luafix rule `U1` pages loops that build UI elements from a list made in the same file.
Loops with `break`, `return`, `goto` or `...` are only reported and need a manual fix.

## 3. Vortex staging and hard links

Vortex uses NTFS hard links from its staging folder into `Data Files`. Editing a file in `Data Files` can break the link,
or change the shared file. On the next Deploy, Vortex can overwrite your change.

- Change the file in the Vortex staging folder, or make sure both paths share the same file.
- `vortex_tidy.py --apply` writes through the same file handle, so the link stays intact.
- Check a file's links with:

```powershell
fsutil hardlink list "Data Files\ModName.esp"
```
