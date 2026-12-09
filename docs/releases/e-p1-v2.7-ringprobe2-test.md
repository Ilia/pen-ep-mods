# E-P1 2.7 ring probe 2: camera test (not a release)

Build spec: `builds/e-p1-v27-ringprobe2.json` (pinned) = the ring probe of probe card 1 (#117) plus the **stock ring-on command** (fallback D1), on 2.5. No memory probe.
Card file: `build/e-p1-v27-ringprobe2/card/DCOLYMP/E0689999.BIN`, sha256 `eb02cf20fdd9dfa6f0c16e9481e70207feec0800e33968d41e1f32a1bcc69fcc`.
Why: probe card 1 showed the lens reports the ring only after the camera sends "ring on", which stock does in MF only. This build sends it in A and S with S-AF, and sends "ring off" when you
leave that state for P or M. Details and evidence: `research_notes/E-P1 lens ring/README.md` section 7.

**What changes for you:** in A or S with S-AF the focus ring will probably move focus now (as in MF), and the camera may react to the ring (MF Assist). That is the point of the probe, not a fault.
The readout is now also drawn in MF with PEAKING on.

## Before flashing

- On 2.6: set **Image Aspect 4:3**, Picture Mode Natural, IS OFF (this build is 2.5-based: no 5:4 / 21:9 / XPAN, no PEAKING LVL / ZEBRA). Camera language does not matter.
- FACE DETECT off. Native electronic MFT lens with a by-wire focus ring (the prime from probe card 1). Write down the lens and the FOCUS RING direction setting.
- Recovery card file ready on the computer: `build/stock-recovery/card/DCOLYMP/E0689999.BIN` (stock 1.4).
- FIRMWARE shows BODY 2.6 on this probe too. The 12 lines on live view tell it apart from the release.

## The test: phone photos of the screen (all 12 lines sharp; dim scene, textured target 1-3 m)

Revised after the Opus review (2026-12-09, FLASH WITH CHANGES, no byte changes).

Mode A, AF MODE S-AF, power on, live view. Lines to read: line 4 `T6`, line 5 `GT` and `ER`, line 12 `ON` / `OFF`, lines 9-11 `CHG` / `NBUSY`, line 12 `PASS`.
Use a card with nothing valuable on it. Note the MF ASSIST setting (run once with it OFF if you can).

**Pause rule:** after entering S-AF, after releasing a half-press, and after any mode or AF MODE change, **wait at least 2 s before pressing anything**. The ring-on command is sent about a second after each of these, and a button press during it is the one untested overlap.

Notes on the counters: stock switches the ring off at every half-press and shot, and this probe switches it back on about a second after release, so `ON` goes up by one after each half-press, menu visit or playback. `ON` / `OFF` count attempts, not lens answers; the real proof is a ring turn that raises `CHG` while `NBUSY` stays the same.

| # | Do this | Photo | Expect |
|---|---|---|---|
| 1 | A, S-AF, hands off 5 s | 1 | `ON 01`, `T6 01`, `GT 0001` (it was 0000 on probe card 1) |
| 2 | Ring a quarter turn clockwise, slowly, **no half-press**; hold still | 2 | **`CHG` up, `NBUSY` unchanged** (the key result); `D` and `S` of one sign |
| 3 | Ring still: half-press to AF lock, release, wait 2 s; three times | 3 | `CHG` and `NBUSY` rise together; `ON` about `04` |
| 4 | Ring a quarter turn again, no half-press | 4 | as photo 2: ring still reported after the half-presses |
| 5 | Mode **S**, S-AF, wait 2 s, then the ring a quarter turn | 5 | as photo 2 (counters restart on a mode change) |
| 6 | Mode **P**, S-AF, wait 2 s, turn the ring | 6 | `OFF` up by one, `T6 00`, `GT 0000`, ring changes nothing |
| 7 | Back to A, S-AF, wait 2 s. AF MODE to **C-AF**, wait 2 s | 7 | `T6 00`, `GT 0000` (stock switched it off; `OFF` unchanged) |
| 8 | AF MODE back to S-AF, wait 2 s. MENU and back; PLAYBACK and back (wait 2 s each) | 8 | `GT 0001` again, `ON` up by one per return |
| 9 | Take one real photo, wait 2 s | 9 | shot and card write fine; `GT 0001` again |
| 10 | Power off and on, A S-AF, wait 2 s; check AF and MF still work | 10 | readout starts again; AF and MF as stock |

Also photograph `PASS` twice about 10 s apart once (to measure the pass rate), and write down: any freeze or stutter, MF Assist pop-ups, whether focus followed the ring in S-AF, whether the shutter fired.
Send the photos with the lens model.

**If it freezes at any step:** write down the step and the last button pressed, take the battery out, then recover as below if it does not boot normally.

## Recovery

Card formatted in a computer or another camera if this one does not boot: `DCOLYMP` holding only the stock `E0689999.BIN` from `build/stock-recovery/card/`, full battery, hold **OK** at power-on.
Then flash 2.6 again the same way, from `build/e-p1-v26/card/`.
