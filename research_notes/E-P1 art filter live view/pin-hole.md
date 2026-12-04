# E-P1 Pin Hole live view: why it staggers (2026-12-05)

Static study of the E-P1 firmware 1.4 (`OLY_E_068_1402_0000_0000.BIN`, block 0 at 0x6F191420). Read-only: nothing
built or flashed. Labels: **V** verified from bytes or disassembly, **I** inferred, **U** unknown. Block-0 offset =
address − 0x6F191420.

## Short answer

Pin Hole live view is slowed down twice, and both slowdowns are in code that only Soft Focus, Grainy Film and Pin Hole
go through:

1. **A frame-rate cap set per filter (V).** For these three filters the LV code starts a one-shot timer for each
   processed frame and drops new frames until it expires. The period comes from 0x6F531E84: **Pin Hole 180 ms** in
   normal LV (code 82), 230 ms for code 73, 470 ms in mode 3. Soft Focus and Grainy Film get 85 ms. Pop Art,
   Pale&Light and Light Tone have no cap at all. So Pin Hole runs at about 5 fps at most. Soft Focus and Grainy Film run at
   about 10 fps (I, from 10 ms ticks plus the next sensor frame).
2. **A software vignette on every frame (V).** The CPU multiplies the luma (I) of the whole 640×480 LV frame by a
   gain map in a C loop (0x6F1ED781). Soft Focus and Grainy Film use the hardware blend engine instead. The LV task
   waits for the result (I: send and then wait on reply).

The cap is fixed and does not depend on the vignette table. Making the vignette gentler (the v21 table) changes
neither the cap nor, much, the loop cost.

**Recommended edit:** 1 byte, `0x6F595ACC: EA → AD`. In live view, Pin Hole then goes down Pop Art's path: no timer,
no extra resize, no CPU vignette. The preview keeps Pin Hole's tone, colour and WB but shows no vignette. Photos keep
the vignette (V: the still path is separate). Details and alternatives are in §4.

## 1. What 0x6F1ED575 and its neighbours do

| Address | What it does | Per LV frame? |
|---|---|---|
| 0x6F1ED575 | `mov 0x6F2F7B60,a0; retf`. Only a getter for the 64-entry table (V). Only caller: 0x6F1ED60E | – |
| 0x6F1ED57E | Clears the 4 cached dimensions in the map header, which forces a rebuild (V) | at setup |
| 0x6F1ED58F | **Builds the gain map** (V). Returns 0 at once if the cached w/h/crop match (V). Otherwise: `x²` table, then per map entry `idx = r²·k >> 18` (corner ≈ index 24 at 4:3, I from the constants), linear interpolation of the table, ±7 dither from the xorshift at 0x6F1ED554, clamp 0..1024. Size: (w/4)·(h/2) uint16 = 160×240 = 38,400 at 640×480 (V) | **No**: only when the aspect/mode changes (state 0x6025D500, V) |
| 0x6F1ED781 | **Applies the map to the frame** (V). Loops: h/2 rows × w/4 entries. Each entry reads and writes 4 32-bit words: top-left, top-right, bottom-left and bottom-right, by mirror symmetry. Per word it scales bytes 0 and 2 (`×g >>10`) and keeps bytes 1 and 3 (`and 0xFF00FF00`). An entry with gain exactly 1024 is skipped. Checks a cancel flag once per row | **Yes**, every frame |
| 0x6F1ED8FA | The same apply for stills (still path 0x6F56F9F0) | – |

Per-frame work at 640×480 (V for the loop bounds, I for the cost): 38,400 entries cover the whole frame (307,200 px,
614 KB of 4:2:2). The stock table is 1024 only up to index 2, so ~86 % of entries are active. The v21 table is 1024
up to index 3, so ~80 % are active. Each active entry costs ~60 instructions, 8 multiplies (`udf01`, I), 4 loads and
4 stores. That is about 2 M instructions and ~125 k read-modify-writes per frame. In HD (1280×720) it is ×3. LV frames
live at uncached 0xAE…
addresses (`E-P1 focus peaking/README.md`), so the pass probably runs on uncached memory (I). Time in ms: U (CPU clock
unknown).

## 2. Who calls what: the LV art-filter chain

**Per-frame LV handler 0x6F5320DC** (10 call sites in the LV state machine, 0x6F530503…0x6F5309D4, V). It calls
0x6F531CCA with d0=1, which maps setting 0xC011 (49169) 69..74 → 78..83 (V), so LV frames use **codes 78..83**.
0x6F531ED3, with one caller (0x6F53044A), uses 69..74 (V). Which situation that one serves is U.

**Filter class, jump table 0x6F595A98** (codes 69..84, V):

| Handler | Codes | Effect |
|---|---|---|
| 0x6F531DAD | 70, 71, 72, 75, 79, 80, 81, 84 (Pop Art, Pale&Light, Light Tone) | 0x6025D435 = 0. Flags = 8 |
| 0x6F531DC8 | 74 (Grainy Film, first code) | 0x6025D435 = 1. Flags 8 \| 16 |
| 0x6F531DEA | 69, 73, 78, 82, 83 (Soft Focus, Pin Hole, Grainy Film LV) | 0x6025D435 = 1. Flags 8 \| 16 \| 32 |

**Flag 16, the throttle (V)** (0x6F532221–0x6F532286, and the same at 0x6F532054). If the counter 0x6025D434 is 0, it
starts timer 0x6F29E528(1, period(code), cb 0x6F531E7D) and sets 0x6025D416 = 1. The timer callback clears 0x6025D416
again. Then it processes the frame and increments the counter. If the counter is not 0, it returns 14587 (busy) and
the frame is dropped. The vsync handlers (e.g. 0x6F530630, 0x6F5306DC, 0x6F530887) reset the counter only once 0x6025D416
is 0. They show a frame only when the counter is 1 (0x6F530606–0x6F530624). The timer counts ms/10 + 1 ticks
(0x6F29E7F6, V), so the tick is probably 10 ms (I).

**Flag 32, post-processing in the art task (V):** 0x6F532E60 → 0x6F532D4E. This runs a hardware resize to 640×480
(0x6F533AD8, job 23), then sends a message to mailbox 0x22D0C86F with code = (0x6025D408) and waits (0x6F1BC9E7). The
art task 0x6F534709 dispatches on the code:

| Code | LV handler | Work per frame |
|---|---|---|
| 69 / 78 Soft Focus | 0x6F53484D | 3 hardware jobs 0x6F534E0B (job 23, resize/blur) + hardware blend 0x6F5666E1 (150/106) → 0x6F1ECD84 (V) |
| 83 Grainy Film LV | 0x6F534C64 | grain texture made once (0x6F534D79), then hardware blend 0x6F5666E1 (V) |
| 74 | 0x6F1ECD84 | the message is itself a hardware job (V) |
| **73 / 82 Pin Hole** | **0x6F534A7C** | setup only on change (0x6F1ED57E + 0x6F1ED58F at **0x6F534C02**). Then **every frame** 0x6F1ED781 at 0x6F534C59 (CPU) |
| others | – | reply 1 |

Inside 0x6F534A7C, the CPU pass is skipped when (0x6025D4E0) == 512 (V). That value comes from 0x6025D40C, which is
set to 512 when 0x6F535314() == 4 (V). What mode 4 is: U.

## 3. The per-filter frame-period table (0x6F531E84)

Argument d0 = setting 0x8561 (34145). In the art task, 34145 = 3 selects 1280×720 (V), so it is probably the HD movie
mode (I).

| Code | Filter | Period (ms) | In mode 3 |
|---|---|---|---|
| 69 | Soft Focus | 85 | 85 |
| 78 | Soft Focus (LV) | 85 | 150 |
| 74 | Grainy Film | 50 | 50 |
| 83 | Grainy Film (LV) | 85 | 150 |
| 73 | **Pin Hole** | **230** | 230 |
| 82 | **Pin Hole (LV)** | **180** | **470** |
| others | – | not used (flag 16 off) | – |

The immediates are `mov imm16,d1` (`2D lo hi`) at 0x6F531EA4 (150), 0x6F531EAE (50, `85 32`), 0x6F531EB2 (150),
0x6F531EBA (85, `85 55`), 0x6F531EBE (230), 0x6F531EC3 (470) and 0x6F531ECB (180) (V). Pin Hole's period is about
2× the others, probably sized for the CPU pass (I).

## 4. Candidate edits

Bytes are block-0 bytes, checked against the stock file and the v21 build (both identical here, V).

| # | Edit | Address (offset) | Stock → new | LV result | Photos | Risk |
|---|---|---|---|---|---|---|
| **E1** | Pin Hole LV class = Pop Art's | 0x6F595ACC (0x4046AC) | `EA 1D 53 6F` → `AD 1D 53 6F` | No cap, no resize, no art-task message, **no vignette**. Should be as smooth as Pop Art (I) | Unchanged (V: the still path 0x6F56F8C2 keys on its own code 0x602682F0, with its own map buffer and struct) | Low. 0x6F531DAD is the path Pop Art/Pale/Light Tone take (V). Pin Hole movies probably lose the vignette and gain frame rate (I) |
| E1b | Same for code 73 (the 0x6F531ED3 path) | 0x6F595AA8 (0x404688) | `EA 1D 53 6F` → `AD 1D 53 6F` | As E1, if that path is in use | Unchanged (V) | Low. Add only if E1 alone still staggers |
| E2a | Skip only the per-frame CPU pass | 0x6F534C3F (0x3A381F) | `C8` → `CA` (`beq`→`bra` 0x6F534C61) | No vignette, but still capped at 180 ms, so on its own it is **not enough** | Unchanged (V) | Low: d0 is already 0 there (d2 cleared at 0x6F534AA7 and tested at 0x6F534C31), so it replies success (V) |
| E2b | Shorten Pin Hole's cap | 0x6F531ECC (0x3A0AAC) | `B4 00` → `55 00` (180→85) | With E2a: about Soft Focus's ~10 fps. **Alone: keeps the vignette**, and the rate becomes about max(85 ms, HW + CPU pass) | Unchanged | Medium: the cap may exist to leave CPU time for AF/AE/UI. Without it, buttons or AF may lag during Pin Hole LV (U) |
| E2c | Same in mode 3 | 0x6F531EC4 (0x3A0AA4) | `D6 01` → `96 00` (470→150) | as E2b | Unchanged | as E2b |
| E2d | Same for code 73 | 0x6F531EBF (0x3A0A9F) | `E6 00` → `55 00` (230→85) | as E2b | Unchanged | as E2b |

Not recommended: putting nops over the `call 0x6F1ED781` at 0x6F534C59 (`DD 28 8B CB FF F0 3C`). The `exthu d0; ret`
after it would return d0 = width·2 (non-zero) as an error status to the LV task (V). E2a does the same job without
that problem. Table-only edits (all 1024) would make the loop cheap but also remove the vignette from photos, and they
leave the 180 ms cap.

**Keep the vignette and match the others: no small edit does it (I).** The vignette is a CPU multiply. The hardware
blend 0x6F5666E1 takes a weighted sum with one weight pair per frame, not a per-pixel gain (I). The best that keeps
the vignette is E2b+E2c, at a rate limited by the CPU pass (U, probably near Soft Focus's at best).

**Static checks:** decode block 0. Compare the bytes above. Disassemble 0x6F531CCA–0x6F531E18 and the table at
0x6F595A98: entry 13 (code 82) should now equal entry 1 (code 70). For E2, 0x6F534C3F should read `bra 0x6F534C61`
and 0x6F531ECB `mov 85,d1` (checked on a scratch copy). Nothing else references the table (one `mov` at 0x6F531DA3).

**Camera test (E1):** ART 6 LV pans as smoothly as ART 1. The preview has no vignette. A photo still has it. Check
also a Pin Hole movie and MF magnify.

## 5. Open (U)

- The CPU clock and memory timing, so the real ms of the CPU pass. Also whether the frame given to the art task
  (message word 16) is one of the uncached 0xAE… LV buffers.
- Which of 0x6F531ED3 (codes 73…) and 0x6F5320DC (82…) serves normal still-mode LV. 82 is likely (10 call sites, I).
  E1 + E1b covers both.
- The meaning of setting 0x8561 = 3 (HD movie, I), of 0x6F535314() == 4, and of the 512 skip.
- Whether movies use this LV path (I: yes, same state machine).
- The LV sensor frame rate, so the exact fps under each cap.
