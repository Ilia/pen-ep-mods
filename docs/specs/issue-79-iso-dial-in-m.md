# Spec: issue #79 (EX-04), ISO on a dial in M: `e-p1-v26-isom`

Issue: https://github.com/Ilia/pen-ep-mods/issues/79 (EX-04, feasibility, implementation conditional on evidence). Date 2026-12-08. Static research, nothing built, nothing flashed.
Related: #35 (dial assignments, `issue-35-dial-assignments.md`), #34 (button + dial combos, `issue-34-button-dial-combos.md`), #117 (lens ring, `issue-117-lens-ring-aperture.md`), #46 / #47 (probe `u16 0x601E754E`), #67-#70 (manual lens).
Labels: **V** read from the bytes (address given), **I** inferred, **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`, unpacked block 0 (`build/OLY_E_068_1402_0000_0000/b0.bin`).

## 0. Verdict

**Feasible, effort S, as one 5-byte patch plus a 37-byte stub. There is no free dial in M** (both dials are used: shutter and aperture; #35 section 0). The cheapest way to give ISO a dial is to **borrow the aperture dial when the stock firmware has nothing to put on it**: in M, with no electronic lens, the lookup `0x6F3B9042` returns ISO (item 9) instead of aperture (item 4). With an electronic lens the stub does nothing, so aperture control is "restored" with no code and no stored setting (AT1). The camera then runs its own dial engine for ISO. The one thing the bytes cannot show: that the stock dial engine steps item 9 correctly (same as #35 step 1.3) and that `0x601E754E` is 0 with an adapted lens (#47 P4 measures it).

Options compared (cheapest first):

| # | Option | Cost | Verdict |
|---|---|---|---|
| A | **Tail stub at 0x6F3B908D, trigger = no electronic lens (this spec, v1)** | 5 B patch + 37 B, no setting, no menu, no hook on key paths | **Chosen.** Stock behaviour with any electronic lens |
| B | Same stub, trigger = Fn held (bit 0 of 0x601E5CE0) | same site, 42 B; works with electronic lenses too; Fn tap action must be OFF or ignored (#34 D4) | Build constant `TRIG_FN` (section 3.3). Needs probe of the held byte (I) |
| C | #35 data rows for M: (shutter, ISO) / (ISO, shutter) | no code, about 300 B data at 0x6F4C7000 | Works, but the user swaps in the menu and a stored row stays after an electronic lens is mounted (fails AT1 "restored"). Alternative route only |
| D | Fn value that writes settings 113 / 114 (swap dial 2 to ISO and back) | needs #28 (L) and a new Fn value, writes stored settings (FR2: "do not introduce a new persistent setting") | Rejected: more code, persistent, no better than A + B |
| E | Lens ring (#117) as an ISO control in M | effort L, ring signal unproven in S-AF (#117 probe), electronic lens only | Rejected for v1. #117 says the ring posts the dial events 0x40 / 0x41, so it already follows whatever dial 1 / 2 is set to |
| F | #34 combo (Fn + dial, three hooks) | M | Rejected: option B reaches the same result at the shared lookup with one site |

## 1. Goal and acceptance (from the issue)

Allow the otherwise free dial in M to adjust ISO when no native exposure control needs it, without overriding electronic lens aperture or shutter. Stock behaviour with the feature off / unavailable (FR2). Validate state before changing it (FR3). Use stock setters, keep AE / AF, ISO and shutter limits, drive states and the film burst guard.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | M, no-contact lens: ISO both directions, shutter unchanged; electronic lens: aperture restored; Auto ISO transitions safe | camera steps 2.3-2.8 |
| AT2 | Invalid / unavailable inputs, incompatible contexts: no partial state, hang, unrelated setting change; baseline when disabled | steps 2.9-2.12, rollback 2.14 |
| AT3 | Regression, `docs/camera-checklist.md` rows 1-13, P/A/S/M, ART, menu, playback, capture, power cycle, file decoding | step 2.13 |
| AT4 | Evidence | sha256 stock and build, probe values, photos in `research_notes/E-P1 iso in M/README.md` and the `bodies/e-p1/NOTES.md` test log |

Non-goals: movie, other modes (P / A / S unchanged), a menu row, a new setting, changing #35's tables, ring control.

## 2. How stock works (facts to reuse, do not re-derive)

### 2.1 Dial path (V, disassembled 2026-12-08; #34 / #35 / #117 agree)

| Fact | Address | Label |
|---|---|---|
| `0x6F3BE890(event)`: `cur = 0x6F37A216()` (current item, 2000 = none); `mode = get(35)`; `fn = 0x6F3B9042(mode, event)` (call at 0x6F3BE8B4); `a3 = 0x6F37B0AF(fn)` (disabled flag, 0 = usable). If `cur == 2000` or `cur != fn` and `0x6F37E058(cur) == 0`: go to the select path 0x6F3BE8F8. Else step `cur` with `0x6F37AA6B(event)` | 0x6F3BE890-0x6F3BE97B | V |
| Select path: `fn == 2000` or `a3 != 0` -> drain the event (`0x6F35446B`) and return 0; else `0x6F3BFF65() == 0` -> select `fn` with `0x6F3B8DA0`, step it with `0x6F37AA6B`, redraw (0x6F34ABFA post 0x02000060 ...). **So whichever id `0x6F3B9042` returns is what the dial selects and steps**, whatever was selected before | 0x6F3BE8F8-0x6F3BE97B | V |
| `0x6F3B9042(d0 = mode, d1 = event)`: `d2 = 4`; mode 58 -> exit; events 0x40 / 0x42 -> 0x6F3B9092 (list 0x6F4B15C4), 0x41 / 0x43 -> 0x6F3B90A1 (list 0x6F4B15E4), else 2000; non-2000 id -> `d2 = get(setting)`. **Common tail 0x6F3B908D: `88 1c df 80 08` = `mov d2,d0; exthu d0; ret [d2],8`** (5 B). All three callers (0x6F3BE8B4, 0x6F3BE996, 0x6F3C6581) end there; only d2 is saved by the frame | 0x6F3B9042-0x6F3B90B0 | V |
| M (mode code 6): dial settings 113 (events 0x40 / 0x42) = default 5 (shutter), 114 (0x41 / 0x43) = default 4 (aperture) | 0x6F4B15C4 / 15E4, 0x6F37DFF9 (`cmp 6` -> 113 / 114) | V |
| ISO item: descriptor id 9 at 0x6F464868 (36 B: `09 00 10 00 .. 724b3d6f 924b3d6f .. 1446466f 0401 01c0`), word +28 = 0x0104, the same word as ids 2, 12, 24 (Live Control items). The dial engine `0x6F37A341` switches on the low byte of `0x6F37AF89(item)` through 0x6F4645F0; types 3 and 4 share the case 0x6F37A3EF | 0x6F464868, 0x6F37A341-0x6F37A3D3 | V (bytes), I (that +28 low byte is that type, #35) |
| `0x6F37B0AF(item)` = per-item, per-mode "disabled" rule (descriptor flag words tested in 0x6F37A982: bits 1, 2, 4, 8, 16, state reads of settings 34 / 37 / 65). Whether it returns 0 for ISO (9) in M, and what it returns for aperture (4) with no lens | 0x6F37B0AF, 0x6F37A982 | V code, **U** result |
| Lens present: `u16 0x601E754E != 0` (39 literal references in block 0; slot-0 presence word, reader 0x6F1CDCED; #46 / #47 / #67 / #69 / #70 use it). Value 0 with a no-contact lens is expected by #47 P4 | 0x601E754E | V (address), I (value with an adapter), **U** |
| Held-key state byte 0x601E5CE0, Fn = bit 0 (#34 2.3) | 0x601E5CE0 | V (layout), I (meaning), **U** |
| What stock does with the aperture dial and no lens (inert? disabled? shows F0.0?) | | **U** (stage 0, step 1.2) |

### 2.2 Free space (checked 2026-12-08 after `git pull`, against every `docs/specs/*.md`, the README table and all `builds/*.json` ops)

| Range | State | Label |
|---|---|---|
| **0x6F3322C0-0x6F3322FF** (64 B, block-0 0x1A0EA0) | 0xFF in stock (V, read); no `builds/*.json` op touches it (V, scanned); right after #77's 0x6F332240-0x6F3322BF, before the unclaimed rest of #35's fallback | V |
| 0x6F3B908D-0x6F3B9091 (5 B, block-0 0x227C6D) | stock `88 1c df 80 08`; no `builds/*.json` op overlaps 0x6F3B9042-0x6F3B90AF (V, scanned); no spec writes it (#34 D10 and #35 D3 only name it) | V |
| RAM | none needed | V |

## 3. Design

### 3.1 Stub (assembled with `build/toolchain/bin/mn10300-elf-as`, 37 B)

```
iso_swap:                    # entered by jmp from 0x6F3B908D; d2 = fn id; frame of 0x6F3B9042 (ret [d2],8)
    mov d2,d0
    exthu d0
    cmp 4,d0                 # only the aperture dial
    bne out
    mov 35,d0                # mode
    call 0x6F34CA1E,[d2,d3],12   # same call as 0x6F3B90B3 / 0x6F3BE8AA
    exthu d0
    cmp 6,d0                 # M
    bne out
    movhu (0x601E754E),d0    # lens-present word
    cmp 0,d0
    bne out                  # electronic lens: stock
    mov 9,d2                 # ISO
out:
    mov d2,d0
    exthu d0
    ret [d2],8               # the displaced stock tail
```
Registers: d0, d1, a0, a1 scratch; d2 is saved and restored by the frame; d3, a2, a3 are not touched (stock tail does not touch them either). The stub returns the stock value in every case except (M, no lens, fn == 4).

### 3.2 Behaviour table

| Mode | Lens | dial fn from setting | returned | Result |
|---|---|---|---|---|
| M | none / no contacts | 4 (aperture, default dial 2) | **9 (ISO)** | dial 2 steps ISO |
| M | none / no contacts | 5 (default dial 1) | 5 | shutter, stock |
| M | electronic | 4 / 5 | 4 / 5 | stock |
| M | none, user set DIAL FUNCTION to something else | other | unchanged | stock |
| P, A, S, ART, iAUTO, SCN, movie, mode 58 | any | any | unchanged | stock |

With the other dial setting (DIAL FUNCTION M = (4, 5), dial 1 aperture) the swap follows the function, not the physical dial (V: the stub tests the id).

### 3.3 Build constants and optional trigger

| Constant | Values | Default |
|---|---|---|
| `TRIG` | `LENS` (this section), `FN` (Fn held: replace the lens test by `movbu (0x601E5CE0),d0; btst 1,d0; beq out`, accept fn 4 or 5, 42 B), `ALWAYS` (probe: M always swaps fn 4; not for release) | `LENS` |

`FN` makes ISO available with an electronic lens too (any dial turned while Fn is held in M steps ISO). The Fn tap action still fires on release (stock FUNCTION value or #28 `fn_dispatch`): use FUNCTION = OFF or add #34's `cmb_used` test (decide D4). `FN` needs the byte to be the debounced held level (I; #34 probe P3).

## 4. Patch sites (new spec `builds/e-p1-v26-isom.json`; base = ops of `builds/e-p1-v26-ar6x.json` (camera-passed), never edit an existing spec)

| # | Address / block-0 offset | Stock -> new | Size |
|---|---|---|---|
| 1 | 0x6F3B908D / 0x227C6D | `expect 881cdf8008` -> `dc 33 92 f7 ff` (`jmp 0x6F3322C0`, rel32 = 0x6F3322C0 - 0x6F3B908D = 0xFFF79233, checked with `mn10300-elf-as`) | 5 B |
| 2 | 0x6F3322C0 / 0x1A0EA0 | 0xFF x 64 -> `iso_swap` (37 B, builder links it at this address, `call` target re-assembled) + 0xFF padding | 37 B of 64 |

Nothing else is written: no setting, element, text, Fn value, menu data, RAM byte or palette entry. The DIAL FUNCTION menu keeps showing "FNo." for dial 2; the on-screen item while turning is ISO (U, step 2.3).

## 5. Build, unit tests, mutation, CRAP

1. `research_notes/E-P1 iso in M/build_isom.py` (pattern of `E-P1 2.6 stage 0/build_s0.py`, `tools/elf_ops.py`): reads `builds/e-p1-v26-ar6x.json`, asserts `expect`, assembles `iso.S`, writes the two ops, asserts: claimed run 0xFF in stock and in every `builds/*.json`; the `jmp` target equals the stub address; the stub ends with the stock tail bytes `88 1c df 80 08`; size <= 64 B; `TRIG` in {LENS, FN, ALWAYS}.
2. `test/test_build_isom.py` (pytest): op list = ar6x ops + 2; byte-exact jmp; stub bytes; the three call sites of 0x6F3B9042 (0x6F3BE8B4, 0x6F3BE996, 0x6F3C6581) are unchanged (no patch there); nothing outside the claim.
3. Simulator test (`mn10300-elf-run`, stage 0 harness, fakes entered the stock way, `get` clobbering d0, d1, a0, a1): `iso_swap` against a C model over mode 0..255 x fn {4, 5, 9, 123, 2000, 0xFFFF04} x lens word {0, 1, 0x100} (and Fn byte {0, 1, 0xFE} for `FN`). Checks: result d0 equals the model; d2 (restored), d3, a2, a3, sp preserved; `get` called exactly once with 35 and only when fn == 4; returns by `ret [d2],8`. The upper 16 bits of d2 on entry do not leak (exthu).
4. Mutation: text mutator of stage 0 on `iso.S` (constants 4, 35, 6, 9, 0, branch senses); target: no survivor; each survivor a missing test or an equivalent mutant with the reason. `mutmut` on `build_isom.py` (target >= 90 %).
5. CRAP (threshold 30): the stub has complexity 4; Python functions < 10; branch coverage from the simulator sweep (say if not measured). Report per function.

## 6. Camera test checklist

Stage 0 needs no new build. Photograph every screen. Use the current pinned build and a stock-electronic lens plus a no-contact (adapted) lens.

| # | Do | Pass if / what to record |
|---|---|---|
| 1.1 | Menu > Custom B > DIAL FUNCTION > M | current row (default FNo. + SHUTTER); which physical control is dial 1 / dial 2 (turn each in M) |
| 1.2 | M, **no-contact lens**, live view: turn each control, both ways | record: does anything change with the aperture control? does the display show an item? (decides whether the swap is a pure gain) |
| 1.3 | M, electronic lens: turn each control | shutter and aperture step as stock |
| 1.4 | With #47's probe or #46's `dist_probe` (if built): `u16 0x601E754E` with the adapter and with no lens | 0 without an electronic lens (decides TRIG = LENS); otherwise use FN or T3 (D1) |
| 2.1 | Flash `e-p1-v26-isom` (stock file first; README flashing steps); FIRMWARE | BODY shows the build id; start-up as ar6x; hold OK at power-on with the card: updater runs |
| 2.2 | M, electronic lens: both controls, 20 turns each way | exactly as stock (shutter, aperture); step counts equal; EXIF FNumber = screen |
| 2.3 | M, no-contact lens: turn the aperture control one detent up | ISO becomes the active item on screen and steps one value (AUTO / 100 ... 6400); record the sequence |
| 2.4 | Same, 10 detents each way, then past both ends | no wrap or hang; clamps at the ends; shutter unchanged (value and EXIF) |
| 2.5 | Shoot after setting ISO 400 / 1600 | EXIF ISO = screen; exposure matches the metering at that ISO |
| 2.6 | Turn the shutter control after ISO; then ISO again | shutter steps as stock; ISO resumes; no stuck item |
| 2.7 | Mount an electronic lens (power off / on, or live swap) | aperture control steps aperture again with no menu action; ISO value kept |
| 2.8 | ISO AUTO <-> numeric via the dial and via Live Control | no wrong increment; Auto ISO limits (ISO-AUTO SET) respected |
| 2.9 | P, A, S, ART, iAUTO, SCN: turn both controls | as stock (not swapped) |
| 2.10 | Movie mode | as stock; no hang |
| 2.11 | Menu, playback, magnify, Live Control (OK), half-press, AF, burst while turning | as stock, no hang; ISO of each shot = value at release |
| 2.12 | Power off / on in M with ISO changed | ISO kept as stock does; dial still works |
| 2.13 | `docs/camera-checklist.md` rows 1-13; 10 JPEG + RAW; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | all pass, 0 errors |
| 2.14 | Rollback: flash the previous build | camera boots, dials as stock; nothing was stored by this build |

## 7. Regression list

Dial in P / A / S / M with electronic lens (both functions), program shift, exposure compensation, DIAL DIRECTION (setting 364) reversed and normal, DIAL FUNCTION menu changes, Live Control, ISO via the Fn / menu, Auto ISO, #35 rows when merged, #34 / #117 hooks when merged, ring (#117) events, arrows, movie, power cycle, OK-held updater.

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| ISO (9) is "disabled" in M by 0x6F37B0AF, or the engine does not step it | the dial does nothing in the swapped case (drained, `a3 != 0`); everything else stock | U (2.3) |
| `0x601E754E` is not 0 with an adapter | swap never happens | U (1.4); `TRIG = FN` |
| `0x601E754E` is 0 with an electronic lens at some moment (lens busy, lens change) | one dial turn goes to ISO | I; step 2.7 |
| Stub clobbers d3 / a2 / a3 or the frame | hang at the first dial turn in any mode | I; simulator test, jmp out is the common tail of all callers |
| Aperture reachable only through the menu / Live Control while the swap is on (no-contact lens) | none: with no lens aperture is not settable anyway | I |
| Combined with #35 M rows or #34 / #117 stubs | stacked changes at the same tail | D5 |

Rollback: power off, flash the previous file; hold OK at power-on with the file alone in `DCOLYMP`: the updater runs before segment B. The stub changes no stored setting, so there is nothing to restore.

## 9. Decide before build

| Id | Decision | Options |
|---|---|---|
| D1 | Trigger | `LENS` (default; needs 1.4 or the first flash to confirm), `FN` (Fn held, works with electronic lenses), or the stock predicate: `0x6F37B0AF(4) != 0` (aperture refused by stock; needs +10 B and a `call`; decide after 1.2) |
| D2 | Which dial | the one carrying aperture (fn 4), as written; or the physical dial 2 only (needs the event, d1, which the tail no longer holds: not recommended) |
| D3 | Modes | M only (as written); also add S or A (aperture / shutter dial inert?) after stage 0 |
| D4 | Fn tap in `FN` mode | require FUNCTION = OFF, or #34's `cmb_used` |
| D5 | Shared tail with #35 D3 and #34 D10 | one stub at 0x6F3B908D: this spec's stub is the reference; any other spec adds its test to it, never a second `jmp`. If #35 M rows are built too, the stub still only acts on fn == 4 |
| D6 | ISO list | stock item 9 list as is; #77 (Auto ISO) edits other value records (175 / 271), not item 9 |
| D7 | Free-space sub-range | 0x6F3322C0-0x6F3322FF (64 B); if #77 grows, take 0x6F332300-0x6F33233F (inside #35's fallback) |

## 10. Dependencies and effort

- Issue prerequisites CT-08 (#35) and ST-10: no build dependency; this spec reads #35's facts and shares the lookup tail.
- Base `ar6x`; stage 0 toolchain only for the simulator test. Effort **S** (one stub, one builder, one flash); the camera result (2.3) decides whether more is needed.
