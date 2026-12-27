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
