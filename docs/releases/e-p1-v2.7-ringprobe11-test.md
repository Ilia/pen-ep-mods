# E-P1 ringprobe11 — read the 17mm f/1.8 v1.1 ring data

E068 only · `builds/e-p1-v27-ringprobe11.json` · `DCOLYMP/E0689999.BIN`

SHA-256 `b651028586fba2f2a9b1eca8f8868bc7b536677f8a5cf6920fa95f2c020e94af`

**One photo, no ring turns.** This body diagnostic asks for the lens's
capabilities and, if they match, its ring-counter parameters. It sends
no lens settings, lens updates, focus or exposure commands. The readings
are not a live count of turns.

1. Mount the original **17mm f/1.8**, clutch forward, fully charged
   battery. Set **P**, plain **S-AF** (+MF off), 4:3, Natural, IS and
   face detection off. Power off. Keep the stock recovery updater
   `build/stock-recovery/card/DCOLYMP/E0689999.BIN` available.
2. Insert the prepared card. Hold **OK**, switch on and release OK.
   The screen stays black and the lamp lights. Leave power and covers
   alone until the lamp blinks. Switch off, then start normally in P.
   Check `P11 GT` on the LCD. BODY still reads 2.6.
3. With shutter released, **switch P → A once**. Leave the ring and
   shutter alone. Wait a few seconds and photograph the **whole LCD**
   with a phone, whatever it shows. Send that photo. Return to P and
   power off. If the display or lens behaves abnormally, stop. Stock
   recovery uses the same procedure with only the stock file in DCOLYMP.

## Reading the screen

Hex, leading zeroes omitted. Expected for the 1.1 lens if its ring
parameters match the 1.2 image:

```
P11 GT   8         0
FW FL    1100      00110011
ID IN    110A      00034100
TX ER    2         0
AK LN    C4        5
W1 P1    20000001  01040B0B
LO HI    0B0B      0104
```

* `P11 GT`: state / stock ring gate. `0` waiting, `1/2` queued/sent,
  `3` error, `4` missing reply, `5` invalid frame, `6` different data,
  `7` between inquiries, `8` both match, `9` interrupted.
* `FW FL`, `ID IN`: lens version / focal pair, class / ordinary flags.
* `TX ER`: requests sent / error (`7001` cancelled, `7002` no buffer).
  `AK LN`: last completed read checksum reply / length including checksum.
* `W1 P1`: first capability word / ring parameter page. `LO HI` splits
  that page into two 16-bit values. Even a match does not verify how
  this revision enables or clears reporting.
* `C6 C0`: current and starting focus values. `LK LI`: primary link and
  maker bytes. `A4 DW`: ordinary status and settled passes (target `C`).

## Camera result — 2026-12-20

**Read-only comparison passed.** One owner photo, E-P1 in A, original
17mm f/1.8. The A icon covers the probe label at top left. The visible
state is `8` and the display matches the comparison above. Remaining rows:

```
C6 C0    035D      035D
LK LI    1         0
A4 DW    E040      C
```

`FW 1100` confirms lens 1.1. `TX 2 ER 0` and state `8` mean both
inquiries passed validation. The second reply (`AK C4 LN 5`) contains
`0B0B / 0104`, the same parameters as the 1.2 image. The focus values
agree at the two observations. No rotation, encoder enable/clear or
stationary-focus test was performed by this probe.
