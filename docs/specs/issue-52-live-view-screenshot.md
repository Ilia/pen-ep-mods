# Spec: issue #52, live-view screenshot to SD (SA-15): `e-p1-v26-shot`, canary `e-p1-v26-shotc`, shared SD write service `sd_put` (also for #95)

Issue: https://github.com/Ilia/pen-ep-mods/issues/52 (SA-15, P2). Prerequisites in the issue: SA-12 (#49 compositor) and PL-06 (not looked up here). Shares the write path with #95 (PL-13 diagnostic log).
Related: #28 (Fn builder, trigger), #48 (same frame facts), #49 (hook line `s0_lv`, plane), #34 / #32 (alternative triggers).
Date 2026-12-08. Static research, nothing built, nothing flashed, nothing run on the camera.
Labels: **V** read from the bytes (address given) or a verified note, **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420.

## 0. Verdict

| Question | Answer |
|---|---|
| Is there a readable frame? | **Yes.** The displayed live-view buffer (960x240 samples of Y0 Y1 Cb Cr, stride 3,840 B) and our own 320x240 overlay plane. The stock OSD planes (INFO text, AF frame, histogram, grid) are other buffers and are **not** in v1 (U). |
| Is there an SD write path our code can call? | **Yes, and it is stock.** Whole-file write: message cmd **0x71** to the file task, the same RPC that the read canary used on the camera. The stock DPOF code writes `MISC/AUTPRINT.MRK` this way. It deletes an old file of the same name, allocates clusters, writes sectors, creates the directory entry. **Never run on the camera by us: U.** |
| Can it append or write in pieces? | **No.** One request = one whole file, one contiguous RAM buffer. #95 must rewrite a whole bounded file. |
| Effort | **M** (canary S). Feasible. Needs camera facts: write speed, stall of live view, write-protect and full-card status codes, chroma order. |

## 1. Goal and acceptance (from the issue)

Save a diagnostic screenshot of live view to SD on an explicit action, including the chosen overlay state if technically available, without modifying captured photos. No new persistent setting (FR2).

| ID | Criterion (SA-15-AT) | Pass if |
|---|---|---|
| AT1 | Trigger with card present / full / absent / write-protected, idle and capture | a valid, independently decodable file or a clear failure; no DCIM collisions; no corrupt shot |
| AT2 | Invalid inputs, incompatible contexts | menu, playback, magnify, HDMI, capture: no write, no hang, no partial state; disabled = stock |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; `tools/photo_check.py` 0 errors; card passes a file-system check on a computer |
| AT4 | Evidence | sha256 of stock and builds, inputs, expected vs actual, open items |

## 2. Facts the design stands on

### 2.1 What can be read

| Fact | Address / source | Label |
|---|---|---|
| Live-view buffers `{0xAE637000, 0xAEA2B800, 0xAE242800}`, size 0x3F4800 (1920x1080x2). Index u32 0x6025D664, table 0x6F595BE0, next table 0x6F595BD4 `{1,2,0}` | `frame-format.md` Q1 | V |
| Displayed = `table[(idx+2) mod 3]`. In flight (written by the IMG job) = `table[idx]`. Idle = `table[(idx+1) mod 3]`. Valid at the mov-task hook, because the flip comes before the next job set-up | `frame-format.md` Q1 | V code, I timing |
| LCD image: 960x240 samples at the buffer origin, stride 3,840 B, 4-byte groups **Y0 Y1 Cb Cr**. Luma of LCD pixel x on row y: `base + 3840*y + 4*floor(3x/2) + (3x mod 2)`, i.e. `6x` for even x and `6x-1` for odd x | NOTES 2026-12-04 (camera, `diag-channels`) | V (camera) |
| Chroma: which group's Cb/Cr belongs to LCD pixel x, and that 3 samples = 3 RGB dots | | **U** (a raw dump settles it offline) |
| Display-size index 0 = LCD 960x240: leaf 0x6F5342AD (`d0 == 0`). Other outputs (HDMI, EVF) have other sizes | `frame-format.md` Q2 | V |
| Guards used by every overlay stub: `(0x6025D328) == 60` (through running), `byte 0x601F79AD == 1` (live view), gate `0x6F5220CB(...) == 0` (display state 5/6 and flag 0x6025B900) | stage 0 `s0_tick`, #49 s2 | V (camera-passed) |
| Our plane: 0xAEE20000, 320x240, 1 B/pixel, index 0 transparent, 1..7 palette. Shown while byte 0x6025B909 == 2. Face task owns the plane while byte 0x60266769 == 0 | #49 s2, `overlay.md` Q1 | V |
| Plane palette RGB source: 8 x 4 B at 0x6025D1CC (entry 1 white; 0x6025D1E0 and 0x6025D1E8 are written by #45) | `overlay.md` Q2, README | V |
| Stock OSD: GUI planes OSD8 / OSD16 / OSD256, each 960x720, 2 buffers each (OSD256 at 0xAEEEE400, 691,200 B per buffer). Which buffer is shown, the 4 bpp / 8 bpp layout and the GUI palette (VSC 0x9BE00400) are not traced | `live-view-display.md` s3 | V (sizes), U (rest) |

### 2.2 What can be written (V from disassembly of this session; label U = never run by us)

| Fact | Address | Label |
|---|---|---|
| RPC client `0x6F1BC9E7(d0 = queue 0x22660EA5, d1 = cmd, a0 = request)`, `call ...,[d2,d3,a2,a3],76`, returns u16 status. **Camera-passed from the mov-task hook for cmd 0x72** (SD canary and loaders) | file-api.md; NOTES 2026-12-05 | V (read, camera) |
| Write command **0x71**: handler 0x6F228F86 sets request `+4 = 0` and calls 0x6F2259BD; reply via 0x6F228E46. Cmd 0x70 also reaches it with `+4` left as given | 0x6F228F86-0x6F228FB9 | V |
| Write body 0x6F2259DE: (1) `+8 == -1` -> current directory `(24, dev table)`; (2) `+24 == 0` -> sectors = ceil(`+28`/512); (3) `+36 == 0` -> current time from 0x6F22B019 into `+36` and `+32`; (4) `+40 = 0`; (5) 0x6F225AAA: delete an existing file of that name (dir-layer op 2); (6) if status 0 and sectors > 0: allocate clusters `0x6F2225D6(dev, sectors<<9)` -> `+40`, error code from 0x6F224A8D(dev) on failure; (7) sector write 0x6F225AF1 (sector op 4: `+8` = first cluster, `+16` = sectors, `+20` = buffer); (8) create entry 0x6F225B3C (dir-layer op 4: size `+28`, times `+32 / +36`, cluster `+40`, attribute 0x20 archive); (9) on any error with `+40 != 0`: free the chain (0x6F222733) | disassembled | V |
| Request layout (48 B, same as the read request): `+4` op (handler sets), `+6` device 0, `+8` start cluster (-1 = cwd = card root), `+12` pointer to path (11-byte components, byte [11] = `/` to continue, else end; NUL pointer = start directory itself), `+16` pointer to 11-byte name (upper case, space padded, no dot, no wildcard needed), `+20` buffer, `+24` sectors (0 = compute), `+28` bytes, `+32` / `+36` FAT date-time (0 = now), `+40` out first cluster | file-api.md; 0x6F2259DE | V |
| Directory walk fails with 0x0E00 if a path component is not an existing directory. **There is no make-directory call in this path.** Op 5 of the dir layer shares the create handler 0x6F224C83 with op 4; whether it makes directories is not traced | 0x6F224B6F table 0x6F306CA0; 0x6F224C83 | V (0x0E00), U (mkdir) |
| FAT date-time word: `bits 31..25 year-1980, 24..21 month, 20..16 day, 15..11 hour, 10..5 minute, 4..0 second/2`. 0x6F22B019 stores it through the pointer at `(4,sp)`, frame `[a2],24`, as DPOF does at 0x6F225A1E-0x6F225A35 | 0x6F1BDB33; 0x6F22B019 | V |
| Card ready flag: u16 0x602090CC (1 = mounted). Sector ops refuse with 0x0D0E while it is 0. A failed allocation returns the device error word (table 0x602090B8 + 2*dev) | file-api.md Q3; 0x6F224A8D | V |
| Status codes: 0 OK; 0x0E00 directory missing; 0x0E0C not found (read); 0x0D0E not mounted. Codes for **write-protected** and **card full** are **not found** in the static read | | U |
| Existing file with the same name: deleted first (step 5). Whether a "deleted" status 0x0E09 is turned into 0 before step 6 is not traced (DPOF rewrites its file the same way, so I: yes) | 0x6F2250CC, 0x6F225A4B | I |
| The write is synchronous: the reply comes after steps 5-8. Time for N sectors is **U** | | U |
| The camera uses the same FAT module for its own files; the free-cluster counter is decremented by the same allocator (0x6F2226C9), so a root-level file does not desynchronise it | 0x6F2225D6 | I |
| Task context: calling from the mov task is camera-proven for cmd 0x72. The file task (stack 1,536 B) already runs the DPOF write. Not from an interrupt (blocks) | file-api.md Q2 | V / I |

## 3. Design

### 3.1 Shared SD write service (also #95)

One function, one place, C ABI (d0, d1, a0, a1 args as in stage 0):

```
/* returns the u16 file-task status, 0 = written. Blocks until done. Not from interrupts. */
int sd_put(const char *dir /* NULL = card root, else 11 bytes + NUL, e.g. "SHOTS      " */,
           const char *name /* 11 bytes, "DDHHMMSSBMP", needs no NUL */,
           const void *buf  /* uncached alias, 512-byte aligned (I, U), readable to the next 512 */,
           uint32_t bytes);
```
Body: refuse with 0x0D0E (no RPC) if `u16 0x602090CC == 0`; zero a 48-byte stack request; `+6 = 0`, `+8 = -1`, `+12 = dir`, `+16 = name`, `+20 = buf`, `+28 = bytes`; `status = RPC(0x22660EA5, 0x71, &req)`; store `status` in RAM `sd_last` (u16, readable by probes and #95). If `dir != NULL` and `status == 0x0E00`, the caller decides about the root retry (the screenshot retries once with `dir = NULL`). Size about 150 B in C (`-Os`), one 48 B request on the stack (the mov-task canary used the same 52 B).
Rules for callers: one call at a time (the mov hook is the only caller in a build; #95 flushes from the same hook), never inside a capture, never when `sd_ready()` is false, buffer content stays untouched until return.
**#95 use (design note, not part of this build):** ring in RAM, flush every N seconds only when idle, as a whole file; two alternating names `LOGA    TXT` / `LOGB    TXT` so a power loss during one rewrite (it deletes first) loses at most the older log; bounded size (e.g. 4 KB = 8 sectors), no arbitrary RAM dump. Flush from the same mov-task hook, after `shot_tick`, with the same guards.

### 3.2 Screenshot formats

| Variant | File | Size | Source | Use |
|---|---|---|---|---|
| **RAW** (canary) | `DDHHMMSSYUV` | 921,600 B = 1,800 sectors (240 rows x 3,840 B) | the displayed buffer itself, **no copy, no scratch** | proves frame address, stride and write path; lets the owner decode luma and chroma on a computer (settles the chroma U for #48, #17) |
| **BMP** (release) | `DDHHMMSSBMP` | 1,078 + 76,800 = 77,878 B = 153 sectors | built in scratch RAM (3.3) | opens everywhere; 320x240, 8 bit, palette |

BMP layout (V by construction, host-checked with PIL): `BM`, file size 77,878, data offset 1,078, DIB 40, width 320, height +240 (bottom-up), planes 1, 8 bpp, no compression, image size 76,800, 2,835 px/m, 256 colours. Palette of 256 BGRA entries. Pixel row `r` (0 = bottom) = LCD row `239 - r`.
Index mapping: `idx = (Y * 15) >> 4` for video (0..239); palette entry `i` < 240 = grey `(i * 273 + 128) >> 8`; entries 240+k (k = 1..7) = plane colour k, RGB read from 0x6025D1CC + 4k at capture time. Plane pixel `p != 0` overrides the video pixel with index 240 + p, **only when** byte 0x6025B909 == 2 and byte 0x60266769 != 0 (our plane shown and not the face task's). v1 is grey: no Cb / Cr (U). Colour BMP (24 bit, 230,454 B) is a later step after the raw dump shows the chroma order.
File name from the camera clock: `DDHHMMSS` (day, hour, minute, second rounded down to even) + extension, 11 bytes. The same name twice in a row (same 2 s) is refused (status 3), so there is never an overwrite. Folder `SHOTS` at the card root.

### 3.3 Scratch RAM (BMP variant)

The idle live-view buffer `table[(idx+1) mod 3]` + **0x232800** (3,840 x 600, rows 600-1079, never scanned by the LCD: the LCD shows rows 0-239), 77,878 B, uncached 0xAE alias. Safe while the mov task is blocked in the hook, because only the mov task starts jobs and flips (I). Why not the top rows: if the display latches late, the idle buffer can still be on screen for one vsync (frame-format.md Q1). The RAW variant needs no scratch.
Free image runs are not used for the buffer: 78 KB would not fit the claimed ranges.

### 3.4 Control flow (`shot_tick`, called once per mov pass from `s0_lv`)

```
shot_tick():
  if req != 1 and not (canary and ++pass == CANARY_PASSES): return      ; req = 1 set by the Fn handler (UI task, one byte store)
  if not ctx_ok(): { if ++wait > 60: req = 0, status = 1 ; return }     ; keep the request for about 2 s of passes, then drop
  req = 0
  if idx >= 3: status = 1; return
  name = fatname(now)           ; DDHHMMSS + "BMP"; same as last -> status 3, return
  build (BMP: scratch from displayed + plane, palette from 0x6025D1CC) or (RAW: buf = displayed)
  st = sd_put("SHOTS      ", name, buf, bytes)
  if st == 0x0E00: st = sd_put(NULL, name, buf, bytes)                  ; no folder: card root
  status = 0 if st == 0 else 4 ; sd_err = st
ctx_ok(): sd ready (0x602090CC != 0), through == 60, LV flag == 1, display-size leaf == 0, gate 0x6F5220CB == 0
```
Status byte (RAM `shot_st`): 0 done, 1 refused by context / bad index, 2 no card, 3 same name, 4 file task error (u16 in `sd_err`), 0xFF never ran. Shown in the canary as the FIRMWARE-screen digit (0xAF36DA73, the SD canary's mechanism, V on camera); in the release as a short #49 LABEL text if #49 is in the build (decide D8).
Blocking: the mov task waits for the file task for the whole write. Live view freezes for that time (U: ms or seconds). Nothing else is started by the hook meanwhile, so buffers stay stable.

### 3.5 Trigger

| Option | Cost | Verdict |
|---|---|---|
| **Canary:** one automatic shot `CANARY_PASSES` (about 300 = 10 s) passes after live view first passes the guards, once per boot | 0 UI work | `shotc` only |
| **Fn value (recommended release trigger):** #28 FNTAB row `{value 2172, item 0, shot_fn}`; `shot_fn(ctx)` stores `req = 1` and returns | one list slot, one R / B donor pair, **a name text** | needs D1, D2 |
| Long press or button + dial (#32, #34) | their own specs | alternative if the Fn list is full or no name text is free |

Value 2172 is absent from 0x6F3E94B0 and from the lists of settings 71, 74, 79 (README clash entry for #31: free ids 174-177, 388, 396, 2171-2176; 174-177, 388, 396 and 2171 are taken). The Fn list has 15 slots; with #28's four consumers, #30 and this value it is 16, so a fifth donor set is needed (#28 D10). A name text: no stock text for SCREENSHOT / SHOT / CAPTURE / SNAP / SAVE / COPY exists (searched block 1: only "PHOTO TEST", "PRINT ..."); text 456 is already wanted by #50 / #51. So the Fn value is blocked on a text decision (D2).

## 4. Patch sites (new spec `builds/e-p1-v26-shot.json`; `shotc` = same minus the Fn row)

Base: the merged #49 line (`e-p1-v26-ov` = v26-sa-both2 + v26-s0, hook 0x6F52FB4E = `jmp 0x6F334200` is s0's). Never edit an existing spec.

| # | Address | Block-0 offset | Stock -> new | Size |
|---|---|---|---|---|
| 1 | `s0_lv` in `.text` (0x6F334200..) | 0x1A2DE0.. | add `call shot_tick` before the 9-byte replay (after `ov_post`) | +6 B (in #49's budget) |
| 2 | `shot_tick`, `fatname`, `bmp_build`, `shot_fn`, rodata (header, dir name) | 0x6F33DC00 = 0x1AC7E0 | 0xFF -> code | **<= 768 B**, ends 0x6F33DEFF |
| 3 | `sd_put` | 0x6F341D40 = 0x1B0920 | 0xFF -> code | **<= 256 B**, ends 0x6F341E3F (0x6F341E40-0x6F341FFF, 448 B, held for #95 log code) |
| 4 | RAM `req, wait, pass, shot_st, last_name(4), sd_err(2), sd_last(2)` | 0xAF339E60 | 0xFF -> explicit init (`req = 0, shot_st = 0xFF`) | 16 B of 0xAF339E60-0xAF339E7F |
| 5 | FNTAB row `{2172, 0, shot_fn}` and list / picker / row data | in #28's builder | by `build_fnb.py --feature shot.json` | 8 B + donors |
| 6 | canary digit write (shotc only) | 0xAF36DA73 | status digit | 6 B |

All ranges are 0xFF in stock (checked 2026-12-08: 0x6F33DC00-0x6F33DFFF, 0x6F341D40-0x6F341FFF, 0x6F339E00-0x6F339FFF) and not referenced by an aligned word. No stock byte is changed by this spec outside #1.
Link script: start from `research_notes/E-P1 2.6 stage 0/src/s0.ld`; two MEMORY regions (`code` 0x6F33DC00 length 0x300, `sdw` 0x6F341D40 length 0x100); `.bss` forbidden; ASSERT on both sizes.

## 5. Build and tests

- New folder `research_notes/E-P1 screenshot/`: `build_shot.py` (uses `build_s0.py` helpers, `tools/elf_ops.py`, `tools/make.py` apply + verify), `src/shot.c`, `src/sdput.c`, `test/`.
- Builder asserts: every `expect` byte; new bytes only in the free runs above and none in another spec's claim; `sd_put` is the only function in the `sdw` region; BMP header bytes equal the Python `struct` reference.
- Simulator (`mn10300-elf-run`, stage-0 harness, fakes entered the stock way): `sd_put` with a fake RPC at 0x6F1BC9E7: request fields exactly as 3.1, cmd 0x71, no RPC when 0x602090CC == 0, status stored, `+36 == 0`, caller registers preserved. `shot_tick`: each guard false -> no RPC; all true -> one RPC with the model buffer; the 0x0E00 retry goes to the root; same name -> no RPC; wait counter drops the request after 60 passes; idx >= 3 refused; scratch address = idle + 0x232800 and never inside rows 0-239.
- Host model (Python): BMP of random frames equals the C result byte for byte; luma offsets for x = 0..319 (even `6x`, odd `6x-1`); `PIL.Image.open` decodes and the size is 320x240; palette mapping round trip within 1 level; name builder against 1000 random FAT words.
- Mutation: no tool for MN10300. Use the stage-0 throwaway text mutator (operators, constants, branch senses) against the simulator test; `mutmut` for `build_shot.py`. Report the score and every survivor (missing test or equivalent mutant). Target: no survivor in `ctx_ok`, the offsets, the name builder, the request fields.
- CRAP (threshold 30): `shot_tick` split so each function has complexity <= 10 (`ctx_ok`, `fatname`, `bmp_build`, `rq_fill`); report complexity, and coverage from the simulator if measurable, else say it is not measured. Python: coverage.py branch + radon.

## 6. Camera test checklist (first flash is stock or v25, as always; one stage at a time)

| # | Do | Pass if |
|---|---|---|
| S0.1 | Card with an empty folder `SHOTS` at the root. Flash `shotc` (RAW). MENU > FIRMWARE | BODY shows 2.6, normal start |
| S0.2 | P mode, AF, live view, wait 15 s | live view stops for a moment once; FIRMWARE digit = 0 (done); `SHOTS/DDHHMMSS.YUV` exists, **921,600 B** |
| S0.3 | Computer: decode luma (Y at `4*floor(3x/2)+(3x mod 2)` per row, stride 3,840) with a 10-line Python script | a recognisable 320x240 grey picture of the live view, upright, not shifted; right half of each row (bytes 1,920-3,839) is junk or zero |
| S0.4 | Same file: try the four chroma orders | one gives natural colour: record it (U settled for #48, #17) |
| S0.5 | Card in the computer: `diskutil verifyVolume` or `fsck.vfat -n` | no errors; the camera's own photos in DCIM unharmed |
| S0.6 | Time the freeze (phone slow motion) and take a photo right after | freeze length recorded; the photo is normal; `photo_check.py` 0 errors |
| S0.7 | No `SHOTS` folder | file lands in the root (retry), digit 0, nothing else changes |
| S0.8 | No card; card write-protected; card nearly full | no hang; digit 2 / 4; **record the status codes** (`sd_err` shown by a probe) |
| S1.1 | Flash `shot` (BMP), Fn = the new value, press Fn in live view | one `.BMP` file, **77,878 B**, opens in a browser, 320x240, matches the screen (grey) |
| S1.2 | With PEAKING / ZEBRA / a #49 label on | those marks appear in the BMP in their colours; with all off the BMP has none |
| S1.3 | Press Fn twice within 2 s | one file (second refused), no overwrite |
| S1.4 | Menu, playback, Live Control, magnify, half-press, movie, HDMI, iAUTO face detection: press Fn | no file, no hang, no other setting changed |
| S1.5 | During a burst write-out and right after a shutter release | no file, no corrupt photo (U: the guard must hold) |
| S1.6 | 20 shots in a row, then power cycle | 20 files, no stall growing, card clean on the computer, camera starts |
| S1.7 | `docs/camera-checklist.md` rows 1-13; hold OK at power-on | all pass; updater runs |

Regression list: rows 1-13; peaking / zebra builds; SD look loader (LOOKS files still load); `photo_check.py` 0 errors on a shoot made with the build; the screenshot files are not in DCIM.

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| First write path ever run by our code: a bad request corrupts the FAT | lost photos | I (stock DPOF uses it); S0.5 checks every run; test with a spare card first |
| Live view freezes for the write (900 KB at an unknown SD speed) | visible stall; other tasks waiting on the mov task time out | U (S0.6); BMP is 12x smaller than RAW |
| Capture or burst write-out overlaps | the file task is busy or buffers change | I (guards), U (S1.5) |
| Write-protect / full card codes unknown | wrong failure text only | U (S0.8) |
| Scratch rows of the idle buffer are not idle | glitch in live view | I (3.3), U (S1.1) |
| 0x6F2259DE overwrite path | not used (names are unique) | I |
| Files in the card root or `SHOTS` | clutter only; never in DCIM | V by design |

Rollback: power off, hold OK at power-on with the previous firmware file on the card. The updater runs before segment B is loaded and the changed bytes are 0xFF runs plus the `s0_lv` call (V: stage 0 README s3). Delete `SHOTS` on the computer. Pinned builds stay untouched.

## 8. Decide before build

| ID | Decision | Options |
|---|---|---|
| D1 | Trigger | canary timer then Fn value 2172 (default); or a #32 / #34 gesture |
| D2 | Name text for the Fn picker and row | none exists. Options: reuse a stock text for the first camera test, a second custom text (the only free one, 456, is wanted by #50 / #51), or a gesture trigger without a name |
| D3 | Fn slot | the list has 15 slots; #28 D10 (fifth donor set) |
| D4 | Folder | `SHOTS` with root fallback (default), or root only; mkdir from firmware (not traced) is out of scope |
| D5 | File name | `DDHHMMSS` from the clock (default; wrong if the clock is unset) or a RAM counter that restarts at each boot (may overwrite) |
| D6 | Format after the canary | grey BMP (default), colour BMP after S0.4, keep RAW as a build option |
| D7 | Stock OSD in the screenshot | no in v1; later: read OSD256 / OSD16 buffers (which one is shown, bpp and GUI palette are U) |
| D8 | Feedback after a shot | FIRMWARE digit (canary), #49 LABEL text for ~1 s (release) |
| D9 | Hook | `s0_lv` of the #49 line (default). Without #49 the build needs its own 0x6F52FB4E dispatcher: one dispatcher only (README clash) |
| D10 | Overflow if the C build exceeds 768 B | 0x6F33DF00-0x6F33DFFF (256 B) or 0x6F341E40-0x6F341FFF (held for #95) |
| D11 | `sd_put` buffer alignment (512-aligned needed?) | keep 512-aligned uncached buffers; test a 4-aligned one in S0 only if needed |
