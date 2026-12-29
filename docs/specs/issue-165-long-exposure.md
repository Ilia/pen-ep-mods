# Spec: issue #165 (EX-08), longer preset shutter speeds (to 180 s) and an on-screen countdown: `e-p1-v26-lx`, probe `e-p1-v26-lxp`

Issue: https://github.com/Ilia/pen-ep-mods/issues/165 (EX-08, P2, milestone E-P1 2.9). Date 2026-12-14. Static research only: nothing built,
flashed or run. Nothing in the repo was changed except this file.
Related: #49 overlay compositor (draw path), #84 C build layer `sdk/` (code, hooks, simulator), #89 menu contract, #92 settings store,
#81 interval shooting (shot path, timers), #95 diagnostic log (probe read-out), #118 free-running timer, #76 / #80 (exposure program).
Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement or an owner decision.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`, block 0 from
`tools/oe.py` `unpack(bytes)[0][0].code`. Disassembly: `build/toolchain/bin/mn10300-elf-objdump -D -b binary -m am33-2 --adjust-vma=0x6F191420`.

## 1. Goal and acceptance

Owner (2026-12-13): **preset shutter speeds beyond 60 s, in steps up to 180 s**, chosen like the stock values on the dial in M (and S if
possible), not BULB. Candidate sets: A = 75, 90, 120, 150, 180 s; B = 80, 100, 130, 160, 180 s (owner has not chosen; recommendation in
section 4.1). Timed BULB only as a fallback. Second part: **a countdown on the LCD while the shutter is open** (remaining time; elapsed for BULB).

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | New times selectable on the dial in M (and S), photo taken | JPEG + ORF saved, `tools/photo_check.py` 0 errors, measured open time within 2 % of the value's real time (table 4.1), EXIF ExposureTime = the shown value |
| AT2 | Countdown | visible while the shutter is open, accurate to +-1 s, gone when the exposure (and any dark frame) ends; nothing drawn on other shots |
| AT3 | Fallback / negative | every stock value (BULB, 60 s .. 1/4000) and P/A/ART/SCN behave and record exactly as stock; turning past the slowest new value stops (or reaches BULB in M) as stock does at 60 s; power cycle keeps the chosen value; no hang |
| AT4 | Regression | `docs/camera-checklist.md` rows 1-13 on the build |
| AT5 | Evidence | sha256 of stock and builds, stopwatch and EXIF readings per test shot, open items |

Non-goals: times above 180 s, Live Bulb / Live Time, tethered (PTP) shutter lists, a TIME mode, changes to P/A program limits (they stay 60 s).

## 2. Verdict

| Part | Verdict | Effort | Why |
|---|---|---|---|
| Longer preset times | **Feasible, recommended route = extend the Tv tables.** Probe-gated only on the shutter driver accepting > 64 s (U) | **M** | The value is a free-form Q8 APEX number all the way to the shutter: list-driven dial (V), u32 microseconds to the MEC task (V), no 16-bit field on the path found. The 60 s floor is three `mov -1536` immediates in the AE (V) plus three text/EXIF index functions whose loops stop at 60 s (V). Data and three 5-6 B hooks; no new setting, no menu row |
| Countdown | **Feasible in principle, probe-gated.** | **M** (after probe) | Timer source and exposure flag exist (V). Whether the LCD and the #49 plane are live during the exposure is **U**: live view needs the sensor, which is integrating. Stock BULB elapsed display: not found statically (U) |
| Timed BULB (fallback) | Feasible but weak | S | Stock BULB TIMER is already a self-closing maximum, in minutes (V); but BULB still needs the button held (E-P1 has no TIME mode). Only useful with a locking remote cable |

## 3. How stock works

### 3.1 The Tv value, its lists and the dial (V unless marked)

| Fact | Address | Label |
|---|---|---|
| Shutter speed = setting **5**, tag 0x80DA (tag table u32 0x6F3E4850 + 4 x id). Read with `0x6F34CA1E(d0 = id)`, written with `0x6F39524F(d0 = id, d1 = value)` | 0x6F3B7E15 (reader), 0x6F3975E8 (writer) | V |
| Unit: **Q8 APEX Tv, signed** (value = 256 x log2(1/t)). 0x0C00 = 1/4000, 0 = 1 s, **0xFA00 = -1536 = "60""**, **0x8000 = BULB** | lists below; #76 2.1 | V |
| Three value records (20 B, `{u16 id, u16 step, ptr list, u32 0, u16 bytes, u16 2, u16 0x0301, 0}`), one per EV STEP (setting 90, values 85 / 128 / 256): **1/3 EV 0x6F4A44A4** (list 0x6F49F876, 118 B = 59 values: BULB, -1536, -1450, ... 3328), **1/2 EV 0x6F4A44B8** (list 0x6F49F8EC, 80 B = 40: BULB, -1536, -1408, -1280, -1109, -1024, -896, ...), **1 EV 0x6F4A44CC** (list 0x6F49F93C, 42 B = 21: BULB, -1536, -1280, ...). The lists run to 3328 (1/8000); the AE caps the fast end | bytes | V |
| BULB sits at index 0 of every list, **60 s at index 1**; a new value goes between them | lists | V |
| Dial step / snap use the **value record list**, not arithmetic: `0x6F39BC64` (next, d1 = 1) and `0x6F39BC9F` (d1 = 0) look the record up (`0x6F39C292`), take list pointer +4, size +12 / element size +14, and call the stepper 0x6F39C2BE | 0x6F39BC64, 0x6F39BC9F | V (code), I (roles next / previous) |
| Range globals: **Tv min u16 0x601F7332, Tv max u16 0x601F7330**, read only through `0x6F3501F6(a0 = &min, a1 = &max)` -> 0x6F20BEE3; written at 0x6F20BDDF / 0x6F20BDF6 from the AE result +36 (max) / +38 (min) | 0x6F20BEE3, 0x6F20BDCB-0x6F20BDFA | V |
| **The 60 s floor is set in the AE**: 0x6F55FA76 fills the range: max = X-Sync (mode block +16) when the flash is on, else 3072 (1/4000); **min = `mov -1536,d0` at 0x6F55FA96** | 0x6F55FA76 (called from 0x6F55E5AD) | V |
| **User-Tv clamps** `0x6F55FBF7(d0 = Tv, d1 = min, a0 = max)`: in the Tv corner resolver (mark 0x9B00, S and M, #76) **`mov -1536,d1` at 0x6F55EB41**; in the M path (#80: 0x6F55ECC9 / 0x6F55ED17): mode 58 -> Tv = 0x8000 (BULB), else **`mov -1536,d1` at 0x6F55ED5B** with max 3072 | 0x6F55EB41, 0x6F55ED5B | V |
| Program records (21 x u16 at 0x6F5A4E50 + 42 n): M (key 6) and S (key 5) use the user's Tv for every corner (0x9B00); P (3), A (4) and the scene keys have corners 1/4000 .. 60 s (0xFA00). The new floor does not touch P/A: their corner stays 60 s | records | V |
| Clamp after the range change: `0x6F397596` re-snaps setting 5 only against the **fast** limit (0x601F7330) and setting 3000 | 0x6F397596 | V (code), I (3000 = requested Tv) |
| Other Tv limit seen: `0x6F3976E4` returns -512 (4 s) when setting 35 == 5 else -768 (8 s); `0x6F3976C8` = max(Tv, that) | 0x6F3976C8 | V code, **U** which modes call it (not S/M by the program records, I) |
| Comparator `0x6F385078` clamps its first Tv argument to [-1792, 1792] before comparing via 0x6F34BF51 | 0x6F38507F-0x6F385090 | V code, **U** use (if it compares Tv, 160 s and 180 s would compare equal to 128 s) |

### 3.2 Display text: a formatter over fixed tables (V)

| Fact | Address |
|---|---|
| Tv text: `0x6F34BF17` (thunk) -> **`0x6F1BBF99(d0 = Tv, d1 = min, a1 = max, a0 = buf, step on stack)`**: BULB passes through; else clamp Tv to [min, max] (the range globals), then pick the table by step (256 / 128 / else 1/3) | 0x6F1BBF99; callers 0x6F3763D2, 0x6F378526, 0x6F380441, 0x6F3806FB, 0x6F3836C2, 0x6F3839D5 |
| Index functions, one per step: **1/3 `0x6F1BC740`**, **1/2 `0x6F1BC789`**, **1 EV `0x6F1BC7CE`**. BULB -> 0; Tv <= 0: loop i < 19 / 13 / 7, index = 19 / 13 / 7 - i; Tv > 0: 19 / 13 / 7 + i. **For Tv < -1536 the loop runs out and the function returns d0 unchanged (the Tv itself) = an index far outside the table**: the hard 60 s limit of every text and EXIF path | 0x6F1BC740-0x6F1BC810 |
| Text tables (packed back to back, so they cannot grow in place): 1/3: 62 x 7 B at **0x6F2AF28C** (" buLb", " 6o" ", ... 7-segment style, 'o' = 0) and 62 x 8 B at **0x6F2AF43E** (" buLb", "60"  ", ..., "1/16000"); 1/2: 43 x 7 B **0x6F2AF726**, 43 x 8 B **0x6F2AF853**; 1 EV: 22 x 7 B **0x6F2AFA58**, 22 x 8 B **0x6F2AFAF2**. Base operands: `add imm32,a0` at 0x6F1BC2C5 / 2DA / 2EF / 304 / 319 / 32E | strings, code |
| 0x6F3836C2 path turns 'o' into '0' after formatting (8 chars) and copies the text into the GUI string table | 0x6F3836CB-0x6F3836DF |
| Separate tethering (PTP 0xD10D) enumeration: record 0x6F4AB1BC, rational list 0x6F4AB060 (58 x `{den, num}`) and Tv list 0x6F4AB148, filtered by the range globals | 0x6F3A3EB8; out of scope |

### 3.3 EXIF (V)

| Tag | How | Address |
|---|---|---|
| ExposureTime, BULB or mode 58 | `{measured / 10, 100}` from job +28340 (u32, I: ms) | 0x6F569E95-0x6F569EAC |
| ExposureTime, timed | `0x6F1BC073(Tv = job+28298, min +28300, max +28302, step)` -> clamp, then rational tables via the same index functions: 1/3 `{num, den}` x 62 at **0x6F2AF62E** (`0/0` BULB, `60/1`, `50/1`, ...), 1/2 at **0x6F2AF9AC**, 1 EV at **0x6F2AFBA2** (base operands at 0x6F1BC3A2 / 3BF / 3DC); auto-choice of 1/3 vs 1/2 table by Tv mod 85 / mod 128 in 0x6F1BC3EE | 0x6F569EC9 |
| ShutterSpeedValue | `0x6F1BC1F7(job+28316, step)` -> 0x6F1BC68B / 6BA / 6E9: index from `0x6F1BC8F0` (loop to |Tv| index 100), tenths table 0x6F2B0155 (30 entries, 0.0 .. 9.7 EV in 1/3; 1/2 table after it). 7.5 EV sits inside: **no patch needed** | V code, I (no patch) |

So stock records "60/1" for Tv -1536 although the shutter opens 64 s (3.4): EXIF and labels are nominal, as on every Olympus.

### 3.4 Tv to the shutter (V unless marked)

| Fact | Address | Label |
|---|---|---|
| **Tv -> microseconds `0x6F1BC21F(d0 = Tv) -> u32`**: `0x6F1BD099` splits 2^(-Tv/256) into a Q16 mantissa (table 0x6F2B01D0) and an exponent (integer part capped at 15), then `4,096,000,000 / mantissa << (e + 4)`. Tv -1536 -> 64,000,000 us (**"60"" opens 64 s**); -1920 -> 181,019,336 us. u32 holds up to about 4,290 s, so 180 s is far from overflow | 0x6F1BC21F, 0x6F1BD099 | V (arithmetic), U (64 s on the camera) |
| Capture path: cam module computes Tv (fast clamp 3328 at 0x6F27809B) and **calls 0x6F1BC21F at 0x6F27807C**; BULB branch stores Tv 0x8000 and returns 480000 (unit / role I) | 0x6F278040-0x6F278098 | V code, I role |
| cam_shutter task, message 7 / 11: **`mov (4,a0),d0; mov d0,(28,a2)`** copies the u32 exposure time into the MEC request block (+28), dark flag byte +32, then posts with 0x6F1CA1A7. Same layout as the shell's `mec shutter set [expose_time[us]]` (u32 0x601E732C, code 3) | 0x6F28C465-0x6F28C49C, 0x6F1C9117 | V |
| Inside the MEC task (timer channel, max count, any watchdog on the open time) | 0x6F1C9F83-0x6F1CABB5 | **U** (not traced; the one real risk) |
| Other readers of 0x6F1BC21F: 0x6F24DA12 (`<< 8 / 1000`, already overflows at 64 s, so not on the long path, I) and 0x6F1E505D (compares with 32,000,000 / x, I: IS / flash decision) | | V code, I role |

### 3.5 BULB, BULB TIMER, noise reduction (V unless marked)

| Fact | Address | Label |
|---|---|---|
| **BULB TIMER = setting 272**, Custom Menu E row (group 0x6F46E960: 90, 2, 158, 9, 221, 175, 360, **272**, 261, 2215), tag 0x9AA2, value record 0x6F4A50FC, list 0x6F49FE7E = **1, 2, 4, 8, 15, 20, 25, 30 min**, default 8 | records | V |
| At the take: if the shot Tv (tag 0xA02A, AE result +2) == 0x8000, **BULB TIMER x 60000 (`fb 14 60 ea` at 0x6F217531) -> u32 ms into take job +16** = the self-close maximum | 0x6F217509-0x6F217537 | V |
| BULB open time is held by the button (or the remote: `0x6F3B7E15` accepts the remote release only for Tv 0x8000 with mode 6, or mode 58) | #81 3.1 | V |
| NOISE REDUCT. prm 0x8441: 1 -> job[3188] = 1 (ON), 16 -> 8 (AUTO, default), else 0 (OFF). The rule that orders a dark frame and its length is not traced | 0x6F56A6F2-0x6F56A725 | V (values), **U** (threshold, length; I: equal-length dark frame, so 180 s + 180 s with ON) |
| Dark expose = MEC dark flag 0x601E7330 (#108) | 0x6F1C9059 | V |

### 3.6 During the exposure (LCD, flags, timers)

| Fact | Address | Label |
|---|---|---|
| Trig globals (name -> address from the dbginfo printer 0x6F3DFDC7): `app_trig_expose_flag` u16 **0x60244870**, `g_nr_disp_flag` u8 **0x6024486E**, `g_mode_nr` u8 0x60244859, `g_take_display_update_flag` 0x6024486D, `g_liveview_preview_flag` 0x60244872, `g_stop_takepic_flag` 0x60244875 | 0x6F3DFFF8 etc. | V (addresses), I (meaning) |
| Writers: 0x60244870 set at 0x6F3DB5CE, tested == 1 at 0x6F3DEA8D; NR display: 0x6F3DD557 sets 0x6024486E = 1 then calls the GUI request `0x6F37CF8A(50)` (stock "busy / NR" screen, I) | | V code, I role |
| Free-running timer **`fw_time` = get_time() 0x6F2A4326**, 30-bit up-counter (MMIO 0x99200050), microseconds (I, #118), wraps after 1,073 s: a wrap-safe delta covers 180 s + 180 s | #118 | V / I |
| Soft timer 0x6F29E528 (10 ms slots, u16 ms), cancel 0x6F29E549, deferral 0x6F29D48C | #81 3.2 | V |
| #49 plane draw: LV hook 0x6F52FB4E (mov-task wait wrapper, "every frame, at least every 60 ms"), plane 0xAEE20000 id 0x1F01, context gate `0x6025D328 == 60`, `0x601F79AD == 1`, `0x60266769 != 0`, `fw_display_lcd() == 0`, `fw_plane_gate() == 0` | #49 2 | V |
| Is the LCD on, does the mov loop still pass, does the plane gate open, while the shutter is open? What does stock show for a 60 s shot and for BULB (elapsed counter?) | | **U** (probe P1) |

## 4. Design

### 4.1 Value set (recommendation: B, on the stock grids)

| Label | Tv (Q8) | grid | real time (2^(-Tv/256)) | in 1/3 list | in 1/2 list | in 1 EV list |
|---|---|---|---|---|---|---|
| 80" | -1621 (0xF9AB) | 1/3 | 80.6 s | yes | | |
| 90" | -1664 (0xF980) | 1/2 | 90.5 s | | yes | |
| 100" | -1706 (0xF956) | 1/3 | 101.4 s | yes | | |
| 130" / 120" | -1792 (0xF900) | 1/3 and 1/2 and 1 | 128 s | yes ("130"") | yes ("120"") | yes ("120"") |
| 160" | -1877 (0xF8AB) | 1/3 | 161 s | yes | | |
| 180" | -1920 (0xF880) | 1/2 | 181 s | yes | yes | |

**Recommendation: set B** (80, 100, 130, 160, 180 in 1/3 EV; the 1/2 EV list gets 90, 120, 180 and the 1 EV list 120), because:
the stock helpers classify a Tv by Tv mod 85 (1/3) or mod 128 (1/2) (0x6F1BC337, 0x6F1BC367, 0x6F1BC3EE) and every B value is on one of
those grids, so nothing but the 60 s bound is new; the labels follow the stock convention (60" = 64 s, 130" = 128 s). Set A needs 75 s
(-1595) and 150 s (-1851), which sit on neither grid: they work through the list-driven dial (3.1) and our exact-match lookup (4.3), but
any stock helper that rounds to the grid (not all are traced) would show or record them as 80" / 160": more risk for no gain.
If the owner wants exact labels (A), the same build takes A by changing the table in 4.3 (decision D1).

### 4.2 Part 1, times: data plus three immediates

1. **Lists**: copy the three Tv lists to free space with the new values inserted between BULB and -1536 (1/3: 64 values, 1/2: 43, 1 EV: 22);
   repoint the three value records (pointer and byte count). The dial then steps BULB <-> 180" <-> ... <-> 60" in M; S has no BULB (as stock).
2. **Floor**: change the three `mov -1536` to `mov -1920` (`2d 80 f8` / `2c 80 f8`): range min (display clamp, re-snap), S corner clamp, M clamp.
   P/A corners stay 60 s (program records untouched).
3. **Text and EXIF**: copy the 6 text tables and 3 rational tables to free space with the new entries **appended** (indices 62.., 43.., 22..),
   repoint the 9 base operands; hook the three index functions: if Tv is one of the new values return its appended index, else replay and go on.
   Stub (one per step, about 24 B each, d0/d1 only, entered by `call ...,[d2,d3],8` so it leaves with `retf [d2,d3],8` like the original):

```
lx_idx3: exth  d0
         mov   lx_tab3,a0      ; {u16 tv, u16 index} pairs, 0-terminated
1:       movhu (a0),d1
         cmp   0,d1
         beq   stock
         exth  d1
         cmp   d1,d0
         beq   hit
         add   4,a0
         bra   1b
hit:     movhu (2,a0),d0
         retf  [d2,d3],8
stock:   mov   d0,d3           ; replay 0x6F1BC740: 83 1b fa cb 00 80
         exth  d3
         cmp   -32768,d3
         jmp   0x6F1BC746      ; flags of the cmp are still live for the bne there
```
   (a0 is not an argument of the index functions and is overwritten by the table wrappers right after the call, V for the 6 wrappers; other callers (0x6F3A4017..) I; the 1 EV entry is 5 B `18 fa c8 00 80`, replay `exth d0; cmp -32768,d0; jmp 0x6F1BC7D3`.)
   New strings: 7 B `" 8o" "`, `" 9o" "`, `" 1oo""`, `" 12o""`, `" 13o""`, `" 16o""`, `" 18o""`; 8 B `"80"  "`, `"90"  "`, `"100" "`, `"120" "`,
   `"130" "`, `"160" "`, `"180" "`; rationals `{80,1}` ... `{180,1}` (nominal, as stock; D2).
4. **No new setting**: the value lives in stock setting 5 (#92 store not needed). Under stock firmware a saved -1621 .. -1920 would be clamped to
   60 s by the stock AE and print an out-of-table text: the notes tell the owner to set 60" or faster before flashing other firmware (D4).

### 4.3 Part 2, countdown (`lx` feature on the #49 compositor)

- Start: first LV-hook pass (or soft-timer tick) with `app_trig_expose_flag` 0x60244870 == 1 (I, P1 confirms) records `t0 = fw_time()` and the
  planned time `T = 0x6F1BC21F(Tv)` (Tv = setting 5); BULB (0x8000) counts up.
- Draw: a #49 text widget `"REM 2:41"` / `"BULB 0:37"` (rect proposed bottom left {8, 216, 120, 14}, I), redrawn once per second; while the
  dark frame runs (`g_nr_disp_flag` 0x6024486E == 1, I) `"NR 2:41"` counting the same length (U: length).
- Stop: flag back to 0, or `g_stop_takepic_flag`, or 1 s past `T` + dark frame: clear the rect and give the plane back.
- Fallback draw path if P1 shows the mov loop stops or the plane is gated off during the exposure: a 1 s soft timer (0x6F29E528, re-armed) whose
  callback defers (0x6F29D48C) to a draw on the plane, **only if** P1 shows the LCD and plane are powered; else the countdown is not possible
  without a GUI-widget path (stock text element), which is a separate research item (D3).
- Off switch: `ov_user` bit (#50) or none; no new persistent setting (#92 only if the owner wants an on/off row, D5, #89 row contract).

### 4.4 Timed BULB fallback (only if P0 fails)

Change the BULB TIMER unit from minutes to seconds-in-steps: `fb 14 60 ea` (x 60000) at 0x6F217531 -> x 1000 with a new list {75 .. 180} or
{80 .. 180} (value record 0x6F4A50FC list / size; element texts for the popup as in #76). The shutter still needs the button held or a locking
remote (V: BULB is held), so it does not meet "preset like stock values"; offer only if the shutter driver refuses > 64 s timed.

## 5. Patch sites (stock bytes read from the v1.4 image)

| # | Address | Block-0 offset | Stock bytes | New |
|---|---|---|---|---|
| 1 | 0x6F55FA96 | 0x3CE676 | `2c 00 fa` (`mov -1536,d0`, range min) | `2c 80 f8` |
| 2 | 0x6F55EB41 | 0x3CD721 | `2d 00 fa` (S corner clamp min) | `2d 80 f8` |
| 3 | 0x6F55ED5B | 0x3CD93B | `2d 00 fa` (M clamp min) | `2d 80 f8` |
| 4 | 0x6F4A44A8 / 0x6F4A44B0 | 0x313088 / 0x313090 | `76 f8 49 6f` / `76 00` (1/3 list, 118 B) | new list, `80 00` (64 x 2) |
| 5 | 0x6F4A44BC / 0x6F4A44C4 | 0x31309C / 0x3130A4 | `ec f8 49 6f` / `50 00` (1/2 list) | new list, `56 00` (43 x 2) |
| 6 | 0x6F4A44D0 / 0x6F4A44D8 | 0x3130B0 / 0x3130B8 | `3c f9 49 6f` / `2a 00` (1 EV list) | new list, `2c 00` (22 x 2) |
| 7 | 0x6F1BC2C7, 2DC, 2F1, 306, 31B, 330 | 0x2AEA7, 0x2AEBC, 0x2AED1, 0x2AEE6, 0x2AEFB, 0x2AF10 | `8c f2 2a 6f`, `3e f4 2a 6f`, `26 f7 2a 6f`, `53 f8 2a 6f`, `58 fa 2a 6f`, `f2 fa 2a 6f` (text table bases) | relocated tables |
| 8 | 0x6F1BC3A4, 3C1, 3DE | 0x2AF84, 0x2AFA1, 0x2AFBE | `2e f6 2a 6f`, `ac f9 2a 6f`, `a2 fb 2a 6f` (rational bases) | relocated tables |
| 9 | 0x6F1BC740 | 0x2B320 | `83 1b fa cb 00 80` | `jmp lx_idx3` + nop |
| 10 | 0x6F1BC789 | 0x2B369 | `83 1b fa cb 00 80` | `jmp lx_idx2` + nop |
| 11 | 0x6F1BC7CE | 0x2B3AE | `18 fa c8 00 80` | `jmp lx_idx1` |
| 12 | free space (sdk `core` or a new claim) | | 0xFF | lists 258 B, text 1,005 + 690 + 345 B rebuilt (the tables are copied whole, 2,040 B), rationals 544 B, stubs ~80 B, countdown C ~600 B |
| (fallback) | 0x6F217531 | 0x86111 | `fb 14 60 ea` | x 1000 |
| (reference) | 0x6F28C46F | 0xFB04F | `f8 00 04 f8 29 0c` (u32 time into the MEC request) | unchanged |

Size: about 3.5 KB of data plus code. The #84 `core` region (7,680 B at 0x6F334200) is shared by #17/#42/#49/#53; the tables need their own
claim in `docs/specs/README.md` "Claimed free space" (D6). Hooks 9-11 are in the 0x6F1BC000 library: no other spec patches it (README scan).

## 6. Build plan

- **P0 `e-p1-v26-lxp` (probe, times only)**: rows 1-11 with set B, no countdown. Answers the one blocking U (MEC accepts 80 .. 181 s) on the camera.
- **P1 (same probe image)**: an `sdk` feature `lxp` on the LV hook and a 1 s soft timer that logs per pass into a RAM ring (data_b), flushed by
  #95's `sd_put` after the shot: `fw_time`, 0x60244870, 0x6024486E, 0x60244859, 0x6025D328, 0x601F79AD, `fw_display_lcd()`, `fw_plane_gate()`,
  soft-timer callback count. Draws a test dot on the plane every second.
- **`e-p1-v26-lx`**: rows 1-12 plus the `lx` countdown on the #49 compositor (recipe `sdk/specs/lx.toml`, sources `sdk/features/lx/`), base = the
  current release spec, merged with `ov`. New `fw_api.toml` rows: `fw_tv_us` (0x6F1BC21F, `[d2,d3]`, frame 16, args Tv, ret u32), `fw_time` (#118),
  `fw_timer` / `fw_timer_cancel` (present), `fw_get` (0x6F34CA1E for setting 5). Data ops (lists, tables, records, bases, immediates) generated by
  the builder from one Python table of the chosen set, every stock byte asserted (`expect`).
- #89 menu contract and #92 settings store: **not used** unless D5 (countdown on/off row).

## 7. Tests (host, simulator, mutation, CRAP)

- Host (pytest, read back like the camera): each relocated list = stock list with the new values inserted in order after BULB; record byte counts;
  each text table = stock entries unchanged at their indices plus the new entries appended; rationals likewise; the three stub tables map every
  new Tv to its appended index; every changed byte inside the listed ranges; nothing in other specs' claims.
- Simulator (`mn10300-elf-run`, #84 harness): run the **stock** 0x6F1BC740 / 789 / 7CE + 0x6F1BC2B9..0x6F1BC3EE + 0x6F1BBF99 bytes with the hooks:
  for every Tv in all three lists (stock and new), every step, range min -1920 / max 3072: the text and rational equal the Python model; every stock
  Tv bit-identical to stock (compare against an unpatched run); BULB unchanged. 0x6F55FBF7 clamp with the patched immediates: -1920 kept, -1921 clamped.
  `lx` countdown C: scripted `fw_time` with wrap (0x3FFFFFFF), BULB count-up, dark frame, stop flag.
- Mutation (CLAUDE.md, two workers): the C mutation script `sdk/tools/cmut.py` over `sdk/features/lx/*.c`; the text mutator over the three stubs
  (constants, branch senses, deleted instructions, retf frame); `mutmut run --max-children 2` over the builder's data-generation helpers only if they
  land in a shared tool (memory note: no mutation on one-off builders). Report score and every survivor.
- CRAP (threshold 30) everywhere: `sdk/tools/crap.py` for the C, coverage.py + radon for the builder; keep each function under complexity 10.

## 8. Camera test plan (M.Zuiko 17 mm f/1.8, lens cap on for long shots)

| Step | Do | Expect |
|---|---|---|
| C1 | M, EV STEP 1/3: turn the dial slow-wards from 60" | 80", 100", 130", 160", 180", then BULB; back fast-wards the same; text correct on the rear LCD and the INFO screens |
| C2 | Shoot 80" and 180", NOISE REDUCT. OFF, stopwatch from shutter sound to sound | 80.6 s and 181 s +-2 %; JPEG + ORF; EXIF ExposureTime 80/1, 180/1; `photo_check.py` 0 errors |
| C3 | Same, NOISE REDUCT. ON | total about 2 x (U); note what the LCD shows |
| C4 | S mode (dial past 60") | 80" .. 180" offered, no BULB; shot as C2 at 100" |
| C5 | EV STEP 1/2 and 1 EV | 90", 120", 180" / 120" offered; one shot at 90" |
| C6 | All stock values spot check: 60", 1", 1/4000, BULB 10 s, P and A in the dark | exactly as stock (P/A stop at 60") |
| C7 | Power cycle on 180" | still 180" |
| C8 | Probe P1 log at 60" (stock value) and 180", and BULB 30 s | log answers 3.6 U rows |
| C9 | Countdown build: 80" and BULB 30 s | countdown visible, +-1 s, gone at the end |
| C10 | `docs/camera-checklist.md` rows 1-13 | pass |

## 9. Risks and rollback

| Risk | Effect | Label / mitigation |
|---|---|---|
| MEC task or shutter hardware caps the open time (timer channel width, watchdog) | shutter closes early, hangs, or error | **U**; P0 tests 80" before 180"; battery full; stop at the first wrong time |
| Untraced code assumes Tv >= -1536 (e.g. 0x6F385078 clamps at -1792, 0x6F3976C8) | wrong compare, odd text in a screen not tested | U; C1 checks every screen with the new values |
| Long exposure heat / noise, battery drain (180 s + 180 s NR) | noisy files, low battery | I; owner informed; not a firmware fault |
| Saved new value under stock firmware | clamped to 60 s, garbage text | I; set 60" before flashing other firmware (notes) |
| Countdown draws while stock owns the plane | stray pixels | #49 gate rules; P1 first |

Rollback: power off, hold OK at power-on with the previous firmware file on the card (as every build); all changes are data, three immediates,
three entry hooks and unreferenced 0xFF space.

## 10. Decisions for the owner

**Owner answers 2026-12-14:** D1 **B**; D2 **real** time in EXIF (81/1 .. 181/1, not nominal); D3 **skip** the countdown if the LCD or plane is off during the exposure (no GUI-widget research); D4 **both** S and M; D5 **always on** (no menu row). D6 not asked: take the recommendation.

| ID | Decision | Recommendation |
|---|---|---|
| D1 | Set A (75, 90, 120, 150, 180) or B (80, 100, 130, 160, 180; 1/2 EV: 90, 120, 180; 1 EV: 120) | **B** (section 4.1) |
| D2 | EXIF ExposureTime nominal (80/1, as stock does for 60") or real (81/1 .. 181/1) | nominal, as stock |
| D3 | If the LCD or plane is off during the exposure: drop the countdown, or fund a GUI-widget research item | decide after P1 |
| D4 | S mode too, or M only | both (stock S already shares the clamp) |
| D5 | Countdown on/off row (needs #89 / #92) or always on for exposures >= 2 s | always on, no new setting |
| D6 | Free-space claim for ~3.5 KB | new claim in `docs/specs/README.md` |

## 11. Dependencies

#84 `sdk/` (hooks, thunks, simulator) and #49 compositor (built, `ov`) for the countdown; #95 `sd_put` / log for the P1 read-out; #118 `fw_time`;
#76 / #80 own nearby AE code (0x6F20B838 fill hook, M path 0x6F55ED17): no overlap with rows 1-3, but merge their specs with care.

## 12. Not found / open (static limits)

- How the MEC task times the open shutter and its maximum (U).
- What stock shows on the LCD during a long timed exposure and during BULB; no BULB elapsed-time element was found (U).
- The dark-frame rule (threshold, length) behind NOISE REDUCT. AUTO (U).
- Who calls 0x6F385078 and 0x6F3976C8 (U).

## Builds: reproduce and rebuild

No build yet. Rows are added when `e-p1-v26-lxp` / `e-p1-v26-lx` are made.

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| (none) | | | | |
