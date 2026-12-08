# E-P1 2.7 probe card 1: camera test (not a release)

Build spec: `builds/e-p1-v27-probe1.json` = `e-p1-v27-ringprobe` (#117) + `e-p1-v27-memprobe` (#89), on 2.5.
Card file sha256: `5159187d9e8c6fc80e1b7f3b047f392225d2ceda50f65ba78c23a4121712e426`. Opus check 2026-12-08: flash, as a probe.
Detailed scripts: `research_notes/E-P1 lens ring/README.md` section 3, `research_notes/E-P1 menu memory probe/README.md` section 5.

## Before flashing

- On 2.6: set **Image Aspect 4:3**, Picture Mode Natural, IS OFF (probe1 is 2.5-based: no 5:4 / 21:9 / XPAN, no PEAKING LVL / ZEBRA, no 2.6 face-detection change).
- Camera language **English** (the memory probe replaces English labels).
- Recovery card file ready on the computer: `build/stock-recovery/card/DCOLYMP/E0689999.BIN` (stock 1.4).
- BODY shows 2.6 on this probe too: the 12 hex lines on live view are what tell it apart from the 2.6 release.

## Part 1: start-up and memory probe (#89)

| # | Do this | Write down |
|---|---|---|
| M1 | Power on | Normal shooting screen? A black screen or hang **before** live view = the longer start-up copy failed: recover (below) and write "no boot" |
| M2 | MENU > Custom Menu > page **E**: photograph rows 1-5 (don't press OK) | Rows 1 / 3 / 5: `T 4BF000` / `H 4C9000` / `E 4CFFFF`, or blank / garbage / freeze. If the menu freezes: power off and do not open Custom E again |
| M3 | Leave the menu, take 3 photos, play one back, reopen Custom E | Same texts? |
| M4 | Power cycle, reopen Custom E | Same texts? |

## Part 2: focus-ring probe (#117)

Native electronic MFT lens with a by-wire focus ring (a prime first, then a zoom). Dim room, textured target 1-3 m, camera on a table. FACE DETECT off, PEAKING off. Photograph the screen (all 12 lines) at each step, named by step number.

| # | Mode | Do this |
|---|---|---|
| R1 | A, S-AF | Hands off 10 s |
| R2 | A, S-AF | Ring slowly clockwise a quarter turn, hold still |
| R3 | A, S-AF | Ring slowly back counter-clockwise |
| R4 | A, S-AF | Ring fast half a turn clockwise (R4a), then back (R4b) |
| R5 | A, S-AF | Hands off the ring: half-press to AF lock 5 times at different distances |
| R6 | A, S-AF | Half-press held (AF locked), ring slowly clockwise |
| R7 | A, S-AF | Zoom lens only: zoom to the other end, ring still; then ring a quarter turn |
| R8 | MF | Hands off 5 s; ring clockwise a quarter turn; back. (`GT` should read 0001 here) |
| R9 | S-AF+MF | Half-press to AF lock, then ring slowly clockwise |
| R10 | S, S-AF | Repeat R1, R2, R3, R5 |

A hang when live view starts points to the ring readout; a hang before that points to the start-up copy.

## Recovery

Card formatted in a computer or another camera if this one does not boot: `DCOLYMP` holding only the stock `E0689999.BIN` from
`build/stock-recovery/card/`, full battery, hold **OK** at power-on. The updater does not run the changed start-up copy.
Then flash 2.6 again the same way (`build/e-p1-v26/card/`).
