# E-P1 ringprobe13 — test rotation with corrected control replies

E068 only · `builds/e-p1-v27-ringprobe13.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `908178077c063c4b88559832bcaaa3a2a169db5ce7e842eadcbe83df166d5511`

Original 17mm f/1.8 on **1.1**, clutch forward. No lens update. This
body diagnostic requests encoder reporting and its removal. It makes
no exposure adjustment or MF drive request. It corrects the two expected
data sums from [probe 12](e-p1-v2.7-ringprobe12-test.md#camera-result--2026-12-20).

## Flash once, then test at rest

1. Fully charged battery, **P**, plain **S-AF** (+MF off), 4:3,
   Natural, IS and face detection off. Keep the stock recovery file
   `build/stock-recovery/card/DCOLYMP/E0689999.BIN` available.
2. Power off and insert the card. Hold **OK**, switch on, release OK.
   The screen stays black and the lamp lights. Leave power and covers
   alone until the lamp blinks. Switch off. Start normally in P.
   BODY remains 2.6. Look for `P13 GT` (partly covered by the mode
   icon), state `F`, `GT 0` and `FW FL 1100 00110011`. Recovery uses
   the same procedure with only the stock updater in DCOLYMP.
3. Focus on a detailed target by half-pressing, release fully and
   wait two seconds. Switch **P → A once**. Leave the shutter and
   ring alone. Let the numbers settle, then photograph the entire LCD.

Expected rest result, hex with leading zeroes omitted:

```
P13 GT   8   0
ON OFF  12  02
ER CL    0   0
TX N    80  80
+  -     0   0
PN PX   20   0
C6 CH  ...   0
```

`C6` should equal `C0` on the bottom row. `ON OFF` are only transfer
checksums. `TX N` counts active requests and accepted replies. `PN`
counts quiet replies after clear; `PX` flags an unexpected field.
State `7` is active, `E` is checking after clear, `8` is complete,
`9` interrupted, `C` uncertain cleanup. [Other LCD fields](e-p1-v2.7-ringprobe12-test.md#lcd-key)
are shared with probe 12.

**If the screen differs, stop and send the photo.** If stalled, return
to P, give live view a few seconds to request cleanup, then photograph
and power off normally. Do not repeat on an error, missing OFF after
ON, or abnormal lens behaviour. Keep the lens mounted.

## Direction and cleanup

After confirming normal transfers, cleanup and focus at rest, use
the observed +1 as a baseline for comparison (see below). Fix the camera in place, with objects
in front of and behind the target. One window per boot, no reflash:

1. Fresh power-on in P, focus and release as above, wait two seconds.
   Start turning steadily **clockwise** as seen from behind the camera
   **while still in P**, then switch to A without pausing. Keep turning
   through `OFF 02` while `PN` counts, until completion. Watch sharpness
   the entire time. **Stop immediately if focus moves, even briefly.**
   Photograph the whole LCD.
2. If completion and cleanup were normal, power off and repeat on
   another boot **counterclockwise**. Send both labelled photos, the
   FOCUS RING direction setting and any observed focus movement.

Opposite signs during the active windows and silence during continued
turns after clear are the relevant comparison. No signal at rest cannot
on its own establish that the lens acted on either request.

## Controls after successful turns

Return to P. Check S-AF lock at two distances, stationary focus on
a plain S-AF turn, normal MF, then S-AF+MF adjustment after lock.
Restore plain S-AF. On separate fresh boots, interrupt active sampling
with (a) AF to another distance without a turn and (b) a return to P.
Report focus travel, lock and LCD. Expect `9` with OFF `02` on an
observed interruption. Returning to A must not restart the trial.
Discarded AF samples do not demonstrate silence during AF.

## Camera result — 2026-12-20

First photo after the rest instructions, E-P1 in A, lens `1100`.
Hex, leading zeroes omitted:

```
P13 GT   8   0
ON OFF  12   2
ER CL    0   0
TX N    80  80
+  -     1   0
ZE NA    0  7F
UP DN    1   0
PN PX   20   0
C6 CH  711   0
AK LN   C7  23
SW C0    0 711
```

The transfer and both windows completed. One of 128 active replies
carried a signed sample of **+1**, the other 127 omitted it. All 32
post-clear replies omitted it. The display gives no timestamp for
the +1. The owner confirmed the ring was untouched. Compare against
a sustained turn and repeat the hands-off run before choosing any threshold.
This is not a clean zero-input baseline or proof of stationary focus
through a turn.

### First turn attempt

After the clockwise instructions the owner reported turning the ring,
no visible counter and no apparent refocusing. The LCD already shows
state `8`, `ON OFF 12 02`, `ER CL 0 0`, `TX N 80 80`, `PN PX 20 0`
and `CH 0`. The motion rows read as `+ - 1 0`, `ZE NA 0 7F`,
`UP DN 1 0`, matching the hands-off run. The photo cannot establish
when the ring turned relative to the 128 active reads.

**Timing control, same build:** power off, start in P and focus as
above. After release and the two-second wait, **start turning clockwise
in P** and, without pausing, switch to A. Keep turning steadily through
`PN 20`, then photograph the LCD. Stop immediately if focus moves.
Do not wait to see the counter start. The right number on `TX N`
counts accepted replies, not turns. Once it reaches `80` hex, the
motion totals are frozen until power-off. If the totals still match
rest, investigate the reporting path before assigning a direction.

### Clockwise from P through A

The next photo after the timing-control instructions shows state `8`,
`ON OFF 12 02`, `ER CL 0 0`, `TX N 80 80`, `+ - 1 50`, `PN PX 20 0`,
`C6 CH 61D 0`, `C0 61D` (hex). **80 negative replies** out of 128,
versus none hands-off. One positive reply also occurred at rest.
All 32 post-clear replies omitted the field. The reported focus value
matched the starting value throughout sampling. Confirm sharpness by
eye and compare with a counterclockwise turn using the same timing.

### Counterclockwise from P through A

The reverse trial finished in state `8`, `ON OFF 12 02`, `ER CL 0 0`,
`TX N 80 80`, `+ - 3E 0`, `ZE NA 0 42`, `PN PX 20 0`,
`C6 CH 621 0`, `C0 621` (hex). Counts below are decimal.

| Trial | Positive replies | Negative replies | Field absent | Quiet after clear |
|---|---:|---:|---:|---:|
| Hands off | 1 | 0 | 127 | 32/32 |
| Clockwise from P | 1 | 80 | 47 | 32/32 |
| Counterclockwise from P | 62 | 0 | 66 | 32/32 |

The dominant sign reversed and each turn held its own starting focus
reading. The owner confirmed the image stayed sharp through both turns.
The probe does not adjust the aperture. Continue with
[probe 14](e-p1-v2.7-ringprobe14-test.md) and retain the AF/MF controls.
