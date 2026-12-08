# Spec: issue #44 (SA-07), zebra threshold chosen by the owner: builds `e-p1-v26-sa-both3` (base), `e-p1-v26-zprobe-a` / `-b`, `e-p1-v26-zfile`, `e-p1-v26-zlvl`

Issue: https://github.com/Ilia/pen-ep-mods/issues/44 (SA-07, P2). Written 2026-12-08 from static research. Nothing is built, flashed or run on a camera.
Labels: **V** read from the bytes (address given) or a cited note, **I** inferred, **U** needs a camera measurement. Block-0 offset = address - 0x6F191420.
"Decide before build" items are open choices for the owner, not guesses. Scratch work (assembled sizes, byte diffs) is in
`scratchpad/research/44/` and is not part of the repo.

**Scope after 2.6.** `e-p1-v26-sa-both2` / `e-p1-v26` already ship ZEBRA OFF / LOW / NORMAL / HIGH = luma 250 / 235 / 220 (camera-passed
`e-p1-v26-sa-zebra`, 2026-12-07; NOTES.md). This spec is only what is left: **a threshold the owner can choose (finer steps or a number) and where it is set and stored.**
Zebra in ART (#124, T' = min(T, F[T] >> 2)) is a different feature that edits the same lines of the body: section 8 coordinates them.

## 0. Verdict

| Question | Answer |
|---|---|
| Feasible? | **Partly.** The body change that makes any threshold possible is small and certain (stage 0, effort **S**, -10 B in place). Choosing the number on the camera is the hard part: the stock menu engine only picks from a list (I), so a number needs a card file (stage F), a longer list (stage L) or a button + dial gesture (stage A, deferred). |
| Hook | None new. Two in-place edits inside `sa_body`: 26 B at 0x6F1B606B and 1 B at 0x6F1B5F2E. One 16 B table at 0x6F33BF90. |
| New setting, menu row, text, element, Fn value | **None** in stages 0 and F. Stage L adds value elements and texts (needs #89). |
| Persistence | Stage 0: baked table. Stage F: the card file. Stage L: setting 30 (already saved by the camera). Stage A: #92 field. |
| Effort | 0: **S**. F: **M** (needs #88). L: **M** (needs #89 M0 on a camera, paging **U**). A: **L** (needs #34, #87, #49, #92). |

## 1. Goal and acceptance (from the issue)

FR1 bounded zebra threshold presets with a documented preview-luma mapping, default consistent with the zebra implementation. FR2 existing behaviour and stored settings
unchanged when not selected; no new persistent setting unless needed. FR3 validate before changing state; bad input = safe fallback, never a partial change.
Issue note: verify full / limited luma range and never call the value "sensor clipping".

| Id | Criterion | Pass if (this spec) |
|---|---|---|
| AT1 | Brightness ramp; threshold changed; endpoints and reset; mode switch | For each level, the marked region of a ramp / grey card is monotonic (higher T = smaller region); T = 255 marks only Y = 255; reset (file removed, ALL RESET) returns 250 / 235 / 220; no stale marks after P to ART, MF to AF, menu and back |
| AT2 | Negative and fallback | Bad / absent / oversize file, card pulled, value out of range, face detection, menu, playback, magnify, HDMI: no hang, no other setting changed, 2.6 zebra levels in force |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; sa-both2 passes repeated (PEAKING, PEAKING LVL, ZEBRA, ART rows); `tools/photo_check.py` 0 errors, no magenta in any file |
| AT4 | Evidence | sha256 of stock and each build, the luma-range probe result (section 9, Z1-Z3), expected vs actual per level; unrun tests stay open |

Non-goals: sensor (RAW) clipping, a histogram, movie, other bodies, LUT management, an on-screen number entry widget (not in stock), zebra in ART (#124).

## 2. What exists (do not redo)

| Fact | Where | Label |
|---|---|---|
| ZEBRA row = setting 30, prm tag 0x81F1 (u8), values 0..3 = OFF / LOW / NORMAL / HIGH; value elements 788 (OFF), 789 (LOW), 790 (NORMAL) re-texted, 685 (HIGH) new; pop-up 683 at 0x6F33BE24 (360 B, 4 entries at y 38..134); row element 786; op-52 entry 0x6F4614F0; value record 0x6F4A5098 (taken over from dormant 266); labels GUI 156 / 371 / 213 / 370 | `build_sa.py` FEATURES, `builds/e-p1-v26-sa-both2.json` | V |
| `sa_body` 561 B at 0x6F1B5F00-0x6F1B6130 (block-0 0x24AE0), one op of sa-both2, entered by `jmp` from v25's 0x6F1B1F35 | sa-both2 op list | V |
| ZB read: tag 0x81F1, `extbu; cmp 4,d0; bcs; clr d0` (value >= 4 = off), stored at 0xAF1B1F14. The `cmp` immediate is the byte at **0x6F1B5F2E** (`a0 04`) | body bytes | V |
| Threshold ladder (26 B, 0x6F1B606B-0x6F1B6084, block-0 0x24C4B): `movbu (ZB),d0; mov 0,a2; cmp 1,d0; bne; mov 6,a2; cmp 2,d0; bne; mov 21,a2; cmp 3,d0; bne; mov 36,a2`. Bytes `fca8141f1baf 9a00 a001 c904 9a06 a002 c904 9a15 a003 c904 9a24`. **a2 = 256 - T**: 6 / 21 / 36 = T 250 / 235 / 220 | body bytes, assembled and compared | V |
| Cell test: `mov a2,d3; add Y,d3; lsr 8,d3` = 1 iff Y + a2 >= 256, i.e. Y >= T; a2 = 0 never marks. Works for a2 in 1..255 (T 255..1) | `sa.S` draw loop | V |
| Redraw key = `PK \| ZB << 2`; a change hides once, then re-shows. ZB up to 15 gives key <= 63, never 0xFF (the boot value) and never 0 unless both are 0 | `sa.S` | V |
| Stored values 1..3 are camera-saved and survive power-off and ALL RESET returns 0 | NOTES.md 2026-12-07 / 12-08 | V camera |
| The menu is list-driven: every row built here is `{value, element}` pairs (op-52) + a pop-up with one entry per value (3 records each). No numeric stepper found in the tables studied | `build_sa.py`, #89 s2 | I |
| Pop-up geometry: entry k at y = 38 + 32 k (slot), 54 + 32 k (name); a 5-entry page ends at y 182. Picture Mode's pop-up (element 363) pages 5 per page with the page size probably in the `{8,43,150,y,idx,2,5}` record | art filters README Q3; dump of element 683 | V layout, **U** paging of a custom pop-up |
| Free 2-character texts: 539-546 (GUI 595-602) and 549-557 are 10 B records `02 00 01 00 'A' '1' 00 00`, unreferenced (#89 s4.4); 538 (#58), 547-548 (#57), 536 (#30) are taken | block 1 read | V |
| Element table full (4,708 ids); new ids 4708-4807 only after #89 stage 0; its M0 camera step is not done | #89 | V / U |
| Mapping: marks use the **displayed 8-bit luma** of the live-view buffer `table[(idx+2) mod 3]`, not sensor data. P/A/S/M curve is the identity (flat curve 0x6F2FB774) so a clipped white reads >= 250 (camera: LOW marks clipped lamps). T = 250 / 235 / 220 = 98 / 92 / 86 % of 255. Full vs limited range, and the black level, are not measured | ART zebra README s3; #45 s4.2 | V (identity), **U** (range, black) |
| #124 (ART zebra) plans `T' = min(T, F[T] >> 2)`, F = u16[256] at the pointer in 0x601F4EE0, floor 160, as +40-60 B in a new `sa-both3` | `research_notes/E-P1 ART zebra/README.md` s5 | I |
| #45 (shadow marks) pairs the shadow limit with the zebra level: 5 / 20 / 35 = **255 - T = a2 - 1** | #45 s4.2 | V |

## 3. Design

### 3.1 Stage 0: one 16-byte table instead of the ladder (build `e-p1-v26-sa-both3`, behaviour identical to sa-both2)

`ZT[v]` (u8, v = ZEBRA raw value 0..15) holds **a2 = 256 - T**, 0 = no marks. Default `00 06 15 24 00 x12` (0, 6, 21, 36). The body reads it **through the uncached alias 0xAF33BF90**
(a later loader writes it at run time through the same alias, as #27 and #98 do for their tables; a cached read could be stale). A value >= 16 clamps to 0 (OFF) as today.

```
8:  movbu (ZB),d0        ; fc a8 14 1f 1b af
    mov   ZT,a0          ; fc dc 90 bf 33 af     ZT = 0xAF33BF90
    movbu (d0,a0),d0     ; f4 00
zslot: nop x10           ; cb x10  (free slot: #124 puts `call zinv,[],0` here (a far call, 7 B: `dd876518000000`, then 3 nops; #124 spec), it may change d0 = a2)
    mov   d0,a2          ; f1 e2
```
Assembled with `build/toolchain` (V): same 561 B, 26 B in place; the 16-B form leaves 10 B for `zslot`. (Without the slot the body is 551 B.) a0 is free here (loaded with the frame table
later, `mov FRAMES,a0`); d0 is reloaded by the next line.

### 3.2 Stage Z (probe, table only, no code): `e-p1-v26-zprobe-a`, `-b`
sa-both3 with only the ZT bytes changed, to settle the two **U** facts (range, black level) before anything is labelled in percent. Two builds, each one op:
**`e-p1-v26-zprobe-a`** LOW / NORMAL / HIGH = T 255 / 253 / 250 (ZT `00 01 03 06`); **`e-p1-v26-zprobe-b`** T 1 / 16 / 32 (ZT `00 FF F0 E0`).

### 3.3 Stage F (numeric, card file): `e-p1-v26-zfile`
`LOOKS/ZEBRA.TXT` (8.3 name `ZEBRA   TXT`, folder `LOOKS` already in the image, V #88 s4), ASCII, at most 64 B, **three decimal numbers = T for LOW, NORMAL, HIGH**, separated by any of
space, comma, CR, LF: `250 235 220` is the built-in default. Rules (all or nothing, FR3): exactly three numbers, each **160..255** (160 is #124's floor), no other character except the
separators; else the file is ignored and ZT keeps its baked bytes. On success: `ZT[1..3] = 256 - n` written through 0xAF33BF91-93 in one pass, after validation of all three.
The loader is a #88 job (next free id after J7; proposed **J8**, BOOT and RELOAD, mov task only, R1). No card or no file = the baked table = 2.6 behaviour (V by design). The row keeps its labels LOW / NORMAL / HIGH.
Parser: C in the #84 image, estimate 150 B (I), budget 192 B.

### 3.4 Stage L (finer steps in the menu): `e-p1-v26-zlvl`
The ZEBRA list grows from 4 to N values. Raw 1..3 keep their meaning (250 / 235 / 220: stored settings stay valid); raw 4.. are new levels. Proposed table (decide D2):

| raw | 0 | 4 | 1 | 5 | 6 | 2 | 7 | 8 | 3 |
|---|---|---|---|---|---|---|---|---|---|
| T | off | 254 | 250 | 245 | 240 | 235 | 230 | 225 | 220 |
| a2 | 0 | 2 | 6 | 11 | 16 | 21 | 26 | 31 | 36 |
| label | OFF | 99 | 98 | 96 | 94 | 92 | 90 | 88 | 86 |

Labels are **% of full-scale preview luma, 2 characters** so they fit the free 10 B text records 539-546 (rewritten in place; the 4 old labels LOW / NORMAL / HIGH become numbers too, a mixed list reads badly: D3).
Pop-up order is the list order (descending T). Pop-up: `3 + 3 N` records of 24 B (N = 9: 720 B) at a new address, element-table slot 683 re-pointed (0x6F45B4B8, block-0 0x2CA098), value list and op-52 list re-issued
(`{1,0,value,element,0}` 12 B each; entry 0x6F4614F0 +4 list, +8 count; value record 0x6F4A5098 +4 list, +12 count), value elements 788 / 789 / 790 re-texted (edit +8 of each record), 685 and the new ones cloned
from 790 with ids from #89. A single page holds 5 entries (OFF + 4 levels); more needs paging (**U**, D4). Everything else of the sa-both2 ZEBRA row is unchanged. The pop-up, element and list ops of sa-both2 become dead data (they stay, the merge replaces only the pointers).

### 3.5 Stage A (numeric, on the camera): not in this spec's build list
A key + dial gesture (hold a button, turn the dial; #34 hooks 0x6F3BE890 / 0x6F3BE97E / 0x6F3C63B8, held-key byte 0x601E5CE0) adjusts T in steps of 1 or 5 and shows a toast "ZEBRA 238" (#49 text widget); the three T are kept in a #92 field
(proposal **F3**: bytes {T_low, T_norm, T_high, 0}, 0 = default) and copied into ZT on change and at start. Needs #34 + #87 + #49 + #84 + #92 (none built): **effort L, decide after stage F is on the camera (D1).**

### 3.6 Where it fits with #50's OVERLAYS row (owner decision 2026-12-08)
OVERLAYS is an on / off list of overlays saved in #92 F0. **ZEBRA stays its own row**: its OFF value is the on / off switch and its level is the threshold; a second on / off in OVERLAYS would be two writers of one state. If the owner wants a ZEBRA
entry in OVERLAYS anyway, the entry needs a remembered level (a #92 field, F4 proposal) and ZEBRA's OFF must follow it (D5).

## 4. Patch sites

Base: `builds/e-p1-v26-sa-both2.json` (never edited). Each new spec is that list with the op(s) below replaced or added; nothing outside these bytes changes.

| # | Stage | Address | Block-0 | Stock (sa-both2) -> new | Size |
|---|---|---|---|---|---|
| 1 | 0 | 0x6F1B606B | 0x24C4B | `fca8141f1baf 9a00 a001 c904 9a06 a002 c904 9a15 a003 c904 9a24` -> `fca8141f1baf fcdc90bf33af f400 cb x10 f1e2` | 26 B in the body op (561 B, `expect` = stock body) |
| 2 | 0 | 0x6F1B5F2E | 0x24B0E | `04` -> `10` (clamp to 16) | 1 B |
| 3 | 0 | 0x6F33BF90 | 0x1AAB70 | 0xFF x16 -> `00 06 15 24 00 00 00 00 00 00 00 00 00 00 00 00` | 16 B, new op, `expect` 16 x 0xFF |
| 4 | Z | 0x6F33BF90 | 0x1AAB70 | zprobe-a: `00 01 03 06` + 12 x 00 (T 255 / 253 / 250); zprobe-b: `00 FF F0 E0` + 12 x 00 (T 1 / 16 / 32) | 16 B (replaces row 3) |
| 5 | F | job J8 row in #88's table, parser in the #84 image | in `core_cold` | 0xFF -> code | <= 192 B at 0x6F336700-0x6F3367BF, about 12 B of #88's 512 B; no RAM |
| 6 | L | 0x6F33BFC0-0x6F33C4FF | 0x1AABA0 | 0xFF -> pop-up (720 B), value list (10 B), op-52 list (108 B), 5 new value elements (48 B each), end records | <= 1,344 B, about 1,100 used |
| 7 | L | element slot 683 (0x6F45B4B8) and slots of the new ids | 0x2CA098 | pop-up pointer; new-id slots only after #89 stage 0 (table at 0x6F4C9000) | 4 B each |
| 8 | L | op-52 entry 0x6F4614F0 (+4, +8), value record 0x6F4A5098 (+4, +12) | 0x2D00D4 / D8, 0x313C7C / 84 | list pointers and counts N | 16 B |
| 9 | L | block-1 texts 539-546 (0x21F042 + 10 k) | block 1 | `A1`..`A8` -> `99`..`88` (10 B each, same length); `expect` the stock record | 80 B |
| 10 | all | FIRMWARE digit ops | as sa-both2 | version digit as the base | - |

Free-space checks (2026-12-08, after `git pull` at 5be0a9e; README "Claimed free space" and every file of `docs/specs/` read): 0x6F33BF90-0x6F33C7FF is 0xFF in stock, named only by #105 as a candidate ("screen-aids reservation", it asks the screen-aids owner, so this spec is that owner)
and by no row of the README table; sa-both2's last op ends at 0x6F33BF8C (V, op list). This spec takes **0x6F33BF90-0x6F33BF9F** (stage 0) and, for stage L only, **0x6F33BFC0-0x6F33C4FF**; **0x6F33C500-0x6F33C7FF stays free** (#105's fallback). 0x6F336700-0x6F3367BF: unclaimed (#92 ends at 0x6F3366FF, #46 starts at 0x6F336800; #84 D10 names the window as a spill area, so it is a *share* with #84, D6).
The sa-both2 body run 0x6F1B5F00-0x6F1B6131 is edited in place (no growth). #45 / #41 / #10 claims above 0x6F1B6132 are untouched.

## 5. Builder and tests

1. `research_notes/E-P1 zebra threshold/build_sa3.py <out-dir>` (about 60 lines, pattern of `build_sa.py`): read sa-both2, assert the 26 B + 1 B stock bytes of op "sa_body" (`expect`), assemble `src/sa3.S` (= `sa.S` + the lines of 3.1 + `.set ZT`), assert the new body length = 561, replace the op, add the ZT op, `tools/make.py apply` + `verify`. Stage Z / F / L take `--zt` / `--list` options (`zprobe-a`, `zprobe-b`); hard stop on any failed assert. Do not edit `sa.S`, `build_sa.py`, or any pinned list.
2. pytest `test/test_build_sa3.py`: the list equals sa-both2 in every op but the body op, plus the ZT op; the body differs from sa-both2's only inside the 26 B of row 1 and the 1 B of row 2 (byte-by-byte diff); ZT bytes; ZT range 0xFF in stock and in all ops of `builds/*.json`; no overlap with any README row (parsed); `.set ZT` equals the builder constant; every `expect` holds; stage L: the pop-up decodes (el.py parser) to N entries, every pointer resolves, labels decode to the table above, the old four texts differ only in 2 characters.
3. Simulator (`test/run.sh` pattern, `mn10300-elf-run`; add the region 0xAF330000 for ZT): extend `harness.c` model with `bias[16]`. Sweep ZB 0..15 and 16, 17, 255 x PK 0..3 x Y in {T-1, T, T+1, 0, 255} for every table entry, random tables; plane bytes, palette, show/hide sequence, key change hides once, d2/d3/a2/a3/sp preserved, every refusal unchanged. **Differential**: with the default table, plane equals `sa.S`'s on 100 random frames x PK x ZB 0..3, and ZB >= 4 gives no zebra marks. ZT written after boot through 0xAF is seen on the next pass. Stage F: parser against a C model on 2,000 random and mutated files (separators, 159 / 160 / 255 / 256, leading zeros, 64 B and 65 B, empty, binary): all-or-nothing, never a partial write.
4. Mutation (CLAUDE.md): text mutator over the new `sa3.S` lines (constants +/-1, `cmp 16`, ZT address digits, branch senses, `add`, the `mov d0,a2`), `build_sa3.py` and the parser with the AST mutator or mutmut. Target: all killed; each survivor named as a missing test (write it) or an equivalent mutant with the reason. Expected equivalents: none in the body (the clamp 16 is killed by ZB = 15 / 16, the table address by the random-table test); in the parser the `<=` / `<` of the 160 bound is killed by 159 / 160. **Not run: nothing is built.**
5. CRAP (threshold 30): `build_sa3.py` functions <= 10 complexity at full branch coverage; parser <= 8 (`zt_parse` splits `num` and `check`). Assembly has no CRAP tool (say so in the report). **Not measured.**

## 6. Camera test checklist (first flash is stock or a pinned build; one stage per flash; owner)

| # | Do | Pass if |
|---|---|---|
| Z1 | Flash `e-p1-v26-zprobe-a`. P mode, MF, ZEBRA LOW / NORMAL / HIGH. A clipped white lamp or window | LOW (T 255) marks only the clipped core, NORMAL (253) and HIGH (250) grow. If LOW marks nothing: Y never reaches 255 (limited range or a tone curve): record the largest level that marks |
| Z2 | Flash `e-p1-v26-zprobe-b`. Lens cap on, face detection off, LIVE VIEW BOOST OFF, ZEBRA LOW / NORMAL / HIGH | LOW (T 1): if the whole picture marks the black level is >= 1 (noise floor); NORMAL (16): all marked = limited-range black near 16; HIGH (32). Record the smallest level that marks everything: this is the black level for #45 D2 and for the percent labels |
| Z3 | Same, a grey card at EV -2 .. +2 | marked area grows monotonically as T falls |
| S0 | Flash sa-both3. ZEBRA LOW / NORMAL / HIGH on the same scene as sa-both2 (side-by-side photos of the LCD) | identical marked areas; PEAKING, PEAKING LVL, ART rows, power cycle, ALL RESET as sa-both2 |
| F1 | zfile, no `ZEBRA.TXT` on the card | as S0 |
| F2 | `ZEBRA.TXT` = `250 235 220` | as S0 |
| F3 | `255 250 240` (then `200 190 180`) and restart | LOW / NORMAL / HIGH follow the numbers (Z1 scene), still monotonic |
| F4 | Bad files: `300 250 240`, `150 140 130`, `250 235`, `abc`, 100 B of text, 0 B, a name in lower case; card pulled after boot | each: built-in levels, no hang, live view runs, other settings unchanged |
| F5 | File edited on a computer, card back in, restart | new numbers (reload without restart: U, #88 RELOAD) |
| L1 | zlvl: Custom A > ZEBRA | list of N entries, labels numeric, OFF default; 5 entries on one page, no glitch; with 6+: paging works (**U**) or the build stops at 5 |
| L2 | Pick each level, power cycle, ALL RESET | kept; ALL RESET returns OFF; stored raw 1..3 from a sa-both2 card still mean 250 / 235 / 220 |
| R | Shoot RAW+JPEG with zebra at three levels, `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"`; `docs/camera-checklist.md` rows 1-13; FACE DETECT on, MENU, playback, magnify, movie button, HDMI; hold OK at power-on | 0 errors, no magenta in any file, no hang, updater runs |

Regression list: rows 1-13, the sa-both2 and rc4 passes (PEAKING colour and level, ZEBRA in every ART slot), start-up time, live-view cadence with PEAKING + ZEBRA on (phone 60 fps video vs sa-both2: the table adds 4 instructions per pass, none per cell).

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Cached read of a table written at run time | stale threshold | I; the body reads through 0xAF (tested by "write after boot") |
| Percent labels read as sensor clipping | owner misreads | I; label rule D3, release note says "preview luma" |
| Limited-range buffer (black near 16, white near 235) | levels above 235 never mark | **U** (Z1, Z2); then the table moves, the mechanism does not |
| Custom pop-up over 5 entries | menu glitch | **U** (L1) |
| File parser reads past the buffer | hang | host-tested; 64 B cap, #88 `SD_BUF` bounds |
| #124's step runs on a bad F pointer | wrong T | in #124's spec; here `zslot` is a plain call, floor 160 |

Rollback: power off, hold OK at power-on with the previous file on the card (the updater runs before any of this code; the body runs only in live view after the update decision, V screen-aids README). Pinned `sa-both2`, `v26`, `sa-zebra` stay untouched. Delete `ZEBRA.TXT` to get the built-in levels.

## 8. Cross-spec points

| Point | Clash | Resolution |
|---|---|---|
| **#124 (ART zebra) edits the same lines** | both rewrite the threshold block of `sa_body` (a new `sa-both3`) | **One `sa-both3`, built once**: this spec's stage 0 (table + `zslot`) is the common base; #124 adds `e-p1-v26-sa-zinv` on top: `call zinv,[],0` in `zslot` (5 B), `zinv` outside the body (needs 40-60 B; room 0x6F1B6132+ only after #45 / #41 settle, or the #124 claim), computing `T = 256 - a2`, `T' = min(T, F[T] >> 2)`, floor 160, `a2 = 256 - T'`, skipping a2 = 0. With ZEBRA.TXT or a longer list, T' follows the chosen T for free. #124 must not re-edit the ladder bytes |
| #45 shadow marks | sets the shadow limit from ZB with its own ladder (5 / 20 / 35) | with ZT the limit is **a2 - 1** (-1 when a2 = 0 = off), read from the same register, no second table. #45's stack local keeps its place. Shadows are not inverted by #124 |
| #10 / #41 growth of `sa_body` | merged sa.S about 1,134 B | this spec adds 0 B (in place, 561 B); the merged source carries the 3.1 lines unchanged |
| #50 OVERLAYS and #92 | zebra on / off | section 3.6; no #92 field in stages 0, F, L |
| #88 | job id, `SD_BUF` | J8 (stage F), no request of its own |
| #89 | element ids, texts 539-546 | stage L asks #89 for 5 element ids in the screen-aids share 4780-4807 and the eight texts; takes none before M0 passes |
| #84 | `core_cold` window | stage F shares 0x6F336700-0x6F3367BF with #84's spill use (#86 D10) |
| Start-up stub 0x6F1B1A00 | identical in every part | unchanged (copy of sa-both2's) |

## 9. Decide before build

| Id | Decision | Options / default |
|---|---|---|
| D1 | Which UI first | **F (file)** after stage 0 and the probe (default: no menu risk, no element ids); L only if the owner wants it on the camera; A later |
| D2 | Level list for L | the 9-row table of 3.4 (default) or a shorter one that fits one page (OFF + 4: 250 / 240 / 235 / 220 or similar) |
| D3 | Label style | percent in 2 characters (fits free text records), or luma 3 digits (needs block-1 free space, #89 D5), keep LOW / NORMAL / HIGH for the old three (mixed list) |
| D4 | More than 5 entries | paging (U, camera L1) or stop at 5 |
| D5 | ZEBRA entry in OVERLAYS | no (default) or yes with a #92 field for the remembered level |
| D6 | Parser window | 0x6F336700-0x6F3367BF in `core_cold` (default) or the sa data run 0x6F33C500-0x6F33C5FF |
| D7 | File bounds | 160..255 (default, #124's floor) or 128..255 |
| D8 | Default after the probe | keep 250 / 235 / 220 (default) or move if Z1 / Z2 show limited range |
| D9 | File name | `LOOKS/ZEBRA.TXT` (default, next to `ASPECT.TXT`) or a new folder |

## 10. For `docs/specs/README.md` (the coordinator adds these)

Cross-spec clashes:

- **Zebra threshold block of `sa_body` (#44, #124, #45):** one `sa-both3`. #44 stage 0 replaces the 26 B ladder at 0x6F1B606B (block-0 0x24C4B) with a table read (`ZT`, 0xAF33BF90, a2 = 256 - T) and a 10 B `zslot` for #124's call; the clamp byte 0x6F1B5F2E becomes 16. #124 uses `zslot`, #45 reads the shadow limit as a2 - 1. Nobody else edits those bytes.
- **`ZT` 0x6F33BF90-0x6F33BF9F (16 B, read through 0xAF33BF90):** written only by the build, the #44 `zfile` loader and (stage A) the #92 copy step.
- **File `LOOKS/ZEBRA.TXT`** is read only by #88 job J8 (#44); three numbers 160..255.

Claimed free space:

| Range | Spec |
|---|---|
| 0x6F33BF90-0x6F33BF9F (16 B, `ZT`; RAM through 0xAF33BF90), in place 0x6F1B606B-0x6F1B6084 (26 B) and 0x6F1B5F2E (1 B) inside `sa_body`; no element, setting, text, Fn value or palette entry | #44 zebra threshold stage 0 (`e-p1-v26-sa-both3`, `e-p1-v26-zprobe-a` / `-b`) |
| 0x6F336700-0x6F3367BF (192 B parser, shared window with #84 `core_cold`; about 12 B of #88's job table row J8); no RAM | #44 stage F (`e-p1-v26-zfile`) |
| 0x6F33BFC0-0x6F33C4FF (1,344 B: pop-up, lists, value elements; about 1,100 used), element-slot edits (683 and the new ids), op-52 entry 0x6F4614F0, value record 0x6F4A5098, texts 539-546 in place, 5 ids from #89's 4780-4807 | #44 stage L (`e-p1-v26-zlvl`) |
