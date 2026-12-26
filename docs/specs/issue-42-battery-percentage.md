# Spec: issue #42 (SA-05) battery percentage on the E-P1 live view

Status: research done 2026-12-08; stage A `e-p1-v26-batt-diag` built 2026-12-10 on the #49 compositor (see "As built" at the end), **not yet flashed**. Issue: https://github.com/Ilia/pen-ep-mods/issues/42.
Labels: **V** read from the stock bytes (address given), **I** inferred, **U** needs a camera measurement or an owner decision.
Stock: `firmware/OLY_E_068_1402_0000_0000.BIN`, block 0 at 0x6F191420 (block-0 offset = address - 0x6F191420).
Disassembly helper: `build/toolchain/bin/mn10300-elf-objdump -D -b binary -m am33-2 --adjust-vma=0x6F191420 build/OLY_E_068_1402_0000_0000/b0.bin` (after `tools/oe.py unpack`).

## 1. Goal and acceptance (from the issue)

Show an estimated battery percentage in the live view, beside or in place of the stock icon. Never weaken the stock
low-battery warnings. An unknown reading shows "unavailable". No new persistent setting unless necessary.

| Acceptance (issue) | Meaning for this build |
|---|---|
| AT1 full / mid / low, power-cycle, monotonic within load tolerance, no invalid percent, no altered warnings or shutdown | Owner discharge log (section 8). Displayed value never rises within one power-on. Never above 100, never below 0 |
| AT2 invalid / unavailable inputs, incompatible contexts, no partial state update, no hang; baseline when disabled | `--%` for: no sample yet, raw 0 or 0xFFFF, no battery class (section 3), stock mark 255. Contexts that refuse the plane (face task, non-LCD, gate, menu, playback) draw nothing |
| AT3 regression | section 9 |
| AT4 evidence | section 8 table filled in, build sha256 recorded |

## 2. Verdict

**Feasible. Effort M.** The stock firmware already reads the battery A/D and already has a 4-step level (100 / 75 / 50 / 1).
A real percentage needs the raw A/D value, which is available at one function entry, and a calibration that needs the camera.
Drawing reuses the stage-0 text overlay. The curve (raw to percent) is **U** until the owner's discharge log exists.

## 3. How stock works (all V unless marked)

| What | Address | Notes |
|---|---|---|
| A/D read `(d0 channel) -> u16` | 0x6F1E0CD1, `[d2,a2],12` | Blocking (takes a kernel block 0x6F1A0644, waits on a flag). **Do not call it from our code** |
| Battery sample, channel 4 | `mov 4,d0; call 0x6F1E0CD1` at 0x6F1E08B3 and 0x6F1E0F0E | Result is `exthu`'d, then passed to 0x6F1E0FA5 |
| Temperature (I) channel 11 | `mov 11,d0; call 0x6F1E0CD1` at 0x6F1E09B9; value >> 2 kept in u16 0x601F34A8 (setter 0x6F1E1CA7, getter 0x6F1E1CB0) | 240 or more is treated as 135. Feeds 0x6F1E0B53 (table lookup), so the stock thresholds depend on it (I: battery temperature) |
| **Stock check, `0x6F1E0FA5(d0 raw u16, d1 mode 0/1)`** | entry bytes `82 15 a5 01 c9 0a` (block-0 offset 0x4FB85), `call ...,[d2],8` | Exactly two callers: 0x6F1E08C5 (mode 0, `clr d1`) and 0x6F1E0F18 (mode 1). No pointer to it anywhere in block 0 (scan of 0x6F/0xAF/0x4F/0x60 aliases). Compares raw with u16 limits 0x601F3498 and 0x601F349A and returns 256 / 512 / the mode |
| Quantiser `0x6F1E0C8B(d0 = raw>>2, a0 = 6-byte threshold record)` | 0x6F1E0C8B | Returns **100 / 75 / 50 / 1** from three byte thresholds (rec[3], rec[4], rec[5]); 75 only for record types 0..2 with rec[1] == 4. Called as `asr 2` of the raw value at 0x6F1E0919-0x6F1E0921 |
| Threshold records | built by 0x6F1E0A42 from RAM table 0x601F33A8 (rows of 33 B, 3 B per condition, via 0x6F1E0E99) and, for modes 0 and 2, from the flash table **0x6F2F3F6C** (7 rows x 11 entries x 4 B, bytes 0x88..0xAB = 136..171 in raw>>2 units) | Which row and entry is used on a BLS-1 pack: **U** (depends on battery type 0x601F34A6, setting 12618 = 0x314A, and temperature) |
| Level store / get | set 0x6F1E1C56 (`d0` level; also writes setting 4978 via 0x6F1C044E), get 0x6F1E1C4D; RAM u16 **0x601F349E** | The stock 4-step level |
| Class store / get | set 0x6F1E1C7A (setting 6290), get 0x6F1E1C71; RAM u16 **0x601F34A0** | 256 / 512. Class 256 sets level 100 at 0x6F1E08ED-0x6F1E08F5 (I: no pack, i.e. external power) |
| GUI mark | 0x6F37CFD2: returns **255** unless class has bit 0x200; then the level if it is 100 / 75 / 50 / 1, else 255. Stored in u8 **0x60244873** at 0x6F3DB3AB, 0x6F3DED61, 0x6F3DEECC | This is `g_current_batt_mark`. The icon is drawn from it by the GUI. Icon position on screen: **not found, U** |

Raw scale: raw is the 10-bit value (V: the stock code uses `raw >> 2` against 8-bit thresholds). Millivolts per count: **U**.
fovea's E-PL3 figure (9,770 uV per count, 2 cells) is only a prior (I). The 8-bit threshold bytes 0x88..0xAB suggest a
full-charge band at the high end (I).

## 4. Design

Two stages, two builds. Stage A is a diagnostic so the owner can measure; stage B shows the percentage.

### 4.1 Capture (both stages): one 6-byte patch in the kernel range

| Item | Value |
|---|---|
| Site | 0x6F1E0FA5, block-0 offset 0x4FB85 |
| Stock bytes (assert) | `82 15 a5 01 c9 0a` = `mov d0,d2; extbu d1; cmp 1,d1; bne 0x6F1E0FB3` |
| New bytes | `dc <rel32> cb` = `jmp BATT_CAP` (5 B, rel32 is relative to the jmp's own address) + `nop` |
| Return points | not taken: 0x6F1E0FAB (the `call 0x6F1E09B9`); taken: 0x6F1E0FB3 |
| Nobody else jumps into 0x6F1E0FA6-0x6F1E0FAA | V: no branch target found |

`BATT_CAP` (new code, about 40 B, in the free run, see 4.4). It may use only d0, d1, d2: the stock function saves d2 itself
(`call ...,[d2],8`) and reloads d0 after its own call, and d3/a2/a3 belong to the caller.

```
BATT_CAP:  mov  d0,d2                 ; replay (raw u16, already exthu'd by both callers)
           movhu d0,(BATT_RAW)        ; 0xAF339E10, uncached alias
           extbu d1                   ; replay
           movbu d1,(BATT_MODE)       ; 0xAF339E12
           movbu (BATT_SEQ),d0 ; inc d0 ; movbu d0,(BATT_SEQ)   ; 0xAF339E13, "new sample" counter
           cmp   1,d1                 ; replay (flags must be the last thing set)
           bne   .t
           jmp   0x6F1E0FAB
.t:        jmp   0x6F1E0FB3
```

Why this site: one patch covers both callers; no stock call is added; no semaphore; the stock logic sees its own first
instructions replayed. Rules it must keep (the v25 stubs' rules, code-space-hooks.md): no call out, no blocking, no
write outside its own three state bytes, so the OK-held updater still works if the stub is wrong.
Kernel range is copied from flash at every reset, **also on the update path** (V, stage-0 verification), so the stub
exists there too and must be harmless. Initial image values: BATT_RAW 0xFFFF, BATT_SEQ 0.

### 4.2 Stage A: diagnostic (`e-p1-v26-batt-diag`)

Draw, in the stage-0 plane, one line, scale 2, left edge as stage 0:
`RRRR M S LL C` = raw hex or decimal (u16), mode (0/1), sample counter, stock level (u16 0x601F349E, low byte read), class (u16 0x601F34A0
as 1 or 2). Digits only (the font has 0-9, A-Z, space, `%+-./:`). Redraw only when SEQ, level or class changes.
Purpose: the owner logs raw at full / 75 / 50 / 25 / warning / shutdown, with and without live-view / AF / flash, in the cold.
No percentage is claimed. This is the safe first flash.

### 4.3 Stage B: percentage (`e-p1-v26-batt`)

C function `batt_pct(raw)` and a small filter, called from `s0_tick`:

1. Unavailable (`--%`): SEQ never changed since power-on, raw 0 or 0xFFFF, class (u16 0x601F34A0) is not 512, or GUI mark 0x6F37CFD2 would return 255 (equivalently: level not in {100,75,50,1}).
2. Filter: median of the last 5 samples (5 x about the stock check period; period **U**).
3. Curve: piecewise-linear table of about 6 points in `.rodata`, raw to percent. **Values are U until the stage-A log exists**: do not ship placeholder numbers. Clamp to 1..100.
4. Monotone within a power-on: displayed = min(previous displayed, model). A battery swap means a power cycle, which clears the state (the kernel range is restored from flash at reset, V).
5. Never show 0 or a number above the stock level's band: if stock level is 1 (stock warning band, blinking icon), show at most 5% (I, so the number never contradicts the warning). Decide the exact cap before build (section 7).
6. Text `NN%` (or `--%`), white, scale 2, drawn at the position chosen in section 7. Redraw only when the shown number changes or the plane was lost (stage-0 `owned` logic).
7. No writes to any stock state. The warning logic, the level (0x601F349E), the class and the GUI mark are only read.

### 4.4 Placement and sizes

| Item | Where | Size budget |
|---|---|---|
| `BATT_CAP` stub, `.text` | free run 0x6F334200-0x6F339E00 (24,064 B; stage 0 uses 0x6F334200-0x6F33454B), after stage 0's code | 48 B |
| Stage A C (format line, 6 draw calls) | same run | about 0.5 KB |
| Stage B C (filter, curve, text) | same run | about 0.8 KB, plus about 40 B table |
| State bytes | 0xAF339E10 raw u16, 0xAF339E12 mode, 0xAF339E13 seq, 0xAF339E20-0xAF339E5F filter and shown value (stage 0 uses 0xAF339E00-01; limit 0xAF33A000) | 80 B |
| Hook | 0x6F1E0FA5, 6 B | - |

Whole build (stage 0 + this): well inside the free run. Check the stage-0 asserts (`.bss` empty, `.data` at 0xAF..) still hold.

## 5. Build spec and builder

| Item | Value |
|---|---|
| New specs | `builds/e-p1-v26-batt-diag.json`, then `builds/e-p1-v26-batt.json`. New files only; never edit a pinned spec |
| Starts from | `builds/e-p1-v26-s0.json` (195 ops, pinned sha256 ed100c41...7601f): its C framework (`research_notes/E-P1 2.6 stage 0/`: `build_s0.py`, `src/s0.c`, `fw.S`, `s0.ld`, `tools/elf_ops.py`). Copy to a new `research_notes/E-P1 battery/` (`build_batt.py`, `src/batt.c`, `src/batt_cap.S`, `src/batt.ld`); do not edit the stage-0 files |
| New ops vs s0 | 1 hook op at 0x6F1E0FA5 (6 B, `expect` the stock bytes), `.text` grows, `.data` grows. Stage-0 canary and "2.6" demo text: drop the demo text (it would collide), keep the canary |
| FIRMWARE digit | as stage 0 (BODY 2.6). **Decide before build** if the diag build shows a distinct digit |
| Dependencies | #49 SA-12 / #86 PL-04 (shared overlay allocator) is the clean home for the text; v1 does not need it (own rectangle, section 7). Peaking (v25 body) yields to the C owner: see 4.5 |
| Not combined | with screen aids (#43/#40, `e-p1-sa-*`) or others: a later spec, only after each is tested alone (README rule) |

### 4.5 Plane ownership (inherited from stage 0)

While `s0_tick` returns 1 the peaking body is skipped. In MF with PEAKING on, stage 0 yields, so **no battery text in MF with
peaking** unless the peaking loop moves into C (stage-0 milestone M6) or a compositor exists (#49). Face detection on: no plane. HDMI/EVF: refused.
Decide in section 7 whether v1 accepts this.

## 6. Settings and menu

None in v1 (FR2: no new persistent setting). The text shows whenever live view owns the plane. A toggle is #50 (SA-13) /
#49 (SA-12): the screen-aids notes say only settings 30, 399 (used by `e-p1-sa-*`) and 264 (PEAKING) are free rows, so a
per-overlay row is not available; the planned route is one SCREEN AIDS row with presets. Out of scope here.

## 7. Decide before build (owner)

| # | Decision | Default if no answer |
|---|---|---|
| 1 | Position of the text in the 320x240 plane. Stock icon position is **not found**. Stage 0's left-edge box is at x 8, y 108 | top right, x 272, y 4 (outside AF frame); check against the stock OSD z-order on the camera |
| 2 | Accept no text in MF with peaking on in v1? | yes, document it |
| 3 | Cap when the stock level is 1 (warning band) | show at most 5% |
| 4 | Always on, or tied to a toggle (#50)? | always on in v1 |
| 5 | Show `--%` or hide when unavailable? | show `--%` (the issue says "show unavailable") |
| 6 | Label the number as an estimate (e.g. `~87%`)? | no; the font has `-` and `%` only, no `~` |

## 8. Camera test plan

First flash is the unmodified stock file, as always (README). Full battery, formatted card, DCOLYMP holds one file.

**Stage A (`e-p1-v26-batt-diag`)**

| # | Do | Pass / record |
|---|---|---|
| A1 | Flash; MENU > Setup > FIRMWARE | BODY 2.6; start-up time as v25 |
| A2 | P mode, live view, face detection off | One line of numbers, sharp, scene visible; SEQ increments over a minute. Write down the period between SEQ steps (U: cadence) |
| A3 | Fully charged pack, then use the camera normally | Log raw, mode, level, class at about every 10% of use. Photo, no photo, live view on and off. Note when stock level drops 100 -> 75 -> 50 -> 1 and when the stock icon starts blinking, and the raw at shutdown |
| A4 | Same with flash fired, AF driven, cold (fridge 10 min, if the owner agrees) | Does raw sag under load? Does it recover? Is mode 0 or 1 the load case (U) |
| A5 | Class: with the AC adapter, if the owner has one (U) | Class and raw with external power |
| A6 | Fail-safe checks | No hang, no change to photos (`tools/photo_check.py` on the card, 0 errors), warnings and shutdown as stock |

**Stage B (`e-p1-v26-batt`)**: fit the curve from A3 and A4 first.

| # | Do | Pass / record |
|---|---|---|
| B1 | Power on with a full pack | `--%` for the first 5 samples, then a number 90-100, never above 100 |
| B2 | Run the pack down, note the number at each stock level change | Number never rises within a power-on; stays within a band of each stock level (100, 75, 50, 1) that the owner accepts (AT1) |
| B3 | Power-cycle at mid charge | Number starts from `--%`, then near the same value as before (+/- 5) |
| B4 | Fire flash, burst, AF in a dim room | No jump of more than 10 points |
| B5 | Pull the card, remove nothing else: low pack | The stock warning icon and shutdown happen as on v25, no later, no earlier |
| B6 | AC adapter or no pack, if available (U) | `--%` |

**Regression (both stages)**: P/A/S/M and ART 1-6 each take a photo; MENU, playback, Live Control, magnify x7/x10, movie
button: no text over menus, no hang, no text in the JPEG; burst with a stock look works; peaking in MF as v25 (no text
there); RAW+JPEG files pass `tools/photo_check.py` (`0 errors`); settings kept across power-off; OK held at power-on with
the card: the updater still runs (do this once with the stub in place, because the stub is in the kernel range).

## 9. Unit and simulation tests (host)

- `build_batt.py` tests (pytest, `uv run --no-project --with pytest`): the hook op asserts the stock 6 bytes and the return
  points; the stub bytes disassemble to the listing in 4.1; the new ranges are 0xFF in stock and in `e-p1-v26-s0` and not
  referenced (use the stage-0 reference scan); no overlap with s0, fl08, ar1, sa ranges (the stage-0 list of ranges); `tools/make.py apply` + `verify` pass.
- Simulator (`mn10300-elf-run`, as stage 0 `test/run.sh`): the real stub at its address with a fake of the stock entry, entered
  with d0/d1 = (raw, 0), (raw, 1), edge values 0, 0x3FF, 0xFFFF: RAM bytes written, d2 = raw, taken and not-taken exits,
  d3/a2/a3 untouched, SEQ wraps 255 -> 0. C model of `batt_pct` against the table: unavailable cases, clamp, monotone, median of 5,
  stock level 1 cap, curve end points and every segment boundary.
- Mutation: text mutator on `batt.c` and `batt_cap.S` against the simulator tests (as stage 0 did, no C mutation tool is wired);
  mutmut on `build_batt.py` and any new Python (as `tools/elf_ops.py`). Every survivor triaged: missing test (write it) or
  equivalent (say why). Expect equivalent survivors only in comments and in an upper bound that nothing reaches.
- CRAP (threshold 30): report per function from branch coverage and radon. `s0_tick` is about 18 already: the battery draw must go in its own function, not into `s0_tick`.

## 10. Risks and recovery

| Risk | Effect | Label | Recovery |
|---|---|---|---|
| Stub in the kernel range is wrong | Battery check misbehaves, or crash at power-on, also on the update path | I, low (6 B, replayed stock bytes, no call) | Hold OK at power-on with the stock BIN on the card; if the camera does not start, battery pull, then the same |
| The stub's writes hit memory in use | Wrong digit or crash | I, low (static scan clean; stage 0 canary proves writes in this run) | as above |
| Raw or the curve is wrong | Number misleading | U | Stage A before stage B |
| Plane outside MF z-ordered over the stock OSD | Text over icons | U | choose the position on the camera, section 7.1 |
| Face task starts while the plane is shown | Missing face frame or colours | known, stage-0 risk 5 | accept |
| The percentage contradicts the stock warning | User confusion | I | cap (section 7.3) |
| Level / class settings 4978 and 6290 persist (setter 0x6F1C044E) | Stock shows a stale mark until the first check after power-on | U | not our code; our value is `--%` until a sample |

Going back: flash `e-p1-v25` or the stock BIN the same way. Set Picture Mode to a stock entry first if film looks are on.

## 11. Not found / not done (static research limits)

- Screen position of the stock battery icon: not found (U).
- Which threshold row applies to a BLS-1 pack, and the period of the stock check: not traced (U).
- Meaning of mode 0 vs 1 (U) and of class 256 (I: external power).
- Millivolts per count and the discharge curve: need the stage-A log.
- Whether the plane is visible and ordered correctly outside MF: stage-0 camera check, still open.

## As built: stage A (2026-12-10)

`e-p1-v26-batt-diag` was built on the camera-passed overlay compositor (`e-p1-v26-ov`, #49) through the shared C layer (#84), not on
`e-p1-v26-s0` as sections 4.2, 4.4 and 5 planned (no `research_notes/E-P1 battery/` copy of the stage-0 builder). What differs from the plan:

| Item | Plan | As built |
|---|---|---|
| Base | `e-p1-v26-s0` (195 ops) | `sdk/specs/battdiag.toml` = `ov.toml` (v25 + merge of `e-p1-v26-sa-both2`, same live-view hook) with `OV_DEFAULT = OV_LABEL\|OV_BATT` (PROBE outlines off, "2.6" kept) and `OV_WITH_BATT`; 236 ops (ov's 235 + the hook) |
| Hook | 0x6F1E0FA5, `expect 82 15 a5 01 c9 0a`, `dc rel32 cb` | as planned, V by disassembly: `sdk/layout.toml` region `battcap` (kind hook, 6 B), section `.battcap` in `sdk/features/batt/batt_cap.S`; exits are `[[sym]]` rows `BATT_CHK_EQ1` 0x6F1E0FAB and `BATT_CHK_NE1` 0x6F1E0FB3 of `sdk/fw_api.toml` |
| Stub | listing of 4.1 | the same 11 instructions (`batt_cap`, in the shared `.text`); also V: d0 is dead at both exits (0x6F1E09B9 starts `mov 11,d0`, 0x6F1E1CB0 `movhu (0x601F34A8),d0`), d1 must stay `extbu` (0x6F1E0FD8 returns it), flags are dead at both exits |
| State bytes | 0xAF339E10-13 fixed | linker-placed in `data_a` (README note "fixed bytes become linker symbols"): `batt_seq` 0xAF339E1C, `batt_mode` 0xAF339E1D, `batt_raw` 0xAF339E1E-1F (u16, image value 0xFFFF); widget state `line` 0xAF339E06-17, `drawn` 0xAF339E18-1B. `.data` 32 B of the window's 95 |
| Line | `RRRR M S LL C`, scale 2, left edge | `RRRRR M SSS LLL C`, 17 characters, fixed fields (raw u16 decimal in 5, mode in 1 with `-` over 9, counter in 3, level u8 in 3, class `1` = 256, `2` = 512, `-` other), scale 2, in the compositor's BATT rect top right. 17 x 12 px = 204 px does not fit ov's 56 px BATT rect, so with `OV_WITH_BATT` the rect is x 108, y 8, w 204, h 14 (`ov.h`) |
| Redraw | when SEQ, level or class change | widgets path: `ov_show_widgets` also redraws when `batt_stale()` (key = seq, level byte, class u16); marks path (ZEBRA / PEAKING in MF): `ov_post` restamps every pass as for the label |
| ov changes | none | only under `#ifdef OV_WITH_BATT` (`OV_BUILT` gains BATT, `ov_draw` calls `batt_draw`, the stale test); without it `ov.c` compiles to the same bytes: `e-p1-v26-ov` and `e-p1-v26-sdk0` rebuild to their pinned sha256 |
| Stack | | one frame deeper than ov: `ov_draw` 56 + `batt_draw` 32 + `sdk_text` 44 B (U: live-view task headroom; the canary build reported no trouble at ov's depth) |

Tests: `sdk/test/t_batt.c` + `t_battrun.S` (simulator suite `batt`: the real hook site and stub against a copy of the stock entry bytes;
the line, rect, redraw rule and stamp), host suite `h_batt`, `sdk/test/test_batt.py` (hook op, stub listing, state placement, no other build
or README row on the hook site), `test_repro.py` pins the build. Camera test plan: `docs/releases/e-p1-v2.7-batt-diag-test.md`.

## As built: stage B in the 2.7 alpha (2026-12-23)

The owner asked for the percentage after two photos of the stage-A line, about 20 minutes apart with live view on: `740 1 53 100 2`
then `716 1 61 100 2` (24 counts, 8 samples: one stock sample about every 2.5 minutes; level 100, class 2 = battery). "The rest you can
make a guestimate." No discharge log exists, so section 4.3 is built as an estimate and differs from it where noted:

* **Curve:** a straight line, `bpct_of(raw)` = 100 from `BATT_FULL` 745 up, 1 at `BATT_LOW` 552 and below (138 x 4, the lowest
  threshold byte of the flash table 0x6F2F3F6C, where stock drops to level 1), linear between. The two photos read 97 % and 85 %,
  about two hours of live view a charge. The 6-point table of 4.3 waits for a log (photos when the stock icon changes level).
* **Filter:** the first sample shows at once (no `--%`: nothing is shown until there is a number); the second waits; from the third
  on, the median of the last three (4.3 said five: with one sample every 2.5 minutes five would lag 10 minutes).
* **Monotone, cap, class:** as 4.3. At most 5 % while the stock level is 1; nothing unless class is 512.
* **Text:** `NN%` in the camera's 12 x 12 live-view font 9 (owner's choice over the 5 x 7 font, the 12 x 20 font 7 and font 10),
  digits 8 apart, right-aligned by spaces in the rect {256, 6, 36, 12}, level with the stock battery icon (overlays9: {277, 8, ...}, under the icon at power-on; overlays10: {256, 8, 35, 12}, low); no font has '%', so `rt/osd.c` adds one (10 x 12, two dots
  and a 2-pixel slash, the strokes of the font) for any font that lacks it.
* **In place of the stock icon** (owner, 2026-12-23, overlays12): the GUI battery mark 0x6F37CFD2 (section 3) is read only by the
  GUI status routine, which stores it in 0x60244873 and redraws on a change; stock answers 255 = no icon on mains power and for a
  full pack once `(0x6023F378)`, the power-on display flag, is 0. A 7-byte hook at its entry (`call 0x6F351CD4,[],4`, region
  `battmark`, `sdk/features/batt/mark.S`) answers 255 while the BATTERY % row (info 7040, through the stock info getter) is ON
  and the stock level is not 1, in every screen; otherwise it replays stock. overlays13 also required live view (0x601F79AD), and
  the camera still showed the icon at power-on: the GUI builds its status line before live view sets the flag (I). With the row ON
  there is no stock icon in playback and the menus at levels 75 and 50 either. The GUI asks on its own events only (at
  power-on once, then not for about 30 s), so the answer cannot wait for our first drawing: overlays12 did, and the camera showed
  the stock icon over the number for 30 s. In the warning band (level 1) the compositor
  hides the number and the stock blinking icon shows: the warning is untouched. The number moves into the icon's place, rect
  {280, 6, 36, 12}. Stack: ink spacing made `osd_text`'s frame 200 B (was 132) on the live-view task (about 390 of 2,368 B used
  before, #17).
* **Row:** BATTERY % (item 7040, saved slot 4928), last in Custom Menu D (DISP / sound / PC) after FILM NAME, OFF until set. The
  compositor shows it when the row is ON and there is a number; the picture-only INFO style and Live Control hide it as the other
  widgets (#51). With peaking on, the marks body leaves out x 256..291, y 6..17 (the whole box) (a second row table, `ov_holes.row_b`).
* **Sources:** `sdk/features/batt/pct.c`, `pct.h` and the stage-A capture stub `batt_cap.S` in `sdk/specs/overlays.toml` (no
  `batt.c`: the stub's cells are defined in `pct.c`); built by `research_notes/E-P1 overlay toggles/build_rows.py` as
  `e-p1-v27-overlays9` (spec `docs/specs/issue-50-overlay-toggles.md`).

## Builds: reproduce and rebuild

Checked 2026-12-10 on the Mac mini: the `make.py` and builder commands below were run and gave the sha256 in the table. The firmware file stays
on that machine in `build/<name>/` (git-ignored, never published); the build spec is all that is needed to make one again.

| Build | Build spec | sha256 of `DCOLYMP/E0689999.BIN` | Pinned | State |
|---|---|---|---|---|
| `e-p1-v27-overlays14` (2.7 alpha 6) | `builds/e-p1-v27-overlays14.json` | `f46cb6905cc728e86d21c67668fb7345570eca0afe70fb5ec4d4f033ca02d220` | yes | built, not yet on the card; no live-view condition in the hook; plan `docs/releases/e-p1-v2.7-overlays14-test.md` |
| `e-p1-v27-overlays13` (2.7 alpha 5) | `builds/e-p1-v27-overlays13.json` | `caad61c037d2193c85e0cb8c8e4710b14cdb7fe4846e45284ef0afdbac078fde` | yes | camera 2026-12-23: the icon still showed at power-on; superseded by overlays14; the hook answers from the BATTERY % row; plan `docs/releases/e-p1-v2.7-overlays13-test.md` |
| `e-p1-v27-overlays12` (2.7 alpha 4) | `builds/e-p1-v27-overlays12.json` | `f6296f27373ae9764a1c77fb0f91b32204743c027ce5b7ea3930384097442dad` | yes | camera 2026-12-23: the stock icon over the number for the first 30 s after power-on; superseded by overlays13; replaces the stock icon; plan `docs/releases/e-p1-v2.7-overlays12-test.md` |
| `e-p1-v27-overlays11` (2.7 alpha 3) | `builds/e-p1-v27-overlays11.json` | `5807c8d66020f19b9fd7ad789b4dfdf39499d018cccedeae958b9ff272fbe57f` | yes | superseded by overlays12 before a camera report; the number at x 256..291, y 6..17, level with the stock icon; plan `docs/releases/e-p1-v2.7-overlays11-test.md` |
| `e-p1-v27-overlays10` (2.7 alpha 2) | `builds/e-p1-v27-overlays10.json` | `60444195d7fd64283e613ebfeceedf9cccda8c4df49e9d640317f4dd6120cb47` | yes | camera 2026-12-23: beside the stock icon, but 2 to 3 rows low; superseded by overlays11; the number at x 256..290, left of the stock battery icon; plan `docs/releases/e-p1-v2.7-overlays10-test.md` |
| `e-p1-v27-overlays9` (2.7 alpha, stage B) | `builds/e-p1-v27-overlays9.json` | `1cc719f92573624a953723fa2d539d73607b697f2b02b447e590c016826e29af` | yes | camera 2026-12-23: works; at power-on the stock battery icon (about x 295..318, y 2..20) covered the number; superseded by overlays10 (sources in commit 1c804c2); plan `docs/releases/e-p1-v2.7-overlays9-test.md`; firmware and spec as in `docs/specs/issue-50-overlay-toggles.md` "Builds" |
| `e-p1-v26-batt-diag` | `builds/e-p1-v26-batt-diag.json` (236 ops) | `809e3987b74030cd076369e339747f9e4070bd532456ca19d8e1ce6b8ce27653` | yes | on the camera 2026-12-23: the owner's two photos above (stage A done); plan `docs/releases/e-p1-v2.7-batt-diag-test.md` |

### 1. Firmware from the build spec

Python 3.9+, macOS or Linux; no compiler.

```sh
python3 -I tools/fetch.py e-p1            # the stock file OLY_E_068_1402_0000_0000.BIN into firmware/, sha256 checked
python3 -I tools/make.py builds/e-p1-v26-batt-diag.json
```

`tools/make.py` checks the stock file's sha256 and every `expect` byte (the hook's `82 15 a5 01 c9 0a` among them), writes
`build/e-p1-v26-batt-diag/card/DCOLYMP/E0689999.BIN` and prints its sha256, which must equal the table. For a pinned spec it refuses to write anything else.

### 2. The build spec from its sources

Needs the C toolchain in `build/toolchain` (git-ignored; see `docs/specs/issue-49-overlay-compositor.md` "Builds" for how to build it);
`sdk/VERSIONS` pins the versions, the flags and the `fw_api.toml` hash.

```sh
python3 -I sdk/build.py sdk/specs/battdiag.toml <ABSOLUTE scratch dir>                      # build and prove; writes only in the scratch dir
python3 -I sdk/build.py sdk/specs/battdiag.toml <ABSOLUTE scratch dir> --write-spec --pin   # the same, and writes builds/e-p1-v26-batt-diag.json
```

Sources: the recipe `sdk/specs/battdiag.toml` (`sdk/features/batt/`, `sdk/features/ov/` with `OV_WITH_BATT`, the shared `sdk/hook`, `sdk/rt`, canary)
over the base `builds/e-p1-v25.json`, merged with `builds/e-p1-v26-sa-both2.json`. The builder checks the toolchain, flags and stock table
against `sdk/VERSIONS`, that every new byte is in a declared region over 0xFF in stock (hooks: the whole region), the hook sites' stock bytes,
the merge has no conflict, and that `make.apply` + `make.verify` accept the result; it prints the sha256, which must equal the table.
`sdk/test/test_repro.py` rebuilds it and compares with the pinned spec.
