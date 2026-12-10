# E-P1 2.7 ring probe 5: camera test (not a release)

Build spec: `builds/e-p1-v27-ringprobe5.json` (pinned). Card file: `build/e-p1-v27-ringprobe5/card/DCOLYMP/E0689999.BIN`, sha256 `7e7f7a7669686e73bceb03d4b606608f8bfe7c8c252b118b3e0ff5a7f857807c`.
Question: does the lens **count ring turns by itself** and report the count when asked, the way the E-P5 asks, **with no "ring on" and with the focus not moving**?
Details: `research_notes/E-P1 lens ring/README.md` section 14.

**What is different from ring probes 2 and 3:** this build never sends "ring on". The ring should do nothing in S-AF, as on 2.6. It sends the lens two messages the E-P1 never sends by itself
(the E-P5 does): one question about a second after live view settles, then, only if the lens says it has a ring counter, a status request every 2 s. Only a lens the E-P5 would ask is asked (line 8 below); any other lens is sent nothing at all.

## Before flashing

On 2.6, Image Aspect 4:3, Picture Mode Natural, IS OFF, FACE DETECT off, the same by-wire prime lens as before (write down the model), card with nothing valuable on it, recovery card file ready
(`build/stock-recovery/card/DCOLYMP/E0689999.BIN`). FIRMWARE shows BODY 2.6. The readout has **12 lines**; lines 8-12 are new.

## The new lines

| Line | Shows | Read it as |
|---|---|---|
| 7 | `ID xxxx C4 xx PASS xxxx` | `ID` is the lens ID (yours was `110A`) |
| 8 | `LI aa bb LK cccc` | what the lens told the camera about itself. The question is only sent with `ID` 110A or higher, `LI 00 00` and `LK 0001` |
| 9 | `AK xx ER xxxx N xx LN xxxx` | `AK`: `00` not asked, `01` asked, `02` answered, `03` refused / failed, `04` no reply |
| 10 | `W1 xxxxxxxx W2 xxxxxxxx` | the answer. **`W1` ending in an odd digit (1, 3, 5, 7, 9, B, D, F) = the lens has a ring counter** |
| 11 | `TW xxxxxxxx RC xxxx PL xx` | `PL` counts answered status requests (goes up every 2 s), `RC` is the last ring count |
| 12 | `SM xxxx PS xxxx PE xx` | `SM` is the sum of the ring counts, `PE 01` = a status request failed and the probe stopped asking |

## The test (phone photo of the whole screen after each step; A mode, AF MODE S-AF, a dim scene, textured target 1-3 m)

**2 s pause rule:** after power-on, a mode change, a half-press or a menu visit, wait at least 2 s with hands off. The probe only sends while nothing else is going on.

| # | Do this | Look at | Photo |
|---|---|---|---|
| 1 | Power on, A mode, S-AF, live view, hands off, wait 5 s | lines 7-9: `ID`, `LI`, `LK`, `AK` | 1 |
| 2 | Wait 10 s more, hands off | line 9-12: `AK`, `W1`, `PL` (going up?), `PE` | 2 |
| 3 | Turn the ring slowly a quarter turn, **no half-press**, then hands off for 3 s. Watch the picture and listen | **Does the focus move?** Lines 11-12: did `RC` or `SM` change? | 3 |
| 4 | Turn it back the other way, hands off 3 s | same | 4 |
| 5 | Half-press and release (AF), wait 3 s | AF works as on 2.6; `PL` still going up | 5 |
| 6 | Take one real photo (full press), wait 3 s | the shot is saved; line 4 `A4` | 6 |
| 7 | Switch to MF, turn the ring | MF focuses with the ring as on 2.6 | 7 |
| 8 | Power off and on, S-AF: half-press | AF works; the readout starts again (`PASS` low, `AK` back through `01`) | 8 |

If step 1 shows `AK 00` and it stays `00` in step 2: the conditions of line 8 are not met and nothing was sent. Do steps 5-8 anyway (they should be exactly 2.6) and stop.

## What the result means

| What you see | Meaning |
|---|---|
| **`PL` going up, `RC` / `SM` change when you turn the ring, focus does NOT move** | **Found it.** Stop and tell me. |
| `PL` going up, `RC` and `SM` stay `0000` while you turn the ring | the lens has the counter but does not feed it without "ring on": tell me, the next probe decides |
| `AK 02`, `W1` ends in an even digit, `PL 00` | the lens answered: no ring counter. This route is closed |
| `AK 02`, `W1` odd, `PE 01` | the lens has the counter but refused the status request from this body: note `PS` |
| `AK 03` or `AK 04` | the lens did not take the question: note `ER` |
| `AK 00` | nothing sent: note `ID`, `LI`, `LK` |
| the focus moves with the ring in S-AF | not expected (no "ring on" is sent): tell me, with the photo |

Also write down: any freeze, a stutter of the live view about a second after it settles (one late AF right after the question is possible if the lens does not answer it), any lens or AF fault, and whether line 4 `A4` changed between photos 1 and 6.

## If it freezes, or AF / MF stops working

Write down the step and the last button pressed. Power off and on first (the lens resets with the power). If it still misbehaves, take the battery out. If it does not boot normally, recover below.

## Recovery

Card formatted in a computer or another camera if this one does not boot: `DCOLYMP` holding only the stock `E0689999.BIN` from `build/stock-recovery/card/`, full battery, hold **OK** at power-on.
Then flash 2.6 again the same way, from `build/e-p1-v26/card/`.

## Result

2026-12-10, five photos, by the owner's account steps 2, 3, 4, 5 and 7 (A mode S-AF x 4, MF x 1; `PASS` 0AD0, 0CC9, 0E30, 0F8E, 139E). `C6` / `LC` stay `035D` through steps 2-4 (ring turned both ways in S-AF: no change) and read `0409` after the half-press of step 5 and `077C` in MF, so `C6` follows the focus position, not the ring.

Readout: on every S-AF photo `ID 110A`, `LI 00 00`, `LK 0000`, `AK 00`, all reply cells 0, `PASS` rising (0AD0 .. 0F8E). **Nothing was sent**: the gate's
third condition, `LK` (0x601E9B32) == 1, is not met on this camera. That condition was ours, not the E-P5's, and it named the wrong word (the second of two link flags). No freeze reported; MF photo: `FC 0001`, `T6 01`
(the stock ring-on in MF). Superseded by `e-p1-v27-ringprobe5b` (`docs/releases/e-p1-v2.7-ringprobe5b-test.md`).
