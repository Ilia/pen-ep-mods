# E-P1 ringprobe8 — 17mm signed dial test

`builds/e-p1-v27-ringprobe8.json` · E068 only · `DCOLYMP/E0689999.BIN`
SHA-256 `4f3f0d39f775f67031f318c1aefa6580cbdfa84986aa77a43cdc5c3a4fc1947c`

**Question:** with S-AF idle and the ring gate off, do opposite turns
produce opposite signed values while focus stays put? One window per
power-on. No change to exposure. The readout occupies the peaking plane.

## Flash once

Use the 17mm f/1.8 with its clutch forward (toward the subject), fully
charged battery, **P**, plain **S-AF**, S-AF+MF off, 4:3, Natural, IS off,
face detection off. Keep `build/stock-recovery/card/DCOLYMP/E0689999.BIN`
available. Camera off, insert the prepared card. Hold **OK**, switch on,
release OK. The LCD stays black and the lamp lights. Leave power and covers
alone until the lamp blinks, then switch off and on normally. Expect BODY
2.6 and `P8 LV`. If startup, AF or the display behaves abnormally, stop.
Stock recovery uses the same updater with only the stock file in DCOLYMP.

## Three photos, then an AF control

Use a tripod and a fixed, detailed target with something nearer and farther
in view so a shift in sharpness is visible. Note the FOCUS RING direction
setting. On each normal startup in **P**, autofocus on the same target once,
release fully and wait two seconds. Switch to **A**. Leave the shutter alone.
Watch the right number on **TX N**. Once N reaches `04`, do the trial below.

| Power-on | Trial |
|---|---|
| 1 | Rest: touch nothing. |
| 2 | CW: looking from behind the camera toward the subject, turn slowly clockwise for 5–8 seconds. No return turn. |
| 3 | CCW: turn slowly counterclockwise for 5–8 seconds. No return turn. |

Watch the image throughout; stop turning if focus moves. When **ST 8**
and **N 40** appear (hex `40` = 64), take a phone photo of the whole
LCD. Label it rest, CW or CCW and report any shift in sharpness. If N
stalls or another terminal state appears, photograph that instead and send
it before trying more turns. Return to P, switch off and restart normally
between trials. No OK or reflash. No 45mm trial needed.

**AF-only control:** on a fourth normal startup repeat the setup. With
the ring untouched and N advancing, half-press once to focus on a different
distance, then release. Photograph the LCD. Sampling should stop when AF
is observed (ST 9 or dispatch cancellation ER `7001`); check normal AF
still works. This tests interruption, not dial reporting during AF.

## Reading the display

Hex throughout. `P8 LV` shows lens class and live-view passes. `ST ER`
shows state and error. `TX N` counts submissions including the capability
query, then valid status replies only. A full window ends at `41 40`.

| ST | Meaning |
|---|---|
| 0 | Waiting for 12 consecutive eligible A/S-AF live-view passes |
| 1 / 2 / 7 | Queued / submitted / ready for the next sample |
| 3 | Error; ER `7001` cancelled at dispatch, `7002` no buffer, or stock error |
| 4 / 5 | Missing completion data / invalid reply; no more attempts |
| 6 | Empty capability list or different function word; no private poll |
| 8 / 9 | Window complete / interrupted |

* `W1 SW`: capability word and **last** status word. Only an exact
  one-word `20000001` capability qualifies. SW bit 0 marks a present value.
* `AK LN`: last command sum and length including checksum. Expect `C3 06`
  for capability; `C7` and at least `25` hex for a present dial sample.
* `+  -`: counts of positive and negative samples. `ZE NA`: present zeros
  and absent samples. These four counts should sum to N.
* `UP DN`: positive and negative magnitudes accumulated separately.
  `NZ GT`: last nonzero signed sample (32-bit two's complement) and live
  ring gate. GT should be 0.
* `C6 CH`: live focus-related cell and number of active live-view passes
  differing from its value at inquiry. CH is not a count of motor steps.
  Zero alone cannot establish optical stability.

Compare the two directions with rest. A stationary image and repeatable
opposite signs are the useful result. A status flag alone, an AF-related
change or a single nonzero reading is insufficient.

## Camera results — 2026-12-20

Four photos received. Each shows `ST 8 ER 0`, `TX 41 N 40`, `W1 20000001`,
`SW 0`, `AK C7 LN 23`, `ZE 0 NA 40`, no signed samples, `GT 0 CH 0`.
The last reply was 35 bytes including checksum, enough for the status word
but not the dial field. NA counts all 64 valid replies as absent, not zero.
The first three photos show C6 `03CB`; the fourth shows a different live
value. CH stops updating at completion, so a later change does not register.

The owner confirmed there was no power cycle between photos. All four
show the **same completed window**: 64 valid polls total. The first
photo already shows ST 8. Later turns and the AF check were outside
sampling. Use the first window as baseline if the ring was untouched.
Repeat CW, CCW and AF separately, starting each with the dial in P
and a normal power cycle. Check N is zero before switching to A and
advancing during the action. There is no need to reflash.

### Repeat 1 — clockwise, 17mm

Owner-labelled Test 1 shows `ST 8 ER 0`, `TX 41 N 40`, `W1 20000001`,
`SW 0`, `AK C7 LN 23`, `ZE 0 NA 40`, `GT 0`, `C6 035D CH 0`.
All 64 valid replies omitted the dial field, as in the baseline. C6 differs
from the earlier screen but did not deviate from this window's starting
value on sampled passes. Optical stability and turn timing cannot be read
from the final frame.

### Repeat 2 — counterclockwise, 17mm

Owner-labelled Test 2 shows `ST 8 ER 0`, `TX 41 N 40`, `W1 20000001`,
`SW 0`, `AK C7 LN 23`, `ZE 0 NA 40`, `GT 0`, `C6 035D CH 0`.
The two directional trials together yielded 128 valid private replies
and no dial samples. Neither direction produced a reported zero or a
signed value. This tests the `0600` poll with the gate off; the capability
bit alone does not establish that reporting is active in this configuration.

### Repeat 3 — autofocus interruption, 17mm

The half-press photo shows `ST 9 ER 0`, `TX 6 N 5`, `W1 20000001`,
`SW 0`, `AK C7 LN 23`, `ZE 0 NA 5`, `GT 0`, `C6 061C CH 0`.
One capability inquiry and five completed polls, then sampling stopped
as intended. State 9 means eligibility was lost; it does not identify
which condition changed or prove AF lock. The five replies precede the
interruption. C6 is live while CH freezes, so these are not AF motion data.

No more trials requested on this build. The 17mm answered the private poll
but omitted the dial field in both turn windows. Revisit the reference
body's reporting conditions before another probe. Do not map exposure
to C6 or enable focus movement to obtain a signal.
