> **Correction (2026-12-04, measured on the camera with `e-p1-no-ibis-diag-channels`):** the live-view buffer is
> **Y0 Y1 Cb Cr** per 4-byte pair (bytes 0 and 1 luma, 2 Cb, 3 Cr). Luma of LCD pixel x (sample 3x) is at byte
> 4·⌊3x/2⌋ + (3x mod 2). The buffer, stride 3840 and 960×240 hold. The earlier readings (luma at +0/+2, then at +1)
> were wrong; see bodies/e-p1/NOTES.md test log.

# E-P1 stage 3: the live-view frame (address, layout, luma) and a zebra on the face plane (static design, 2026-12-04)

Static study of firmware 1.4 (`OLY_E_068_1402_0000_0000.BIN`, block 0, runtime base 0x6F191420). Nothing was built or
flashed. Labels: **V** = read from bytes/disassembly, **I** = inferred, **U** = unknown.

## Short answer

1. **On screen** is the buffer *before* the current index: `table[(idx+2) mod 3]`, with idx = u32 0x6025D664 and
   table 0x6F595BE0. The flip passes `table[idx]` (0x6F5357BD) and then advances idx; the next frame's job writes
   `table[idx]`. The displayed buffer is not written again for two flips, so it is the one to read (V code, I timing).
   The same address is in the VSC shadow of **DMA6**, 0x60256A74 (V).
2. **Layout:** each buffer is a 1920×1080 frame, **2 bytes per pixel, YCbCr 4:2:2 interleaved, bytes Y Cb Y Cr**
   (V for the colour word the firmware builds for these buffers), **stride 3840 B** (I strong: 1920×1080×2 = the
   4,147,200-byte size, fills use memory width 1920 and height 1080, the image-plane slide effect steps 3840 B per
   line). On the LCD the live-view image is **960×240 at the buffer origin** (3 samples per LCD pixel, one per RGB
   dot), with letterboxing for other aspect ratios (I strong). So LCD pixel (x, y) has its luma at
   `base + 3840·y + 6·x` (I).
3. The buffers are at 0xAE… addresses, the uncached alias (I), so the CPU reads fresh data. One 320×240 pass costs
   about 5 ms (I, ±2×; CPU clock U).
4. **Design:** a 257-byte stub at 0x6F1B1AE0 on the stage-2 hook. In MF live view it fills the face plane (0x1F01 =
   0xAEE20000, 320×240, stride 320) with palette index 2 (set to red) where Y ≥ 235, and 0 elsewhere. It shows the
   plane once and redraws every 4th pass of the mov loop. It hides the plane as stage 2 does.

## Q1. Which buffer is on screen, and which is safe to read

| Fact | Evidence | Label |
|---|---|---|
| `0x6F535792` returns `table[idx]` (table 0x6F595BE0 = {0xAE637000, 0xAEA2B800, 0xAE242800}, idx = u32 0x6025D664). `0x6F53577A` sets idx = next[idx] (0x6F595BD4 = {1, 2, 0}) | disassembly | V |
| Flip `0x6F5357A4`: if byte 0x6025D68A == 0, `call 0x6F520945` with d0 = `table[idx]` (the call at 0x6F5357BD), **then** advance idx. With 0x6025D68A != 0 there is neither flip nor advance | 0x6F5357A4–0x6F5357C9 | V |
| The through job's write address is `table[idx]` at set-up time: `0x6F53201C` (in 0x6F531ED3) and 0x6F532F60 (in 0x6F532F0F). In the mov state handler the flip (0x6F53038F) comes before the next job's set-up (0x6F5303F9 → 0x6F532F0F, 0x6F53044A → 0x6F531ED3) | disassembly | V order in that handler |
| So between flips the hardware writes `table[idx]`, the screen shows `table[(idx+2) mod 3]`, and `table[(idx+1) mod 3]` is idle (shown two flips ago) | the two facts above | I |
| `0x6F520945` (state 5/6/7) puts the address in a 12-byte request record at (12,sp), points 0x6025AF88 at it, sets mode 8 (0x6025AF64) and calls `0x6F51B52D`. Mode bit 8 → `0x6F51BA39` copies the record to 0x60258704 and queues command 0. `0x6F516C00` runs the queue **at once in the caller's task** (table 0x6018B0D4[0] = `0x6F517A92`) | disassembly; table read from the data image | V |
| Command 0 (`0x6F517A92`): record word 0 → shadow **0x60256A74** and VSC **DMA6 (0x9BE00028)**; the record of slot 2 → DMA8 (0x9BE00030, the face plane, as in overlay.md) | 0x6F517A92–0x6F517ABD; pointer table 0x6018B110 / 0x6018B118 | V |
| So DMA6 (shadow 0x60256A74) = the displayed live-view buffer base. Whether the VSC latches DMA6 at the next vsync | – | V write, U latch |
| Safe to read: the displayed buffer `table[(idx+2) mod 3]`. It is written again only after two more flips (33 ms at 60 fps, 67 ms at 30 fps). If DMA6 is latched late, the previous buffer, `(idx+1) mod 3`, is still idle. Either way nothing writes what is being scanned | – | I |
| The hook (top of the mov loop, 0x6F52FB4E) runs in the same task as the flip and the job set-up, never in the middle of them | overlay.md Q4 | V |

Chosen in the stub: idx → `(idx+2) mod 3` → table. It needs no range check on the result, and idx ≥ 3 is skipped.
Reading the DMA6 shadow would also work, but other display modes write DMA6, so it would need a check that the value is
one of the three buffers.

## Q2. Layout of the live-view buffers

| Fact | Evidence | Label |
|---|---|---|
| Buffer size 0x3F4800 = 4,147,200 = 1920 × 1080 × 2 | overlay/LV notes, arithmetic | V |
| Buffer-clear helper `0x6F532EC8(a0 = buffer, d0 = memory width, d1 = w, a1 = h, (4,sp) = colour key)` builds {addr, u16 1920 or d0, u16 **1080**, w, h, x = 0, y = 0, RGB} and calls `0x6F5365B5`. All callers pass memory width **1920**; full clears are 1920 × 1080 (0x6F532B1B, 0x6F532E48, 0x6F533101) | disassembly | V |
| `0x6F5365B5` converts the RGB (bytes +16/+17/+18) with BT.601 (19595/38470/7471, −11056/−21712/32768, 32768/−27440/−5328, +128) and fills a 16×16 tile of 128 words with **`Y | Cb<<8 | Y<<16 | Cr<<24`**. In little-endian memory that is **Y0 Cb Y1 Cr** (YUYV, 2 B/px: 16 px × 2 B × 16 rows = 512 B). It then submits an IMG-engine job (`0x6F1ECD84`) that spreads the tile over w × h of the buffer | 0x6F5365B5–0x6F5366B1 | V tile format; I that the job writes the same format |
| The keys compared in 0x6F532EC8, 0x80008000 and 0x80068006, are that same word for RGB (0,0,0) and (6,6,6): Y=0/6, Cb=Cr=0x80 | 0x6F532EE4–0x6F532F03 | V |
| Y is full range: Y = 0.299R+0.587G+0.114B with no +16 offset | same coefficients | I |
| Stride: the image-plane slide effect ("disp_effect_slide_auto", 0x6F58EE0E) moves the plane address by `k · (1080/n) · 3840` bytes and posts it as a mode-8 request (0x6F51DE85, 0x6F51DF23) | disassembly | V constant; I that it is the LV pitch |
| The VSC pitch register itself was not found. DMA6 receives only an address. Candidates are DMA9–DMA26, AREA, IMGPLANE1–4 (writers of shadows 0x168–0x174: 0x6F512D02, 0x6F517785, 0x6F510F1A …, not traced) | `shadow.py` scan | **U** |
| Live-view image size per output device: `0x6F5342AD` maps byte 0x6025D441 (setting 0x9451, read at through start 0x6F530224) to an index: 1 or other → **0**, 2 → 1/2 (by 0x6025D442 = setting 0xC321), 4 → 3. Table 0x6F5952B0 {w,h}: **0 = 960×240**, 1 = 640×436, 2 = 640×524, 3 = 800×600, then 640×480, 960×180, 640×326, 640×392, 800×450, 640×360 | 0x6F5342AD; table dump | V code/table; I meaning (0 = LCD: 960×240 is the 230k-dot panel, 320×240 × RGB) |
| The clears of the image area use `(w,h) = table[index]` at x = y = 0 (0x6F5329F0, 0x6F533BEA …), so the image starts at the buffer origin | disassembly | V call; I meaning |
| Other aspect ratios: `0x6F533BA4` scales the height by the aspect (table 0x6F595270: 4:3, 3:2, 16:9, 6:6 …), giving 240, 212 or 180 lines, and offsets it by (240 − h)/2 | 0x6F533C28–0x6F533C90 | V arithmetic, I meaning |
| So on the LCD at 4:3: **960×240 YUYV, origin = buffer base, stride 3840 B; LCD pixel (x,y) ↔ samples 3x…3x+2 of line y; luma at base + 3840·y + 6·x** (6x is always even, so always a Y byte) | all of the above | I (strong); camera test below |
| 640×480 / 320×240 in the mov job (0x6F532C3F–0x6F532C9C) are the job's input and a second output, not the display image. The second output goes to **three 76,800-byte buffers 0xADCF6400, 0xADD09000, 0xADD1BC00** (table 0x6F595C3C, index 0x6025D6C4). After each flip `0x6F535835` publishes the newest one in 0x6025D6CC (address), 0x6025D6D0/D2 (320, 240), and mov command 33 (`0x6F52FD9A`) hands it out | disassembly | V code; format U (320×240 × 1 B: Y only is likely, for face detection, I) |

## Q3. Reading it with the CPU: cache, cost, engines

| Fact | Evidence | Label |
|---|---|---|
| The buffer addresses are 0xAE…, the uncached alias (as 0xAF… is for 0x6F…, V in code-space-hooks.md). Reads through them see what the IMG engine wrote, with no stale lines | alias rule | I |
| A cached view (0x6E…) would need a cache invalidate per frame; the firmware's invalidate routine was not looked for | – | U |
| Stub inner loop per sample: `movbu (a0),d0; add K,d0; lsr 8,d0; add d0,d0; movbu d0,(a1); add 6,a0; inc a1; inc d1; lne` = 9 instructions, 1 uncached byte load, 1 uncached byte store, no branch (loop buffer) | listing below | V |
| Cost: 76,800 samples × ~9 instructions ≈ 0.7 M instructions, plus 76,800 uncached loads. EPM2Mod measured ≥ 40 ms for 921,600 uncached byte reads on the E-PM2 (≈ 43 ns each), so this is about **4–7 ms per redraw** | estimate | I (CPU clock U) |
| Redraw every 4th mov-loop pass. A pass happens at least once per frame or every 60 ms in live view, so about 7 redraws per second at 30 fps: about 3–5 % of the CPU, and ≤ 7 ms of delay to the mov task once in four passes | overlay.md Q4 | I |
| Engines: the face drawer `0x6F52F2C5` is plain CPU stores (V). The IMG engine (`0x6F1ECD84`, a job block of ~180 B) resizes and fills (V: 0x6F5365B5 uses it to stretch a 16×16 tile). It could make a 320×240 copy, but its job format is U. The 320×240 second output above may already be that copy: a stage 3b could read it 1:1 and contiguously instead (change 3 instructions; format U) | – | V/U |

## Q4. Stage-3 stub

Shape: the stage-2 hook and trampoline pattern (camera-tested), a new body, and all stage-2 safety checks. The hook's
`jmp` is retargeted from 0x6F1B1A20 to 0x6F1B1AE0. The stage-2 bytes may stay in the file as dead code.

Behaviour per mov-loop pass:
- Not (MF ∧ focus-LV ∧ through running ∧ display size index 0): **OFF**, which is stage 2's hide (kind 4 only if we
  showed and the face task does not hold the plane).
- Face task holds the plane (0x60266769 == 0): nothing.
- Not shown yet (0x6025B909 != 2): gate 0x6F5220CB must pass. Then set palette RGB entry 2 = (255,0,0) at 0x6025D1D4
  (the RGB table 0x6025D1CC, entry 1 white at 0x6025D1D0, V; index 2 is used by no stock code: the only caller of the
  face drawer draws with index 1, V). **Draw**, then show 0x1F01 (kind 2), which also loads the palette on this first
  show (V, overlay.md Q2).
- Shown: increment a counter byte at 0x6F1B1BF0 (through 0xAF1B1BF0; 0xFF at boot), and **draw** when
  `counter & 3 == 0`. No re-show is needed, because DMA8 already points at 0xAEE20000.
- **Draw:** src = displayed buffer (+YOFF), dst = 0xAEE20000. For 240 rows × 320 columns: `plane = ((Y + 21) >> 8) · 2`,
  i.e. 2 if Y ≥ 235 else 0. Step 6 B per column, then +1920 B per row. It writes all 76,800 bytes, so it needs no clear
  pass and does not flicker. The last read is base + 919,674, inside the 4,147,200-byte buffer, whatever the true
  layout. The last write is 0xAEE32BFF, just below buffer 0x1F02.

Knobs (one byte each, in `stub3.py`): THR (235 → K = 21 at 0x6F1B1BB6), YOFF (0; 1 for Cb Y Cr Y), MASK (3 at
0x6F1B1B41), MARK (`e0` add d0,d0 = index 2 red at 0x6F1B1BBA; `cb` nop = index 1 white).

Listing, assembled by `stub3.py` (it reuses the stage-2 `Asm` class) and disassembled by `mn10300-elf-objdump` from a
patched copy of block 0 at these addresses:

```
; ---- T: trampoline, entered by jmp from 0x6F52FB4E (frame of call 0x6F52FB4E,[a2],12 built)
6f1b1ae0: dd 15 00 00 00 f0 0c   call 0x6f1b1af5,[d2,d3,a2,a3],12   ; S; d2,d3,a2,a3 saved by the call
6f1b1ae7: 3e                     mov  sp,a2                 ; replay 0x6F52FB4E..56 (as stage 2)
6f1b1ae8: 52                     inc4 a2
6f1b1ae9: 98                     mov  a2,a0
6f1b1aea: fc cc 61 d8 d7 0a      mov  0x0AD7D861,d0
6f1b1af0: dc 67 e0 37 00         jmp  0x6f52fb57
; ---- S: guards
6f1b1af5: fc a8 a5 79 1f 60      movbu (0x601f79a5),d0      ; prm 0xC021 copy: 1 = MF
6f1b1afb: a0 01                  cmp  1,d0
6f1b1afd: c9 6d                  bne  OFF
6f1b1aff: fc a8 ad 79 1f 60      movbu (0x601f79ad),d0      ; focus task: live view
6f1b1b05: a0 01                  cmp  1,d0
6f1b1b07: c9 63                  bne  OFF
6f1b1b09: fc a4 28 d3 25 60      mov  (0x6025d328),d0       ; mov wait time-out 60 = through running
6f1b1b0f: a0 3c                  cmp  60,d0
6f1b1b11: c9 59                  bne  OFF
6f1b1b13: dd 9a 27 38 00 00 00   call 0x6f5342ad,[],0       ; display-buffer size index (leaf, retf)
6f1b1b1a: a0 00                  cmp  0,d0                  ; 0 = 960x240 (LCD)
6f1b1b1c: c9 4e                  bne  OFF
6f1b1b1e: fc a8 69 67 26 60      movbu (0x60266769),d0      ; 0 = face task holds the plane
6f1b1b24: a0 00                  cmp  0,d0
6f1b1b26: c8 62                  beq  DONE
6f1b1b28: fc a8 09 b9 25 60      movbu (0x6025b909),d0      ; last kind
6f1b1b2e: a0 02                  cmp  2,d0
6f1b1b30: c9 16                  bne  FIRST
6f1b1b32: fc a8 f0 1b 1b af      movbu (0xaf1b1bf0),d0      ; shown: pass counter (uncached alias)
6f1b1b38: 40                     inc  d0
6f1b1b39: fc 82 f0 1b 1b af      movbu d0,(0xaf1b1bf0)
6f1b1b3f: f8 e0 03               and  3,d0                  ; MASK: redraw every 4th pass
6f1b1b42: c9 46                  bne  DONE
6f1b1b44: ca 47                  bra  DRAW
FIRST:
6f1b1b46: dd 85 05 37 00 80 08   call 0x6f5220cb,[d2],8     ; gate (display state 5/6 and flag)
6f1b1b4d: 14                     extbu d0
6f1b1b4e: a0 00                  cmp  0,d0
6f1b1b50: c9 38                  bne  DONE
6f1b1b52: 2c ff 00               mov  255,d0                ; palette RGB entry 2 = (255,0,0)
6f1b1b55: fc 82 d4 d1 25 60      movbu d0,(0x6025d1d4)
6f1b1b5b: 00                     clr  d0
6f1b1b5c: fc 82 d5 d1 25 60      movbu d0,(0x6025d1d5)
6f1b1b62: fc 82 d6 d1 25 60      movbu d0,(0x6025d1d6)
6f1b1b68: ca 23                  bra  DRAW
OFF:                                                        ; = stage 2
6f1b1b6a: fc a8 09 b9 25 60      movbu (0x6025b909),d0
6f1b1b70: a0 02                  cmp  2,d0
6f1b1b72: c9 16                  bne  DONE                  ; not shown: nothing
6f1b1b74: fc a8 69 67 26 60      movbu (0x60266769),d0
6f1b1b7a: a0 00                  cmp  0,d0
6f1b1b7c: c8 0c                  beq  DONE                  ; the face task's show
6f1b1b7e: 80 04 04               mov  4,d0 ; clr d1         ; kind 4 = disable + restore
6f1b1b81: dd 96 f3 36 00 e0 10   call 0x6f520f17,[d2,d3,a2],16
DONE:
6f1b1b88: df f0 0c               ret  [d2,d3,a2,a3],12
DRAW:
6f1b1b8b: fc a4 64 d6 25 60      mov  (0x6025d664),d0       ; idx
6f1b1b91: a0 03                  cmp  3,d0
6f1b1b93: c6 f5                  bcc  DONE                  ; idx >= 3: skip
6f1b1b95: 28 02                  add  2,d0
6f1b1b97: a0 03                  cmp  3,d0
6f1b1b99: c4 04                  bcs  L1
6f1b1b9b: 28 fd                  add  -3,d0                 ; (idx+2) mod 3 = on screen
L1:
6f1b1b9d: 54                     asl2 d0
6f1b1b9e: fc dc e0 5b 59 6f      mov  0x6f595be0,a0
6f1b1ba4: f3 80                  mov  (d0,a0),a0            ; a0 = displayed buffer (0xAE..., uncached)
6f1b1ba6: fc dd 00 00 e2 ae      mov  0xaee20000,a1         ; a1 = face plane 0x1F01
6f1b1bac: 2e 10 ff               mov  -240,d2               ; rows
ROW:
6f1b1baf: 2d c0 fe               mov  -320,d1               ; columns
6f1b1bb2: db                     setlb
6f1b1bb3: f0 40                  movbu (a0),d0              ; Y of sample 3x (byte 6x of the line)
6f1b1bb5: 28 15                  add  21,d0                 ; 256 - THR
6f1b1bb7: f8 c4 08               lsr  8,d0                  ; 1 if Y >= 235
6f1b1bba: e0                     add  d0,d0                 ; -> palette index 2 (MARK)
6f1b1bbb: f0 51                  movbu d0,(a1)
6f1b1bbd: 20 06                  add  6,a0                  ; 3 samples x 2 B
6f1b1bbf: 45                     inc  a1
6f1b1bc0: 44                     inc  d1
6f1b1bc1: d9                     lne
6f1b1bc2: fa d0 80 07            add  1920,a0               ; 3840 - 320*6
6f1b1bc6: 48                     inc  d2
6f1b1bc7: c9 e8                  bne  ROW
6f1b1bc9: fc a8 09 b9 25 60      movbu (0x6025b909),d0
6f1b1bcf: a0 02                  cmp  2,d0
6f1b1bd1: c8 b7                  beq  DONE                  ; already shown: done
6f1b1bd3: 80 02                  mov  2,d0                  ; kind 2 = show
6f1b1bd5: 2d 01 1f               mov  0x1f01,d1
6f1b1bd8: dd 3f f3 36 00 e0 10   call 0x6f520f17,[d2,d3,a2],16
6f1b1bdf: ca a9                  bra  DONE
```

Byte-exact objdump output: scratch `ep1-frame/stub3.lst`.

Ops against the stock file (block 0), on top of the v17 ops:

| Offset | Runtime | Expect (stock) | New |
|---|---|---|---|
| 0x39E72E | 0x6F52FB4E hook | `3e5298fccc61d8d70a` | `dc921fc8ffcbcbcbcb` (jmp 0x6F1B1AE0; 4 × nop) |
| 0x206C0 | 0x6F1B1AE0–0x6F1B1BE0 | 257 × `ff` | `stub3.bin` (hex below) |
| 0x207D0 | 0x6F1B1BF0 counter | `ff` | unchanged; must stay unreferenced |

```
dd15000000f00c3e5298fccc61d8d70adc67e03700fca8a5791f60a001c96dfca8ad791f60a001c963fca428d32560a0
3cc959dd9a2738000000a000c94efca869672660a000c862fca809b92560a002c916fca8f01b1baf40fc82f01b1baff8
e003c946ca47dd85053700800814a000c9382cff00fc82d4d1256000fc82d5d12560fc82d6d12560ca23fca809b92560
a002c916fca869672660a000c80c800404dd96f33600e010dff00cfca464d62560a003c6f52802a003c40428fd54fcdc
e05b596ff380fcdd0000e2ae2e10ff2dc0fedbf0402815f8c408e0f05120064544d9fad0800748c9e8fca809b92560a0
02c8b780022d011fdd3ff33600e010caa9
```

The v17 hook op (same offset, new `dcd21ec8ffcbcbcbcb`) is replaced, not added. Suggested marker: the canary digit
'8' (canary op `8037…` → `8038…`), so FIRMWARE shows BODY 1.8. `stub3.py` asserts that the stub and counter bytes are
0xFF in stock, that the hook bytes match, the read bound and the write size. It writes `b0s3.bin` (patched block 0)
and `stub3.bin`.

**Camera test** (face detection off; MF; point at a lamp or a window, then at a dark scene):
1. FIRMWARE: BODY 1.8. AF behaves as on v17.
2. MF live view: **red marks exactly on the brightest parts** (lamp, sky), following them as the camera moves, a few
   frames late. A dark scene shows no red.
3. AF: marks gone. MENU and playback: none. Magnify ×7/×10: marks may follow the magnified image. No hang.
4. Live view should not stutter visibly in MF. Watch a pan: compare with AF, where the stub does nothing.
5. Photo in MF, off and on: as v17. The OK-held update still works.

## Q5. Risks: what the camera would show if an assumption is wrong

| Assumption (label) | If wrong, the camera shows | Fix in the next build |
|---|---|---|
| Luma at even bytes, Y Cb Y Cr (V tile, I buffer) | Red on saturated **blue or red** objects, not on white | YOFF = 1 |
| Image 960 wide on the LCD (I) | If 640 wide: the marks are stretched ×1.5, and only the left two thirds of the screen map the whole picture | step 4 instead of 6 |
| Stride 3840 B (I) | If 1920 B: the picture is squashed ×2 into the top half, rows interleaved. If 1280/2560: slanted or repeated bands | skip value |
| Planar Y (not interleaved) (I against) | Marks squeezed into the left half, offset rows | step 2, own stride |
| Image at the buffer origin (I) | Marks shifted by a constant offset | add an offset |
| Displayed buffer = (idx+2) mod 3 (I) | If it is the one being written: torn marks on pans. If it is the idle one: one more frame of lag | use idx+1, or the DMA6 shadow |
| Full-range Y, so 235 is reached (I) | Few or no marks even on a lamp | THR 200 |
| Palette index 2 shows opaque when recoloured (I: index 0 has the same black word as 2–7 and is transparent, so transparency is by index or by colour key, and red is neither) | No marks at all while the plane is shown | MARK = white (index 1) |
| Cost ≈ 5 ms per redraw in the mov task (I) | Live view jerks every 4th frame in MF, shutter-button lag in MF | MASK = 7, or a 160×120 grid |
| 0x6F5342AD index 0 means the LCD (I) | Never shown on the LCD (index ≠ 0 → OFF) | drop that check |
| Counter byte 0x6F1B1BF0 unused at run time (U, computed addresses) | Redraw cadence irregular (harmless). If someone else's data is there: their bug | move it |
| Face-task race and palette as in stage 2 | as in overlay.md: cosmetic | – |

What could hang or slow: the loops have constant bounds (240 × 320). Reads are always inside the 4,147,200-byte buffer
and writes are exactly the 76,800-byte plane 0x1F01, so neither can fault on a wrong layout. idx is range-checked. The
stack use is stage 2 + 16 B (four saved registers). The only blocking calls are the gate and `0x6F520F17`, the same
as in stage 2. The real cost is CPU time in the mov task, which also runs the flip and job set-up: a 5 ms redraw
delays that frame's processing. Lower the cadence before reaching for anything else.

**Card updater:** unchanged from stage 2. The hook is at 0x6F52FB4E in seg B, which only uS2_2 loads, on the
no-update branch of 0x6F1BB018. The stub is in the unreferenced kernel-range gap and reached only from that hook. Every
address it touches (0x6F5342AD, 0x6F595BE0, 0x6025D664, 0x6025D1D4, the plane) belongs to the normal path (V,
code-space-hooks.md). If the build hangs in MF live view, switch to AF or power off, then hold OK at power-on with v17
or the canary on the card.

## Open questions this test answers or leaves

1. Answered by the test: address/buffer choice, width (960), stride (3840), Y byte position, full-range Y.
2. Left: the VSC pitch/size registers for the image plane (U), the frame rate (U), the CPU clock (U), the format of the
   320×240 second output at 0xADCF6400 (U; if it is Y only, stage 4 should read it instead: contiguous, 1:1 with the
   plane).

Scratch (`/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/ep1-frame/`):
`stub3.py` (builder + self-checks), `stub3.bin`, `stub3.lst`, `b0s3.bin`, `d.sh`, `shadow.py` (VSC shadow-register
writers), `who.py`, `rd.py`, `all.dis`.

## Stage 4: edge peaking (static design, 2026-12-04)

Stage 3 passed on the camera (`e-p1-no-ibis-zebra-v18`). The red marks landed on the brightest areas, in place and to
scale. That confirms the layout above: the on-screen buffer is `table[(idx+2) mod 3]`, the bytes are Y0 Cb Y1 Cr, the
stride is 3840, the image is 960×240 with the luma of LCD pixel (x,y) at base + 3840y + 6x, and palette entry 2 (red)
shows opaque. The only remark was that the marks lag when the camera moves (redraw every 4th pass). Stage 4 keeps the
stage-3 frame and replaces the zebra with a gradient test.

**What changes from stage 3:**

| Item | Stage 3 | Stage 4 |
|---|---|---|
| Stub | 0x6F1B1AE0–0x6F1B1BE0 (257 B) | **0x6F1B1C00–0x6F1B1D31 (306 B), block offset 0x207E0** |
| Hook 0x6F52FB4E (offset 0x39E72E, stock `3e5298fccc61d8d70a`) | `dc921fc8ffcbcbcbcb` | **`dcb220c8ffcbcbcbcb`** (jmp 0x6F1B1C00; 4 × nop) |
| Pass counter | 0x6F1B1BF0 | **new byte 0x6F1B1D40** (offset 0x20920, 0xFF in stock), through 0xAF1B1D40. The stage-3 stub is no longer reached after the retarget, so 0x6F1B1BF0 could be reused. A new byte keeps the dead stage-3 bytes and the stage-4 state independent |
| Redraw period | every 4th pass | **every 2nd pass**: `and 1,d0`, the byte at **0x6F1B1C61** (offset 0x20841) = 1 (0 = every pass, 3 = every 4th) |
| Test | Y ≥ 235 | **d = \|Y(x,y)−Y(x+1,y)\| + \|Y(x,y)−Y(x,y+1)\| ≥ T**, T = 40: `add -T,d2`, the byte at **0x6F1B1CF5** (offset 0x208D5) = 0xD8 = −40, signed imm8, so T = 1…128 |
| Grid | 320×240, 1 px | **160×120 cells**, cell (bx,by) → LCD pixel (2bx, 2by), result written as a 2×2 block |

Kept unchanged: the trampoline (replays 0x6F52FB4E…56, jmp 0x6F52FB57), all guards (MF 0x601F79A5, focus-LV 0x601F79AD,
mov time-out 60, display size index 0 via 0x6F5342AD, face task 0x60266769, gate 0x6F5220CB), the palette-entry-2 red
set-up before the first show, show (kind 2, 0x1F01) and hide (kind 4) exactly as in stage 3, and the idx range check.

**Per cell** (a0 → Y(x,y) = base + 7680·by + 12·bx; a1 → plane + 640·by + 2·bx):
`d3 = |Y(a0+6) − Y(a0)|`, `d2 = |Y(a0+3840) − Y(a0)|` (branch-free abs: `t = v>>31 (asr); v = (v^t) − t`),
`d2 = ~((d3 + d2 − T) >> 31) & 0x0202`, giving 0x0202 (two pixels of index 2) if d ≥ T, else 0. Then `movhu` to
(a1) and (320,a1). Halfword stores are aligned, because 2bx and 320 are even.

**Bounds (asserted in `stub4.py`):** x = 2bx ≤ 318, so x+1 ≤ 319, and y = 2by ≤ 238, so y+1 ≤ 239. The neighbours are
always inside the 960×240 image, so no clamp code is needed. The last read is base + 3840·239 + 6·319 = base + 919,674
(the same bound as stage 3, inside the 4,147,200-byte buffer). The last write is plane byte 640·119 + 318 + 320 + 1 =
76,799, the end of 0x1F01.

**Calls and frames, against stock callers (V, all stock call sites in `all.dis`):**

| Call in the stub | Stock call sites | Callee's return |
|---|---|---|
| `call 0x6F5342AD,[],0` | 6 × `[],0` | `retf [],0` |
| `call 0x6F5220CB,[d2],8` | 1 × `[d2],8` | `ret [d2],8` (0x6F5220EB) |
| `call 0x6F520F17,[d2,d3,a2],16` | 3 × `[d2,d3,a2],16` | `ret [d2,d3,a2],16` (0x6F520F62) |
| trampoline `call S,[d2,d3,a2,a3],12` | own | both exits `ret [d2,d3,a2,a3],12` (0x6F1B1CA8, 0x6F1B1D2F) |

The loop uses d0–d3 and a0–a2. d2, d3 and a2 are saved by the trampoline's call. LIR/LAR (setlb) are clobbered as by
stock leaf loops.

**Cost:**

| | Stage 3 (camera-tested, live view fine) | Stage 4 |
|---|---|---|
| Work units per redraw | 76,800 pixels | 19,200 cells |
| Instructions per unit (incl. `lne`) | 9 | 24 |
| Instructions per redraw | 0.69 M | **0.46 M** (+120 rows × 5) |
| Uncached loads / stores per redraw | 76,800 / 76,800 bytes | **57,600 / 38,400 halfwords** |
| Time per redraw (I, from the stage-3 estimate 4–7 ms) | 4–7 ms | **~3–5 ms** |
| Average per pass | ~1–1.75 ms (1 in 4) | **~1.5–2.5 ms (1 in 2)**, about 1.4× stage 3 |
| Lag of the marks | up to ~4 frames | up to ~2 frames (every pass: ~1) |

Listing (`stub4.py` → `stub4.bin`, disassembled from the patched block `b0s4.bin` at these addresses; byte-exact in
`stub4.lst`):

```
; ---- T: trampoline (as stage 3)
6f1b1c00: dd 15 00 00 00 f0 0c   call 0x6f1b1c15,[d2,d3,a2,a3],12   ; S
6f1b1c07: 3e                     mov  sp,a2                 ; replay 0x6F52FB4E..56
6f1b1c08: 52                     inc4 a2
6f1b1c09: 98                     mov  a2,a0
6f1b1c0a: fc cc 61 d8 d7 0a      mov  0x0AD7D861,d0
6f1b1c10: dc 47 df 37 00         jmp  0x6f52fb57
; ---- S: guards (as stage 3)
6f1b1c15: fc a8 a5 79 1f 60      movbu (0x601f79a5),d0      ; 1 = MF
6f1b1c1b: a0 01                  cmp  1,d0
6f1b1c1d: c9 6d                  bne  OFF
6f1b1c1f: fc a8 ad 79 1f 60      movbu (0x601f79ad),d0      ; focus task: live view
6f1b1c25: a0 01                  cmp  1,d0
6f1b1c27: c9 63                  bne  OFF
6f1b1c29: fc a4 28 d3 25 60      mov  (0x6025d328),d0       ; 60 = through running
6f1b1c2f: a0 3c                  cmp  60,d0
6f1b1c31: c9 59                  bne  OFF
6f1b1c33: dd 7a 26 38 00 00 00   call 0x6f5342ad,[],0       ; display size index
6f1b1c3a: a0 00                  cmp  0,d0                  ; 0 = 960x240
6f1b1c3c: c9 4e                  bne  OFF
6f1b1c3e: fc a8 69 67 26 60      movbu (0x60266769),d0      ; 0 = face task holds the plane
6f1b1c44: a0 00                  cmp  0,d0
6f1b1c46: c8 62                  beq  DONE
6f1b1c48: fc a8 09 b9 25 60      movbu (0x6025b909),d0      ; last kind
6f1b1c4e: a0 02                  cmp  2,d0
6f1b1c50: c9 16                  bne  FIRST
6f1b1c52: fc a8 40 1d 1b af      movbu (0xaf1b1d40),d0      ; shown: new pass counter
6f1b1c58: 40                     inc  d0
6f1b1c59: fc 82 40 1d 1b af      movbu d0,(0xaf1b1d40)
6f1b1c5f: f8 e0 01               and  1,d0                  ; PERIOD byte at 0x6f1b1c61: every 2nd pass
6f1b1c62: c9 46                  bne  DONE
6f1b1c64: ca 47                  bra  DRAW
FIRST:
6f1b1c66: dd 65 04 37 00 80 08   call 0x6f5220cb,[d2],8     ; gate
6f1b1c6d: 14                     extbu d0
6f1b1c6e: a0 00                  cmp  0,d0
6f1b1c70: c9 38                  bne  DONE
6f1b1c72: 2c ff 00               mov  255,d0                ; palette RGB entry 2 = (255,0,0)
6f1b1c75: fc 82 d4 d1 25 60      movbu d0,(0x6025d1d4)
6f1b1c7b: 00                     clr  d0
6f1b1c7c: fc 82 d5 d1 25 60      movbu d0,(0x6025d1d5)
6f1b1c82: fc 82 d6 d1 25 60      movbu d0,(0x6025d1d6)
6f1b1c88: ca 23                  bra  DRAW
OFF:
6f1b1c8a: fc a8 09 b9 25 60      movbu (0x6025b909),d0
6f1b1c90: a0 02                  cmp  2,d0
6f1b1c92: c9 16                  bne  DONE                  ; not shown: nothing
6f1b1c94: fc a8 69 67 26 60      movbu (0x60266769),d0
6f1b1c9a: a0 00                  cmp  0,d0
6f1b1c9c: c8 0c                  beq  DONE                  ; the face task's show
6f1b1c9e: 80 04 04               mov  4,d0 ; clr d1         ; kind 4 = disable + restore
6f1b1ca1: dd 76 f2 36 00 e0 10   call 0x6f520f17,[d2,d3,a2],16
DONE:
6f1b1ca8: df f0 0c               ret  [d2,d3,a2,a3],12
DRAW:
6f1b1cab: fc a4 64 d6 25 60      mov  (0x6025d664),d0       ; idx
6f1b1cb1: a0 03                  cmp  3,d0
6f1b1cb3: c6 f5                  bcc  DONE                  ; idx >= 3: skip
6f1b1cb5: 28 02                  add  2,d0
6f1b1cb7: a0 03                  cmp  3,d0
6f1b1cb9: c4 04                  bcs  L1
6f1b1cbb: 28 fd                  add  -3,d0                 ; (idx+2) mod 3 = on screen
L1:
6f1b1cbd: 54                     asl2 d0
6f1b1cbe: fc dc e0 5b 59 6f      mov  0x6f595be0,a0
6f1b1cc4: f3 80                  mov  (d0,a0),a0            ; a0 -> Y(0,0)
6f1b1cc6: fc dd 00 00 e2 ae      mov  0xaee20000,a1         ; a1 -> plane 0x1F01
6f1b1ccc: fc de 88 ff ff ff      mov  -120,a2               ; cell rows
ROW:
6f1b1cd2: 2d 60 ff               mov  -160,d1               ; cells per row
6f1b1cd5: db                     setlb
6f1b1cd6: f0 40                  movbu (a0),d0              ; Y(x,y)
6f1b1cd8: f8 4c 06               movbu (6,a0),d3            ; Y(x+1,y)
6f1b1cdb: f1 03                  sub  d0,d3
6f1b1cdd: 8e                     mov  d3,d2
6f1b1cde: f8 ca 1f               asr  31,d2
6f1b1ce1: f2 2b                  xor  d2,d3
6f1b1ce3: f1 0b                  sub  d2,d3                 ; d3 = |dx|
6f1b1ce5: fa 48 00 0f            movbu (3840,a0),d2         ; Y(x,y+1)
6f1b1ce9: f1 02                  sub  d0,d2
6f1b1ceb: 88                     mov  d2,d0
6f1b1cec: f8 c8 1f               asr  31,d0
6f1b1cef: f2 22                  xor  d0,d2
6f1b1cf1: f1 02                  sub  d0,d2                 ; d2 = |dy|
6f1b1cf3: ee                     add  d3,d2                 ; d = |dx| + |dy|  (0..510)
6f1b1cf4: 2a d8                  add  -40,d2                ; T byte at 0x6f1b1cf5 (= -T)
6f1b1cf6: f8 ca 1f               asr  31,d2                 ; -1 if d < T, else 0
6f1b1cf9: f2 32                  not  d2
6f1b1cfb: fa e2 02 02            and  0x0202,d2             ; 2 px of index 2, or 0
6f1b1cff: f0 79                  movhu d2,(a1)              ; plane (2bx..2bx+1, 2by)
6f1b1d01: fa 79 40 01            movhu d2,(320,a1)          ; plane (2bx..2bx+1, 2by+1)
6f1b1d05: 20 0c                  add  12,a0                 ; 2 LCD px = 6 samples x 2 B
6f1b1d07: 21 02                  add  2,a1
6f1b1d09: 44                     inc  d1
6f1b1d0a: d9                     lne
6f1b1d0b: fa d0 80 16            add  5760,a0               ; 2 x 3840 - 160 x 12
6f1b1d0f: fa d1 40 01            add  320,a1                ; skip the block's second plane line
6f1b1d13: 22 01                  add  1,a2
6f1b1d15: ba 00                  cmp  0,a2
6f1b1d17: c9 bb                  bne  ROW
6f1b1d19: fc a8 09 b9 25 60      movbu (0x6025b909),d0
6f1b1d1f: a0 02                  cmp  2,d0
6f1b1d21: c8 0e                  beq  DONE2                 ; already shown: done
6f1b1d23: 80 02                  mov  2,d0                  ; kind 2 = show
6f1b1d25: 2d 01 1f               mov  0x1f01,d1
6f1b1d28: dd ef f1 36 00 e0 10   call 0x6f520f17,[d2,d3,a2],16
DONE2:
6f1b1d2f: df f0 0c               ret  [d2,d3,a2,a3],12      ; second exit (DONE is out of disp8 range)
```

Ops against the stock file (block 0), on top of the v18 ops: offset **0x39E72E** expect `3e5298fccc61d8d70a`, new
`dcb220c8ffcbcbcbcb` (replaces v18's hook op). Offset **0x207E0** expect 306 × `ff`, new `stub4.bin`:

```
dd15000000f00c3e5298fccc61d8d70adc47df3700fca8a5791f60a001c96dfca8ad791f60a001c963fca428d32560a0
3cc959dd7a2638000000a000c94efca869672660a000c862fca809b92560a002c916fca8401d1baf40fc82401d1baff8
e001c946ca47dd65043700800814a000c9382cff00fc82d4d1256000fc82d5d12560fc82d6d12560ca23fca809b92560
a002c916fca869672660a000c80c800404dd76f23600e010dff00cfca464d62560a003c6f52802a003c40428fd54fcdc
e05b596ff380fcdd0000e2aefcde88ffffff2d60ffdbf040f84c06f1038ef8ca1ff22bf10bfa48000ff10288f8c81ff2
22f102ee2ad8f8ca1ff232fae20202f079fa794001200c210244d9fad08016fad140012201ba00c9bbfca809b92560a0
02c80e80022d011fddeff13600e010dff00c
```

The counter at 0x20920 stays `ff` (no op). `stub4.py` asserts that the whole range 0x6F1B1C00–0x6F1B1D40 (stub, gap,
counter) is 0xFF in stock, the stock hook bytes, the read and write bounds, and the two tunable bytes. It writes
`stub4.bin`, `hook4.bin` and `b0s4.bin`.

**Camera test** (face detection off, MF): focus on a high-contrast subject and turn the ring. Red marks should appear
along edges and be densest at best focus, and thin or vanish when defocused. The stage-3 checks (AF, menu, playback,
magnify, photo, power cycle, OK-held update) apply as before.

**Risks:**

| Risk | What the camera shows | Tune |
|---|---|---|
| T too low (noise, high ISO, dim light) | Red speckle over flat areas and textures that does not change with focus | raise T (byte 0x6F1B1CF5 = −T): 60 → 0xC4, 80 → 0xB0 |
| T too high (low-contrast or dim subjects) | Few or no marks even in focus | lower T: 25 → 0xE7, 20 → 0xEC |
| Lag still too much at every 2nd pass | Marks trail moving edges by ~2 frames | byte 0x6F1B1C61 = 0 (every pass): cost about doubles, ~3–5 ms per pass |
| Every pass too slow | Live view stutters in MF | back to 1. The next steps are word stores or a cached read, both new work |
| Display already sharpened or scaled, so the gradient is not a pure focus measure | Marks on strong edges even when slightly out of focus | raise T, judge by mark density rather than presence |
| 2×2 blocks and 1-pixel spacing | Coarse marks that cover the very edge being judged | inherent at 160×120 |
| Counter, face race, palette, updater | as stage 3 | – |

Scratch (`…/scratchpad/ep1-frame/`): `stub4.py`, `stub4.bin`, `hook4.bin`, `stub4.lst`, `b0s4.bin`.

## Byte-channel diagnostic (static design, 2026-12-04)

**Why.** Camera results after stage 4 (`bodies/e-p1/NOTES.md`) contradict a plain Y0 Cb Y1 Cr reading:
- **v19** (T=40) and **t80** (T=80) read +0, right +6, below +3840. Dark and coloured areas were solid red in and out
  of focus, while neutral white areas were clean.
- **y1** (every read +1) still showed brown wood and dark areas as solid red.
- **Stage 3** read +0 at 6x, which is byte 0 for even x and byte 2 for odd x. It marked warm-lit crystals as alternate
  columns.

So bytes 0 and 2 (and 1 and 3) do not carry the same quantity, and the meaning of each byte is unresolved. This stub
**shows each byte position on its own**, with no inference in the stub.

**What it draws.** For plane pixel (x, y), x 0…319, y 0…239:
`v = buf[3840·y + 12·(x>>1) + 4·(x&1) + o]`, with `o = (x ≥ 160) + 2·(y ≥ 120)`. The pixel gets palette index 2 (red) if
v ≥ V (V = 160), otherwise 0.

| Quadrant | Byte read |
|---|---|
| top left | o = 0 |
| top right | o = 1 |
| bottom left | o = 2 |
| bottom right | o = 3 |

Pixels 2k and 2k+1 read groups 3k and 3k+1 (12k and 12k+4) at the **same** byte position. So each quadrant shows
one byte position across the whole picture in the 960-sample geometry, and a group-to-group change of meaning shows
up as stripes inside a quadrant, not as a mix. Each quadrant is that quarter of the picture: the top-left quadrant
shows the top-left quarter of the scene through byte 0, and so on. Point the camera so that the test objects fall in
each quadrant, or pan them through all four.

**What each byte should show** (unsigned, neutral chroma = 128, as the stock fill word builds it):

| If the byte is | Marked (≥ 160) | Not marked |
|---|---|---|
| Luma Y | bright areas of any colour: white bowl, lamp, window, warm-lit crystals | dark areas, navy book, dark wood |
| Cb (B−Y) | blue objects: blue sky, navy book if saturated enough, blue cloth | neutral white, grey, black, red, yellow, brown |
| Cr (R−Y) | red, orange, warm-lit objects: brown wood (weak), skin, red cloth, tungsten-lit crystals | neutral, blue, green |

Other outcomes:
- **Stripes inside a quadrant** (every other column marked): the byte changes meaning from group to group, so the
  layout is not 4-byte YC groups at these addresses.
- **Dark areas marked:** the byte is inverted, or it is signed chroma (neutral = 0x00, negative ≥ 0x80). Signed Cb would
  mark yellow, brown and dark-warm areas, not blue; signed Cr would mark green and cyan.
- **All four quadrants marking only bright areas:** every byte is luma (8-bit Y only, or 4:4:4 groups). The stage-4
  failures would then come from the 3840 stride or the row/column pairing.

**Calibration:** V = 160 (one tunable byte, 256 − V, at **0x6F1B1E2D**, offset 0x20A0D = 0x60, V = 1…255, for example
0xA0 → V = 96; 0x30 → V = 208). Redraw period at **0x6F1B1DC1** (offset 0x209A1) = 1, every 2nd pass.

**Addresses and bytes:**

| Item | Value |
|---|---|
| Stub | **0x6F1B1D60–0x6F1B1EA1 (322 B), block offset 0x20940** |
| Counter | **0x6F1B1F00** (offset 0x20AE0), through 0xAF1B1F00 |
| Free-space check | 0x6F1B1D60–0x6F1B1F00 is all 0xFF in stock (asserted) |
| Hook | offset **0x39E72E**, stock `3e5298fccc61d8d70a`, new **`dc1222c8ffcbcbcbcb`** (jmp 0x6F1B1D60; replaces the stage-4 hook op) |
| Builder | `research_notes/E-P1 focus peaking/stubs/diag_channels.py` (Asm from `stage2_overlay.py`), copy in scratch as `ep1-frame/stub6.py` → `stub6.bin`, `hook6.bin` |

**Self-checks in the builder:** a Python model replays the loop's pointer arithmetic for all 76,800 pixels. It asserts
that every plane byte is written exactly once (indices 0…76,799), that every read is the specified
`3840y + 12(x>>1) + 4(x&1) + o`, and that the largest read is 3840·239 + 12·159 + 4 + 3 = 919,675 < 4,147,200. It
also asserts the stock 0xFF range, the stock hook bytes and the tunable bytes. Separately, every non-branch
instruction of the listing re-assembles with `mn10300-elf-as` to the same bytes. The one exception is `mov 96,d3`,
kept on purpose in the 3-byte imm16 form `2f 60 00` (gas picks `8f 60`) so that V can go down to 1. The building
check caught one hand encoding: `cmp 0,a3` is `bf 00`, not `bb 00`.

**Calls (same as stage 4, matching all stock call sites):** `0x6F5342AD [],0` (6 sites, `retf [],0`), `0x6F5220CB
[d2],8` (1 site), `0x6F520F17 [d2,d3,a2],16` (3 sites). The trampoline uses `[d2,d3,a2,a3],12`, with both exits
`ret [d2,d3,a2,a3],12`. The loop uses d0–d3 and a0–a3, all saved by the trampoline's call.

**Cost:** 14 instructions per 2 pixels (7 per pixel), 76,800 uncached byte loads and 76,800 byte stores per redraw:
about 0.54 M instructions, close to stage 3 (0.69 M, 9 per pixel), so ~4–6 ms per redraw (I). At every 2nd pass that
averages ~2–3 ms per pass, about 2× stage 3's average and ~1.2× stage 4's.

**Listing** (assembled by the builder, disassembled from the patched block at these addresses; byte-exact in
`ep1-frame/stub6.lst`):

```
6f1b1d60: dd 15 00 00 00 f0 0c   call 0x6f1b1d75,[d2,d3,a2,a3],12 ; S; trampoline as stages 3/4
6f1b1d67: 3e                     mov sp,a2                   ; replay 0x6F52FB4E..56
6f1b1d68: 52                     inc4 a2
6f1b1d69: 98                     mov a2,a0
6f1b1d6a: fc cc 61 d8 d7 0a      mov 0x0ad7d861,d0
6f1b1d70: dc e7 dd 37 00         jmp 0x6f52fb57              ; back into the wait wrapper
6f1b1d75: fc a8 a5 79 1f 60      movbu (0x601f79a5),d0       ; 1 = MF
6f1b1d7b: a0 01                  cmp 1,d0
6f1b1d7d: c9 6d                  bne 0x6f1b1dea
6f1b1d7f: fc a8 ad 79 1f 60      movbu (0x601f79ad),d0       ; focus task: live view
6f1b1d85: a0 01                  cmp 1,d0
6f1b1d87: c9 63                  bne 0x6f1b1dea
6f1b1d89: fc a4 28 d3 25 60      mov (0x6025d328),d0         ; 60 = through running
6f1b1d8f: a0 3c                  cmp 60,d0
6f1b1d91: c9 59                  bne 0x6f1b1dea
6f1b1d93: dd 1a 25 38 00 00 00   call 0x6f5342ad,[],0        ; display size index (0 = 960x240)
6f1b1d9a: a0 00                  cmp 0,d0
6f1b1d9c: c9 4e                  bne 0x6f1b1dea
6f1b1d9e: fc a8 69 67 26 60      movbu (0x60266769),d0       ; 0 = face task holds the plane
6f1b1da4: a0 00                  cmp 0,d0
6f1b1da6: c8 62                  beq 0x6f1b1e08
6f1b1da8: fc a8 09 b9 25 60      movbu (0x6025b909),d0       ; last kind (2 = shown)
6f1b1dae: a0 02                  cmp 2,d0
6f1b1db0: c9 16                  bne 0x6f1b1dc6
6f1b1db2: fc a8 00 1f 1b af      movbu (0xaf1b1f00),d0       ; new pass counter 0x6F1B1F00
6f1b1db8: 40                     inc d0
6f1b1db9: fc 82 00 1f 1b af      movbu d0,(0xaf1b1f00)
6f1b1dbf: f8 e0 01               and 1,d0                    ; MASK byte at 0x6f1b1dc1: every 2nd pass
6f1b1dc2: c9 46                  bne 0x6f1b1e08
6f1b1dc4: ca 47                  bra 0x6f1b1e0b
6f1b1dc6: dd 05 03 37 00 80 08   call 0x6f5220cb,[d2],8      ; FIRST: gate
6f1b1dcd: 14                     extbu d0
6f1b1dce: a0 00                  cmp 0,d0
6f1b1dd0: c9 38                  bne 0x6f1b1e08
6f1b1dd2: 2c ff 00               mov 255,d0                  ; palette RGB entry 2 = (255,0,0)
6f1b1dd5: fc 82 d4 d1 25 60      movbu d0,(0x6025d1d4)
6f1b1ddb: 00                     clr d0
6f1b1ddc: fc 82 d5 d1 25 60      movbu d0,(0x6025d1d5)
6f1b1de2: fc 82 d6 d1 25 60      movbu d0,(0x6025d1d6)
6f1b1de8: ca 23                  bra 0x6f1b1e0b
6f1b1dea: fc a8 09 b9 25 60      movbu (0x6025b909),d0       ; OFF: as stage 2
6f1b1df0: a0 02                  cmp 2,d0
6f1b1df2: c9 16                  bne 0x6f1b1e08
6f1b1df4: fc a8 69 67 26 60      movbu (0x60266769),d0
6f1b1dfa: a0 00                  cmp 0,d0
6f1b1dfc: c8 0c                  beq 0x6f1b1e08
6f1b1dfe: 80 04                  mov 4,d0                    ; kind 4 = hide + restore
6f1b1e00: 04                     clr d1
6f1b1e01: dd 16 f1 36 00 e0 10   call 0x6f520f17,[d2,d3,a2],16
6f1b1e08: df f0 0c               ret [d2,d3,a2,a3],12        ; DONE
6f1b1e0b: fc a4 64 d6 25 60      mov (0x6025d664),d0         ; DRAW: idx
6f1b1e11: a0 03                  cmp 3,d0
6f1b1e13: c6 f5                  bcc 0x6f1b1e08
6f1b1e15: 28 02                  add 2,d0
6f1b1e17: a0 03                  cmp 3,d0
6f1b1e19: c4 04                  bcs 0x6f1b1e1d
6f1b1e1b: 28 fd                  add -3,d0                   ; (idx+2) mod 3 = on screen
6f1b1e1d: 54                     asl2 d0
6f1b1e1e: fc dc e0 5b 59 6f      mov 0x6f595be0,a0
6f1b1e24: f3 80                  mov (d0,a0),a0              ; a0 = buffer, o = 0
6f1b1e26: fc dd 00 00 e2 ae      mov 0xaee20000,a1           ; a1 = plane 0x1F01
6f1b1e2c: 2f 60 00               mov 96,d3                   ; V byte at 0x6f1b1e2d = 256 - V (imm16 form kept on purpose)
6f1b1e2f: fc df fe ff ff ff      mov -2,a3                   ; 2 row blocks: o_y = 0, 2
6f1b1e35: fc de 88 ff ff ff      mov -120,a2                 ; BLK: 120 rows
6f1b1e3b: 85 b0                  mov -80,d1                  ; ROW: 80 pairs, x 0..159 (o_x = 0)
6f1b1e3d: db                     setlb
6f1b1e3e: f0 40                  movbu (a0),d0               ; byte 12k+o
6f1b1e40: ec                     add d3,d0
6f1b1e41: f8 c4 08               lsr 8,d0
6f1b1e44: e0                     add d0,d0                   ; d0 = 2 if >= V
6f1b1e45: f8 48 04               movbu (4,a0),d2             ; byte 12k+4+o
6f1b1e48: ee                     add d3,d2
6f1b1e49: f8 c6 08               lsr 8,d2
6f1b1e4c: ea                     add d2,d2                   ; d2 = 2 if >= V
6f1b1e4d: f0 51                  movbu d0,(a1)               ; plane (2k, y)
6f1b1e4f: f8 59 01               movbu d2,(1,a1)             ; plane (2k+1, y)
6f1b1e52: 20 0c                  add 12,a0
6f1b1e54: 21 02                  add 2,a1
6f1b1e56: 44                     inc d1
6f1b1e57: d9                     lne
6f1b1e58: 20 01                  add 1,a0                    ; o_x = 1
6f1b1e5a: 85 b0                  mov -80,d1                  ; 80 pairs, x 160..319
6f1b1e5c: db                     setlb
6f1b1e5d: f0 40                  movbu (a0),d0
6f1b1e5f: ec                     add d3,d0
6f1b1e60: f8 c4 08               lsr 8,d0
6f1b1e63: e0                     add d0,d0
6f1b1e64: f8 48 04               movbu (4,a0),d2
6f1b1e67: ee                     add d3,d2
6f1b1e68: f8 c6 08               lsr 8,d2
6f1b1e6b: ea                     add d2,d2
6f1b1e6c: f0 51                  movbu d0,(a1)
6f1b1e6e: f8 59 01               movbu d2,(1,a1)
6f1b1e71: 20 0c                  add 12,a0
6f1b1e73: 21 02                  add 2,a1
6f1b1e75: 44                     inc d1
6f1b1e76: d9                     lne
6f1b1e77: fa d0 7f 07            add 1919,a0                 ; next line, o_x = 0 (3840-1920-1)
6f1b1e7b: 22 01                  add 1,a2
6f1b1e7d: ba 00                  cmp 0,a2
6f1b1e7f: c9 bc                  bne 0x6f1b1e3b
6f1b1e81: 20 02                  add 2,a0                    ; o_y = 2 (unused after block 2)
6f1b1e83: 23 01                  add 1,a3
6f1b1e85: bf 00                  cmp 0,a3
6f1b1e87: c9 ae                  bne 0x6f1b1e35
6f1b1e89: fc a8 09 b9 25 60      movbu (0x6025b909),d0       ; already shown: done
6f1b1e8f: a0 02                  cmp 2,d0
6f1b1e91: c8 0e                  beq 0x6f1b1e9f
6f1b1e93: 80 02                  mov 2,d0                    ; kind 2 = show 0x1F01
6f1b1e95: 2d 01 1f               mov 0x1f01,d1
6f1b1e98: dd 7f f0 36 00 e0 10   call 0x6f520f17,[d2,d3,a2],16
6f1b1e9f: df f0 0c               ret [d2,d3,a2,a3],12        ; DONE2
```

**Stub bytes** (`stub6.bin`):

```
dd15000000f00c3e5298fccc61d8d70adce7dd3700fca8a5791f60a001c96dfca8ad791f60a001c963fca428d32560a0
3cc959dd1a2538000000a000c94efca869672660a000c862fca809b92560a002c916fca8001f1baf40fc82001f1baff8
e001c946ca47dd05033700800814a000c9382cff00fc82d4d1256000fc82d5d12560fc82d6d12560ca23fca809b92560
a002c916fca869672660a000c80c800404dd16f13600e010dff00cfca464d62560a003c6f52802a003c40428fd54fcdc
e05b596ff380fcdd0000e2ae2f6000fcdffefffffffcde88ffffff85b0dbf040ecf8c408e0f84804eef8c608eaf051f8
5901200c210244d9200185b0dbf040ecf8c408e0f84804eef8c608eaf051f85901200c210244d9fad07f072201ba00c9
bc20022301bf00c9aefca809b92560a002c80e80022d011fdd7ff03600e010dff00c
```

**Risks:** the same as stage 4 for the hook, guards, plane and updater. The cost is close to stage 3. The diagnostic
itself is read-only on the frame and writes only plane 0x1F01. If nothing at all shows in any quadrant, lower V
(0xA0 → 96) before concluding anything.
