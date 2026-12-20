# E-P1 ringprobe15 — aperture step at UI receive

E068 only · `builds/e-p1-v27-ringprobe15.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `41568be883f551deaf83bad8fb78103635c4998414f4015958d84d6316b41bac`

Original 17mm f/1.8 firmware 1.1, clutch forward, plain S-AF. One
trial per boot. The lens reports signed movement for 128 reads.
Only after clear and 32 quiet replies can one stock aperture step
be requested. The UI now checks that request before event filtering.

## Flash and hands-off control

1. Fully charged battery, power off, P. Insert the prepared card.
   Hold OK, switch on and release OK. Leave power and covers alone
   through the black screen until the lamp blinks. Switch off, then
   start normally. BODY still reads 2.6. For stock recovery use the
   same procedure with only `build/stock-recovery/card/DCOLYMP/E0689999.BIN`
   in the card's DCOLYMP directory.
2. Check `P15 GT`, plain S-AF (+MF off), 4:3, Natural, IS and face
   detection off. Focus on a detailed target. Release fully, wait
   two seconds, switch to A without touching the ring or shutter.
3. Photograph the whole LCD before refocusing. Expect state `8`,
   `ON OFF 12 02`, `ER CL 0 0`, `TX N 80 80`, `PN PX 20 0`,
   `CH 0`, **`AV RC 0 0`** and no change to A's aperture at completion.
   Values are hexadecimal. Compare the live `C6` with starting `C0`.

Stop on focus movement during a turn, errors, unexpected exposure
changes or abnormal operation. Return to P, allow a few seconds for
cleanup and power off normally with the lens mounted.

## Clockwise, then counterclockwise

After a clean baseline, use the body dial to set A to f/2.8 if needed.
Return to P and power off. On each new boot:

1. Start in P, focus, release and wait two seconds. Start turning
   **in P**, clockwise from behind the camera. Keep turning through
   the switch to A and until the counters settle. Watch sharpness.
2. Record A's f-number before and after completion. Photograph the
   whole LCD **before** touching the shutter, dial or mode switch.
   A change should happen once. If it doesn't, report the LCD.
3. After a successful step, shoot a frame for EXIF. Return to P,
   power off and repeat counterclockwise. Check that the f-number
   steps back. Run the [AF/MF, interruption and body dial controls](e-p1-v2.7-ringprobe14-test.md#controls).

## Reading the last rows

`AV` is the request state and `RC` the raw stepper return (`80` can
mean unavailable). A call alone doesn't establish an exposure change.

| AV | Meaning |
|---|---|
| `0` | No qualifying turn (need ≥8 replies one way and ≤1 opposite) |
| `1` / `2` | Pending next / previous |
| `3` / `4` | Called next / previous |
| `5` / `6` | No queue or registration / send failed |
| `7` | Timed out after 16 live-view passes |
| `8` | UI context or registration guard |
| `9` | Wake reached another UI loop |
| `A` / `B` | Focus reading changed / another eligibility check failed |

`UI CT`: return address of the receiver that saw the pending wake
and current item. Expect `6F3C1153` and `7D0` (idle) or `4` (aperture).
Zeroes mean no wake observed while pending. `AG C0`: live-view passes
since the request until claim or expiry, and the initial focus reading.

## Camera results — 2026-12-20

**Hands off:** A f/2.8, state `8`, `ON OFF 12 02`, `ER CL 0 0`,
`TX N 80 80`, `+ - 1 0`, `ZE NA 0 7F`, `UP DN 1 0`, `PN PX 20 0`.
`C6 = C0 = 04F1`, `CH 0`. `AV RC 0 0`, `UI CT 0 0`, `AG 0`:
the isolated +1 didn't request a step. The wake path needs a turn.

**Clockwise from P:** A still f/2.8, `TX N 80 80`, `+ - 1 3E`,
`ZE NA 0 41`, `UP DN 1 52`, `PN PX 20 0`, `ER CL 0 0`, `CH 0`.
`AV RC 9 0`, `UI CT 6F3BA231 000007D0`, `AG 0`. The wake reached
an idle UI on the first pass, but the caller guard rejected it.
The stepper did not run.
