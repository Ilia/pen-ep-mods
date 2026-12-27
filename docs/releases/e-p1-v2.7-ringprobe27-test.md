# E-P1 2.7 beta 1 + ringprobe27 — Olympus 25mm f/1.8 first

> **Withdrawn from camera testing, 2026-12-27. Do not flash or repeat.**
> With the overlay visible, the owner reported that live view freezes
> after about 10–15 seconds of turning the 25mm ring in either direction.
> The camera then shuts down and restarts normally. The cause is unknown.
> The procedure below is a record of
> the experiment. Turning BATTERY % off only hides the display; it does
> not remove the lens dispatcher hooks.

This measures
what the lens already reports in plain S-AF. It adds no lens commands.
The ring should change neither focus nor aperture. The final half-press
is the only time we want focus to move during the recording.

## Install

Use the E-P1 body updater `build/e-p1-v27-ringprobe27/card/DCOLYMP/E0689999.BIN`,
SHA-256 `7a589d64d06eaf7c9e3a73a080ac84077f3c93b436312df080bdab076c89f597`.
Check that it is the only file in `DCOLYMP`. The earlier probe 25 card
is a different build. The unmodified beta does not have the prompts.

1. With the 25mm mounted, use a full battery, English, Natural, 4:3,
   a stock Fn assignment and IS off. Switch off in **P**.
2. Insert the verified card. Hold **OK**, switch on, then release OK.
   Leave power, doors and lens alone through the black screen until the
   lamp **blinks**. Switch off, then on normally. **BODY 2.6** is correct
   for [2.7 beta 1](https://github.com/Ilia/pen-ep-mods/releases/tag/e-p1-v2.7-beta1).
3. Select **S-AF** without MF underneath, single frame and face detection
   off. In Custom Menu D set **BATTERY % ON** and **FILM NAME OFF**.
   In Custom Menu A set **FOCUS METER OFF**. Turn zebra and peaking off.
   Return to ordinary
   live view with shooting information visible. Use INFO if in picture-only
   view. The test appears when the battery percentage is the only widget.

## One run

In **P**, focus on a detailed nearby subject with a half-press. Release
fully and wait two seconds. Have a more distant subject ready for the
final AF check. Keep the camera and lighting steady for the turns.

Look at **row four** for the prompt. Switch to **A** only at **`GO A`**
(`00000001`) with **`P27 LN 00000001 0000001F`** on row two. If the
length differs or the prompt stalls, photograph the screen and stop.
Read directions **from behind the camera**, looking towards the subject.

| Prompt | What to do |
|---|---|
| `WAIT`, `REST` | Hands off the shutter and ring. |
| `STOP` | Let go of the ring. Wait for the next prompt. |
| `CW` | Turn clockwise steadily until `STOP`. |
| `CCW` | Turn anticlockwise steadily until `STOP`. |
| `AF NOW` | Leave the ring alone. Aim at the distant subject, half-press once to focus and release fully. Do not take a picture. |
| `DONE` (`0000000A`) | Photograph the entire LCD with a phone **before** changing mode. Label it “25mm f/1.8”. Say whether focus stayed still during both turns and moved during AF. |

If focus moves during a turn, `RETRY` appears or the camera behaves
unexpectedly, stop and photograph the screen as it is. To repeat after a
missed prompt, return to **P**, wait for `GO A` and start again. Going
back to P clears the previous result. Turn **BATTERY % OFF** to hide
the test. Reinstall unmodified beta 1 to remove it.

## Reading the result

All numbers are hexadecimal. Top rows: focal pair / lens firmware,
last acknowledged phase / received length, lens class / maker. The mode
icon can obscure some labels. Rows `REST N`, `CW N`, `CCW N`, `AF N`
show accepted reply count and a mask of bytes differing from the first
rest reply. All four counts must be nonzero. `ERR FC` shows rejected
replies or new lens information / last sampled focus. Require zero errors.

`AF MOV` gives busy and focus-change masks. In either column `1` is rest,
`2` clockwise, `4` anticlockwise and `8` AF. `MOV 10` flags movement in
a pause. Ideally both columns read `8`. Any low three bits or pause
movement undermine the stationary-focus comparison. If AF does not move
focus, repeat with more separation between the targets.

`CW CC` shows byte positions with bits seen only in one turn, after
excluding rest and AF. `ON REV` counts replies differing from baseline
during each turn. `CAP GT` and `C6 DR` are live lens flags / ring gate
and focus position / direction setting. A changed byte is a lead, not
proof of a signed encoder. A zero mask covers only the stock replies
sampled here.

## Camera observation — 25mm f/1.8, first run (2026-12-26)

The owner's LCD photo shows A, f/1.8, `MM FW 00190019 00001000`
(25mm, lens firmware 1.0), `DONE A`, `LN 1F` and zero errors. All
four windows received replies. Both turn windows show `8C` (140)
replies, with zero changed-byte masks. `ON REV` and `CW CC` are both
`0 0`. No sampled byte distinguished either turn from rest.

**AF control missing.** The AF change mask and `AF MOV` were also
zero. The photo alone cannot establish when the shutter was pressed
or whether focus visibly moved. The follow-up was stopped after the
freeze and shutdown report. There is no confirmed near-to-far AF result.
The published 25mm firmware analysed offline was 1.1, not the installed 1.0.
