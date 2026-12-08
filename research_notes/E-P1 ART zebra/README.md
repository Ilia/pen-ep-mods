# #123 zebra in ART live view: static cause (2026-12-08)

Static study, fw 1.4 + rc4 image. Labels: **V** read from bytes / camera result, **I** inferred, **U** unknown. Nothing built (owner: 2.6 ships
zebra as it is; sensor-luma zebra in ART is a 2.7 item). No code was written, so no tests or mutation.

## Camera data (rc4, owner)
Peaking works in every ART slot. Zebra HIGH: ART 1 and 6 good, ART 2, 3, 4 few marks, ART 5 none. P/A/S/M fine (V).

## 1. The hook and gates are not the cause (V from the camera)
Peaking shares the hook 0x6F52FB4E, the time-out 0x6025D328 == 60, display index 0x6F5342AD == 0, gate 0x6F5220CB and face-task flag with
zebra, and it draws in all six slots. Zebra draws in ART 1 and 6. So the body runs, passes every gate, and the plane index 3 / palette 3 draw.
What differs per slot is only the luma the zebra test sees.

## 2. Which buffer zebra reads in ART (I, strong)
The same on-screen buffer as everywhere: `table[(idx+2) mod 3]` (table 0x6F595BE0, idx 0x6025D664), 960x240. Peaking reads it too and marks edges
of the art-processed picture in every slot, so it holds the finished ART image (glow / grain / curve already applied). Nothing in the body
selects a different buffer per mode. ART 2/5/(3/4 "slow" filters) cap the LV rate (85-180 ms per frame, `pin-hole.md`): zebra and peaking
redraw per pass, so marks follow the art frame cadence; this does not change luma.

## 3. Why the luma never reaches the threshold (I; the per-slot pattern fits)
Zebra marks Y >= 250 / 235 / 220 (LOW / NORMAL / HIGH) of the displayed 8-bit luma. Y of a clipped area is the look's tone-curve white point:
- The stage-2 tone curve is built per job by 0x6F1FA4C6 (jump table 0x6F3031B4 on the mode code; ART 69-74 and LV 78-83 pick fixed curves:
  ART 1 0x6F2FE574, 2 0x6F2FE374, 3 0x6F2FE774, 4 0x6F2FE974, 6 0x6F2FEB74, 5 0x6F2FF374 when c34 == 2, i.e. LV (I)), then composed with a near-identity
  1024-entry table (0x6F2FF586 / FD86 / 0586) and stored at block 0x601F4E00 + 224 = **0x601F4EE0**; 0x6F1F47FA copies it into ISP table A (0x9B610000).
  A look file's curve (`LOOKS/ARTn.LUT`) replaces the table behind that pointer.
- **Built-in rc4 curves do not explain it (V, computed):** out(220 / 235 / 250 / 255) >> 2 is 228/239/250/253 (ART 1), 222/235/247/250 (2),
  225/237/248/251 (3), 227/236/247/250 (4), 233/242/250/252 (5), 223/235/247/250 (6); P/A/S/M flat curve 0x6F2FB774 is the identity.
  ART 5's built-in curve is brighter than P.
- **Shipped look files do (V arithmetic, U which files are on the owner's card):** film fits made by `tools/epm2mod_luts.py` have white points
  (curve[255] >> 2): Portra 400 224 (ART 1), Portra 160 224 (2), Velvia 218 (3), Kodachrome 206 (4), **Tri-X 207 (5)**, Vision3 500T 222 (6).
  HIGH is 220: ART 1 and 6 can only mark a fully clipped area (reaches 222-224); ART 3/4 never reach 220 without overshoot (sharpening, noise);
  **ART 5 never (207) and has no sharpening** (L5: zero sharpness tables 0x6F302E42/4A), so no overshoot; ART 2 adds the glow blend (pulls
  highlights toward the blurred copy). This reproduces all six camera results (I). **Check:** remove `LOOKS/` (built-ins, white 250-253) or use a
  linear-curve LUT: HIGH should then mark in every slot, ART 5 included.
- ART 5 LV path (V): 0x6F531DC8 / DEA (flags 8|16, 83 adds 32), art task handler 0x6F534C64: grain texture (expanded once by 0x6F534D79), hardware blend
  0x6F5666E1 with weights 256 / 256 flag 16, then job 23 resize back. Whether the grain blend lowers luma further: U (blend semantics not decoded).

## 4. Is there a pre-look buffer? (V/I): no
The tone curve is applied by the ISP hardware (table A) before any frame reaches RAM. The art task's input is the already-curved 640x480 frame; the
glow / grain blends run on top of it. No RAM buffer holds pre-curve luma, and the ISP does not give a second stream (only one live at a time).

## 5. What a 2.7 "sensor-luma" zebra would cost (design, not built)
Do not look for a buffer: **invert the curve instead.** Threshold per pass T' = min(T, F[T] >> 2), F = u16[256] at the pointer *0x601F4EE0
(accept only 0x60xxxxxx / 0x6Fxxxxxx pointers, floor T' at 160). In P/A/S/M with the flat curve T' == T (zebra unchanged, V); with a look
the marks mean "pre-curve luma >= T" in every slot, from the loaded file, no per-slot constants. Cost: it changes sa-both2's own body, so a new spec
`sa-both3` = sa-both2 + about 40-60 B (room: #45's claim 0x6F1B5F00-0x6F1B61BF), simulator-testable with a fake F; open (U): that 0x601F4EE0
is current during LV (not stale from a still job), that table A is the luma curve and out >> 2 is the buffer luma (I). Not covered by the curve
inverse: the glow blend (ART 2) and grain (ART 5) acting after the curve. A probe that shows max Y per slot would settle the U items first.
