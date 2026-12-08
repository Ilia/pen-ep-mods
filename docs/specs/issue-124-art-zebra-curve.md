# Spec: issue #124, zebra in ART marks the sensor level, not the finished look: build `e-p1-v26-sa-zinv` (+ `-w`, `-m6` variants), on top of #44's `e-p1-v26-sa-both3`

Issue: https://github.com/Ilia/pen-ep-mods/issues/124 (follow-up to #123, 2.7). Written 2026-12-09 from static research. Nothing is built, flashed or run on a camera.
Labels: **V** read from the bytes (address given) or a cited note, **I** inferred, **U** needs a camera measurement. Block-0 offset = address - 0x6F191420.
"Decide before build" items are open choices for the owner, not guesses. Scratch work (disassembly helpers, `zinv.S`, the simulator rig, mutants) is in
`scratchpad/research/124/` and is not part of the repo; the 25 lines of `zinv.S` are in section 3.2 so nothing has to be re-derived.
The issue title says "measures sensor clipping, not the finished look"; the body and the 2.6 release notes say the opposite (zebra reads the finished look). The body is right: suggest retitling to "Zebra in ART measures the finished look, not the sensor".

## 0. Verdict

| Question | Answer |
|---|---|
| Feasible? | **Yes**, with no new buffer and no new setting. The finished-look zebra becomes a sensor-level zebra by moving the threshold, not the pixels: displayed threshold = the look's own curve applied to the chosen level. Effort **S** (53 B of new code, 1 call site of 10 B), **M** counting the camera runs. |
| Hook | `zslot`, the 10 B slot that #44 stage 0 leaves in `sa_body` at **0x6F1B6079** (block-0 0x24C59): `call zinv,[],0` + 3 nops (7 + 3 B). `zinv` is 53 B at **0x6F33C600**. |
| Reads | The ISP table-A source pointer **0x601F4EE0** -> `u16[256]`, 10-bit output (V). Same data for built-in looks, `LOOKS/ART*.LUT`, #119 `Lnnnn.LUT`, #27 and #26 reloads: they all end in the stage-2 curve tables. No per-slot table, no event hook. |
| Not needed | A curve inverse. The test is "displayed Y >= F[T] >> 2" (F monotonic, V), one table read. The research note's `T' = min(T, F[T] >> 2)` is exactly this. |
| Depends on | **#44 stage 0** (`sa-both3`: `ZT` table + `zslot`). Not buildable without it. |
| Open (**U**) | (1) 0x601F4EE0 is the live-view job's pointer while live view runs; (2) table A is the luma curve and `F >> 2` is the displayed Y; (3) ART 5 grain / mono path leaves enough margin (variant `-m6`); (4) P/A/S/M with non-default contrast moves the zebra (D1). All four are answered by one camera session (section 6). |

## 1. Goal and acceptance (from the issue)

Zebra marks the same sensor level in every ART slot as it does in P/A/S/M: with a look whose curve ends at 206-224, HIGH / NORMAL / LOW must still mark a blown-out area (issue: "HIGH should then mark in every slot").
Open points named in the issue: pointer current during live view, table A is the luma curve, glow and grain after the curve stay uncovered.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Blown-out lamp or window (clipped in P mode at ZEBRA LOW), `LOOKS/ART1-6.LUT` on the card | In every ART slot 1-6, LOW, NORMAL and HIGH mark that area. Marked area grows LOW -> NORMAL -> HIGH |
| AT2 | Same scene without `LOOKS/` (built-in looks) | Marks at least as large as 2.6 in every slot, same order LOW < NORMAL < HIGH |
| AT3 | P/A/S/M, Picture Mode Natural, contrast 0 | Marked area identical to `e-p1-v26-sa-both3` / 2.6 (F is the identity: T' = T, V computed) |
| AT4 | Change look while zebra runs (dial ART 1..6, Fn film look, #26 reload when built) | Marks follow within about 1 s, no stale region, no hang |
| AT5 | Negative | Face detection, menu, playback, magnify, HDMI, card pulled, `LOOKS/` bad file: no hang, no other setting changed, zebra still drawn with the 2.6 level when no curve is found |
| AT6 | Regression | `docs/camera-checklist.md` rows 1-13; PEAKING / PEAKING LVL / ZEBRA rows; `tools/photo_check.py` 0 errors, no magenta in any file |
| AT7 | Evidence | sha256 of stock and each build, a table of marked / not marked per slot x level x look source, sim test output, mutation list |

Non-goals: sensor (RAW) histogram, glow (ART 2) and grain (ART 5) acting after the curve, vignette (#113) acting after the curve, shadow marks (#45), other bodies.

## 2. What exists (do not redo)

| Fact | Where | Label |
|---|---|---|
| Cause: zebra reads the on-screen buffer `table[(idx+2) mod 3]` holding the finished ART image; look files end at 224 / 224 / 218 / 206 / 207 / 222 (ART 1-6, curve[255] >> 2, from `tools/epm2mod_luts.py` fits; which files are on the owner's card is **U**); HIGH is 220. No pre-look buffer exists (the ISP applies the curve before frames reach RAM) | `research_notes/E-P1 ART zebra/README.md` s2-s4, `docs/releases/e-p1-v2.6.md` Notes | V (camera pattern fits), I (white points) |
| Zebra test per cell: `mov a2,d3; add Y,d3; lsr 8,d3` = 1 iff Y + a2 >= 256, **a2 = 256 - T**, a2 = 0 never marks; a2 is set once per draw pass at label `8:` | `sa.S` draw loop | V |
| #44 stage 0 (committed spec): ladder at 0x6F1B606B (26 B) becomes `movbu (ZB),d0; mov ZT,a0; movbu (d0,a0),d0; zslot: nop x10; mov d0,a2`; `ZT` 16 B at 0x6F33BF90 read through 0xAF33BF90; clamp byte 0x6F1B5F2E = 16. **zslot is at 0x6F1B6079 (= 0x6F1B606B + 6 + 6 + 2), 10 B** | `issue-44-zebra-threshold.md` 3.1, 4 | V (assembled there) |
| Stage-2 tone curve builder **0x6F1FA4C6** (called once per job from 0x6F1F9852). By mode code (jump table 0x6F3031B4, entries for 69-74 and 78-83 are the same six cases): ART 2 (code 69 / 78) 0x6F2FE374, ART 1 (70 / 79) 0x6F2FE574, ART 3 (71 / 80) 0x6F2FE774, ART 4 (72 / 81) 0x6F2FE974, ART 6 (73 / 82) 0x6F2FEB74, ART 5 (74 / 83) 0x6F2FF374 when job byte c34 == 2 (live view), else a flat curve. Each table is `u16[256]`, 0..1023, never falling. The case address is read by me from the jump table | disassembly of 0x6F1FA4C6-0x6F1FA68D; table dump | V |
| The builder composes the table with one of three equal near-identity 1024-entry tables (0x6F2FF586 / FD86 / 0586; the three are byte-equal) into the RAM buffer **0x601F6898** (`F[i] = B[curve[i]]`), **unless** a u16 of the job (+24) is below the first threshold (2816 at 0x6F2FF574 / 57A / 580), in which case it returns the raw curve table pointer. Either way the result is `u16[256]`, 10-bit | 0x6F1FA640-0x6F1FA68D | V (code), I (what the +24 value is) |
| The caller stores the returned pointer at **0x601F4EE0** (`mov a0,(224,a1)` at 0x6F1F9859, a1 = job block, 0x601F4E00 per the research note) | 0x6F1F9852-0x6F1F9859 | V |
| 0x6F1F47FA (called from 0x6F1F2CAA when the ISP is programmed) reads **(0x601F4EE0)**, skips it when 0, and copies 256 u16 into ISP table A (0x9B610000 + 4 i). It re-uploads when the pointer changed **or** when it equals 0x601F6898 (the composed buffer; content may change under the same pointer). Table B pointer is 0x601F4EE4, further tables 0x601F4EE8... | 0x6F1F47FA-0x6F1F4838 | V |
| Flat curve 0x6F2FB774 composed: `F[i] >> 2 == i` for every i 0..255, F[255] = 1023. The sixteen curves 0x6F2FB774 + 0x200 k (I: the P/A/S/M contrast / Picture Mode ladder) give `F[T] >> 2` for T = 220 / 235 / 250 / 255 of 218 / 230 / 250 / 255 (k = 1), 216 / 232 / 249 / 255 (k = 3), down to 207 / 225 / 247 / 255 (k = 10); brighter ones (k = 5: 245 / 254 / 255 / 255) leave T unchanged | computed from b0.bin | V |
| Look files write the slot tables above (cached address and its 0xAF alias) in the loader (v25 `loader6.s`, #119 `loader7`, #27 APPLY, #26 reload); a look file's curve is `u16[256]` 0..1023 never falling, required | `E-P1 SD loader/release-2.3/loader6.s`, #26 s2, #119 s2 | V |
| Curves are rebuilt every job, so a changed table shows in the next job's F and the next ISP upload | `E-P1 SD loader/buffered-path.md` 134, #26 s2 | V |
| Peaking works in all ART slots; zebra HIGH (rc4, owner): ART 1, 6 good, 2, 3, 4 few marks, 5 none | ART zebra README | V camera |
| Free space and element/setting tables: this spec adds none (no element, setting, text, Fn value, palette entry, RAM byte) | | V |

## 3. Design

### 3.1 Rule

Per draw pass, after `ZT` gave `a2 = 256 - T` (T = the chosen level, 0 = off):

```
if a2 == 0: leave 0
p = *0x601F4EE0 ; if (p >> 28) != 6: leave a2          # null, or not a 0x6xxxxxxx RAM pointer
T = 256 - a2
c = max(F[T] >> 2, 160)                                 # F = u16[256] at p; floor 160
if c < T: a2 = 256 - c                                  # T' = min(T, c)
```
So `T' = min(T, max(F[T] >> 2, 160))`, marks the pixels whose displayed Y is at least what the look makes of sensor level T. Properties (all **V**, simulator-checked in 3.4): output T' is always in [min(T,160), T]; T' = T for the flat curve and for any curve brighter than the identity (never fewer marks than 2.6); a bad pointer or a bad table can lower T to 160 at worst, never above T. a2 is recomputed on **every draw pass** (every 2nd pass once shown; the redraw key is not involved): a look change, a #26 reload or a #27 APPLY needs no event, the next pass reads the new F. Cost: about 20 instructions per pass, none per cell.

Illustrative T' (I, linear curve with white point w): w = 207 (Tri-X-like, ART 5): LOW / NORMAL / HIGH = T 250 / 235 / 220 -> T' 202 / 190 / 178; stock-image ART 4 (white 214): 211 / 203 / 195. The real values come from the owner's files (**U**).

**ART 5 (B&W, curve ends 206-207):** same rule, no special case. LV path: code 83 / 74 with c34 == 2 picks 0x6F2FF374 (V), so the Tri-X file's curve is in F. The grain blend runs after the curve (hardware blend 0x6F5666E1, weights 256 / 256, art task 0x6F534C64, V from the ART zebra note) and may speckle the marks near the threshold (U). Variant `-m6` lowers T' by 6 inside the changed branch only (P/A/S/M and bright curves stay bit-identical), for the owner to judge on a grainy scene (D2).

### 3.2 `zinv` (53 B, assembled with `build/toolchain`, V)

In: d0 = a2. Out: d0 = a2'. Clobbers d0, d1, a0, a1 only; `call zinv,[],0` / `retf [],0`; no stack, no RAM.

```
	.set	FPTR, 0x601F4EE0
	.set	FLOOR, 160
zinv:	cmp	0,d0
	beq	zret              /* off: leave 0 */
	mov	(FPTR),a0
	mov	a0,d1
	lsr	28,d1
	cmp	6,d1
	bne	zret              /* null / not 0x6xxxxxxx: keep T */
	mov	256,d1
	sub	d0,d1             /* d1 = T */
	mov	d1,a1
	add	d1,d1
	movhu	(d1,a0),d1        /* F[T], 10 bit */
	lsr	2,d1
	cmp	FLOOR,d1
	bcc	1f
	mov	FLOOR,d1
1:	cmp	a1,d1
	bcc	zret              /* F[T]>>2 >= T: keep T */
	mov	256,d0
	sub	d1,d0             /* d0 = 256 - T' */
zret:	retf	[],0
```
Bytes (53): `a000c830fca0e04e1f60f1d1f8c51ca506c9212d0001f101f1e5e5f494f8c502fac9a000c6052da000f195c6072c0001f104de0000`.
Variants: `-m6` adds `add 6,d0` after `sub d1,d0` (55 B); `-w` (diagnostic, 51 B) replaces `mov 256,d1; sub d0,d1` by `mov 255,d1` so every level marks the look's own white point, F[255] >> 2 (ignores T; used only if AT1 fails, section 6 step 6).

### 3.3 Call site

`call zinv,[],0` to a far target assembles to the 7-byte `dd` form, not 5 B (V: every far `call` in `sa_body` is `dd`). #44's "5 B" is wrong but harmless: 7 + 3 nops = the 10 B slot. With zslot at 0x6F1B6079 and zinv at 0x6F33C600: displacement 0x186587, bytes **`dd 87 65 18 00 00 00 cb cb cb`** (linked and read back, V).

### 3.4 What the simulator proved (V, scratch rig: `mn10300-elf-run`, 10 curves x 256 inputs + null + 0xAF pointers)
Curves: flat, the six stock ART curves composed with the B table, a linear w = 207, a "dark" curve (floor), a bright curve (T kept). All outputs equal the Python model. 15 hand mutants of `zinv.S` (floor +/-1, `cmp 0` / `beq`, `lsr 28` / `cmp 6` / `bne` of the pointer test, `mov 256` / `255`, `sub` / `add`, `lsr 2` / `3`, both `bcc`, the final `sub`) were all killed. The rig is a 40-line asm file plus a generator; it is not in the repo yet (section 5).

## 4. Patch sites

Base: `builds/e-p1-v26-sa-both3.json` (built from #44 stage 0; never edited). New spec `e-p1-v26-sa-zinv` = that list with the rows below added; `-w` and `-m6` differ only in the `zinv` bytes.

| # | Address | Block-0 | Stock (sa-both3) -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F1B6079 | 0x24C59 | inside the `sa_body` op (561 B at 0x24AE0, `expect` = the sa-both3 body): `cbcbcbcbcbcbcbcbcbcb` -> `dd876518000000cbcbcb` | 10 B (replace the body op with the edited 561 B) |
| 2 | 0x6F33C600 | 0x1AB1E0 | new op, `expect` 53 x 0xFF -> `zinv` (bytes in 3.2) | 53 B; claim 64 B (0x6F33C600-0x6F33C63F) |
| 3 | version digit ops | as sa-both3 | unchanged | - |

Free-space check (2026-12-09, after `git pull` at 62437a3; every file of `docs/specs/` and the README "Claimed free space" read): 0x6F33C600-0x6F33C63F is 0xFF in stock, no op of any of the 75 `builds/*.json` overlaps it (parts / new lengths counted, V scan +-0x20 B), and no 32-bit word in block 0 points into 0x6F33C5C0-0x6F33C660 (V scan, both aliases).
It lies inside the "screen-aids reservation 0x6F33B800-0x6F33C800" (#44 owns it). Taken by #44: 0x6F33BF90-9F (ZT), stage L 0x6F33BFC0-0x6F33C4FF; #44 D6 may use 0x6F33C500-0x6F33C5FF; #105 names 0x6F33BF90-0x6F33C7FF as a fallback; #27 starts at 0x6F33C800. This spec takes **0x6F33C600-0x6F33C63F only**, which leaves 0x6F33C500-0x6F33C5FF (#44 D6) and 0x6F33C640-0x6F33C7FF (448 B, #105 fallback) free. 0x6F33BFA0-0x6F33BFBF (32 B) is too small for `zinv`. Not in the seg A tail (0x6F4BE850+, being probed) and not in the 0x6F5CC830+ scratch RAM.

## 5. Builder and tests

1. `research_notes/E-P1 ART zebra/build_zinv.py <out-dir>` (about 60 lines, pattern of `build_sa.py`): read `builds/e-p1-v26-sa-both3.json`, assert the `sa_body` op has `cb x10` at body offset 0x179 (`expect`), assemble `src/zinv.S` with `build/toolchain`, link at 0x6F33C600 against the body at 0x6F1B5F00 so the call bytes come from the linker, assert zinv length 53 (55 / 51 for the variants) and the call bytes `dd876518000000cbcbcb`, write `builds/e-p1-v26-sa-zinv.json` (+ `-w`, `-m6`), `tools/make.py apply` + `verify`. Hard stop on any failed assert. Do not edit `sa.S`, `build_sa.py`, `build_sa3.py` or any pinned list.
2. pytest `test/test_build_zinv.py`: the list equals sa-both3 in every op but the body op (diff only in the 10 B of row 1) plus the zinv op; zinv bytes equal the table in 3.2 (and a hash); range 0xFF in stock and in all ops of `builds/*.json`; no overlap with any README row (parsed); `expect` holds; variants differ from the main build only inside the zinv op.
3. Simulator (`research_notes/E-P1 ART zebra/test/run.sh`, rig as `E-P1 screen aids/test`): `ztest.S` + generated `.hword` data for >= 10 curves (flat, six stock ART composed, linear w = 207, dark, bright, monotonic random curves, curve with F[T] = 1023 and 0), pointer cases null, 0xAF1B6898, 0x7F000000 (all kept T), 0x60xxxxxx (used), inputs a2 = 0..255, compare d0 with the Python model, and check d2 d3 a2 a3 sp preserved (`call ... ,[],0` must not touch them). **Differential:** the sa-both3 body with `zslot` = nops vs with the call and a flat curve: plane bytes equal on 100 random frames x PK x ZB 0..3. Run the 15 mutants of 3.4 plus: `bne` -> `bra` in the pointer test, floor compare `bcc` -> `bhi`.
4. Mutation (CLAUDE.md): text mutator over `zinv.S` and the call bytes; AST mutator or mutmut over `build_zinv.py`. Target all killed. Expected equivalents: none known; `cmp FLOOR / bcc` with a curve whose F[T] >> 2 is exactly 160 needs a test case (add it). **Not run in the repo: nothing is built; the 15-mutant run above is scratch.**
5. CRAP (threshold 30): `build_zinv.py` functions <= 8 complexity at full branch coverage. Assembly has no CRAP tool (say so in the report). **Not measured.**

## 6. Camera test checklist (owner; one flash per row; first flash is `sa-both3` or a pinned build)

| # | Do | Pass if |
|---|---|---|
| 0 | On 2.6 (no build): P mode, MF, ZEBRA HIGH; a clipped lamp. Then each ART slot with `LOOKS/` as shipped, then with `LOOKS/` removed | Baseline table: P marks, ART with files marks little or nothing, ART without files marks (the issue's quick check; confirms the cause) |
| 1 | Flash `e-p1-v26-sa-both3` (#44 stage 0), same scene | identical to step 0 in P and ART (no change by design) |
| 2 | Flash `e-p1-v26-sa-zinv`. P, MF, Natural, contrast 0, ZEBRA LOW / NORMAL / HIGH on the lamp | same marks as step 1 (AT3) |
| 3 | ART 1..6 with the shipped `LOOKS/` files, same lamp, LOW / NORMAL / HIGH | Every slot marks the lamp at every level (AT1). Record, per slot, which levels mark and the marked area, as a 6 x 3 table |
| 4 | Same without `LOOKS/` | Marks at least as large as step 0 (AT2) |
| 5 | Grey ramp / card at EV -2 .. +2, ART 5 and ART 1 | marked area grows monotonically with EV and LOW < NORMAL < HIGH; ART 5 without a speckled, flickering edge (grain). If speckled: flash `-m6` and repeat |
| 6 | If step 3 fails in any slot: flash `e-p1-v26-sa-zinvw` (every level marks the look's white point) in that slot | marks the clipped lamp: the rule works and 0x601F4EE0 is live, then fix the level; marks nothing: pointer not current or not the luma curve (U1 / U2), report the slot; stop |
| 7 | Turn the dial ART 1 -> 6 -> P and use Fn film look in P and ART with zebra on | marks follow the look within about 1 s, no stale marks, no hang (AT4) |
| 8 | P / A / S / M, Picture Mode Vivid and Muted, contrast +2 / -2, same lamp, LOW | note any change from step 1 (D1); none for Natural / contrast 0 |
| 9 | `docs/camera-checklist.md` rows 1-13; PEAKING colours and PK LVL; FACE DETECT on in AF; MENU; playback; magnify; movie button; HDMI; hold OK at power-on; shoot RAW+JPEG in each ART with zebra on and run `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors, no magenta in any file, live view cadence as sa-both2 (phone 60 fps video: the pass adds about 20 instructions) |

Regression list: rows 1-13, the sa-both2 passes (PEAKING colour and level, ZEBRA in every ART slot), power cycle, ALL RESET (zebra OFF), start-up time. Evidence goes to `bodies/e-p1/NOTES.md` and `research_notes/E-P1 ART zebra/`.

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| 0x601F4EE0 holds a still-job or stale pointer while live view runs | wrong T', bounded to [160, T] | **U1**, step 6 |
| Table A is not the displayed luma, or `F >> 2` is not the buffer Y (e.g. per-channel gamma before the matrix) | marks too early / late in colour scenes | **U2**; in grey it holds (neutral R = G = B) |
| Grain (ART 5), glow (ART 2), vignette (#113), matrix (#111), WB tint (#112) act after the curve | speckle, missing marks at the corners | I; `-m6`, documented in the release note |
| Contrast / Picture Mode curve in P/A/S/M | marks earlier than 2.6 | I; D1 (apply always, or gate to ART) |
| Raw-pointer path re-uploads only on a pointer change (0x6F1F4805-0x6F1F4814); if a table is rewritten in place the ISP may keep the old curve while zebra reads the new one | one mismatched frame group after a reload | I, pre-existing stock behaviour, notes say "re-uploaded every job" (buffered-path.md 134) |
| Reading a table being rewritten by the loader | one wrong pass; T' stays in [160, T] | V by construction |
| `zinv` clobbers d1 / a0 / a1 | #41 / #45 locals kept in them are lost | decided in section 8; the body today reloads all three |
| Call distance / `dd` form | wrong site bytes | V: bytes in 3.3 are linker output |

Rollback: power off, hold OK at power-on with the previous file on the card (the updater runs before any of this code). Pinned `sa-both2`, `v26`, `sa-zebra` stay untouched; `sa-both3` (no zinv) is the fallback of this build.

## 8. Cross-spec points

| Point | Clash | Resolution |
|---|---|---|
| **#44 stage 0 (`sa-both3`)** | #124 sits on `zslot` | Hard dependency. #44 must keep `zslot` 10 B at body offset 0x179 and `d0 = a2` there. Correction for #44 3.1: the call is 7 B, not 5 B |
| **#44 stages F / L (file, longer list)** | change T, not the rule | `zinv` takes whatever `ZT` gives; file bounds 160..255 and floor 160 agree (D7). T < 160 stays T |
| **#45 shadow marks** | #44 8 says the shadow limit is "a2 - 1" read from the same register | **After zinv a2 is T'-based and changes with the look; the shadow limit must not move with the highlight look.** #45 must take its limit from `ZT` (d0 before `call zinv`), or from a copy saved before the slot. Add to #45 |
| #10 / #41 growth of `sa_body` | none | `zinv` is outside the body (0x6F33C600); the call stays at the slot, wherever the merged body puts it. Registers: `zinv` clobbers d0, d1, a0, a1 only; a merged body must not hold a live value there |
| #26 / #27 / #119 | write the curve tables | no change, no code dependency: the pointer path covers them |
| #98 / #99 grain, #113 vignette, #111 / #112 | act after the curve | outside the rule, listed as non-goals |
| #105 | names 0x6F33BF90-0x6F33C7FF as fallback | leaves 0x6F33C640-0x6F33C7FF (448 B) |
| #89 / #27 | seg A tail, element ids | none used |

## 9. Decide before build

| Id | Decision | Options / default |
|---|---|---|
| D1 | Apply in P/A/S/M too | **yes** (default; flat curve = bit-identical, other contrast curves move the zebra to the true sensor level) or gate to ART (no cheap gate found: the body has no mode test, the hook has none; would need a mode read, **not found**, U) |
| D2 | Margin for grain / noise | 0 (default) or the `-m6` constant after the ART 5 camera step; value 4-8 |
| D3 | Floor | 160 (default, #44 D7) or 128 |
| D4 | Exact `F[T] >> 2` instead of `min(T, .)` for curves brighter than the identity | `min` (default: never fewer marks than 2.6) or exact |
| D5 | Pointer test | `p >> 28 == 6` (default, 9 B) or none (-9 B, trusts the stock pointer) |
| D6 | If U1 / U2 fail | stop (no fallback in this firmware: another pointer, e.g. the ISP table A readback at 0x9B610000, is not known readable) or per-slot constants from the loaded file (needs the slot number in the body, #27 PX rows) |

## 10. For `docs/specs/README.md` (the coordinator adds these)

Cross-spec clashes:

- **`zinv` (#124) in the `sa_body` zebra slot (#44, #124, #45):** `zslot` at 0x6F1B6079 (block-0 0x24C59, 10 B) becomes `dd876518000000cbcbcb` (`call 0x6F33C600,[],0` + 3 nops). Code at 0x6F33C600-0x6F33C63F, no RAM. `zinv` clobbers d0, d1, a0, a1 only and changes a2 to a look-based value, so **#45 must read its shadow limit from `ZT` before the slot, not from a2 after it**. Nobody else edits the slot or the 64 B.

Claimed free space:

| Range | Spec |
|---|---|
| 0x6F33C600-0x6F33C63F (64 B, `zinv` 53 B; read-only image bytes, no RAM), 10 B in place at 0x6F1B6079 inside `sa_body` (the #44 `zslot`); no element, setting, text, Fn value or palette entry | #124 zebra in ART (`e-p1-v26-sa-zinv`, `-w`, `-m6`) |
