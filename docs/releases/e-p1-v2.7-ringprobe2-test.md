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

## The test: 5 photos of the screen (phone, all 12 lines sharp; dim scene, textured target 1-3 m)

Mode A, AF MODE S-AF, power on, live view. The lines to read: line 4 `T6`, line 5 `GT` and `ER`, line 12 `ON` / `OFF`, lines 9-11 `CHG` / `NBUSY`.

| # | Do this | Photo | Expect |
|---|---|---|---|
| 1 | A, S-AF, hands off 5 s | 1 | `ON 01`, `T6 01`, `ER 0`, `GT 0001` (it was 0000 on probe card 1) |
| 2 | Ring a quarter turn clockwise, slowly, **no half-press**; hold still | 2 | `CHG` up, `NBUSY` unchanged, `D` and `S` of one sign |
| 3 | Ring still: half-press to AF lock and release, three times | 3 (after the third) | `CHG` and `NBUSY` rise together; `ON` still `01` |
| 4 | Mode **S**, S-AF: hands off 5 s, then the ring a quarter turn clockwise, slowly | 4 | as photo 2 (the counters restart when the mode changes); `ON` still `01` |
| 5 | Back to A. AF MODE to MF, wait 3 s; AF MODE back to S-AF, wait 3 s | 5 | `GT 0001`, `ON 02` (a second ring-on after about half a second), `ER 0` |

Also write down: did the screen freeze or the picture stutter at any step, did MF Assist (enlarged view) pop up during the half-presses or ring turns, did focus follow the ring in S-AF, did the shutter still fire.
Send the 5 photos with the lens model.

If the screen froze right after entering S-AF (photo 1 impossible): the blocking ring-on command is the cause. Power off (take the battery out if it does not respond), recover as below, and say so.

## Recovery

Card formatted in a computer or another camera if this one does not boot: `DCOLYMP` holding only the stock `E0689999.BIN` from `build/stock-recovery/card/`, full battery, hold **OK** at power-on.
Then flash 2.6 again the same way, from `build/e-p1-v26/card/`.
