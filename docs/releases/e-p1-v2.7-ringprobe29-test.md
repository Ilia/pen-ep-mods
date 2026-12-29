# E-P1 2.7 beta 1 + probe 29 — stay in A

**25mm f/1.8, first run: do not touch the ring.** This checks whether
the camera can see a known autofocus change without a mode switch.
It adds no lens requests. It does not change aperture.

## Install

Use only `build/e-p1-v27-ringprobe29/card/DCOLYMP/E0689999.BIN` in
`DCOLYMP`. SHA-256
`8254164f73d6794e11e1017b21eae5393becc72d900f391b1630babceb9c9a64`.
The E-P1 2.7 beta 1 base still shows **BODY 2.6**.

1. Fully charge the battery. Use the 25mm, English, Natural, 4:3,
   a stock Fn assignment, IS off and **A**. Switch off.
2. Insert the verified card. Hold **OK**, switch on and release OK.
   Leave power, doors and lens alone during the black screen. Wait
   until the lamp blinks about twice a second. Switch off, then on
   normally in **A**.
3. Use plain **S-AF**, single frame, face detection off. Custom Menu D:
   **BATTERY % ON**, **FILM NAME OFF**. Custom Menu A: **FOCUS METER OFF**.
   Turn zebra and peaking off. Show shooting information with INFO.

## One run per power-on

Watch row four, immediately below `WHY AT`. Keep the dial in **A**.

| Prompt | Action |
|---|---|
| `CHECK` | Keep the shutter released. If still here after five seconds, photograph the whole screen and stop. |
| `NEAR` | Check `P29 LN 00000001 0000001F` and `WHY AT 00000000 00000000`. Aim at print about 40 cm away. Half-press until lock, then release fully. |
| `WAIT`, `REST`, `STOP`, `CW`, `CCW` | Keep the camera steady. Leave the ring and shutter alone, including at both turn prompts. |
| `FAR AF` | Aim at something detailed several metres away. Half-press until focus locks, then release. Say whether the scene visibly refocused. |
| `DONE` or `HALT` | Take a phone photo of the entire LCD. Results stay up until power-off. |

If a prompt stalls, take a photo as it stands. Stop if live view freezes
or the camera behaves unexpectedly. Do not try to reproduce a freeze.

`WHY` shows the current problem before the trial and the first failed
check at `HALT`. `AT` gives the phase that stopped. Codes: 1 not A,
2 not S-AF, 3 S-AF+MF enabled, 4 primary lens link not ready, 5 lens
gate nonzero, 6 waiting for a 31-byte status reply, 7 overlay lost
during a measurement or pause before far AF.

At `DONE`, require nonzero counts on `REST N`, `CW N`, `CCW N` and
`AF N`, zero errors on `ERR FC`, `KEY` = 1 and `MOV` = 8 with visible
refocusing. `AF` is the busy mask. Both masks use 1/2/4/8 for rest,
CW, CCW and far AF. `MOV` also flags 10 hex for a pause. `KEY` bit 1
flags a press other than half-only during far AF, including an early
press. `FC` is the last sampled wire focus; `C6` is live.

Only after this control is checked, restart normally in A and repeat
with one brief turn at `CW` and one at `CCW` as viewed from behind.
Stop if focus moves during a turn. Compare changed-byte masks and
`CW CC` with the control. A candidate bit still needs decoding.

## Offline settings comparison — 2026-12-30

**Passed in the emulator.** All 17 matching checkpoints produced byte-identical
reports on `e-p1-v27-beta1` and `e-p1-v27-ringprobe29`. The E068 firmware
formatter at `0x6F379680` emitted all 458 rows with 11 values each. The
shared reader checked all 34 reports. No physical camera reports were used.

| Action from the same initial state | Expected from beta 1 and observed on both images |
|---|---|
| Read twice at idle | No differences in any scenario |
| Cancel the near half-press sequence with full contact, then run 480 comparison passes | No changes at cancel or completion. Probe reached `DONE`, `MOV=8`, `KEY=1`. Aperture 4 stayed 768, FOCUS RING 55 stayed 1, Fn 71 stayed 362 and Picture Mode 174 stayed 2. |
| Fn assigned to Picture Mode (71 = 174), open and back out without moving | No changes |
| Fn → Right → OK; separately Fn → Right → Back | Only 174 changed. Both current and user values went 2 → 3. Back after moving **keeps** the selection on beta 1. |
| Clear current 4, 55, 71 and 174 in emulator RAM, then run the firmware's user-to-current reload at `0x6F34CD05` | All four scenarios returned to their respective post-action reports with no differences |

The reviewed Picture Mode transition, in report order, was
`[2,2,1,1,0,0,0,2,2,1,1]` → `[3,3,2,2,0,0,0,3,3,2,2]`.
The replay also checked current and user getters for 20 IDs, including
neighbours 3/5, 54/56, 70/72 and 173/175, ISO, Auto ISO, aspect and IS.

### Reproduce

Use the two existing pinned images in `build/`, Node 24+ and a main checkout
with the shared reader (`53700a4` here) and `build/ep1-lab` (Nostalgia-OM
`8ca4f8f`, om-emu `9d0c5c6`). From this worktree:

```sh
PEN_MAIN=../firmware ../firmware/build/node/bin/node 'research_notes/E-P1 lens ring/test/settings29.mjs'
```

The first line names a fresh local results directory (`build/ring29-settings-sscJ3k`
for this run). The test runs `snapshot e-p1` on each guest output, then
`check` between matching builds and between checkpoints. For example, with
`D` set to that directory:

```sh
python3 -I ../firmware/camera/pen_camera.py check "$D/beta1-passive-after.json" "$D/ringprobe29-passive-after.json"
python3 -I ../firmware/camera/pen_camera.py check "$D/ringprobe29-ok-before.json" "$D/ringprobe29-ok-after.json" --expect "$D/picture-mode.json"
```

**Scope.** Function-level replay, English, A, plain S-AF, seeded parameter
storage and an empty virtual looks directory. The first picker entry populates
extra report columns, so both runs open and close it once before the measured
Fn actions. The ring case supplies simulated replies directly to the observer
and models the compositor. The dispatcher and LCD checks remain separate.
Reload checks the RAM copy only. A real power cycle, saved assignments, lens
response, AF, exposure, image files, startup and recovery still need their
existing checks. No hardware run was made for this comparison.

Test quality: 14/14 targeted mutations detected (100%, no survivors).
Maximum CRAP 9 (`compare`), none above 30, from V8 coverage and branch counts.
