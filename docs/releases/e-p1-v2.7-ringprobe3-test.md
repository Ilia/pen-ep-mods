# E-P1 2.7 ring probe 3: camera test (not a release)

Build spec: `builds/e-p1-v27-ringprobe3.json` (pinned). Card file: `build/e-p1-v27-ringprobe3/card/DCOLYMP/E0689999.BIN`, sha256 `4ff3385f009a78586bde3a0b1540e86c2e45885c8a56bda4018ddce764f33132`.
Same as ring probe 2 (stock "ring on" command in S-AF), but the "ring on" now carries a **different flag byte per mode**. Question: does any value make the lens
**report the ring turns (CHG goes up) while the focus does NOT move**? Details: `research_notes/E-P1 lens ring/README.md` sections 8 and 9.

## Which value is sent where (readout line 5, `SV`)

| Mode (S-AF) | Value sent | `SV` shows |
|---|---|---|
| A | FOCUS RING direction + 2 | `02` (direction 0) or `03` (direction 1) |
| S | 0x80 | `80` |
| M | 0xFF | `FF` |
| P | nothing: ring off (the control, as in ring probe 2) | `00` |

Stock sends only 0 or 1, which is what ring probe 2 did (focus moved with the ring). MF, S-AF+MF and C-AF stay stock's.
Changing mode in S-AF: about a second later `ON` goes up by 1 with the new value in `SV`. `OFF` may go up by 1 or stay the same (stock often switches the ring off itself on a mode change). Both are normal.

## Before flashing

Same as ring probe 2: on 2.6, Image Aspect 4:3, Picture Mode Natural, IS OFF, FACE DETECT off, the same by-wire prime lens, card with nothing valuable on it, recovery card file ready
(`build/stock-recovery/card/DCOLYMP/E0689999.BIN`). Note the FOCUS RING direction setting. FIRMWARE shows BODY 2.6. The readout now has **15 lines**; lines 13-15 are new (lens ID, lens record cells).

## The test (phone photo of the whole screen after each step, a dim scene, textured target 1-3 m)

**2 s pause rule:** after any mode change, AF MODE change, half-press or menu visit, **wait at least 2 s before touching anything**. The command goes out about a second later; a button press during it is the one untested overlap.

Do the block below once in **A**, then in **S**, then in **M** (always AF MODE S-AF, power on, live view). Then **P** once.

| # | Do this | Look at | Photo |
|---|---|---|---|
| 1 | Set the mode, S-AF, hands off, wait 3 s | line 5: `SV` is the value of the table, `ER 0`; line 4: `T6 01`; line 12: `ON` went up | 1 |
| 2 | Turn the ring slowly a quarter turn, **no half-press**. Watch the picture and listen | **Does the focus move** (picture sharpens or blurs, motor sound)? Line 10 `CHG`: up? Line 11 `NBUSY`: unchanged? | 2 |
| 3 | Turn it back the other way | same, and line 8 `D` / `S` sign flips | 3 |
| 4 | Half-press and release (AF), wait 2 s, ring turn again | `ON` up by 1, `SV` the same, then as step 2 | 4 |

In each of A, S and M, also take **one real photo** (full press) after step 4. In M, do not use BULB.

At the end, in P: wait 3 s, turn the ring: `T6 00`, ring changes nothing (photo 5). `SV` may still show the previous mode's value (e.g. `FF`) when stock switched the ring off first: that is fine.

Last: power off and on, check once that **MF** focuses with the ring and **S-AF** focuses on a half-press, as on 2.6. Then flash 2.6 back (below).

## What the result means

| What you see | Meaning |
|---|---|
| **`CHG` up, `NBUSY` flat, focus does NOT move** | **Found it.** Write down which mode (which value). Stop and tell me. |
| `CHG` up, focus moves | the value is only a direction flag: no help (as ring probe 2) |
| `CHG` flat, focus does not move | the lens ignores the value (also useful: tells me which values are dead) |
| `SV` not the table value in A / S / M after the 3 s wait | tell me (in P it may keep the old value) |
| `ER` above 0 | the lens answered the command with an error: note it |
| lines 13-15 change when you turn the ring but `CHG` stays flat | another cell carries the ring: send me the photos before and after |

Also write down: any freeze or stutter, MF Assist pop-ups, whether the shutter still fires, and the lens model. Photograph line 13-15 once with the ring still and once right after a turn (photos 2 and 3 cover it).

## If it freezes

Write down the step and the last button pressed, take the battery out. If it does not boot normally, recover below.

## Recovery

Card formatted in a computer or another camera if this one does not boot: `DCOLYMP` holding only the stock `E0689999.BIN` from `build/stock-recovery/card/`, full battery, hold **OK** at power-on.
Then flash 2.6 again the same way, from `build/e-p1-v26/card/`.
