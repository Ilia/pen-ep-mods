# #141 [E-P3][2.7] Exposure zebra: build spec (research, 2026-12-23)

Issue: https://github.com/Ilia/pen-ep-mods/issues/141. Milestone E-P3 2.7. Body E-P3, E085 fw 1.6. Section 7 supersedes the early
recipe. Emulator only. Labels **V** / **I** / **U** as in `issue-147-e-p3-sdk-port.md`. The zebra is drawn by the same E-P3 marks body as peaking:
the shared parts (hook, plane, frame, code region, P0) are in #147 sections 2-5 and 8-10 and the body in `issue-140-e-p3-focus-peaking.md`
section 3; this spec gives the zebra's own rules, sites and tests.

## 1. E-P1 reference

| E-P1 | What |
|---|---|
| #43 (2.6, `e-p1-v26-sa-zebra`, `sa-both2`; in 2.7 `e-p1-v27-overlays14`) | ZEBRA row (setting 30, prm 0x81F1): OFF / LOW / NORMAL / HIGH = luma >= 250 / 235 / 220, magenta (palette entry 3), in AF and MF, in the same cell pass as peaking (`sa.S`): per cell `(Y + 256 - T) >> 8` is 1 where `Y >= T`; a cell that is both shows as zebra |
| `research_notes/E-P1 screen aids/README.md` Part A | the rows, the thresholds, the branch-free form; the simulator sweep |
| 2.7 | zebra leaves out the widgets' cells (HOLES) and the crop bars (CROP / GUARD) like peaking |

## 2. E-P3 sites

All of #140 section 2, except the MF condition (the zebra runs in any focus mode) and:

| Item | E-P3 | Label |
|---|---|---|
| Owner rule in AF | img3 is also TSK_DISP_FRAME's AF-frame layer: while it shows AF frames (half-press, target display) the zebra yields and returns after (#147 2.3) | V (code), U (how often in AF: P0 row 4) |
| Zebra palette entry | **6** (`PAL_ZEBRA`, magenta 255, 0, 255); stock 2 / 3 are the AF frames' green / orange | V |
| ZEBRA row | a dormant setting with a 4-value row (#138, #89). Candidate: **setting 29, prm 0x81F1** (the E-P1 ZEBRA prm; no immediate load of 0x81F1 in E085 block 0) | V scan, I dormant |
| Luma of the YUYV buffer | display-referred 8-bit Y as on the E-P1 (whose thresholds were camera-checked); range (full 0-255 or video 16-235) on the E-P3 is **U**: P0 row 2 reads Y of a white card (a clipped highlight); if it reads 235 the three thresholds become 235 / 222 / 208 (the same fractions of the range) | U (P0) |

## 3. Patch design

In `sa_e085.c` (#140 section 3): `zb` = ZEBRA (0..3, else 0); `a2`-style bias `256 - T` with T = 250 / 235 / 220 (or the video-range
values above, a build-time table chosen from P0); per cell `zebra = (Y + bias) >> 8`; plane byte `PAL_ZEBRA` where zebra, else the
peaking result; zebra drawn in AF and MF, in the same contexts as peaking otherwise (live view, TFT, owner free, gate). With peaking
off and zebra on, the edge test is skipped (threshold "-511" in `sa.S`: no edge possible); with zebra off, bias 0.

No new hook, no new region: zebra and peaking are one build (`e-p3-v27-sa`) and one pass.

## 4. Build recipe

The build `e-p3-v27-sa` of #140 section 4 (same recipe, same commands); the ZEBRA row's menu data from #138. Tests added for the zebra
in the same suites: a synthetic frame with ramps 200..255, each level marks exactly `Y >= T` (and only inside the picture rectangle);
zebra over a peaking edge shows zebra; zebra in S-AF and C-AF; ZEBRA OFF draws nothing; the AF-frame owner case (img3 shadow not ours)
hides. CRAP with the peaking body (one source); mutation: as #140 (owner decision).

## 5. Emulator checks (#175)

#147 E1, E2, E5 and #140 S1-S3, plus:

| # | Entry and setup | Expected |
|---|---|---|
| Z1 | `sa_e085` with a buffer of Y = 240 everywhere, ZEBRA = 2 (NORMAL, T 235), S-AF | every picture cell = index 6; palette entry 6 = (255, 0, 255) |
| Z2 | Same, ZEBRA = 1 (LOW, T 250) | no cell marked |
| Z3 | Same, img3 shadow = another buffer (AF frames up) | nothing drawn, no show; hide if we had shown |

## 6. Camera tests (`e-p3-v27-sa`)

| # | Do | Pass if |
|---|---|---|
| 1 | ZEBRA LOW / NORMAL / HIGH on a scene with a bright lamp and a grey card (P, S-AF) | magenta on the lamp; more area from LOW to HIGH; grey card unmarked |
| 2 | Same in MF with peaking on | both; zebra over edges where clipped |
| 3 | Half-press in S-AF | AF frame shows (stock colours); zebra back after release |
| 4 | Exposure compensation +3 on the card | the card becomes marked at the expected level |
| 5 | Aspects, menu, playback, Live Control, HDMI, magnify | as #140 tests 5, 7, 8 |
| 6 | Files | no zebra in any file (`tools/photo_check.py`) |

## 7. BODY 1.Z emulator results

The [shared marks pass](issue-140-e-p3-focus-peaking.md#7-shared-marks-pass-on-body-1b)
reads the Custom Menu D setting 7045: Off, Low (250), Normal (235) and
High (220). A supplied ramp from 200 to 255 checked all three inclusive
thresholds. At the clipping threshold a coincident peaking mark remained
magenta. The virtual flash replay checked a complete 4×4 magenta cell on
the composited LCD in S-AF, MF and C-AF. Clean INFO hid both aids.
The camera still has to confirm the extended reset copy, actual luma
range and the visibility of marks alongside native AF.

With High selected through the keys, the packed Custom Menu replay
initially stopped at a difference between the published and displayed
buffers. The follow-up passed: their pixels matched and the next
DISPLAY store selected the pending buffer. Full staging at `39d1b3a`
passed 12/12 named replays without skips, 10/10 boot and updater checks
and 77/77 live checks. The local card copy matched the packed file.
See the [shared replay results](issue-140-e-p3-focus-peaking.md#7-shared-marks-pass-on-body-1b).

## Builds: reproduce and rebuild

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p3-v27-sa` (with #140) | `builds/e-p3-v27-sa.json` | `1555df91e5adcc2fd8b845772d34e5c327a68e98d3fb103ef2988abd1d3f8f31` | no | built, emulator staging passed; no camera test |
| BODY 2.7 | `builds/e-p3-v27.json` at `10c828c` | `66f1c9c63bc4176f13debe3147885ca46c21bd3ccfe744e1cc3a12adbfe12c43` | no | superseded |
| BODY 2.7 | `builds/e-p3-v27.json` | `15818364612284a2136d85222a24190acfde8838e0779fabbe89f1c5042c2790` | yes | built, emulator only; [rebuild commands](issue-201-e-p3-min-shutter.md#builds-reproduce-and-rebuild) |

1. Firmware: `python3 -I tools/fetch.py e-p3` then `python3 -I tools/make.py builds/e-p3-v27-sa.json`.
2. Build spec: `python3 -I "research_notes/E-P3 live view/build_aids.py" builds/e-p3-v27-sa.json`. Requires the MN10300 toolchain in `build/toolchain` and the 1.B menu spec. Checks source and stock hashes, linked code, available space, overlaps and container verification.
