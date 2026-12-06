# fovea features on the E-P1 and E-P2: feasibility (static study, 2026-12-07)

Read-only study. Nothing was built, flashed or committed. Sources: fovea (github.com/leanderkuehnel0/fovea, MIT,
commit 0f6a562, the `sdk/arch/epl3` and `sdk/projects/main` trees), the stock files
`firmware/OLY_E_068_1402_0000_0000.BIN` (E-P1 1.4, block 0 at 0x6F191420) and
`firmware/OLY_E_070_1302_0000_0000.BIN` (E-P2 1.3, block 0 at 0x6F181420), and `builds/e-p1-v23.json`.
Labels: **V** read from bytes or disassembly, **I** inferred, **U** unknown.

**Scope (changed during the study):** the features go **into the firmware image**, not into a card-loaded plugin.
Two ways are compared: **A**, hand-written assembly hooks as our builds do now, and **C**, C compiled with fovea's
toolchain and its thunk and stub pieces, linked at fixed addresses into the free code space and installed by our
build specs as ordinary byte ops. fovea's loader and `FOVEA.BIN` format are covered only where they show how
fovea reaches the firmware.

Goal features (the owner's choice): focus distance and depth of field on screen, a focus meter, battery percentage,
manual lens data in EXIF (focal length, aperture, lens model), and a film-look panel on the Fn button. Focus peaking
already exists in our E-P1 builds.

## Verdict

- **Every feature has a firmware anchor on the E-P1, and the E-P2 shares almost all of them.** The strongest
  match is EXIF: the E-P1 serializer and tag table have the same layout as the E-PL3's, so fovea's `main_exif.c`
  carries over with one offset change. The weakest part is the Fn panel: the Fn key code is still U.
- **Use C for anything that draws or computes, and A for the hooks.** The HUD (text), the depth-of-field maths, the
  battery model, the focus meter and the panel are hundreds of lines of logic each. Hand-written assembly for them
  would be slow to write and hard to check. The hooks themselves are a few bytes each and stay hand-written, in the
  style of the existing stubs.
- **There is no stock text or OSD API to reuse cheaply. Draw everything into the face-detection plane** (320×240,
  one byte per pixel, 8 palette entries), which our peaking already owns (V camera). The HUD then needs its own
  small bitmap font, and C is the natural way to write it.
- **Space is enough for all six features, but only just on the E-P1** without one extra step (below): about 45 KB is
  free after v23, against an estimated 14–20 KB for all features in C. The E-P2 has more room (about 60 KB in
  clean runs, and a further 80 KB that needs a canary check).
- **E-P2 caveat:** its application code is the E-P1's, shifted, but its **kernel layer is different** (other task,
  queue and allocator entry points). C code that calls only the shared application functions (settings getter,
  file service, plane draw and show, lens and EXIF data) ports with an address table. Anything that needs tasks,
  sleeps or the allocator must be found again on the E-P2.

## Q1. fovea's architecture, and what transfers

### Loader (for reference only; not used under the new scope)

| Item | fovea (E-PL3 1.6) | Label |
|---|---|---|
| Boot hook | `usr1_task`'s last `call OlyTaskSelfEnd,[],8` at 0x6E70A0AB → a 410-byte stub over a debug-shell function. The stub creates task `FOVEA` (prio 11, 16 KB stack) and ends USTART1 as before | V (fovea `loader.S`, `patch.toml`) |
| Task | retries `rpc_fopen("C:\\FOVEA.BIN")` until the card is mounted, `rpc_fread` up to 0x7A000 bytes into **0x6EA70000** (uncached alias), purges the D-cache, checks the header, calls the entry with `calls` | V |
| `FOVEA.BIN` | header `FNL2`, load, size, entry, sum32, model[8]; code linked at load+0x1C; **no relocation**, fixed address | V |
| RAM | 0x6EA70000–0x6EAEA000 (488 KB, right after the end of main-code text 0x6EA6D29C), loader stack after it. Chosen empirically ("clean in two short camera runs") | V address, I safety |

**What transfers to a built-in design:** fovea's choice of a fixed link address with no relocation; the
Panasonic-ABI thunks (`py/fovea/fwapi.py` generates them from `firmware.toml`); the reverse entry stubs
(`FOVEA_CALLBACK`) for firmware → C calls; the hook stub with a relocated entry and a trampoline; the
`firmware.toml` evidence discipline. The loader, the runtime hook install (I-cache handling, byte verification at
run time) and the payload format are not needed: a built-in hook is just bytes in the image, copied to RAM with
the stock code at reset (code-space-hooks.md Q3).

### SDK libraries and the firmware API each needs (E-PL3)

| Library / feature | Firmware it needs on the E-PL3 | Needed here? |
|---|---|---|
| runtime (`start.c`, `string.c`), thunks | none; `memcpy`/`memset` in C | yes (C) |
| `log.c` | `rpc_fopen/fwrite/fclose` ("a" mode), a flusher task, `malloc` | optional; the E-P1 has no fopen (below), only whole-file read/write |
| `cfg.c` | file read/write of `FOVEA.CF0/CF1`, a saver task | **no**: use dormant camera settings (stored by the camera itself, V camera for setting 264) |
| `event.c`, `key.c` | hook on `appevent_post` (all GUI events) | yes, in a smaller form: a filter on the E-P1's key event post |
| `hud.c` | hook on `cw_updateDisplay`, OSD layer 1, `gpi_get_glyph` (camera font) | **replace**: draw into the face plane with an own font |
| `ui.c` + `ui_epl3.c` | GUI data slot 0xF, the Custom J Eye-Fi row, menu list view | **replace**: our dormant-row menu method (menu.md) |
| `afc.c` | an own contrast client of the AF statistics unit | no for milestone 1; the meter can use the live-view frame instead |
| body `lens` | `lens_obj_dst`, `lens_attached`, `lens_focal_length_now`, prop 0xA03A, `av_effect` | yes |
| body `batt` | `bchk_ad_read(4)` under semaphore 5, `power_src` | yes |
| body `exif` | hook on `exif_serialize` | yes |
| `main_film.c`, `img_exec` | hook on the image-engine pass, IMG_PARAM layout | no: our film looks already run through the ART slots and LUT loader |

### Toolchain

| Item | Fact | Label |
|---|---|---|
| Build | `toolchain/build.sh`: GCC 16.2 + binutils 2.47 for `mn10300-elf`, C only, no libc; about 15 min on 12 jobs and **about 3.5 GB of build tree** (the install is small; delete the build tree after, the disk is tight) | V (fovea README) |
| Flags | `-Os -ffreestanding -mno-mult-bug -fno-common -ffunction-sections -fdata-sections`, default CPU (base MN10300), never `-mam33`, never `-mrelax` | V |
| Our repo | `build/toolchain/bin` has binutils only (`as`, `ld`, `objdump`), no `gcc` | V |
| **Does the E-P1/E-P2 CPU need AM33 code?** No. Our disassembler runs with `-m am33-2`, which is a superset decoder. Over the whole E-P1 block 0 (about 3 million decoded lines), AM33-only forms are rare (111 `fmov`, 62 `mov_add`, 39 `add_add` …), the rate expected from data decoded as code. The code is base MN10300, as on the E-PL3. GCC's default output fits; the AM33 extensions would not help and might not execute | V counts, I conclusion |
| ABI | the same Panasonic convention on both bodies: integers d0/d1, pointers a0/a1, then the caller's (4,sp)…; d2/d3/a2/a3 callee-saved; the CALL carries the callee's register list and frame (file-api.md "Calling convention") | V |

## Q2. Firmware map: E-P1 address and the E-P2 counterpart

E-P2 counterparts were found by matching normalized instruction sequences (addresses and immediates masked), then
by mapping call targets and absolute operands through matched function pairs. **"same n/40"** is the number of the
first 40 instructions that are identical after masking. Scratch scripts: `$SCRATCH/fv/nmatch.py`, `cmap.py`,
`gaps.py`, `ff2.py`, `x.py` (`$SCRATCH` = `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad`).

Block layout of the E-P2 (V, reset code 0x6F181586 and normal-path task 0x6F1BB2A5): kernel range
0x6F190000–0x6F371000 copied at reset; data image 0x6F36B000–0x6F3713D8 → 0x6038A0E0; **seg A 0x6F371000–0x6F4EF77C**
(from 0x8024FC00), **seg B 0x6F533000–0x6F6043C0** (from 0x80411C00), both copied only on the normal path after
the update decision (0x6F1ECC51 at 0x6F1BB235).

### Priority 1: what the six features need

| Function / data | E-P1 | Label | E-P2 | Label |
|---|---|---|---|---|
| **Settings getter** `(d0 prm, a0 0, d1 idx)` | 0x6F1C0401, `[d2,d3],12` | V | 0x6F1C1124 (40/40) | V |
| Settings setter `(d0 prm, a0 0, d1 idx, a1 value)` | 0x6F1C044E | V (args I) | 0x6F1C1171 (40/40) | V |
| **Lens state record** (lens 0) via 0x6F1CF5C9(0) | **0x601E7EA0**: +4 state, +8 zm_enc u8, +9 fc_enc u8, **+12 obj_dst u32**, **+16 av_effect u16**, +18 dis_zm_enc (from the `LENS_INFO_STATE` debug printer 0x6F1D3009) | V offsets; units I (E-PL3: mm, 0xFFFFFFFF = infinity) | getter 0x6F1D07BA (40/40); record **0x603E7D64** | V |
| Lens present | 0x6F1CF5F7(lens): u16 table 0x601E9830[lens] ≠ 0 | V code, I meaning | from the same matched function | I |
| **Focal length now** | `focal_length_official.current` u32 **0x601F3324** (min +4, max +8, `effect.current` +12), printer 0x6F1E0476 | V address, I units (mm, E-PL3 masks & 0xFFFF) | **0x603F3AE8** (printer 0x6F1E15FE, 40/40) | V |
| **Aperture** (shooting Av) | prm **0xA03A** through the getter, the same id fovea reads on the E-PL3 (5 readers, one setter in TakeFcs 0x6F20BAF8) | V id; I units (APEX × 256?) | same prm id | I |
| Focus mode / MF and live view | prm 0xC021; TakeFcs copy 0x601F79A5, focus_lv 0x601F79AD (focus-af.md) | V | TakeFcs pointer 0x601F79A0 → **0x603F85DC**, so the struct is 0x603F85E0 (+1 mode, +9 lv) | V pointer, I struct |
| **Battery A/D read** `(d0 channel) → u16` | **0x6F1E0CD1**, `[d2,a2],12`, 7 callers: channel 4 (5 sites, battery), 11 (2 sites, thermistor). It is fovea's `bchk_ad_read` (E-PL3 0x6E734D9F: same 7 callers, same channels 4 and 0x0B). Blocking: it waits forever on a flag | V | **0x6F1E1E50** (38/40), 7 callers, channels 4 ×5 and 11 ×2 | V |
| Battery raw value of the stock check | 0x6F1E0FA5(d0 raw, d1 mode) is called with the fresh channel-4 value by the stock check (2 sites: 0x6F1E08C5, 0x6F1E0F18) | V | 0x6F1E2120, 2 sites (0x6F1E1A40, 0x6F1E2093) | V |
| Battery scale | E-PL3: 9,770 µV per count, 2 cells (fovea `main_batt.h`). The E-P1 debug shell prints `vbat16` and `vbat8 = raw >> 2` | I; calibrate on the camera | – | I |
| Battery bars (GUI) | `g_current_batt_mark` u8 0x60244873 (app debug dump 0x6F3E0018) | V | U | U |
| **EXIF serializer** `(a0 record, a1 out)` | **0x6F567151**, `[d2,d3,a2,a3],36`, 4 callers (0x6F538315, 0x6F552908, 0x6F57247D, 0x6F575C2C). Entry bytes `43 0c 2c 49 49` (`mov a0,(12,sp); mov 0x4949,d0`): the same bytes and frame (0x24) as fovea's E-PL3 hook | V | **0x6F59364C**, entry `43 0c 2c 49 49`, 4 callers | V |
| EXIF tag table (u16 tag, u16 type, u32 size, u32 record offset) | 0x6F5A7xxx: ImageDescription **0x568**, FNumber **0x8D8**, MaxApertureValue **0x8C0**, FocalLength **0x8D0**, UserComment 0x808; Olympus Equipment LensType **0x9DE** (u8[6]), LensModel **0xA04** (char[32]), 0x205–0x208 at **0xA28–0xA2E**, MaxAperture **0xA32**. Every offset is the E-PL3's − 0x80, so `main_exif.c` ports with one constant | V | table 0x6F5DEE78…, **same offsets** | V |
| **Face/overlay plane draw** `(d0 id, d1 count, a0 boxes, a1 colour)` | 0x6F52F2C5, `[d2,d3,a2,a3],68` (overlay.md) | V | 0x6F5594CB, `[d2,d3,a2,a3],28`: the same body (clears 19,200 words), a different frame | V body, I args |
| Plane show/hide `(d0 kind, d1 id)` | 0x6F520F17, `[d2,d3,a2],16`, 3 callers | V | 0x6F54E2EF, `[d2,d3,a2],16`, 3 callers | V shape, I args |
| Plane gate | 0x6F5220CB (state 0x6025B8ED, flag 0x6025B900) | V | 0x6F54F803 (35/40) | V |
| Buffer id → address | 0x6F200057 | V | 0x6F2045D1 (40/40) | V |
| Live-view frames | table index 0x6025D664 (frame-format.md) | V | 0x60470E64 (mapped through 0x6F5357A4 ↔ 0x6F56074B, 40/40) | V |
| **Live-view hook** (mov task wait wrapper, entered by `call …,[a2],12`) | 0x6F52FB4E (in use by v23) | V camera | **0x6F559FF4**, entered by `call …,[],12` from the mov loop 0x6F559EAD (39/40); first 9 bytes `clr d0; mov d0,(8,sp); mov (0x60470930),d0` are whole instructions; no direct branch into them found | V bytes, I hookability |
| **Key event post** `(d0 event)` → APPEQUE | **0x6F1C201F**, 4 callers in ui_key, each `call …,[d2,a2],44` (7-byte calls). Events are `key | 0x02000000 / 0x02010000 / 0x02020000` (press, release, repeat: I). Queue id at (0x601E5A48) | V | **0x6F1C2CA7**, 4 callers `[d2,a2],40`; queue pointer (0x603E60F0) | V |
| Fn key code | not found | U | | U |
| App event wait (consumer, seg A) | `appevent::Wait_Event` near 0x6F34AA3F | V string ref | not matched | U |
| **Card file service** (whole-file read cmd 0x72, write cmd 0x71) | RPC 0x6F1BC9E7 `[d2,d3,a2,a3],76`, queue 0x22660EA5; task 0x6F228D74; handler 0x6F2259BD (file-api.md) | V | RPC **0x6F1BCBCE** (298 callers, same frame; a different body); task 0x6F22FB52, handler 0x6F22C785 (40/40) | V |
| Card mounted flag | u16 0x602090CC | V | **0x60415CF8** (mapped through the mount routine 0x6F222B68 ↔ 0x6F22997C, 40/40) | V |
| AF contrast summaries / client slots | 0x602164A4…, slots 0x6021657C/80, dispatcher 0x6F2746D4 (focus-af.md) | V | slots 0x6042341C/20, dispatcher 0x6F27C778 (40/40) | V |

### Priority 2: services (needed only if C code creates tasks or allocates)

| Function | E-P1 | Label | E-P2 | Label |
|---|---|---|---|---|
| Task create `(d0 id, d1 1, a0 entry, a1 prio, (4,sp) stack, (8,sp) 0)` | 0x6F1BBAB0, `[d2,d3,a2,a3],52`, 83 callers | V (file-api.md) | not matched (kernel layer differs) | U |
| Kernel service stubs | send 0x6F1A04C5 (svc 34), receive 0x6F1A04BA (35), wait flag 0x6F1A0512 (52), 0x6F1A0441 (24, d0 argument: delay? I), task end 0x6F1A044C (25, I), block get 0x6F1A0644 (101), block release 0x6F1A0653 (102), debug print 0x6F1A061F (160) | V service numbers, I names | the E-P2 calls other primitives (0x6F190232, 0x6F1901D8, 0x6F1907A9 …); the mapped "0x6F1A0644" is a wrapper 0x6F1BD4B3 | U |
| malloc / free (OAM_Malloc) | 0x6F19A44C `[d2,d3,a2],16` (47 callers), 0x6F19A71E `[d2,d3],12` (48 callers); small (≤ 128 B) and large (≤ 16 KB) heaps | I (strings "OAM_Malloc Small_Heap/Large_Heap") | 0x6F18A33F, 0x6F18A619 (40/40 each) | I |
| D-cache control | cache driver 0x6F298DDA–0x6F298E9B (CHCTR 0x8070); "purge all" entry not pinned | V driver, U entry | 0x6F2A3D81 (40/40) | V driver |
| Debug printf | 0x6F1BBE51 / 0x6F1BBE7C (UART only) | V | 0x6F1BBF74 | V |

**Not needed for the built-in design:** cache purges (new code arrives with the reset copy; shared buffers use the
uncached 0xA… alias, as the SD loader does), task creation (all work runs in hooks), a file API for config or logs
(settings live in dormant camera settings).

## Q3. RAM and hook placement

### RAM for code and data

Built-in code needs no runtime RAM hole: it is part of the image, copied at reset. `.data`/`.bss` can sit in the
same free ranges (it is RAM; v22's state bytes at 0x6F1B1Fxx have run on the camera, V), accessed through the
cached address or the 0xAF alias for anything shared with DMA.

| Body | Range | Size | State | Label |
|---|---|---|---|---|
| E-P1 | 0x6F1B4208–0x6F1B6CF0 (tail of run A after v23's SD loader) | **10,984 B** | free in v23 | V static |
| E-P1 | 0x6F334036–0x6F33C800 (tail of run B after v23's menu/LC/burst data) | **34,762 B** | free in v23 | V static |
| E-P1 | small holes inside 0x6F1B19F0–0x6F1B4208 | about 6 KB | scattered | V |
| E-P1 | seg A tail 0x6F4BE853–0x6F50C000 | 317 KB | not loaded today; usable only by raising the seg-A copy size immediate (0x6F1BB0C1) and proving nothing else uses that RAM | U |
| E-P2 | 0x6F1B0AD0–0x6F1B8330 | 30,827 B | 0xFF, no `mov imm32` or aligned-word reference | V static |
| E-P2 | 0x6F1ACD10–0x6F1B0410 | 14,093 B | same | V static |
| E-P2 | 0x6F338430–0x6F33C400 | 16,344 B | same | V static |
| E-P2 | 0x6F34CD08–0x6F352000, 0x6F353320–0x6F362000 | 21 KB + 60 KB | 0xFF, but other references fall into the same run (0x6F342000 ×5, 0x6F3470FA, 0x6F3481FC …): check them before use | I |

Check against the newest build (v24-rc1 or later) before placing anything; these numbers are v23's. As for the E-P1,
use of the E-P2 runs through computed addresses is U until a canary runs.

### Where the hooks go

| Hook | E-P1 | E-P2 | Path |
|---|---|---|---|
| Start-up (once, after both segment copies) | 0x6F1BB0EA `call 0x6F52072E,[],4` (in use: start-up stub 0x6F1B1A00) | **0x6F1BB2FB** `dd 0d 28 39 00 00 04` = `call 0x6F54DB08,[],4`, block offset 0x39EDB, the only caller | normal path only, after the update decision (V) |
| Per live-view pass (≤ 60 ms) | 0x6F52FB4E → chain 0x6F1B3000 (SD) → 0x6F1B1F20 (peaking). Add the C tick as one more link | 0x6F559FF4, 9 bytes, `jmp` + trampoline as on the E-P1 | seg B, normal path only (V) |
| EXIF | 0x6F567151 entry (5 bytes `43 0c 2c 49 49`, whole instructions) or the 4 call sites | 0x6F59364C entry, same bytes | seg B (V) |
| Key filter | the 4 call sites of 0x6F1C201F (7-byte `dd` calls) retargeted to one stub | the 4 call sites of 0x6F1C2CA7 | **kernel range**: ui_key may run on the update path, so the stub may only read and write its own state in free space (I) |
| Battery capture | the 2 call sites of 0x6F1E0FA5 → stub `mov d0,(VBAT); jmp 0x6F1E0FA5` | the 2 sites of 0x6F1E2120 | kernel range, same rule (I) |

The entry of 0x6F1E0FA5 cannot take a 5-byte jump (its `bne` starts at +4); retargeting its two call sites avoids
that. Kernel-range hooks are the recovery risk named in code-space-hooks.md: keep their stubs self-contained (no
call into seg A/B, no blocking) so the OK-held updater still works if they misbehave.

**C ↔ firmware bridge rules** (from fovea's ABI notes, all apply here): every C → firmware call goes through a
generated thunk; firmware → C uses a stub that calls C with `call x,[],0` (or `calls`) after reserving 12 bytes
(return slot plus GCC's home area), never with a non-empty register list. This also avoids the frame-12 bug found in
the v22 stubs (file-api.md, "Existing stubs").

## Q4. Feasibility and effort per feature

Size estimates are for C at `-Os`, base MN10300, from fovea's source sizes and our stub experience (I). Shared
pieces, paid once: thunks and bridge stubs about 0.5 KB, `memcpy`/`memset` and libgcc integer division about
1.2 KB, a text renderer about 1 KB, and a 6×8 ASCII font (96 glyphs) about 0.6 KB: **about 3.5 KB**.

| Feature | What it needs (E-P1, E-P2 same unless noted) | A or C | Size | Effort | Main unknowns |
|---|---|---|---|---|---|
| **Battery %** | raw channel-4 value captured from the stock check (stub on 2 call sites, about 16 B); median, filter, curve (fovea `main_batt.c`, 105 lines); text into the plane | **C** (A for the capture) | about 0.8 KB + shared | small | A/D scale (calibrate: log raw at full and at shutdown); plane visible outside MF (today the peaking stub shows it in MF only) |
| **Focus distance + DoF** | obj_dst 0x601E7EAC, focal length 0x601F3324, Av prm 0xA03A; fixed-point DoF (avoid soft float: +3–5 KB); format and draw | **C** | about 1.5 KB | small–medium | units and scaling of obj_dst (E-PL3: mm) and prm 0xA03A; obj_dst with lenses that report no distance; only for lenses with contacts |
| **Focus meter** | sum of the peaking gradient over the centre (or AF area) of the live-view frame we already read; bar and peak-hold in the plane. The hardware contrast unit needs an own AF client (medium–hard, focus-af.md); not for the first version | **C** (the gradient loop would move from the peaking stub into C) | about 1 KB (+1.5 KB if peaking moves to C) | medium | frame cost per pass; behaviour under magnify |
| **Manual lens EXIF** | hook on the serializer (entry or call sites); when no lens is attached, write FocalLength (+0x8D0), FNumber (+0x8D8), MaxApertureValue (+0x8C0), LensModel (+0xA04), Equipment 0x205–0x20A (+0xA28…); values from two new settings | **C** (fovea `main_exif.c`, 289 lines, almost 1:1) | about 1.5 KB code; settings rows extra (below) | medium | the record base when the hook runs is fovea's model (V for the E-PL3, I here); whether all 4 callers need it (JPEG, ORF, RAW edit, …) |
| Settings for the above (focal length list, aperture list, on/off per feature) | dormant settings with menu rows (menu.md: 20 blank-label dormant rows; values persist in the camera's own store, V camera for 264). Texts only by overwriting unused strings in place | **A** (data edits, as stage B) | first row's state-table copy is already in v23; about 0.3–1 KB data per further row (I) | medium per row | value ranges beyond a few entries (a focal-length list of 15–20 values needs a longer pop-up, as the PICTURE MODE list did) |
| **Film-look panel on Fn** | key filter on the 4 key-post call sites; panel drawn in the plane; look change through the setter on the picture-mode / ART settings (route A ids 0x9481, 0xC011); swallow keys while open | **C** (A for the filter stub) | about 3 KB | large | **Fn key code (U)**; whether the stock Fn action can be suppressed cleanly by dropping the event (I); events arriving while the GUI is in a menu; the panel covers only what our looks expose (slot choice, maybe a strength step via the per-slot overrides), not fovea's warmth or grain |
| HUD placement and visibility | the plane is 320×240 at LCD resolution, shown by 0x6F520F17(2, id) when the gate passes (LCD/video only, not HDMI); free unless face detection holds it (0x60266769 == 0) | C | in shared | medium | z-order against the stock OSD; EVF (VF-2) output (U); live view outside MF (the plane was only tried in MF) |

**Totals:** about 3.5 KB shared + 0.8 + 1.5 + 1 (+1.5) + 1.5 + 3 ≈ **11–13 KB of code and constants**, plus menu
data. That fits the E-P1's 45 KB, and the E-P2's 60 KB of clean runs, with room for growth. A purely hand-written
version (A) of the same would be 4–6 KB but would take several times longer to write and test; it only pays off for
the battery capture, the hooks, and the menu data.

### Approach C in practice (what has to be built)

1. Build the fovea toolchain once (`toolchain/build.sh`, about 15 minutes; delete the 3.5 GB build tree afterwards).
2. An `e-p1/firmware.toml` (and later `e-p2`) with only the functions above, in fovea's format, so `fwapi.py`
   generates the thunks. Its `[data]` entries hold the RAM addresses above.
3. A link script whose MEMORY regions are exactly the free ranges (for example `.text` in 0x6F334040–0x6F33C800,
   `.bss` and buffers in 0x6F1B4210–0x6F1B6CF0), with `--gc-sections` and `ASSERT`s on the region ends.
4. A converter from the linked ELF to build-spec ops (`expect` = 0xFF for every byte, `new` = the section bytes),
   plus the hand-written hook ops. Each build stays a JSON spec like v23, reviewable byte by byte.
5. One C entry, `hud_tick()`, called from the live-view chain once per pass, which draws into the plane's back
   buffer and shows it; plus `exif_fix(record)` from the EXIF hook and `key_filter(event)` from the key stub.

## Recommended first milestone: battery % in MF live view (E-P1)

| Step | What | Shows on the camera | Risk |
|---|---|---|---|
| M0 | Toolchain built; `firmware.toml` (getter, plane draw/show, buffer id); link script; ELF → ops converter; one C function that returns a constant, called from the live-view chain | nothing changes (a canary byte, as stage 1) | low: proves the bridge and the fixed-address link |
| M1 | Capture stub on the 2 call sites of 0x6F1E0FA5 (raw channel 4 → a word in free space); C draws "RAW nnnn" into the peaking plane in MF live view | the raw number in MF live view | low; gives the A/D scale (note it at full charge and near shutdown) |
| M2 | fovea's battery model with the measured scale; "87%" drawn in the corner | battery % in MF live view | low |
| M3 | Show the plane in all live view (not only MF) when face detection is off; peaking still only in MF | % in every live-view mode | medium: plane behaviour outside MF is untested |
| M4 | Focus distance + DoF line (lens with contacts) | distance and DoF | low–medium |
| M5 | Manual-lens EXIF with two new menu rows | EXIF in the files | medium |
| M6 | Focus meter from the frame gradient | a bar in MF | medium |
| M7 | Fn panel (after the Fn key code is found: log key events from the filter stub into a free-space ring, read with the card loader or the FIRMWARE screen trick) | panel on Fn | large |

The E-P2 follows the same steps once its own peaking (plane draw, frame table, live-view hook 0x6F559FF4) is built.
Every address the C code uses goes into its `firmware.toml`; nothing else changes.

## Unknowns

1. **Fn key code** and the exact meaning of the 0x0200/0x0201/0x0202 event prefixes (I: press, release, repeat).
2. Battery A/D scale on the E-P1/E-P2 (I: like the E-PL3, 9,770 µV per count over 2 cells), and whether calling
   0x6F1E0CD1 directly races the stock check (the E-PL3 needed semaphore 5; the E-P1's lock is U). The capture
   stub avoids the question.
3. Units of obj_dst (I: mm, 0xFFFFFFFF = infinity), of prm 0xA03A (I: APEX × 256) and of the focal-length word
   (I: mm in the low 16 bits).
4. Plane visibility outside MF, its z-order against the stock OSD, and on the EVF.
5. Runtime use of the free ranges through computed addresses (both bodies; the E-P2's large runs have more stray
   references).
6. E-P2: task create, sleep and allocator entry points (its kernel layer differs from the E-P1's); the args of its
   plane draw 0x6F5594CB (frame 28 instead of 68); the struct behind its TakeFcs pointer.
7. Whether the EXIF record handed to the serializer is final at that point on the E-P1 (V for the E-PL3 in fovea's
   notes).
8. Whether the camera's OSD could draw text for us instead (`apposd::draw_osd` 0x6F39DFCB, E-P2 0x6F3C6CAF, 40/40):
   not traced. The own-font route does not depend on it.
