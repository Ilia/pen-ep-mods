# E-P1 ringprobe22 — restart after sleep without cycling power

E068 · `builds/e-p1-v27-ringprobe22.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `664d83a2559674189ec5e449157440b7cf82e22d82cec6ff3fe36824b7def769`

Use the original 17mm f/1.8 firmware 1.1. Use the [same installation
procedure as probe 21](e-p1-v2.7-ringprobe21-test.md), with a full
battery. Check `P22 GT` (BODY 2.6). Push the clutch forward so the
distance scale is hidden. Select **S-AF** without `MF` underneath.
Set sleep to **1 minute** so it can happen during sampling.

## Camera test

1. In P, half-press to focus on detail, release completely and wait
   two seconds. The first number on the top row should end in `F`.
2. Switch to A. Wait for `7`. Turn clockwise to increase the f-number,
   then stop. Leave the camera alone until the screen goes to sleep.
3. Wake with a half-press and release. **Stay in A.** Take a phone
   photo of the whole LCD. If it shows `9`, look for `ON OFF 12 02`
   and `ER CL 0 0` (ignore leading zeroes). If those differ, or the
   state is `C`, stop and send the photo.
4. Without powering off, turn the mode dial to **P**. Focus again,
   release fully and wait for `F`. Switch back to **A** and wait for
   `7`. If either fails to appear after a few seconds, photograph
   the screen there and stop.
5. Turn anticlockwise, pause, then clockwise. Check the f-number
   falls then rises, stops at rest, and focus stays put during both
   turns. Photograph the LCD again before touching the shutter.

If focus moves while turning, the aperture keeps changing at rest,
or an error appears, stop and photograph the screen. Return to P,
allow cleanup, and power down normally with the lens attached.

## Reading the stop

`9` is an interruption. `8` with `WN 4` is normal completion. Both
can accept a new P → A gesture after verified cleanup, subject to
the checks below. Waking in A alone does not restart a stopped trial.

`FG FS` replaces `PN PX` on a recorded stop. `FS` is cached focus
when the check failed. Compare with `C0` at activation and live `C6`.
`RF FL` appears instead of `+ -` when a validated timer reply was
rejected by a stop or lens flag. It gives that reply's focus and flags.

| `FG` (hex) with `RS 2` | First failed check | P → A retry |
|---|---|---|
| `1`, `2` | MOV timeout setting, TakeFcs live view | yes |
| `3`, `4`, `5`, `6` | MF, combined MF, ring command, stock ring gate | no |
| `7`, `8`, `9` | Release mode, AF status, release execution | yes |
| `A` | Lens link, class or maker | no |
| `B` | Left A | yes |
| `C`, `D` | Focus mode, S-AF+MF setting | no |
| `E`, `F` | Cached lens status bit 16, bit 28 | no |

An identity loss, unexplained stop, raw lens fault, sampled focus
change, unresolved UI call or failed clear blocks restart. A successful
restart resets the displayed step and window counts. Four clean
windows per activation. Restore your sleep setting after testing.

## Camera observations — 2026-12-20

The wake photo shows **A**, f/6.3, state `9`, `WN RS 1 2`,
`FG FS 2 035D`, `C0 035D`, `CH 0`, `ON OFF 12 02`, `ER CL 0 0`,
`AV RC 0 0`. The first failed check was loss of TakeFcs live view.
Focus matched at that check; the later live reading differs. Clear
was acknowledged. State `9` while still in A is expected.

**Manual restart after sleep passed.** The owner confirmed `9` changed
to `F` in P. Returning to A gave `7` and the ring adjusted aperture
again in both directions without a power cycle.

## Follow-up: normal shooting

In A at `7`, turn the ring to set an aperture, then stop turning.
Take one photo normally and release the shutter fully. Wait two
seconds in A. Photograph the LCD with a phone before changing modes.
If it shows `7`, try a short turn. If it shows `9`, record `FG FS`,
`ON OFF` and `ER CL` before attempting the P → A restart above.

**Camera result:** the owner reported `9` after taking a photo. LCD in
A at f/2.8, hexadecimal, leading zeroes omitted:

```
P22 GT 9 0        ON OFF 12 02       ER CL 0 0
TX N 119 119      + - 12 0           DR BR 0 2
WN RS 0 2         FG FS 9 0287       C6 CH 04DE 0
AV RC 4 0         UI CT 6F3BA231 7D0 CW CC 0 2
AT C0 B5 0287
```

Release execution was the first failed check. The cached focus at
that instant matched the baseline; the later live value differed.
Clear was acknowledged. Probe 22 requires a P → A restart here too.
