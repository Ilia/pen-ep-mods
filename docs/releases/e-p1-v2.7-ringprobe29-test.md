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

## Local rebuild and offline validation — 2026-12-30

The next camera trial remains the **passive 25 mm control** above. Rebuilt
from the committed `c42abf8` sources, separate from the parked probe 26
files. The generated spec matched the checked-in spec byte for byte.
The 24,182,848-byte updater matched the pin at the top of this page.
Only 2,476 decoded bytes differ from `e-p1-v2.7-beta1`, all in block 0
at the two observer hooks, live-view call, code and state. Stock recovery
matched the original 1.4 image. Model, checksums, round trips and E068
updater branch checks passed. No physical card or camera was used.

### Host checks

The tagged beta's emulator understands the extended menu memory range.
Its **12-entry** Fn fixture also needs to be selected for the beta and
probe names. The earlier main-only replay assumed 11 entries and the
shorter stock range. In an isolated export of `e-p1-v2.7-beta1` with the
probe spec, local stock, 2.6 reference and pinned lab available, run:

```sh
node --test --test-concurrency=1 emulator/ep1/*.test.mjs
NODE_OPTIONS="--import=file://$PWD/emulator/ep1/fnar-fixture.mjs" nice -n 15 node emulator/check_e068.mjs --build e-p1-v27-beta1
NODE_OPTIONS="--import=file://$PWD/emulator/ep1/fnar-fixture.mjs" python3 -I tools/make.py --check builds/e-p1-v27-ringprobe29.json
```

- **46/46** fixture tests. **6/6** host checks on each image: stock
  serialiser, strict startup to live polling, assisted Fn selection,
  candidate serialiser and film names, valid virtual look and malformed
  look fallback through Fn to JPEG/ORF. The tagged build matched the
  ring worktree's output. This does not certify the draft main integration.
- Settings replay repeated with the main checkout's reader: all **17/17**
  report pairs identical, each with 458 rows. The same intended Picture
  Mode transitions and reload checks passed. Reader tests: 35 passed.
- `python3 -I tools/release_check.py` reproduced all 71 pins, including
  67 E-P1 builds, with no skips or failures. All 147 ring tests passed,
  including the deferred callback replay. All 192
  tool tests passed across the runs, including the three film tests
  rerun with the pinned EPM2Mod data and the local E-PM2 reference.
- Simulator: 584 full operations and 462 with bounds checking. The full
  script also returned success in om-emu, reaching **605/605** executable
  instruction addresses in the linked ring section (excluding embedded
  text and font data). Maximum firmware CRAP 15 (`record`, instruction
  coverage); none above 30. `nice -n 15 python3 -I "research_notes/E-P1 lens ring/mutate_ring.py" <scratch> 2 ring29`
  detected 248/250 valid mutations (99.2%, three invalid). The two
  survivors change prompt storage width to six or eight bytes. Both
  preserve the six characters the renderer reads.

### Additional beta checks and limits

Selecting the tagged `overlays16` tests for the exact probe gave 10/12
initially. The release test expects only the battery percentage, but
this probe also draws the diagnostic. The failed assertion prevented
the crop test from receiving its overlay table. On a separate replay,
the beta passed the original battery-only check. For the probe we kept
the battery glyph check and compared **every pixel outside the battery
box** with the expected diagnostic: marker at pixel 0, 12 rows from
`ring29.c`, `CHECK`, `WHY=1` (the fixture is in P), other fields zero,
and the stage-0 font. All 76,368 pixels matched. With that expectation
the extended suite passed **12/12** in one run, including 240 battery
mark cases, all eight crop ratios using table `0x6F33511C`, Fn aspect,
overlay menus, battery icon and ART vignette.

For a separate no-turn trial, the emulator fed synthetic 31-byte
replies to the probe's poll observer and ran the exact image's live-view
hook. The decoded screen showed `NEAR` with `P29 LN 00000001 0000001F`
and `WHY AT 00000000 00000000`, then `DONE` after 480 passes. Each
window had 60 replies. The simulated focus change from `0721` to `0835`
at far AF gave `MOV=8`, `KEY=1`, zero errors and zero direction masks.
This checks the display and counters, not what the lens transmits.

`node emulator/ep1/textlang-run.mjs --build <name>` failed on both
images with the same 66 film-name failures: Japanese 20, simplified
Chinese 24, traditional Chinese 22. English passed 22 serialiser calls
and 12 screen cases. **Use English.** The physical 25 mm result,
power-off persistence and image checks remain pending.
