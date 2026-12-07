# Spec: issue #48 (SA-11), picture-in-picture magnifier: a digital loupe in the live-view frame

Issue: https://github.com/Ilia/pen-ep-mods/issues/48 (SA-11). Prerequisites named by the issue: SA-01 = #38 peaking (closed), SA-12 = #49 compositor (research spec only).
Related: #50 toggle, #51 clean view, #41 meter, #42 battery, #17 film name. Date 2026-12-08. Static research, nothing built, nothing flashed.
Labels: **V** read from bytes or code (address given), **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Earlier verdict: `research_notes/E-P1 screen aids/README.md`, "#48 ... NO-GO for 2.6".

## 0. Verdict and release advice

| Variant | Verdict |
|---|---|
| True magnifier with extra detail (sensor window next to the full view) | **Not feasible** here. Stock magnify is a sensor window (CLIP_LV, V strings 0x6F5A59C0); only one stream is live at a time; MULTI_LV is a debug string only (0x6F5A59F6, U). |
| Digital loupe: 2x copy of the middle of the displayed picture, drawn into the live-view frame | **Feasible, effort M.** No new detail (the readable frame is LCD resolution). |
| **Release** | **Move out of 2.6.** Low gain, depends on #49, first feature that writes into the live-view frame. Keep this spec for 2.7. |

## 1. Goal and acceptance (from the issue)

Investigate a magnified focus window alongside full live view; enable/disable and bounded region; keep the native full magnifier.

| ID | Acceptance (SA-11-AT) | Pass if |
|---|---|---|
| A1 | Canary proves a readable/writable second output; if feasible: sharpness, region edges, capture/AF/menu transitions, frame cadence | canary ramp steady and neutral; loupe shows the centre at 2x; edges inside the screen; no hang in the transitions of section 6; cadence no worse than v25 with peaking (measured, not assumed) |
| A2 | Invalid or unavailable inputs, incompatible contexts | HDMI/EVF, stock magnify, AF live view (if MF only), menu, playback: no loupe, no partial draw, no hang; disabled = v25 behaviour |
| A3 | Regression | `docs/camera-checklist.md` rows 1-13; `tools/photo_check.py` 0 errors; loupe never in a file |
| A4 | Evidence | sha256 of stock and builds, inputs, expected vs actual, open items |

FR2 (no new persistent setting): this spec adds **none**. v1 enable is a build constant; the real switch is #49/#50 (`ov_user` bit 5).

## 2. Facts the design stands on

| Fact | Address / source | Label |
|---|---|---|
| Live-view buffers: table 0x6F595BE0 {0xAE637000, 0xAEA2B800, 0xAE242800}; index u32 0x6025D664; reader `table[idx]` at 0x6F535792; advance 0x6F53577A, next table 0x6F595BD4 {1,2,0} | notes frame-format.md Q1 | V |
| Flip function 0x6F5357A4: `movbu (0x6025D68A)`; if non-zero return; else `d0 = table[idx]`; `call 0x6F520945,[d2],28` at 0x6F5357BD; then `call 0x6F53577A`; `ret [],4` | disassembly (this session) | V |
| The call: bytes `dd 88 b1 fe ff 80 1c` at 0x6F5357BD (offset 0x3A439D); displacement `88 b1 fe ff` = -0x14E78 -> 0x6F520945 | stock file | V |
| Seven callers of 0x6F5357A4: 0x6F53038F, 0x6F530624, 0x6F5306B2, 0x6F530729, 0x6F530782, 0x6F53082E, 0x6F5308E1 (all in the mov module) | call index | V |
| At the flip, `table[idx]` is the frame the last job wrote (job set-up reads the same table, 0x6F53201C); the displayed buffer is `table[(idx+2) mod 3]` | frame-format.md | V code, I timing |
| LCD layout: 960x240 samples, stride 3840, 4-byte group `Y0 Y1 Cb Cr`; LCD pixel x = samples 3x..3x+2; luma byte offset 4*floor(3x/2) + (3x mod 2) | `e-p1-no-ibis-diag-channels` | V (camera) |
| Colour fill word in the stock tile code is `Y|Cb<<8|Y<<16|Cr<<24` (0x6F5365B5), which does not match the measured order | frame-format.md Q2 | V code; so grey (Cb=Cr=0x80) is order-proof only if both chroma bytes are 0x80 |
| Display-size index 0 = 960x240 LCD, function 0x6F5342AD (leaf, `retf`, d0/d1 only); table 0x6F5952B0 | | V |
| Stock magnify: prm 0x98D1 (on = 1), ratio prm 0x9812 idx 1; getter 0x6F1C0401 (d0 tag, a0 = 0, d1 = 0, `ret [d2,d3],12`) | focus-af.md Q3 | V |
| Guards used by peaking: mov time-out 0x6025D328 == 60; LV flag 0x601F79AD == 1; MF copy 0x601F79A5 == 1 | sa.S | V |
| Second 320x240 output: job built in 0x6F532BEB (sole caller 0x6F532DB8 inside 0x6F532D4E), input 640x480 (0x6F532C3F), output 320x240 (0x6F532C96), buffers 0xADCF6400 / 0xADD09000 / 0xADD1BC00, table 0x6F595C3C, index 0x6025D6C4, published by 0x6F535835 in 0x6025D6CC | disassembly | V |
| Its 640x480 source is job-struct field +16 = result of 0x6F531E1A, set only if byte 0x6025D408 != 0 and 0x6025D435 != 0 (0x6F531F74, else 0): pointer 0x6025D438, 2,099,200 B from 0x6F2001A6, or fixed 0xAC7139C0 (arg bit 4), or 0x6F53F2B9 (arg bit 0) | 0x6F531ED3-0x6F531F9D, 0x6F531E1A | V code; I that it is art-filter live view only; content and format U |
| Plane: 320x240 8-bit, 8-entry palette, index 0 transparent | overlay.md Q2 | V |
| Free run 0x6F334200-0x6F33A000 is 0xFF in stock (re-read: 0x6F336000-0x6F336800 all 0xFF, offset 0x1A4BE0) | stock file | V |

## 3. Design

### 3.1 Why the frame and not the plane
Plane: 7 colours, 320x240, drawn after marks, flicker risk. Frame: 8-bit grey at 960x240 samples, drawn **before** the flip into the finished frame, so the loupe is on screen from the first scan-out. A draw from the per-pass hook (0x6F52FB4E) would leave the new frame without a loupe between the flip and the next pass (a few ms per frame): not chosen, kept only as fallback (section 6, D3).

### 3.2 Geometry (build constants, host-tested)
Units: LCD pixel x = samples 3x..3x+2; a word = 4 B = 2 samples; x must be even so words align.

| Name | Value | Meaning |
|---|---|---|
| Source window | 48 x 36 LCD px at (136, 102) = samples 408..551, rows 102..137 | centre of 320x240 (I: AF frame not traced) |
| SRC_OFF | 3840*102 + 4*204 = **392,496** | byte offset in the frame |
| Zoom | 2x (each source sample -> one output word `Y,Y,0x80,0x80` = 2 samples; each row written twice) | 4x = two words per sample, 24x18 source |
| Output window | 96 x 72 LCD px at (8, 136) = 144 words x 72 rows | lower left |
| DST_OFF | 3840*136 + 4*12 = **522,288** | |
| Output word | `Y * 0x0101 | 0x80800000` (bytes Y, Y, 0x80, 0x80) | grey |

Host test asserts: source and output windows inside 960x240 samples; even x; disjoint; output rect disjoint from #49's proposed LABEL (8,108,34x14), BATT (256..312, 8..22), METER (100..220, 216..230) rects; every write offset < 3840*240.
Writes per frame 144*72 = 10,368; loads 72*36 = 2,592 (I: about a tenth of one peaking pass).

### 3.3 Code sketch (assembled with `build/toolchain` to 171 B; **not simulated**)
```
pip_flip:                       ; entered by the patched call: frame [d2],28 built, d0 = finished frame
    mov  d0,d2
    call pip_draw,[d3,a2,a3],16 ; own return slot is (0,sp), free
    mov  d2,d0
    jmp  0x6F520945             ; stock function returns with ret [d2],28 for us
pip_draw:                       ; guards (each: bne/beq to out)
    (THROUGH)==60, LVFLAG==1, MFFLAG==1 (D1), call FW_DISP==0, get(0x98D1)!=1
    a0 = d2+SRC_OFF ; a1 = d2+DST_OFF ; d3 = 36
 rows: a2 = 72 ; a3 = a1
 cols:  d0 = Y0 (movbu (a0)) ; w = d0*0x0101|0x80800000 ; store (a3) and (3840,a3) ; a3 += 4
        d0 = Y1 (movbu (1,a0)) ; same ; a3 += 4 ; a0 += 4 ; a2-- ; bne cols
        a1 += 7680 ; a0 += 3840-288 ; d3-- ; bne rows
 out:  ret [d3,a2,a3],16
```
d3, a2, a3 are saved because the stock callers of the flip may keep them live (the stock call saves only d2). Stack use: 16 B frame + two nested stock calls (display-size leaf, getter): small against the mov task's 2,368 B stack (V, stage 0 notes).

## 4. Patch sites (new build `e-p1-v26-pip`, start from `builds/e-p1-v25.json`, never edit it)

| # | Address | Block-0 offset | Stock -> new | Size |
|---|---|---|---|---|
| 1 | call displacement at 0x6F5357BD+1 | 0x3A439E | `88 b1 fe ff` -> `43 08 e0 ff` (target 0x6F336000) | 4 B |
| 2 | `pip_flip` + `pip_draw` | 0x1A4BE0 | 0xFF -> code from `src/pip.S`, expected 171 B | budget 0x6F336000-0x6F3361FF (512 B) |
| 3 | version marker | as the other v26 feature builds (`e-p1-v26-sa-sens2` digit op) | BODY 2.6 | few B |

No menu, text, setting, RAM or `.data` in v1. Canary `e-p1-v26-pip-c`: same sites, source read replaced by a fixed ramp (Y = 16 + 16*(x/12)), no stock-magnify read.

### Free space and clashes (docs/specs read 2026-12-08)
| Range | Claimed by | #48 |
|---|---|---|
| 0x6F334200-0x6F335200 (`.text` assert 0x1000), 0xAF339E00-0xAF339E5F | #49, #17, #42 (stage-0 C line) | not used |
| 0x6F1B5F00-0x6F1B6CF0, 0xAF1B1F10-1F | #41, screen aids | not used |
| 0x6F33A000+ | FL-08, aspect, screen aids | not used |
| **0x6F336000-0x6F3361FF** | free | **claimed, 512 B** |
No clash. When merged into the #49 line, `pip_flip` stays standalone (it needs no s0 hook).

## 5. Build and tests

- New folder `research_notes/E-P1 pip loupe/`: `build_pip.py` (reuse `build_sa.py` helpers: `Plan`, `assemble`, free-run and reference scans, `make.py` apply and verify), `src/pip.S`, `test/`.
- Builder asserts: every `expect` stock byte (`dd 88 b1 fe ff 80 1c` at 0x3A439D; 0xFF run); only the two ops differ from v25; displacement lands on `pip_flip`; code inside the budget; reference scan of the range empty.
- pytest for the builder (new `test/test_build_pip.py`): geometry table, offsets 392,496 and 522,288, window disjointness and bounds (section 3.2), op list.
- Simulator (`mn10300-elf-run`, harness like `research_notes/E-P1 screen aids/test/run.sh`): real `pip.S` at its address, fakes of 0x6F5342AD, 0x6F1C0401 and 0x6F520945 entered the stock way (clobber d0, d1, a0, a1, MDR). A C model of the copy. Cases: each guard false -> no store; all true -> output exactly the model for random frames and for a ramp; all stores inside the output rect; source untouched; d3, a2, a3, sp preserved; d2 preserved by the stock return; `jmp` target reached with d0 = original frame.
- Mutation: no tool for MN10300 assembly. Use the stage-0 throwaway text mutator (operators, constants, branch senses) against the simulator test; `mutmut` for `build_pip.py`. Report the score; triage each survivor (missing test or equivalent mutant, with the reason). Target: no survivor in the guards, offsets, loop counts.
- CRAP (threshold 30): `pip_draw` has about 9 decision points; expected CRAP about 9 at full branch coverage (from the simulator run); report complexity and say coverage is not measured by a tool if so. Python: coverage.py branch + radon.

## 6. Camera test checklist (first flash is stock or v25, as always)

| # | Do | Pass if |
|---|---|---|
| 1 | Flash `e-p1-v26-pip-c`, MENU > Setup > FIRMWARE | BODY 2.6; start-up as v25 |
| 2 | MF live view | 96x72 grey ramp at lower left, steady, **neutral grey** (tint = chroma order wrong, U) |
| 3 | AF live view, MENU, playback, Live Control, half-press, sleep and wake | ramp only in MF live view; no stale pixels; no hang |
| 4 | Magnify x7/x10, movie button, HDMI if available | ramp absent; stock magnify unchanged; no hang |
| 5 | RAW+JPEG, 5 photos and a burst with the ramp on; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors; ramp in no file |
| 6 | Flash `e-p1-v26-pip`; text chart in MF | loupe shows the centre at 2x, grey, steady; edges of the loupe where the constants say |
| 7 | Turn the ring through focus; judge focus in the loupe vs the main view | note honestly whether it helps (expected: little) |
| 8 | Phone slow motion of the screen | loupe on every refresh, no blink (else D3) |
| 9 | Cadence vs v25 with peaking on, and vs pinned 2.3 | no slower than v25 + peaking |
| 10 | PEAKING R/Ye/W and ZEBRA on | marks work; marks inside the loupe are at the loupe scale (I) or absent; no hang |
| 11 | `docs/camera-checklist.md` rows 1-13; hold OK at power-on | all pass; updater runs |
| 12 | Optional research canary: show `*(u32*)0x6025D438` and `0x6025D408` as text in ART live view | tells whether a 640x480 buffer exists (U) |

## 7. Decide before build

| ID | Decision | Options |
|---|---|---|
| D0 | Release | move out of 2.6 (recommended) or accept a late 2.6 canary only |
| D1 | MF only or all live view | default MF only |
| D2 | Zoom, window size, corner | 2x, 48x36 -> 96x72, lower left (default) |
| D3 | Hook | flip call 0x6F5357BD (default) or the per-pass hook if the flip context proves unsafe (U); the per-pass draw needs a redraw check on `idx` |
| D4 | On/off | build constant now; `ov_user` bit 5 with #49/#50 later |
| D5 | Border line around the window | none (default) or 1 LCD px white |
| D6 | Does the finished frame get read after the flip by another job | U: canary result decides H1 vs a draw one flip later |

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| Frame still read by another job after the flip | corrupted live view | U (D6) |
| Chroma order | tinted window | U (canary) |
| Extra time in the mov task | slower live view | U (step 9) |
| Flip called outside live view | stray draw | I (guards) |
| Loupe reaches a file | bad photos | I no; step 5 |
| No focus benefit | feature not worth keeping | I |

Rollback: power off, hold OK at power-on with the previous firmware file on the card. The updater runs before segment B and the changed bytes are an unused 0xFF run and one call displacement (V: stage 0 README s3, overlay.md). Pinned v25 and v26 builds stay untouched.
