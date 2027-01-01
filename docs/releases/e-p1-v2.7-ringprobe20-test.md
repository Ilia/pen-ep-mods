# E-P1 ringprobe20 — cross the first window boundary

E068 · `builds/e-p1-v27-ringprobe20.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `0b18e14846e5c6deabe2df2f24faef6bcd501cad590a7fe3f5c0898d79abb00a`

Use the original 17mm f/1.8 firmware 1.1, clutch forward, plain S-AF,
4:3, Natural, IS and face detection off. With a full battery and
power off in P insert the card. Hold OK, power on and release OK.
Leave power and covers alone through the black screen until the
lamp blinks. Power off, then start normally. Check `P20 GT`, BODY
2.6. Stock recovery uses the same procedure with only
`build/stock-recovery/card/DCOLYMP/E0689999.BIN` in DCOLYMP.

1. Set f/2.8 with the body dial in A. Switch to P, focus on detail,
   release fully and wait two seconds. Switch to A and wait for `7`.
2. Turn clockwise until the f-number rises. Stop. Keep the camera in
   A without touching the shutter, ring or dial. Check the aperture
   stays put while the first window ends (`N 400`, hexadecimal).
3. Watch `WN RS`. When the **left value reaches `1`** and the top
   line returns to `7`, turn anticlockwise. Does the f-number fall?
   Check the image stays sharp. Pause, then turn clockwise again.
4. Photograph the full LCD before refocusing. If the counters freeze
   or a turn fails, take the photo at that point. Include `WN RS`,
   `TX N`, `AV RC`, `DR BR`, `CW CC` and both focus readings.

Completion requires at least one renewed window and a successful
turn in it with stationary focus. Four windows maximum, 1,024 reads
and 1,536 live-view passes per window. See the [diagnostics and
limits](e-p1-v2.7-ringprobe19-test.md#reading-the-screen). Stop on
focus movement, continued changes at rest, errors or abnormal behavior.
Return to P, allow cleanup and switch off normally with lens attached.
Report state `C` before retrying.

## Camera results — 2026-12-20

**Renewal passed.** The owner confirmed control worked until state
`9`; the sleep timer then kicked in. The LCD shows A f/2.2,
`WN RS 1 0`, `TX N 22D 22D`, `AT 22C`, `AV RC 4 0`, `UI CT
6F3BA231 7D0`, `CW CC 16 1A`, `DR BR 0 2`. The last successful
anticlockwise call was in window two. `C6` and `C0` both read
`04FE`, `CH 0`. The counters are hexadecimal: 22 clockwise plus
26 anticlockwise calls reached the 48-call session limit. `ON OFF
12 02`, `ER CL 0 0`, `PN PX 0 0`: acknowledged clear on early stop.

Sleep followed the stop. The owner confirmed normal wake, near and
distant S-AF, and body aperture dial operation after cleanup. This
run does not establish what happens if sleep begins during active
sampling. Probe 20 cannot rearm from state `9` in the same boot.
