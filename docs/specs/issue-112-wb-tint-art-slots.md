# Spec: issue #112 (FL-16b) white-balance tint for ART 1, 2, 4 and 5 looks, build `e-p1-v26-artwb`

Written 2026-12-09 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes (address given) or from a camera-passed
research note (cited), **I** inferred, **U** needs a camera measurement. "Decide before build" items (section 4) are open choices, not guesses.
Block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v25.json` (193 ops, pinned 2.5; the part convention for
`tools/merge_specs.py`). No op of any `builds/*.json` (v26 and the v27 probes included) touches the ranges in 3.1 (scanned 2026-12-09, V), except that every build
that has the loader carries the same single DESC op at block-0 0x22CE0 (46 builds, one variant, V).
Prior art: `issue-25-art-slot-limits.md` (umbrella; its stage A rows 2, 4, 6, 8 and the WSTUB listing are this issue; this spec re-assembles and re-checks them),
`issue-111-art-matrix.md` (sibling, same descriptor op), `issue-90-image-pipeline-api.md` (F12, WB row), `issue-119-lut-card-standard.md`, `issue-27-more-film-looks.md`,
`issue-105-raw-redevelopment.md` (F7), `research_notes/E-P1 SD loader/release-2.3/loader6.s`, `research_notes/E-P1 art filters in PASM/README.md`, `docs/look-files.md`.
`issue-114` (recipe contract) is not in `docs/specs/` yet; nothing here depends on it.

## 0. Verdict

**Feasible, effort S.** The stock tint function already multiplies the R and B gains by a Q8 pair. Stock picks the pair with a four-branch compare on the art code (ART 3
and ART 6 only). One 67-byte stub replaces the compare with a table lookup, so all six slots read a pair from a pointer table. A slot without a file gets an identity
pair (256, 256), which leaves the gains unchanged bit for bit. The loader needs no change: the descriptor already has a WB pointer field per slot, and the loader writes
it whenever the field is non-zero. 141 new bytes in total, all in free 0xFF space, one 18-byte patch site, four 4-byte descriptor fields.

This is the same design as #25 stage A (rows 2, 4, 6, 8, 9). #111, #112 and #25 all replace the 264 B ART descriptor op at block-0 0x22CE0 (README, decided
2026-12-08): **one shared builder emits `artmat`, `artwb` and `artslots`**. #112 is the `--wb` part of that builder, not a competing op.

## 1. Goal and acceptance (from the issue and #25 AT1)

Issue text: "Look files set white-balance gains (R, B) only in ART 3 and ART 6 ... Find a per-slot tint path for the other slots." There is no acceptance list in the
issue; the criteria below come from #25 (AT1, AT2, AT3) and are the ones to test.

| Id | Criterion | Pass if |
|---|---|---|
| FR1 | A look's WB gains (flag bit 2) apply in ART 1, 2, 4 and 5, still, live view and P/A/S/M film looks | same file in ART n shifts a grey card the same way as in ART 3 on v25 (AT1) |
| FR2 | No new setting, menu entry, file field or file flag | `docs/look-files.md` byte layout unchanged; legacy files load as before; no shipped file sets flag bit 2 (V, scan of every `*.LUT` in the repo) |
| FR3 | A slot without a file, a file without flag bit 2, or an invalid file is bit-identical to v25 in the pipeline inputs | identity records; AT2 |
| AT1 | WB file (R 384, B 170, warm) in ART 3 (reference), then ART 1, 2, 4, 5 | grey-card R/B ratio within 3 % of the ART 3 shot; ART 5 stays monochrome, red and blue patches change tone (filter effect) |
| AT2 | Negative and fallback | no file / no WB flag / invalid file: slot looks as v25; ART 3 and ART 6 stock tint unchanged; no hang |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; `tools/photo_check.py` 0 errors |

Non-goals: matrix (#111), vignette (#113), a green-magenta axis separate from R/B (R and B moving together already shifts green-magenta), per-channel curves (#102), more than six slots (#27), reload (#26).

## 2. How stock works (V unless marked)

| Fact | Address / value |
|---|---|
| Tint function | 0x6F2028BE, entered with a0 = a context struct, called as `call 0x6F2028BE,[d2],4` (`cd`/`dd` forms). `movhu (8,a0),d0` = art code, `mov (a0),a1` = pointer to the gains buffer (R u16 at +0, B u16 at +6) |
| Dispatch (the 18 bytes to replace) | 0x6F2028C3-0x6F2028D4: `cmp 71 / beq 0x6F2028D5 / cmp 80 / beq / cmp 73 / beq 0x6F2028F7 / cmp 82 / beq / bra 0x6F20291F` = `a047c810a050c80ca049c82aa052c826ca4c`. No branch, call, pointer or 32-bit literal anywhere in block 0 targets 0x6F2028C4-0x6F2028D4 or the function start as data (scanned) |
| ART 3 branch | 0x6F2028D5: R = R * (u16 at 0x6F302988) / 256 (`udf00`, `ext`, `div d2` with d2 = 256), B = B * (u16 at 0x6F30298A) / 256. ART 6 branch 0x6F2028F7 with 0x6F30298C / 0x6F30298E |
| Clamp | 0x6F20291F: R and B clamped to 1023 (`cmp 1023; ble`), then `ret [d2],4` at 0x6F202932. A pair above about 2 x gain can clamp (U: whether 1023 is the hardware limit) |
| Stock pairs | ART 3 (192, 272) at 0x6F302988; ART 6 (248, 224) at 0x6F30298C. v25 patches them (film mods ORANGE & TEAL / CINE 800) to (276, 238) and (232, 284), ops 0x171568 and 0x17156C |
| Struct | +0 gains ptr, +8 art code = setting 0xC011 (read through the route-A getter stub 0x6F1B2200, so Picture Mode 7-12 in P/A/S/M give the same codes), +10 / +12 (I) colour-temperature shift read by the function 0x6F2027DA that runs just before it |
| Callers (7) | still: 0x6F570DFF (called only when ctx+104 == 1; set to 1 at 0x6F570C11, to 3 at 0x6F570CBF), 0x6F575320 (capture and in-camera RAW edit, #105 F7), 0x6F576BE1; live view / metering: 0x6F1FEE4F, 0x6F206839, 0x6F206BA2, 0x6F206E57. Every one calls 0x6F2027DA with the same struct first |
| Art code per caller | LV callers read 0xC011 at 0x6F1FEE3E, 0x6F20682D, 0x6F206B96, 0x6F206E4B (all four are among the 14 sites redirected to the route-A stub, PASM README); still callers use ctx[28216], written by 0x6F21819C / 0x6F5531D7 (also redirected) |
| Loader | `loader6.s` label `WB:`: if the descriptor field (+20) is non-zero, copy 2 halfwords to the cached and the uncached alias of that pointer: the file's pair when flag bit 2 is set, else identity NWB 0x6F1B395A (256, 256). Range check `chk 570, 2, -64, 959` = 64..1023. A slot with no file is not written at all. Same rule for #119 and #27's APPLY (they write through DESC) |
| Slot index | C2S 0x6F1B3980 = `01 00 02 03 05 04 ff ff ff ff ff ff`: code - 69 (69..74) or code - 78 (78..83) gives the slot: 69 -> ART 2, 70 -> ART 1, 71 -> ART 3, 72 -> ART 4, 73 -> ART 6, 74 -> ART 5 |
| Descriptors | DESC 0x6F1B4100, 44 B per slot, WB field at +20. v25: ART 3 -> 0x6F302988, ART 6 -> 0x6F30298C, all others 0 (v25 op 0x22CE0, 264 B, `expect_sha256` ef80b44e...) |
| Free bytes | 0x6F1B2380-0x6F1B23FF, 0x6F1B2520-0x6F1B253F, 0x6F1B25A0-0x6F1B25BF are 0xFF in stock and v25; no 32-bit word in block 0 points there; claimed only by #25 / #111 as sub-ranges of 0x6F1B2300-0x6F1B25FF (README) |

## 3. Implementation

### 3.1 Build `e-p1-v26-artwb` (new spec; starts from `builds/e-p1-v25.json`)

Applied with `tools/make.py`'s `apply` in memory on stock (2026-12-09): the op list is accepted (all `expect` match, no byte written twice) and the image differs from v25 only at the five runs below (141 B). Nothing was written to `builds/`.

| # | Address | Block-0 offset | Stock (v25) -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F2028C3 | 0x714A3 | `a047c810a050c80ca049c82aa052c826ca4c` -> `dc bdfafaff` + 13 x `cb` (`jmp 0x6F1B2380`; rel32 = 0x6F1B2380 - 0x6F2028C3 = 0xFFFAFABD) | 18 B |
| 2 | 0x6F1B2380 (WSTUB) | 0x20F60 | 0xFF -> hex below | 67 B |
| 3 | 0x6F1B2520 (WBPTR) | 0x21100 | 0xFF -> `a0251b6f a4251b6f 8829306f a8251b6f ac251b6f 8c29306f` (slots ART 1..ART 6: records for ART 1, 2, 4, 5; stock pair addresses for ART 3, 6) | 24 B |
| 4 | 0x6F1B25A0 (WBREC) | 0x21180 | 0xFF -> 4 x `0001 0001` (256, 256) | 16 B |
| 5 | DESC op 0x22CE0 (264 B) | fields below | change `new`, keep `expect_sha256` | 4 fields |

Descriptor WB fields (0x6F1B4100 + 44 s + 20; all 0 in v25, V): ART 1 0x6F1B4114 (block-0 0x22CF4) -> 0x6F1B25A0; ART 2 0x6F1B4140 (0x22D20) -> 0x6F1B25A4;
ART 4 0x6F1B4198 (0x22D78) -> 0x6F1B25A8; ART 5 0x6F1B41C4 (0x22DA4) -> 0x6F1B25AC; ART 3 (0x6F302988) and ART 6 (0x6F30298C) keep their stock-pair pointers.
The builder computes the rel32 values and asserts every `expect` (site bytes, 0xFF runs, DESC `expect_sha256`).

**WSTUB** (entry from the site with d0 = art code, a1 = gains pointer, both set by the two stock instructions before the site; d2 is saved by the caller's `[d2],4` frame; V: assembled with `build/toolchain/bin/mn10300-elf-as`, linked at 0x6F1B2380, disassembled; identical to #25's bytes):
```
WSTUB: mov d0,d1 ; add -69,d1 ; cmp 6,d1 ; bcs 1f
       mov d0,d1 ; add -78,d1 ; cmp 6,d1 ; bcc OUT
1:     mov 0x6F1B3980,a0 ; movbu (d1,a0),d1 ; asl2 d1
       mov 0x6F1B2520,a0 ; mov (d1,a0),a0            ; a0 = {R, B} Q8 pair of the slot
       mov 256,d2
       movhu (a1),d1 ; movhu (a0),d0 ; udf00 d0,d1 ; mov d1,d0 ; ext d0 ; div d2,d0 ; movhu d0,(a1)
       movhu (6,a1),d1 ; movhu (2,a0),d0 ; udf00 d0,d1 ; ext d1 ; div d2,d1 ; movhu d1,(6,a1)
OUT:   jmp 0x6F20291F                                 ; the stock clamp
```
`8129bba506c4098129b2a506c632fcdc80391b6ff41455fcdc20251b6ff3842e0001f065f060f60184f2d0f268f071f86506f86002f601f2d1f269f87506` + `dc 61050500` (rel32 0x6F20291F - 0x6F1B23BE = 0x50561).
Every multiply is the stock sequence of 0x6F2028D5-0x6F20291D with the pair taken from a pointer (V). Registers: the stub changes d0, d1, d2, a0 only (a1 and the clamp tail are as stock; a0 and d0 are reloaded or dead after 0x6F20291F, V from the disassembly). No RAM, no stack.
Cost: 2 multiplies and 2 divides per call in every slot and every non-art mode that reaches the range test (non-art codes exit after 8 instructions).

Behaviour (V arithmetic): identity pair gives `(x * 256) / 256 = x` for every u16 x. ART 3 and ART 6 keep their stock pairs through WBPTR, so their built-in tint and the v25 film-mod values are unchanged. ART 5: the gains are applied before the mono matrix (c38 path), so a pair acts as a colour filter on the black and white (I; U step 4). In P/A/S/M the art code comes through route A, so the same pairs apply to Picture Mode 7-12 (V for the code, I for the effect).

### 3.2 Data formats

No change. `docs/look-files.md`: WB section is 2 x u16 at +570, Q8, 64..1023, flag bit 2 (already validated for every slot by the loader, V). R and B are multipliers on the camera's own gains: warm = R up, B down; R and B both up = magenta, both down = green. Update the slot table ("Tables a file can set": WB tint in all six slots) and README **after** the camera pass, not before.

### 3.3 Merge with the siblings

| Shared item | Rule |
|---|---|
| DESC op 0x22CE0 (one 264 B base op) | one builder `research_notes/E-P1 SD loader/artslots/build_artslots.py` (does not exist yet) with `--matrix` / `--wb` / `--art5`; emits `artmat` (#111), `artwb` (this), `artslots` (= #25 stage A). Ship `artslots`; `artwb` is for the isolated camera test |
| Ranges | WSTUB 0x6F1B2380-0x6F1B23C2, WBPTR 0x6F1B2520-0x6F1B2537, WBREC 0x6F1B25A0-0x6F1B25AF are sub-ranges of #25's claim. #111 owns MSTUB 0x6F1B2300-0x6F1B237F, MATPTR 0x6F1B2500-0x6F1B251F, MATREC 0x6F1B2540-0x6F1B259F. 0x6F1B23C3-0x6F1B23FF, 0x6F1B2538-0x6F1B253F and 0x6F1B25B0-0x6F1B25BF stay free (spare for #25 stage B; 0x6F1B2400-0x6F1B24FF is held for it) |
| Site | 0x6F2028C3 (18 B) is written only by this part. No other spec writes inside 0x6F2027DA-0x6F202935 (grep of all specs, 2026-12-09); #90 F12 and #105 F7 only read it |
| C2S 0x6F1B3980 | read-only here; nobody may move it (#119 keeps 0x6F1B3990-0x6F1B39FF) |
| #119 | merge #119's loader op first, then the DESC fields |
| #27 | APPLY writes the pair through DESC +20 and the DESC must not move; if #27 moves DESC the four field values are regenerated |
| #26 | a reload writes the same fields: no change |
| #105 | in-camera RAW edit reaches the tint through 0x6F575320, so edited ORF/JPEG get the slot's tint (I; step 11) |

README lines for the coordinator (not edited here):
- "Claimed free space": `0x6F1B2380-0x6F1B23C2 (WSTUB), 0x6F1B2520-0x6F1B2537 (WBPTR), 0x6F1B25A0-0x6F1B25AF (WBREC), sub-ranges of #25's row; site 0x6F2028C3 (18 B, block-0 0x714A3) | #112 WB tint for ART 1, 2, 4, 5` (no RAM, no element, setting, text, Fn value or palette entry).
- Clash index: "#112 writes four DESC WB fields (block-0 0x22CF4, 0x22D20, 0x22D78, 0x22DA4) through the shared builder; the WB site 0x6F2028C3 is written only by #112 / #25 stage A; the tint pairs 0x6F302988 / 0x6F30298C are also written by the loader (ART 3, 6 files) and by v25 ops 0x171568 / 0x17156C."

## 4. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | ART 5 WB: **on** (the issue lists it; file pair = colour filter on black and white) or off (leave DESC ART 5 field 0 so the loader never writes it; WBPTR slot 4 still points at the identity record) | owner; recommended on, camera step 4 decides |
| D2 | Version digit (v25 start-up stub op 3 at 0x6F1B1A00, block-0 offset 0x205E0, `mov 0x35,d0` per #25 D5) | owner; #25 D5 |
| D3 | Ship `artslots` (matrix + WB) or `artwb` alone | coordinator; #111 D4 |
| D4 | Base spec: v25 (part convention) or v26 (released). Both apply (V scan) | coordinator |
| D5 | Files that carry a WB section but sit in ART 1, 2, 4, 5 now apply it (it was ignored). No shipped file does (V) | owner: note it in the release notes |
| D6 | Skip the stub work when the pair is identity (saves about 30 instructions per call) | not needed; add only if the live-view frame rate drops (U step 5) |

## 5. Tests for the builder (before any flash)

1. Builder (pattern of `build_arfilm` in #65): reads `builds/e-p1-v25.json`, asserts `expect` of every site, 0xFF run and the DESC `expect_sha256`, computes rel32 values and the four descriptor fields, refuses overlap with any base op and with the #111 / stage-B ranges, writes `builds/e-p1-v26-artwb.json` (no pin).
2. pytest `test_build_artslots.py`: op list = v25 + 4 new ops + 1 changed op; stub bytes disassemble (`mn10300-elf-objdump -m am33-2`) to the listing; the site jump lands on WSTUB and the stub exit on 0x6F20291F; descriptor fields decode to the table; `tools/make.py` output differs from v25 only at the five runs; `merge_specs.py` of `artmat` + `artwb` with the shared DESC gives `artslots` byte for byte; refusal on another base; CLI test.
3. **Simulator, done once in scratch (2026-12-09, not in the repo):** rig = the stock function bytes with the site patched at their real addresses, the stub at 0x6F1B2380, C2S / WBPTR / WBREC / stock pairs at their real addresses, a C harness whose model is written from section 3.1, not from the instructions. Findings that the real rig must reuse: (a) `mn10300-elf-run` has no `udf00`, so the test copy of the stub replaces `udf00 d0,d1` by `mul d0,d1` (same low 32 bits; the camera-passed aspect note shows `udf00` is a 32-bit multiply); (b) the simulator traps on `call X,[d2],4` / `ret [d2],4` in this setup, so the rig enters the stub directly with d0 = code and a1 = gains, saves d2 d3 a2 a3 itself, and defines the exit symbol (`STK_OUT`) as a harness label, so the stock clamp is not run; (c) the model reads each pair from the real tables in memory. Cases: every code 0..255 x 4 gain pairs (480/400, 256/256, 900/700, 64/1023) with distinct pairs in all four WBREC records and the stock pairs for ART 3 / 6, then every code with identity records. Result: **pass**. Check the clamp tail separately in the real rig by running the unmodified stock bytes 0x6F20291F-0x6F202935 on gains above 1023.
4. **Mutation**: builder with `mutmut` as in `tools/pyproject.toml`, expect >= 95 %. Stub: text mutator over the `.s` (delete each instruction, flip each branch, change each constant). Scratch result on the stub: **42 mutants, 40 killed, 2 survivors**, both `ext d0` and `ext d1` deleted: equivalent in the simulator (`mul` leaves MDR at 0 for these positive products) and **required on the camera** (stock has them; `udf00` may not set MDR; keep them). Say so in the report; do not count them as a missing test.
5. **CRAP**, threshold 30: builder functions <= 5 each; WSTUB complexity 3 (two range tests, one fall-through), full coverage by the simulator cases, CRAP 3. Report numbers with the build.
6. Whole-image check: `python3 -I tools/release_check.py` style apply + verify; diff against v25 = the five runs in 3.1 only.

## 6. Camera test checklist (owner)

Set up: language English, RAW+JPEG, tripod, fixed light, a **fixed white-balance preset** (not AUTO, so the AWB loop cannot cancel a tint), a colour chart with red / green / blue patches and a grey card. Flash with OK held. Files made with the snippet in `docs/look-files.md`, neutral linear curve, flag bit 2 only, named by slot (`ART1.LUT` ... `ART6.LUT`): **W** = gains R 384, B 170 (warm); **M** = R 320, B 320 (magenta); **X** = R 1023, B 256 (clamp test).

| # | Do | Pass if |
|---|---|---|
| 0 | MENU > FIRMWARE | BODY shows the new digit |
| 1 | No files. Shoot the chart in ART 1-6 and in P with Natural | each slot as on v25 (patch means within 2 levels of v25 shots of the same scene); ART 3 warm tint and ART 6 tint unchanged; no hang |
| 2 | **W** in ART 3 (reference), then in ART 1, 2, 4 (restart between) | grey card R/B mean ratio within 3 % of the ART 3 shot; ART 2 keeps its glow; no other change |
| 3 | **M** in ART 3, 1, 2, 4 | grey card shifts magenta (G relative to R and B drops) by the same amount in all four, within 3 % |
| 4 | **W** in ART 5, still and live view | still and live view stay monochrome (R = G = B within 2 levels); red patch lighter and blue patch darker than the no-file ART 5 shot; grain unchanged (U) |
| 5 | Live view in ART 1, 2, 4, 5 with **W** | the preview shows the shift, no flicker, frame rate as with no file (U) |
| 6 | Aperture priority, fixed aperture, same scene, ART 1 with and without **W** | shutter speed within 1/3 EV (the gains are not normalised, so exposure metering may move; U) |
| 7 | The same files with Picture Mode 7-12 in P, A, S, M | same result as the slot |
| 8 | **X** in ART 1 | red clips, no wrapped (inverted) colour, no hang (U: clamp at 1023) |
| 9 | An invalid file (R 63) in ART 2 | whole file rejected, built-in look, no hang |
| 10 | RAW+JPEG with **W** in ART 1; open the ORF; compare with ART 3 on v25 | note whether the ORF carries the tint as as-shot WB (U; not a pass criterion) |
| 11 | In-camera RAW edit of a RAW shot made in ART 1 with **W** | note whether the edit applies the tint (I; informational, #105) |
| 12 | A file with no WB flag in ART 1, 2, 4, 5 and a shipped sample in each | unchanged against v25 |
| 13 | Burst with a film look; `tools/photo_check.py` on the card; `docs/camera-checklist.md` rows 1-13 | one photo; 0 errors; all pass, row 4 order ART 5, ART 2, ART 6, ART 1: **ART 1 in colour** |
| 14 | Power off and on | slot looks kept (files are read at start) |

Measurements: patch means from the JPEGs (Pillow). Step 2 settles stills (3 callers), step 5 live view (4 callers), step 4 the ART 5 order, step 6 the metering side effect.

## 7. Regression list

Rows 1-13 of `docs/camera-checklist.md`; ART 3 and ART 6 tint (v25 film-mod values); vignette slots (ART 1, 3, 4, 6); ART 2 glow, ART 5 grain / mono; peaking and Fn menu (2.5 / 2.6); aspects; stock Picture Modes and burst; in-camera RAW edit; white-balance presets and WB fine tune (the 0x6F2027DA stage is not touched). Not modified here: the route-A stub 0x6F1B2200, the settings getter stub 0x6F1B4000, the loader, the clamp tail.

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Wrong slot index in the stub | tint in the wrong slot | I; simulator covers all 256 codes |
| Bad stub bytes or rel32 | hang or corrupt image on the first develop (the tint runs in every job) | I; disassembly and simulator before flashing |
| Identity multiply not bit-exact on the camera | tiny colour change in file-less slots | I (arithmetic exact); step 1 measures it |
| Gains above 1023 | clamp or wrap | U; stock clamps at 0x6F20291F; step 8 |
| Tint changes the exposure meter (LV and metering callers share the function) | exposure shift when a file sets a strong tint | U; step 6; ART 3 / 6 already live with it |
| ART 5 filter effect (D1) | tone change of ART 5 files that carry a WB section | by design |
| DESC op merge (3.3) | descriptor fields of a sibling lost | builder rule |

Rollback: hold OK at power-on with v25 / v26 alone in `DCOLYMP`; the site is pipeline code, not the updater path (0x6F1BB018, V). Set Picture Mode to a stock entry before flashing other firmware.

## 9. Effort

S: one 67-byte stub, three data ops, four descriptor fields, the shared builder (`--wb`), one simulator test, no loader work, no menu, no text.
