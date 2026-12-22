# E-P1 ringprobe24 — wake in A and keep using the ring

E068 · `builds/e-p1-v27-ringprobe24.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `151f89e5e1e48f6fa9e351383ee8577acde367832b52da80ba8ac48ac0b03414`

Use the original 17mm f/1.8 firmware 1.1, ring forward, distance
scale hidden. Full battery, camera off in P. Insert the card, hold
OK, switch on and release OK. Leave power and covers alone through
the black screen until the lamp blinks. Switch off and start normally.
Check **P24 GT** (BODY 2.6). Use single frame, Natural, 4:3, IS and
face detection off. [Stock recovery](e-p1-v2.7-ringprobe21-test.md).

## Wake without changing mode

1. Set sleep to **1 minute**. In **P**, select **S-AF** with **no MF**
   underneath. Focus, release fully and wait for `F` on the top row.
2. Switch to **A**. Wait for `7`, `ON OFF 12 0`, `ER CL 0 0`. Turn
   the lens ring to about f/4. Stop turning. Photograph the LCD with
   a phone, then let the camera sleep.
3. **Stay in A.** Half-press and hold until live view returns. Release
   completely without taking a picture. Keep your hands off the ring.
   Wait two seconds, then photograph the entire LCD before turning.
4. At `7`, check the aperture stayed where you left it. Turn clockwise
   from behind the camera: the f-number should rise. Stop, pause and
   turn anticlockwise: it should fall. Focus may change for AF, but
   must stay put during each turn. Repeat after a longer sleep.
5. Take a photograph, release and check the ring still works at `7`.

## Past the old limit

Set sleep to **Off** or the longest available interval for this test.
Start again in P at `F`, then A at `7`. Leave the shutter alone.
Watch the first number on `WN RS`. A brief `E` or `8` during renewal
is normal. At `WN 4` or higher, look for `7` again and `TX N` moving.
Turn both ways and photograph the screen. Restore your sleep setting.

## Unexpected stop

Photograph the LCD **before switching modes**. Include the first row,
`FG FS`, `KY WT` or `KY ST`, `C6 CH`, `AV RC`, `ON OFF`, `ER CL`.
Ignore leading zeroes; the numbers are hexadecimal.

* `9`, `FG 2`, `KY WT`: live view was lost. `WT` is the remaining
  wake budget. If positive and cleanup reads `12 02` with zero errors,
  try one more half-press with live view visible, then release fully.
  `KY 1` means half held; `3` means released. `KY ST` shows the stable
  pass count. Only `7` is ready.
* If still stopped with acknowledged cleanup, try P → `F`, A → `7`
  and report whether that worked. A new P session resets counts.
* For `C`, errors, unconfirmed clear, focus movement during a turn
  or aperture changes at rest, stop the test. Leave the lens attached
  and power down normally once card activity stops.
