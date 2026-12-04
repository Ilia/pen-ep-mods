# E-P1 focus peaking: feasibility (2026-12-04)

Static study of the E-P1 firmware 1.4 (`OLY_E_068_1402_0000_0000.BIN`, block 0 at 0x6F191420). Read-only: nothing
flashed, no build changed. Labels: **V** verified from bytes or disassembly, **I** inferred, **U** unknown.

| Part | Notes | Verdict |
|---|---|---|
| Live view and display | [live-view-display.md](live-view-display.md) | Feasible in principle: an overlay the CPU draws into exists |
| Focus state, magnify, AF contrast | [focus-af.md](focus-af.md) | "MF and live view on" is two byte reads; a contrast meter needs its own AF client |
| New code: space, hooks, recovery | [code-space-hooks.md](code-space-hooks.md) | Possible; ~79 KB without references; hooks after the updater decision keep recovery |

## Short answer

Focus peaking on the E-P1 is **possible but is a research project**, not a port: the E-P1 has no hardware edge image
(no Key Line, no `line_yc`; V), so edges must be found by new CPU code each frame. What exists to build on:

1. **An overlay the CPU draws pixel by pixel (V):** the face-detection frame plane, 320×240 at one byte (palette
   index) per pixel, two buffers at 0xAEE20000 and 0xAEE32C00, drawn by 0x6F52F2C5 and shown with 0x6F520F17(2, id).
   320×240 is the LCD's own resolution. Whether it can be shown with face detection off is U (0x6F5220CB gates it).
2. **Live-view frames in fixed buffers (V):** three at 0xAE637000, 0xAEA2B800, 0xAE242800 (table 0x6F595BE0, index
   0x6025D664), flipped by 0x6F5357A4; the call at 0x6F5357BD hands over the next frame's address. Frame format and
   stride: U (640×480 likely, I).
3. **Focus state (V):** focus mode is setting 0xC021 (getter 0x6F1C0401; 1 = MF), S-AF+MF is 0x8DE1; the focus task
   keeps a copy at 0x601F79A5 and a live-view flag at 0x601F79AD.
4. **Code space (V, corrected):** the reset code copies 0x6F1A0000–0x6F34A000 at every start; within it
   0x6F1B19F0–0x6F1B6CF0 (21 KB) and 0x6F32E3B8–0x6F33C800 (58 KB) are 0xFF with no reference on 0x6F or its
   uncached alias 0xAF. No boot-time check of the code (V negative). Use through computed addresses: U.
5. **Recovery (V):** the OK-held card-update decision (0x6F1BB018) runs before segments A and B are copied
   (0x6F1BB0D0, 0x6F1BB0E5); hooks in A/B code, or reached only after 0x6F1BB018, cannot stop the updater.

What is missing: the frame format, the frame rate and the context of the flip (task or interrupt), the overlay's
palette and whether it shows without face detection, and whether the free space is truly unused at run time. The
first three need a camera or an emulator; there is no emulator for this processor generation.

## Corrections made while reviewing

- The code-space study counted no references into the free runs "on any alias"; it had not treated 0xAF as an alias.
  Re-checked: 0xAF… is the uncached view of 0x6F… (reset code 0x6F191624 copies data destined for 0x6F342000 to
  0xAF342000). Counting real references (mov imm32, aligned words), parts of two runs are used and the third run is
  most likely uninitialised RAM; the free ranges above are what is left.
- fenykl has no focus peaking and no E-PL3 branch any more; its closest feature is a contrast "focus meter".

## A staged plan, each stage a separate build and a camera test

| Stage | What | Shows on the camera | Risk |
|---|---|---|---|
| 1. Canary | Start hook 0x6F1BB0EA → a stub in free space that calls the original and does one harmless visible thing | the visible thing; normal use | **Done 2026-12-04** (`e-p1-no-ibis-canary`): BODY 1.6 shown, the new code ran |
| 2. Overlay test | Draw a fixed pattern (a box) into the face-detection plane in MF live view, flip it | a box in live view | **Done 2026-12-04** (`e-p1-no-ibis-overlay-v17`, [overlay.md](overlay.md)): box shown in MF live view, hidden in AF, menu and playback; no hang |
| 3. Zebra (in place of a frame dump) | Read the on-screen live-view frame, mark luma ≥ 235 in red on the overlay | where the marks land shows the layout | **Done 2026-12-04** (`e-p1-no-ibis-zebra-v18`, [frame-format.md](frame-format.md)): red on the bright areas, in place and to scale: the frame layout is right |
| 4. Peaking | Per redraw: luma gradient on a 160×120 grid, threshold, palette index into the plane | edges marked in MF | **Done 2026-12-05** (`e-p1-no-ibis-peaking-yy`, after v19/t80/y1 read chroma and `e-p1-no-ibis-diag-channels` measured the layout Y0 Y1 Cb Cr): edges marked in focus, nothing out of focus (daylight; night test to do) |

Each stage keeps the card updater reachable and is a separate spec, as for the film builds.

**Menu (2026-12-05).** Custom Menu A row PEAKING (OFF / R:RED / Ye:YELLOW / W:WHITE), made from the dormant setting 264,
drives the peaking stub: camera-tested (bodies/e-p1/NOTES.md; design in [menu.md](menu.md)).
