# Spec: issue #116, exposure compensation in the ART live view: `e-p1-v26-evlv`

Issue: https://github.com/Ilia/pen-ep-mods/issues/116 (SA-17, P2, enhancement since 2026-12-07). Date 2026-12-08. Static research, nothing built, nothing flashed, nothing written to `builds/` or `build/`.
Labels: **V** read from the bytes or code (address given), **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Base spec for the new build: `builds/e-p1-v25.json` (never edit it).
Prior art: `research_notes/E-P1 art filter live view/pin-hole.md` (art LV chain, 0x6F531CCA, table 0x6F595A98), `research_notes/E-P1 art filters in PASM/README.md` (mode codes, getter), `docs/specs/issue-49-overlay-compositor.md` (text overlay, used only by the fallback).
Research comment on the issue carries the same facts in short form.

## 1. Goal and acceptance (from the issue)

In ART mode (six slots; codes 69-74, and 78-83 in movie LV) the live-view brightness follows the exposure-compensation setting, as it does in P/A/S/M. Photos already follow EV and must stay unchanged. The owner's checks (2026-12-07): all six slots show the effect, so it is most likely stock behaviour (final proof: same test on 2.2 and stock 1.4, #6).

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | ART 1..6, bright scene, EV -2, -1, 0, +1, +2 (keys up/down), LIVE VIEW BOOST OFF | preview brightens/darkens in the right direction, about one stop per 1 EV (zebra area and a phone photo of the LCD agree), in every slot |
| AT2 | Photos in ART at EV -2, 0, +2 | EXIF shutter/ISO/aperture and file brightness equal to v25 within 1/3 EV (`tools/photo_check.py`, 0 errors) |
| AT3 | P/A/S/M | preview and photos with EV unchanged from v25 |
| AT4 | Regression | `docs/camera-checklist.md` rows 1-13; MF peaking, zebra, movie, burst block unchanged |
| AT5 | Evidence | sha256 of stock and build, per-slot results of section 8, open items |

Done when: Step 0 (section 8) is recorded; the build verifies (`make.py`, builder tests, assembler self-check); AT1-AT5 pass on the camera.
If AT1 fails for a reason the hook cannot reach (display side), stop and write the display-side design (section 6); do not tune the hook.

## 2. Facts

### 2.1 EV in stock (V unless marked)

| Fact | Where | Label |
|---|---|---|
| EV = setting 3, prm 0x80BA (`{0x80BA, size 1 u16}` at 0x6F2D4B2C), default 0, unit 1/256 EV. Value lists: step 85 (1/3 EV) 0x6F4A4508, step 128 (1/2 EV) 0x6F4A451C, step 256 (1 EV) 0x6F4A4530; range -3..+3 EV (64768 .. 768) | value-list dump | V |
| Direct readers of `mov 0x80BA,d0`: 0x6F20AF2E, 0x6F20B701, 0x6F56073A, 0x6F56A6A4 (4 sites, scan of block 0) | scan | V |
| Still AE: 0x6F55E431 (caller 0x6F20B356; same function as the E-PM2 `exp_cal_still`, see #76 spec 2.2). EV enters through the input block built at 0x6F20B3C8..0x6F20B83B: +0 shutter (setting 5), +2 ISO (9), +4 aperture (4), **+6 EV (3, plus bracket step)** at 0x6F20B701 | disassembly | V |
| Live-view AE: task 0x6F5615DF (loop; receives on mailbox 0x225C41B6), dispatch table 0x6F5A6F50 (16 slots x 8 B `{id-1279, handler}`: 1280/1287 -> 0x6F561719, 1282/1286/1290/1291 -> 0x6F56170E, 1792 -> 0x6F56175B, 1794 -> 0x6F56176D, 1293 -> 0x6F561704, 2057 -> 0x6F561787). The sender-side router 0x6F55AA88 (table 0x6F5A47C0) handles 1285 inline through 0x6F56472A | tables | V |
| The ids are the E-PM2 EXP_MOVIE codes: 0x500 THROUGH_START (1280), 0x501 THROUGH_END, 0x502 THROUGH_ONCE (1282), 0x503 STILL_END, 0x505 THROUGH_UPDATE (1285), 0x507 RESTART (1287), 0x50A/0x50B ONCE_CONTINUE (1290/1291), 0x700-0x702 LOCK (1792-1794) (`third_party/EPM2Mod/experiments/2026-11-08-feature-map/sections/12-exposure-af-files.md` 1.6) | name match | I |
| Live-view message builder 0x6F20AB61 (callback variants 0x6F20B085 / B1C3 / B1F2) fills a 56-byte context at msg+36 with 0x6F20ABEE. Fields: +0 flag, +5 setting 11, **+6 mode (setting 35, prm 0xC011; raw ART codes 69-74)**, +7 setting 216/236, **+8 LIVE VIEW BOOST (setting 52, prm 0x8451, value list 0x6F4A4EF4 `[6, 3]`)**, +9 metering (setting 2 or 158), +10 setting 244, +11/+12 settings 12/13, **+42 EV (setting 3)**, +44..48 EXPOSURE SHIFT (401-403), +50 movie (65), +51 setting 66, +54 setting 117 | 0x6F20ABEE..0x6F20B001 | V |
| +42 = EV for every mode except M and mode 58 (0x6F20BE8E returns 1, and the builder then stores that 1 in +42, 0x6F20AF23..0x6F20AF42). No ART special case | 0x6F20AF1E | V |
| Mode jump table 0x6F5A4AE0 (72 u32, modes 3..74): modes 3-7, 29, 31, 36, 40, 41, 46, 58 and **69-74** -> 0x6F55B7BC (the common AE chain 0x6F55B849 / B8D3 / B98F); 9 and 67 -> 0x6F55B7CE; 8, 17, 18, 47 -> 0x6F55B7D3; 11, 12, 14, 20, 21, 23, 26, 37, 49 -> 0x6F55B7D8; the rest -> error 0x6F55B7E4 | table | V |
| Program-record table 0x6F5A4E50 (42 B x 33, key = last u16): P (3) and A (4) type 1; modes 69-74 at 0x6F5A52BE..0x6F5A5390 are copies of the P record (type 1, same corners). Mode normaliser 0x6F55EA2E: 76 -> 3, 77 -> 4, 78..83 -> 69..74, others unchanged. Program-shift code 0x6F55F5B3 accepts 3 and 69-74 | tables, code | V |
| Live-view target: 0x6F562948 (per-id switch, table 0x6F5A6FD0) -> 0x6F5630C8 / 0x6F562AA3 / 0x6F562A4F. 0x6F5630C8 chooses one of four stored levels (W+1336 template, hu +0/+2/+6/+8): LIVE VIEW BOOST value 3 or metering 0 -> level +6; metering 1 -> +0; metering 2 -> +2. 0x6F56312F then, for ctx mode != 6, adds the tuning constant 0x596A (default 51; table entry `{0x596A, 1 value, default 51}` at 0x6F2B5900) at 0x6F563194..0x6F5631A3 and stores `{raw, raw+bias}` through a3 | 0x6F5630C8, 0x6F56312F | V |
| **No EV term is added in the live-view target path.** ctx+42 is read in the engine only at 0x6F565E10 / 0x6F565E30 (changed-EV check: compares with the previous EV, re-runs 0x6F565E3A) and 0x6F564621 (copied into the 0x6F5776F3 input block at +10) and 0x6F56364F (copy into the W block at +18). Where EV turns into brightness for P is **not found** | greps over 0x6F550000-0x6F580000 | V reads; role U |
| ART live-view set-up 0x6F531CCA (setting 35 -> 0x6025D408, 0x6025D3D8 |= 0x20000000, class by jump table 0x6F595A98) never reads EV; art post-processing runs in the art task 0x6F534709 | art LV notes | V |
| Sa-zebra camera note: with LIVE VIEW BOOST on, live view (and the zebra marks) ignore EV | `bodies/e-p1/NOTES.md` 2026-12-07 | V (note) |

### 2.2 What this means

Stock handles ART like P/A/S/M in the AE core (V) and the context carries EV (V), so the AE-side explanation "ART is excluded" is not supported. Open (U): (a) the live-view AE does follow EV in ART, but the art LV path hides it; (b) EV acts in P through a step I did not find, and that step is skipped for ART; (c) the owner's camera has LIVE VIEW BOOST on. Tests 1-3 (section 8) separate these.

## 3. Design

One hook at the end of 0x6F56312F, one routine in free space. The routine adds the EV from the context to the target in ART only. It is an experiment: if tests 1-3 show (a) or (c), do not build it.

### 3.1 Patch sites

| # | Address | Block-0 offset | Stock bytes -> new bytes | Meaning | Label |
|---|---|---|---|---|---|
| 1 | 0x6F5631A4 (5 B) | 0x3D1D84 | `f87b02f07f` -> `dc5cceddff` | `movhu d2,(2,a3); movhu d3,(a3)` -> `jmp 0x6F340000`. The `ret [d2,d3,a2,a3],20` at 0x6F5631A9 stays. Reached by every path of 0x6F56312F (the M branch `beq 0x6F5631A4` too) | V (bytes read; patched copy disassembles as `jmp 0x6F340000`, `ret`) |
| 2 | 0x6F340000-0x6F340031 (50 B, new code) | 0x1AEBE0 | 0xFF -> `ev_lv` (3.2) | EV add and replay | V (size from `mn10300-elf-as`; branches resolved by the builder) |

Registers at the hook (V from the function): a2 = ctx pointer, a3 = output block, d2 = target (+bias unless mode 6), d3 = raw target; d0, d1, a0, a1 are free. Flags are not used afterwards.
No new data, no new setting, no menu or text change. Settings untouched (EV stays setting 3).

### 3.2 `ev_lv` (assembler source, assembled and disassembled in the scratch dir; the builder must re-assemble it)

```
ev_lv:  movbu (6,a2),d0          ; ctx mode
        cmp   69,d0 ; blt done
        cmp   74,d0 ; ble art
        cmp   78,d0 ; blt done
        cmp   83,d0 ; bgt done
art:    movhu (-20,a2),d0        ; message id (msg+16; ctx = msg+36)
        cmp   1290,d0 ; beq done ; still-capture requests, skip
        cmp   1291,d0 ; beq done
        movhu (42,a2),d0         ; EV, Q8 (1/256 EV)
        exth  d0 ; exth d2 ; add d0,d2
done:   movhu d2,(2,a3)          ; replay
        movhu d3,(a3)
        jmp   0x6F5631A9
```
Encoding (objdump of the assembled object): 50 B = `f84206 a045 c0xx a04a c3xx a04e c0xx a053 c1xx f862ec fac80a05 c8xx fac80b05 c8xx f8622a 18 1a e2 f87b02 f07f dc<rel32>`; `xx` are the rel8 branch bytes and `rel32` is the jump to 0x6F5631A9, both set by the builder (V for the instruction forms and the 50-byte size).

### 3.3 Variants (decide before build)

| Variant | Id filter | Use |
|---|---|---|
| A (default above) | deny 1290, 1291 | first camera test |
| B | allow only 1280, 1285, 1287 (THROUGH_START, UPDATE, RESTART, I) | if photos change under A |
| C | no id filter | only to learn which ids reach the code |

## 4. Free space and clashes

- Claimed here: **0x6F340000-0x6F3400FF (256 B, 50 B used)**. No RAM.
- Checked against every file in `docs/specs/` (2026-12-08, after `git pull`): no spec claims 0x6F340000+ (nearest: #29 0x6F33E800-0x6F33FFFF, #32 0x6F33E400-0x6F33E7FF, #117 0x6F33D000-0x6F33DBFF, #67 0x6F338000-0x6F3397FF, s0 run 0x6F334200-0x6F339E00). 0x6F340000-0x6F3400FF is 0xFF in stock (free run 0x6F32E3B2-0x6F341FFF, V). No `builds/*.json` op touches it (spec claim check, to be re-asserted by the builder). A scan of block 0 for 32-bit words with the 0x6F/0xAF/0x2F/0xEF alias into the range finds 4 hits (0x6F4669B8, 0x6F4669D6, 0x6F466B4B, 0x6F48DC02): all are ASCII digit strings in character tables, not pointers (V, bytes read).
- Site 0x6F5631A4 is not written by any `builds/e-p1*.json` op (the burst block and the vignette ops sit elsewhere); re-assert in the builder. It is inside the live-view AE engine, which no other spec touches.
- No element ids, settings or Fn values are used.
- Merge: nothing to share. If a later build also wants the live-view AE target, take this hook as the single owner of 0x6F5631A4.

## 5. Build spec

`builds/e-p1-v26-evlv.json`, new, from `builds/e-p1-v25.json` (ops copied by reference or by the builder helper used for the other v26 specs; `expect` bytes asserted). Two new ops (3.1) plus the version op of the other v26 builds if the owner wants the FIRMWARE screen to differ (not required). `make.py` pins sha256 only after the camera pass.

## 6. Fallbacks (only if section 8 shows the AE route cannot work)

1. **EV text overlay.** Draw `EV +1.0` with the #49 compositor (plane 0xAEE20000, `ov_tick`); the value is setting 3 (`fw_get(0x80BA)`, Q8), shown only in ART. Needs #49's text widget; not a brightness change. About 120 B plus a glyph table.
2. **Display-side gain.** If the zebra follows EV but the picture does not (test 2), the art LV path must apply a gain after the art job. Candidates: a luma multiply in the art task (like the Pin Hole loop 0x6F1ED781, CPU cost per frame, see `pin-hole.md`) or a gain in the hardware blend 0x6F5666E1. Not designed: needs the LV buffer format and a speed budget (U).

## 7. Tests and quality gates

| Layer | What |
|---|---|
| Builder | `make.py` verifies expect bytes (0x6F5631A4 stock `f87b02f07f`, 0xFF range), size 50 B <= 256 B, block layout and checksums. One unit test per assertion in `tools/test_tools.py` style, plus one that re-assembles `ev_lv` and compares the bytes |
| Host model | A 15-line Python model of `ev_lv`: inputs mode 0..255, id 0..5122, EV s16, d2; checks mode set {69..74, 78..83}, id deny list, s16 wrap, 16-bit store. Assert against the assembled bytes with the repo's `mn10300-elf-run` flow (as #76 does) for 3 boundary modes (68, 69, 74, 75, 77, 78, 83, 84), ids 1290/1291/1285, EV -768/0/+768 |
| Mutation | `ev_lv` is assembler; there is no mutation tool for MN10300. Mutate the host model (mutmut) and the builder helper only; report score and survivors. The expected survivors are equivalent mutants in the model's printing code. State plainly that the assembly itself is covered by the simulator vectors, not by mutation |
| CRAP | Builder helper functions <= 10 complexity (no tool for the assembly; branch count of `ev_lv` is 8) |

## 8. Camera test (Step 0 first, owner)

Pass/fail columns are the pass criteria; record everything in `bodies/e-p1/NOTES.md`.

| Step | Do | Pass if / record |
|---|---|---|
| 0 | Flash `e-p1-v26-sa-zebra` (camera-passed). Set English, an empty card | FIRMWARE shows the build |
| 1 | P mode, bright scene, ZEBRA on, LIVE VIEW BOOST OFF; EV -2, -1, 0, +1, +2 | Preview and zebra area change per step. Repeat with BOOST ON: record (expected: no change) |
| 2 | ART 1..6, BOOST OFF, same EV steps | Per slot: picture changes yes/no, zebra changes yes/no. Zebra yes + picture no = display-side cause (section 6, item 2); both no = AE or boost side; both yes = not reproducible here |
| 3 | ART 1, dim scene, EV -2 to +2 | Record whether noise or the frame rate changes with EV while the picture does not |
| 4 | Same steps 1-2 on 2.2 and on stock 1.4 (#6 flow) | Same result = stock behaviour |
| 5 | If 1-3 point at the AE side: flash `e-p1-v26-evlv` (variant A). ART 1, EV steps | AT1 pass; record direction and stops per EV |
| 6 | Variant A in ART 2..6, BOOST ON/OFF, ART movie LV | Per-slot results |
| 7 | ART photos at EV -2, 0, +2 with v25 and evlv, `photo_check.py` | AT2 pass |
| 8 | P/A/S/M with EV, MF peaking, zebra, burst block, power cycle | AT3, AT4 |

## 9. Regression list

Rows 1-13 of `docs/camera-checklist.md`; additionally: ART 5 (Grainy path) and ART 6 (Pop Art LV path since 2.2) live view speed unchanged; movie recording preview in ART; LIVE VIEW BOOST ON in P/A/S/M unchanged; EV +-3 limits; M mode (hook runs on the M branch too: no change expected because the mode test fails first).

## 10. Risks and rollback

- Wrong sign or double EV: preview too bright/dark, no crash. The routine only runs on the live-view target path; a bad hook byte could freeze the live view or the camera (the same class of risk as the other hook builds).
- An id outside 1290/1291 may be a still-prep measurement. If photos change, use variant B.
- Rollback: flash the stock file or `e-p1-v25` (`bodies/e-p1/NOTES.md` flow); hold OK at power-on for the updater if the camera does not start. Set Picture Mode to a stock entry first (README).

## 11. Decide before build

1. Does tests 1-3 point to the AE side? If not, do not build section 3; choose section 6 item 2 and write its design.
2. Which message ids are live view? Use variant A, B or C (3.3) after step 5. (U: the E-PM2 names are inferred.)
3. EV sign and scale in the target (I: Q8 add, same unit as the 51 constant). Check at step 5.
4. Is the EV unit the same as ART's own stills AE? Not needed for the hook; needed only for the overlay text (fallback 1: Q8 -> tenths of EV).
5. Whether to also patch the second builder (0x6F560651, still AE) for display: no, photos already follow EV.
6. Whether the build also carries other v26 features (merge only after a camera pass of each part, as the README rule says).
