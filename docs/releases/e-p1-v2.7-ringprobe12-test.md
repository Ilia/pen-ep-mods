# E-P1 ringprobe12 — original 17mm f/1.8, lens firmware 1.1

E068 only · `builds/e-p1-v27-ringprobe12.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `322c1dd40c480dfb0591105bf18c2a662c7fe15da95a1832f77c9e812d80cb7d`

**Superseded — do not repeat.** The expected control replies below
were wrong. See the camera result.

**First run: hands off the ring.** Probe 11 confirmed the two read
pages. This is the first test of the reporting controls on this lens
revision. It requests only the encoder bit, then requests its removal.
It does not update lens firmware, enable MF or adjust exposure.

## Flash once

1. Original 17mm f/1.8, clutch forward. Fully charged battery. Set **P**,
   plain **S-AF** (+MF off), 4:3, Natural, IS and face detection off.
   Keep `build/stock-recovery/card/DCOLYMP/E0689999.BIN` available.
2. Power off, insert the prepared card. Hold **OK**, switch on, release
   OK. The screen stays black and the lamp lights. Leave power and
   covers alone until the lamp blinks. Switch off, then start normally
   in P. BODY still reads 2.6. Look for `P12 GT` (the mode icon may
   cover the label), `F 0`, and `FW FL 1100 00110011` in live view.
   Stock recovery uses the same steps with only the stock file in DCOLYMP.

## Rest, then turns

Use a fixed camera and a detailed target with objects just in front and
behind it. For **each** run, start from power off in **P**. Half-press
to focus on the target, release fully, wait two seconds, then switch
to **A** once. Leave the shutter alone. One window per boot; no reflash.

1. **Rest:** do not touch the ring. Wait for the numbers to settle.
   Photograph the whole LCD. Normal completion in hex, omitting leading
   zeroes:

   ```
   P12 GT   8   0
   ON OFF  73  63
   ER CL    0   0
   TX N    80  80
   +  -     0   0
   PN PX   20   0
   C6 CH  ...   0
   ```

   Check that `C6` equals `C0` on the bottom row. **Stop here and send
   the photo if anything differs**, focus moves or the lens behaves
   unexpectedly. If sampling stalls, return to P, allow live view to
   resume for a few seconds for cleanup, photograph and power off
   normally. If OFF is missing, state is `C`, or either error is nonzero,
   do not repeat the trial or swap lenses while powered.
2. **CW:** only after a normal rest result. Fresh boot as above.
   When `ON OFF` shows `73 0` and `N` advances, turn slowly clockwise
   as seen from behind the camera. Keep turning in the same direction
   through `OFF 63` and the short `PN` count, until state `8` or an
   error. Watch sharpness the whole time. **Stop immediately if focus
   moves, even if it comes back.** Take a full LCD photo.
3. **CCW:** if the first turn completed normally, repeat on a fresh
   boot counterclockwise. Send the three labelled photos, the FOCUS
   RING direction setting and whether sharpness changed at any point.

Look for one sign on CW and the opposite sign on CCW. Zero and absent
are separate. `73` and `63` check transfer sums, not execution by the
lens. Silence after clearing matters most when turns produced signed
samples before clearing and continued without a pause. `PX 1` indicates
a field after clear, even if its value was zero.

## Follow-up controls after normal turns

* After a completed window return to P. Check S-AF lock at two distances,
  no focus travel on a plain S-AF turn, normal MF travel, then normal
  S-AF+MF adjustment after locking. Restore plain S-AF.
* On a fresh run, keep the ring still and half-press while `N` advances
  to focus at another distance. Photograph and report lock and travel.
  A sampled interruption should yield `9` and OFF `63`; discarded reads
  cannot demonstrate silence during AF.
* Fresh run: switch back to P while `N` advances. Check `9`, OFF `63`
  and normal AF. Returning to A must not restart the window.

## LCD key

* `P12 GT`: state and ordinary MF gate. `0` waiting for idle P, `F`
  waiting for eligible A, `1/2` queued/sent, `D` between inquiries,
  `A` awaiting set, `7` sampling, `B` cleanup required, `E` observing
  after clear, `8` complete, `9` interrupted, `3` error, `4/5` missing
  or invalid read, `6` different lens data, `C` cleanup uncertain.
* `ON OFF`: set/clear replies. `ER CL`: read/set and clear errors.
  `7001` cancelled, `7002` no buffer, `6C18` invalid status frame.
* `TX N`: active requests / accepted samples. `+ -`: signed sample
  counts. `ZE NA`: explicit zero / absent. `UP DN`: summed magnitudes.
  `PN PX`: quiet post-clear replies / unexpected field seen.
* `C6 CH`: current focus / raw focus discrepancies. `W1 P1`: both
  identity pages. `AK LN`: last read reply / length including checksum.
  `FW FL`: lens version / focal pair. `SW C0`: last private flags /
  initial focus. The readings cannot replace watching the optics.

## Camera result — 2026-12-20

One rest photo: A, `FW 1100`, `W1 20000001 P1 01040B0B`, state `C`,
`GT 0`, `ER CL 0 0`, `TX N 0 0`, `PN PX 0 0`, `AK LN C4 5`.
OFF reads `02`; ON appears to be `12` under the overlay. Both reads
passed. The probe rejected the set reply, immediately requested clear,
then rejected the clear reply too. No samples, including at rest.
The body resets its checksum at the data phase, so `12/02` are the
correct transport replies. This does not verify the lens bit's state.
