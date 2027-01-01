# E-P1 2.7 beta 1: 25mm ring and autofocus check

**Superseded by [probe 29](e-p1-v2.7-ringprobe29-test.md).** The owner
confirmed P with `GO A` and `00000001 0000001F`, followed by A with
`RETRY`, length `1F` and zero samples. No further probe 28 run needed.

## Unmodified beta — passed on 27 December 2026

The owner reported that the 25mm live-view and near-to-far S-AF check
worked on unmodified E-P1 2.7 beta 1. The next check is probe 28 with
the ring untouched, including during `CW` and `CCW`.

The first check used **unmodified 2.7 beta 1**. The card was then
prepared for probe 28. Do not use probe 27 again. With the 25mm mounted, a full
battery and the camera off, hold **OK** while switching on, then release
OK. Leave power, doors and lens alone while the screen is black. Wait
for the card lamp to blink about twice a second. Switch off, then on
normally. **BODY 2.6** is expected on both builds.

Use English, Natural, 4:3, a stock Fn assignment, IS off, plain **S-AF**
(no MF), single frame and face detection off. Set Custom Menu D →
**BATTERY % ON**, **FILM NAME OFF**; Custom Menu A → **FOCUS METER OFF**;
zebra and peaking off. Use INFO to show shooting information in live view.

Expect a battery percentage and **no debug text**. In **A** leave the
ring alone for 30 seconds and check that live view keeps moving. Half-press
on print about 40 cm away, release fully, then half-press on a detailed
subject several metres away. Report stability and visible refocusing.
Stop here until this check passes.

## Next, with a separately verified probe 28 card

E-P1 body updater `build/e-p1-v27-ringprobe28/card/DCOLYMP/E0689999.BIN`,
SHA-256 `fe290ed290d0074ead2efb8c2a201f70a39b0a9044e15e92f30fd1b93edaa3ae`.
Use the same update sequence and settings. This probe only observes normal
lens replies. The ring should change **neither focus nor aperture**.

1. In **P**, half-press on the nearby print, release fully, then leave
   the camera in live view for 30 seconds. Check that the scene still moves.
   Require `GO A` and `P28 LN 00000001 0000001F`. If either is missing,
   photograph the LCD and stop.
2. Switch to **A**. For this first check **leave the ring alone** through
   `WAIT`, `REST`, `CW`, `CCW` and each `STOP`. This is the no-turn control.
3. At `AF NOW`, aim at the distant subject. Half-press until lock and
   release fully. Do not take a photo. The prompt waits for a half-press.
4. At `DONE 0000000A`, **photograph the entire LCD with a phone before
   switching modes**. Report whether focus visibly moved. P clears the result.
   If a prompt stalls, `RETRY` appears or operation is abnormal, stop.
5. Only after the no-turn result is checked, repeat from P. This time
   make **one brief turn** at `CW` and one at `CCW`, viewed from behind
   the camera. Let go immediately after each. Keep framing and lighting
   steady until `AF NOW`. Stop if focus moves during either turn.

## Reading the two photographs

Require nonzero counts in all four windows, zero errors (`ERR FC` left),
`KEY GT 00000001 00000000` and visible refocusing with `AF MOV` right
column `00000008`. Ideally the left (busy) column is also `8`. `KEY`
bit 0 means a half-only contact occurred during AF; bit 1 flags another
contact, including an early press. AF sampling starts at the prompt;
the 60 visible passes to completion start only once bit 0 is set.

Compare the two runs. The right columns of `CW N` and `CCW N` mark bytes
different from the first rest sample. `CW CC` excludes bits also seen
at rest, during AF or in the opposite direction. A difference warrants
decoding; it does not establish direction. Flat turns with a working AF
control would narrow the search to signals outside these ordinary replies.
Turn off the diagnostic by reinstalling the unmodified beta.

## 25mm f/1.8 — first probe 28 LCD photo, 27 December 2026

The photo shows A, `00190019 00001000` (25mm, firmware 1.0) and length
`1F`. It appears to show `AF NOW` (`09`), not a confirmed `DONE` (`0A`).
The movement mask appears to be `1E`: the reported focus position
differed from the first rest sample during both labelled turn windows,
a pause and AF. This does not say when the optics moved or why. Even
a single earlier change can persist through later windows. The labels
do not establish that the owner turned the ring.

Do not use this run for direction. If still at `AF NOW`, complete the
half-press and photograph the result before resetting. A clean control
requires the shutter fully released from before switching to A until
`AF NOW` and the ring untouched throughout.

## 25mm follow-up — `GO P`, then `RETRY`

The next two photos show A with `GO P` (`00`) and then A with `RETRY`
(`0B`). The latter still shows `LN 1F` but all four sample counts are
zero. No usable comparison started. `RETRY` latches: it cannot advance
to `DONE` by waiting or pressing the shutter. P resets it.

The photos show 21:9. Restore 4:3 for consistency; aspect is not a
direct check. Verify plain S-AF in A, return to P, release the shutter
fully and check `GO A` / `00000001 0000001F` before switching directly
to A. If `RETRY` recurs, note whether `WAIT` or `REST` appeared first.
The probe does not store which check stopped it. Possible causes are
a mode or AF setting, a transient lens link or gate change, or losing
the overlay from `REST` through the last pause.
