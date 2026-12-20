# E-P1 ringprobe10 — can the 17mm report turns with focus stationary?

**Do not install.** The control reply expectations in this historical
procedure were disproved by the [probe 12 camera result](e-p1-v2.7-ringprobe12-test.md#camera-result--2026-12-20).

E068 only · `builds/e-p1-v27-ringprobe10.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `8fccb5178bb48b8443819851a24ee141679c6496db702eebe5187e542ac17231`

**First check the lens version in FIRMWARE.** This trial is for the
original M.Zuiko 17mm f/1.8 on **1.2**. If different, send the version
and stop. Keep the clutch forward and the lens mounted throughout.
This body build temporarily requests encoder reporting. It does not
change aperture, command MF drive, or update the lens.

## Flash once

Use a charged battery, **P**, plain **S-AF** (+MF off), 4:3, Natural,
IS and face detection off. Keep `build/stock-recovery/card/DCOLYMP/E0689999.BIN`
available. With power off, insert the prepared card. Hold **OK**, power
on and release OK. The screen stays black and the lamp lights. Leave
power and covers alone until the lamp blinks. Switch off and boot normally.
Check BODY 2.6, `P10 GT` on screen, `FW FL 00001200 00110011` and normal
AF in P. If the camera or lens behaves abnormally, stop. Stock recovery
uses the same procedure with only the stock updater in DCOLYMP.

## First three screens

Use a tripod and a detailed target with objects in front and behind it.
Note the FOCUS RING direction setting. For **each row**, start from power
off in P, focus on the same mid-distance target, release the shutter fully,
wait two seconds, then switch to **A**. Start when `ON OFF` shows `73 0`
and the right number on `TX N` starts counting. Leave the shutter alone.

| Boot | While N advances |
|---|---|
| 1 — rest | Hands off. Check the result below before continuing. |
| 2 — CW | Turn slowly clockwise as seen from behind the camera for a few seconds. Don't reverse. |
| 3 — CCW | Turn slowly counterclockwise, without reversing. |

Watch sharpness **throughout** each turn. If focus moves, stop turning
and report it even if focus comes back. Photograph the **whole LCD** with
a phone after both transfer results appear. Label each photo. A normal
completed screen reads (leading zeroes omitted, **hex**):

```
P10 GT   8   0
ON OFF  73  63
ER CL    0   0
TX N    80  80
```

Return to P and switch fully off between trials. No reflash. If the
window stalls, return to P to request cleanup, allow live view to resume
and photograph the screen. If OFF is missing after ON, either error is
nonzero, the state is `C`, or anything unexpected happens, **stop the
series and power off normally**. Send that screen and trial label.
Do not change lenses or start another window to try to clear it.

## Controls

* After a completed turn, before switching off, return to P. Check S-AF
  lock at two distances and that turning in plain S-AF leaves focus fixed.
  Select MF and verify normal focusing, then S-AF+MF and verify normal
  manual adjustment after locking. Restore plain S-AF.
* Fresh boot, P → A as above. **No ring turn.** While N is advancing,
  half-press to autofocus on a different distance. Report lock, actual
  focus travel and the final screen. An observed interruption should end
  at `9` with OFF `63` if enabled. The sampled flags can miss AF; an
  interrupted read is discarded. A run with no accepted readings during
  AF travel cannot establish silence during AF.
* Fresh boot, P → A, return to P while N advances. Check `9`, OFF `63`,
  normal AF and that returning to A does not start a second trial.

**Evidence needed:** no signed activity at rest, consistently opposite
signs on CW and CCW with no focus movement, no AF-only false input, and
normal operation after cleanup. The signs need not match a predetermined
direction. A successful transfer is not a readback of the lens setting.
An absent field alone proves neither activation nor removal.

## LCD key

* `P10 GT`: state and stock ring gate. `0` waiting (12 eligible passes),
  `1/2` queued/sent, `3` error, `4/5` missing/invalid result, `6` other
  capability, `7` sampling, `8` complete, `9` interrupted, `A` awaiting
  enable, `B` cleanup required after uncertain enable, `C` cleanup
  unconfirmed. `FW FL` is the body record's revision and focal pair.
* `ON OFF`: transfer checksum replies. `ER CL`: first transfer/read error
  and separate cleanup error. `7001` cancelled before send, `7002` no
  buffer, `6C18` checksum or invalid status. Zero errors alone don't
  qualify a run: check state and both replies.
* `TX N`: private timer requests / accepted samples, excluding controls.
  `W1 SW`: capability / last private status. `AK LN`: last **read**
  checksum reply / frame length including checksum.
* `+ -`: positive / negative samples. `ZE NA`: explicit zero / absent.
  `UP DN`: summed magnitudes. `C6 CH`: current focus value / accepted
  raw focus mismatches against the initial value. The first mismatch
  stops the trial; `CH 0` cannot prove optical stability.
