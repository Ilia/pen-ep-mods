# E-P1 ringprobe7 — private capability test

`builds/e-p1-v27-ringprobe7.json` · E068 only · `DCOLYMP/E0689999.BIN`
SHA-256 `05a135e2d0023d1dc018e49a4869be796dcbe6ffd8236afbaf860b893a78aa42`

One question per power-on: does this lens advertise Olympus dial reporting?
No ring turns are needed. The probe sends no focus, ring-on or update command.
The diagnostic replaces the peaking display. The firmware menu still reads BODY 2.6.

## On camera

1. Fully charged battery. Start with the 17mm f/1.8, clutch forward (toward the
   subject). Use **P**, plain **S-AF**, S-AF+MF off, 4:3, Natural, IS and face
   detection off. Keep the stock recovery file available at
   `build/stock-recovery/card/DCOLYMP/E0689999.BIN`.
2. Flash once: camera off, insert prepared card, hold **OK**, switch on, release
   OK. Black LCD and steady lamp are expected. Leave power and covers alone
   until the lamp starts blinking. Switch off, then on normally.
3. In P, look for **P7 ID** and `ST 0`, `TX 0`. Check BODY 2.6. Aim at a
   fixed, detailed subject. Switch to **A**. Leave the ring and shutter alone
   for five seconds. Take a **phone photo of all 16 lines**, including `WF EX`.
   If the display stays at 0, 1 or 2 after ten seconds, photograph it anyway.
4. Once the result is stable (ST 3–8), check normal S-AF with one half-press
   and release. Check the first row keeps counting and TX does not increase.
   Report any focus movement **before** the half-press, hang or AF problem.
   If anything behaves abnormally stop the test. Stock recovery uses the same
   OK updater with only the stock file in DCOLYMP.
5. Return to P, power off, mount the 45mm f/1.8, **power on normally** and
   repeat steps 3–4. Label the photos by lens; include lens firmware versions.
   No second flash. Leave the E-P5 on stock 1.7.

## Reading the photo

All numbers are hex. Each label pair names the two numbers to its right.
`P7 ID` shows lens class and live-view passes. `LK LI` shows primary link
and the two info bytes. `GT C6` shows ring gate and the focus-related cell.
`DW TX` should reach `C 1` (12 eligible passes, one submission).

| ST | Meaning |
|---|---|
| 0 | Waiting for 12 consecutive eligible live-view passes |
| 1 / 2 | Queued / submitted, awaiting completion |
| 3 | Error: photograph ER. `7001` = cancelled at dispatch, `7002` = buffer unavailable. `6C04` is an early transport timeout. |
| 4 | Queue completed without a transport result |
| 5 | Invalid header, selector, ACK, checksum, size or count |
| 6 | Valid reply: zero words or W1 bit 0 clear |
| 7 | Valid reply: W1 bit 0 set. Candidate for a separate motion test. |
| 8 | Unexpected extra bytes; inspect before interpreting |

`HD LK` is the completed descriptor header and selector (expect `C1020000 0`),
not proof of transmission. `AK IX` is the command sum (`C3`, `FFFF` if unset
after submission) and a snapshot of the driver's shared byte index. `LN N`
is declared length including checksum and function-word count. `W1`–`WF` are
the first N words in order, zero-filled thereafter; `EX` is surplus length.
Only 6 and 7 are conclusive capability results. Neither demonstrates rotation.

## Camera results — 2026-12-20

Both photos show A, class `110A`, primary link up, info `0000`, gate 0,
`DW C`, `TX 1`, `ER 0`, `HD C1020000`, selector 0, `AK C3`, `IX 3`.
Lens names below assume the requested order; neither screen identifies the
lens model. The first C6 also matches the earlier 17mm S-AF baseline.

| Photo | Assumed lens | C6 | ST | LN | N | W1 | Interpretation |
|---|---|---|---|---|---|---|---|
| 1 | 17mm f/1.8 | `035D` | 7 | 6 | 1 | `20000001` | Dial capability bit set |
| 2 | 45mm f/1.8 | `0404` | 6 | 2 | 0 | absent | Valid empty list |

Both states require a matched, checksum-valid reply of exact length. The
second screen's zero-filled W1 is not a received word. The first word also
has bit 29 set; its meaning is unknown. Neither photo establishes what moves
the counter, whether optical focus stays put, or how AF behaved afterward.
