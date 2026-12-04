# E-P1 stage 2: a fixed box on the face-detection plane in MF live view (static design, 2026-12-04)

Static study of firmware 1.4 (`OLY_E_068_1402_0000_0000.BIN`, block 0, runtime base 0x6F191420). Nothing was built
or flashed. Labels: **V** = read from bytes/disassembly, **I** = inferred, **U** = unknown.

## Short answer

1. The gate 0x6F5220CB does **not** check face detection. It passes when the display task's state byte 0x6025B8ED is
   5 or 6 and the display flag 0x6025B900 is non-zero; the live-view image flip checks the same flag (V code, I meaning).
2. `0x6F520F17(2, id)` sets the plane up itself on first use: saves and reprograms 14 VSC registers, loads an
   8-entry palette into VSC 0x9BE00340, writes the buffer address to DMA8 (0x9BE00030) and sets bit 3 of DMA4
   (0x9BE00020). `0x6F520F17(4, 0)` clears that bit and restores the saved registers (V). So the stub can show the
   plane while face detection is off, using a fixed buffer id (0x1F01) without allocating it (V: the id lookup does
   not check allocation).
3. Palette index 1 = white (RGB 255,255,255, V), the face-box colour. Index 0 is very likely transparent (I).
   Indices 2–7 are RGB black, and whether they show as black or as transparent is U.
4. Hook: the entry of 0x6F52FB4E, the mov task's wait wrapper (seg B, one caller, no pointer reference). It runs
   once per mov-loop pass: per frame or every 60 ms in live view, and once more right after THROUGH_END (V).
   It never runs on the card-update path (V: seg B is not loaded there).
5. Stub: 167 B at 0x6F1B1A20–0x6F1B1AC6 plus a 9-byte patch at 0x6F52FB4E. It draws and shows once when entering MF
   live view and hides once when leaving. It does nothing while the face task holds the plane (listing below).

## Q1. The gate, enabling the plane, what clears it

| Fact | Evidence | Label |
|---|---|---|
| `0x6F520F17(d0 = kind, d1 = id)`, called as `call 0x6F520F17,[d2,d3,a2],16`. It first calls the gate `0x6F5220CB` (`call …,[d2],8`) and does nothing unless the gate returns 0. Then: kind 1 → only records the kind; **2** → show buffer `id`; 3 → disable only (`0x6F5221DC`); 4 → disable + restore (`0x6F5221F2`). Last kind stored in byte **0x6025B909** by `0x6F5220EE` (4 is stored as 0) | 0x6F520F17–0x6F520F64 | V |
| Return value: 0 both on success and when the gate refuses; 1 only if the id maps to address 0. A caller cannot tell a refusal from a success, so the stub calls the gate itself | same | V |
| **Gate** `0x6F5220CB`: `s = 0x6F520F68()` = byte **0x6025B8ED** (display-task state). s ∉ {5,6} → 2; s ∈ {5,6} and byte **0x6025B900** == 0 → 1; else **0 = pass** | 0x6F5220CB–0x6F5220ED | V |
| 0x6025B8ED is the state of the display task (entry 0x6F52075C; enter/exit tables 0x6018BB10 / 0x6018BB48, events 0x6018BB80 + 64·state). Entering state 5 sets 0x6025B8FA = 1, state 6 → 2, state 7 → 16 (0x6F52119E, 0x6F5211B9, 0x6F5211D6) | table at ROM 0x6F344458 | V |
| States 5/6 = LCD / video output, 7 = HDMI (so no face plane on HDMI) | the 1/2/16 values next to the `MODE_DISPLAY_TFT/VIDEO/HDMI` debug names | I |
| 0x6025B900 also gates the live-view image flip `0x6F520945` (returns early when 0, 0x6F520953). While live view is visible it must be non-zero | 0x6F520953 | V code, I meaning |
| **Nothing in the show path refers to face detection.** Face detection only decides *when the face task calls* it | whole call tree below | V |
| Show (kind 2), `0x6F5221B0(addr = 0x6F200057(id))`: if 0x6025B909 != 2 → `0x6F522103` (palette, Q2) + `0x6F51B737` → `0x6F51AEF5`; then `0x6F51B73F(addr)` → `0x6F51B17C`: **DMA8 0x9BE00030 = addr** (shadow 0x60256A7C); then `0x6F51B5D5(1, 8)` → `0x6F516C7A`: shadow 0x60256A6C \|= 8 → **DMA4 0x9BE00020** (under interrupt mask level 3, `0x6F1A11EF(3)` … `0x6F1A1210`) | disassembly; pointer table 0x6018B0E8 maps index n → 0x9BE00000 + 4n (dumped) | V |
| DMA4 low 6 bits are per-plane enables: 0x20 = live-view image plane (`0x6F520945` uses `(1, 0x20)`), 0x08 = this plane | same API, two callers | I |
| `0x6F51AEF5` (first show only) saves VSC regs 0x174 (IMGPLANE4), 0x104–0x118, 0x94–0x9C, 0x60, 0x48, 0x20C, 0x14 (DMA1) to 0x602581A4…; then sets IMGPLANE4 bit 16, copies the 0x11C–0x130 / 0xA0–0xA8 / 0x210 values into 0x104–0x118 / 0x94–0x9C / 0x20C, sets 0x60 and 0x48 to 10, clears DMA1 bit 10, and writes the palette | 0x6F51AEF5–0x6F51B179 | V bytes; "copies another plane's area and resize settings" I |
| **Hide/clear**: kind 4 → `0x6F5221F2`: if 0x6025B909 == 2, clear DMA4 bit 3 (`0x6F51B5F8(1,8)` → `0x6F516D82`); then **always** `0x6F51B747` → `0x6F51B18C`, which writes the saved values back. The face task sends kind 4 when it turns off (`0x6F56BA4B`), then frees its buffers | disassembly | V |
| Kind 4 without an earlier kind-2 show would write the restore area (zeros at boot) into those registers, so a kind 4 must only follow a kind 2 | same | V code, effect U |
| The pixels are cleared by the draw routine itself: `0x6F52F2C5` zeroes the whole buffer (19,200 words) before drawing, even with 0 boxes | 0x6F52F2DD–0x6F52F2E7 | V |
| Display reset `0x6F5217F3` zeroes 0x6025B900, 0x6025B909 and other display flags | disassembly | V; when it runs: U |
| Buffer ids: `0x6F200057(id)` = table[id>>8][(id&0xFF)−1] with no allocation check; group 0x1F = 0xAEE20000 / 0xAEE32C00. The only 0x1F00 allocation is the face task's `0x6F56B8E0` (ids at 0x6026676A, zeroed and freed when it turns off) | 0x6F200057; immediate search (other `mov 7936` sites go to unrelated functions) | V lookup, I "only user" |
| Face task ownership byte **0x60266769**: init 1 (0x6F56B6D8); 0 while the face task holds the plane (set after its first draw, 0x6F56B8C7), 1 again after its turn-off (0x6F56B87D) | disassembly | V |

## Q2. Palette

| Fact | Evidence | Label |
|---|---|---|
| 8 entries, one 32-bit word each, at **VSC 0x9BE00340–0x9BE0035C** (block 2 of table 0x6018B5DC, written by `0x6F51C668(2, 8, 0x60256D14)`); shadow 0x60256D14 | 0x6F51B16A; table dumped | V |
| Word: bits 1–7 = Y/2, bits 10–15 = Cb/4, bits 18–23 = Cr/4 (BT.601 from RGB in `0x6F522103`: 19595/38470/7471 …). Bits 0, 8–9, 16–17, 24–31 are kept from the shadow. Nothing else writes the shadow, so they stay 0 from the BSS clear. The GUI 256-colour palette (0x9BE00400) puts a 4-bit alpha in bits 24–27; this palette never sets one | 0x6F51B11C–0x6F51B169; 0x6F518BC3 for the GUI palette | V bytes; "0" I |
| RGB source: 8×4 B at RAM **0x6025D1CC**, read by `0x6F52F4CC(i)`. osddraw init (0x6F52DD1A) zeroes all 8, then sets **entry 1 = (255,255,255)**. No other direct reference to the table | 0x6F52DD1A–0x6F52DD3D; immediate search | V |
| **Index 1 = white** = the face-frame colour (the face task draws with a1 = 1, 0x6F56B9F9) | 0x6F56B9F9 | V |
| **Index 0 = transparent**: the draw routine clears to 0 and rejects index 0 ("PaletteNo.0", 0x6F5950FE), and the stock face frames show over live view | – | I (strong) |
| Indices 2–7: RGB (0,0,0), so Y=0 with neutral chroma. Shown as black or transparent: no data | – | U |
| The draw routine accepts index 1–7 only (`cmp 8 / cmp 0`, 0x6F52F39F) | V | V |
| Palette is loaded only on a kind-2 show while 0x6025B909 != 2 (first show after a hide or a reset) | 0x6F5221B9 | V |

## Q3. How stock draws and shows, and calling it from another task

Face task (entry 0x6F56B6F5, waits on flag 0x0A608CA6 bit 1; command byte 0x60266768: 1 = draw, 0 = off):

1. First draw (0x60266769 == 1): `0x6F56B8D0` allocates two group-0x1F buffers (`0x6F1FFFB4(0x1F00)` ×2 → u16 ids
   at 0x6026676A/0x6026676C), then `0x6F520F17(1, 0)`.
2. Each draw `0x6F56B8FE`: toggles byte **0x6018C360** (0→1→0) **first**, builds boxes, then
   `0x6F52F2C5(d0 = ids[idx], d1 = count, a0 = boxes, a1 = 1)` (`call …,[d2,d3,a2,a3],68`), then
   `0x6F520F17(d0 = 2, d1 = ids[idx])`. So it always draws into the buffer that is **not** on screen (the back) and
   then shows it (V). That DMA8 is latched at the next frame is inferred from this double buffering (I).
3. Off: `0x6F56BA4B` → `0x6F520F17(4, 0)`, frees both ids, sets them to 0; 0x60266769 = 1.

"2" is the **kind** argument (show this buffer), not a plane number (V).

Box record for `0x6F52F2C5`: u16 x, y, w, h (8 B each, ≤ 8 boxes). Checks x+w ≤ 320, y+h ≤ 240, w, h ≠ 0. It draws
2-pixel edges with stride 320 and word stores in the middle of the horizontal edges (V, 0x6F52F2C5–0x6F52F4C9).

Locks: none in the show path. No semaphore or message: only the interrupt mask in the enable/disable register
writes (`0x6F1A11EF(3)`). `0x6F51B5D5` takes a queued path (`0x6F51C554`) when byte 0x60258C5A != 1, the same as for
the face task (V). Calling from another task is safe **if the face task is not using the plane at the same time** (I).
The first show's register save in `0x6F51AEF5` is not masked, and the VSC interrupt dispatcher also writes the
IMGPLANE4 shadow (0x6F517753). Stock has the same race from the face task, so this is a small risk (I).

## Q4. Hook point: entry of 0x6F52FB4E (mov task wait wrapper)

| Fact | Evidence | Label |
|---|---|---|
| Mov task loop 0x6F52F9A3 (seg B) calls `0x6F52FB4E` at the top of every pass: `cd a0 01 20 0c` = `call 0x6F52FB4E,[a2],12` at 0x6F52F9AE. It is the only caller, and no word anywhere holds 0x6F52FB4E | caller index; byte search | V |
| 0x6F52FB4E waits on the mov event flags with the time-out in 0x6025D328: **60 ms during live view** (set by THROUGH_START 0x6F52FD31 and the through-run handler 0x6F530A7E), **−1** (forever) after THROUGH_END (0x6F52FD47), at task init (0x6F52F7D5) and at 0x6F530A15. No other writers | all 5 writers found | V |
| So the pass runs at least every 60 ms in live view and runs once right after the THROUGH_END message (the loop returns to the wait). A check made *before* the wait sees the end of live view at once, in the same task | loop structure | V |
| Entry bytes at 0x6F52FB4E (block offset **0x39E72E**): `3e` mov sp,a2 · `52` inc4 a2 · `98` mov a2,a0 · `fc cc 61 d8 d7 0a` mov 0x0AD7D861,d0 = 9 B of whole instructions; the next instruction is at **0x6F52FB57**. No direct branch targets 0x6F52FB4F–0x6F52FB56 | stock file; full-disassembly scan | V |
| Patch: `dc d2 1e c8 ff` = `jmp 0x6F1B1A20`, then `cb cb cb cb` (nop, never reached) | assembled and disassembled at 0x6F52FB4E | V |
| State at entry: frame of `call …,[a2],12` built; a2 saved by the caller; (0,sp) is the return slot for nested calls, unused at entry. d0/d1/a0/a1 hold nothing the function needs. The trampoline calls the body, replays the 9 bytes, and jumps to 0x6F52FB57; the original `ret [a2],12` returns as before | AM33 call/ret frame rule (code-space-hooks.md Q3) | V bytes, I semantics (same rule as the camera-tested canary) |
| Recovery: 0x6F52FB4E and the mov task are in seg B (0x6F50C000–0x6F5CC82C), loaded only by uS2_2 on the no-update branch of 0x6F1BB018. The kernel-range bytes used (0x6F1B1A20…) are 0xFF with no reference and are reached only from this patch | code-space-hooks.md, this scan | V |

Rejected candidates:

- **0x6F5357BD** (live-view flip): it runs in the mov task. It is inside state handler 0x6F53033A, which is called
  through the slot 0x6025D260 by `calls (a1)` at 0x6F52FF3A, from the frame path (I: the handler is stored in that
  slot at 0x6F5302F7 / 0x6F530567). The context is no longer the problem. It is rejected because it runs only while
  frames flow, so it cannot hide the box at the end of live view, and a 7-byte retarget must keep d0 (the frame
  address).
- **Face task 0x6F56B6F5**: idle while face detection is off.
- **TakeFcs lv_start/lv_end** (0x6F20E81B/0x6F20E84F): kernel range, a task that may exist on the update path; it
  would call seg-B code. Not used.

## Q5. Stub listing (assembled and disassembled at its address; bytes in scratch `ep1-overlay/stub.bin`)

Block-0 offset of 0x6F1B1A20 = **0x20600** (167 B, all 0xFF in stock; the canary's stub ends at 0x205F1).

```
; ---- T: trampoline. Entered by `jmp` from 0x6F52FB4E, inside that function's frame.
6f1b1a20: dd 15 00 00 00 00 0c   call 0x6f1b1a35,[],12     ; S (12-byte frame: box at (4..11,sp))
6f1b1a27: 3e                     mov  sp,a2                 ; replayed 0x6F52FB4E…56
6f1b1a28: 52                     inc4 a2
6f1b1a29: 98                     mov  a2,a0
6f1b1a2a: fc cc 61 d8 d7 0a      mov  0x0AD7D861,d0         ; mov event-flag id
6f1b1a30: dc 27 e1 37 00         jmp  0x6f52fb57            ; rest of the wait wrapper, its own ret [a2],12
; ---- S: body. Uses d0,d1,a0,a1 only; callees save d2,d3,a2,a3 themselves.
6f1b1a35: fc a8 a5 79 1f 60      movbu (0x601f79a5),d0      ; TakeFcs +1 = prm 0xC021 copy
6f1b1a3b: a0 01                  cmp  1,d0                  ; 1 = MF
6f1b1a3d: c9 69                  bne  OFF
6f1b1a3f: fc a8 ad 79 1f 60      movbu (0x601f79ad),d0      ; TakeFcs focus_lv
6f1b1a45: a0 01                  cmp  1,d0
6f1b1a47: c9 5f                  bne  OFF
6f1b1a49: fc a4 28 d3 25 60      mov  (0x6025d328),d0       ; mov wait time-out: 60 = through running
6f1b1a4f: a0 3c                  cmp  60,d0
6f1b1a51: c9 55                  bne  OFF
6f1b1a53: fc a8 69 67 26 60      movbu (0x60266769),d0      ; 0 = face task holds the plane
6f1b1a59: a0 00                  cmp  0,d0
6f1b1a5b: c8 69                  beq  DONE                  ;   -> leave it alone
6f1b1a5d: fc a8 09 b9 25 60      movbu (0x6025b909),d0      ; last kind
6f1b1a63: a0 02                  cmp  2,d0
6f1b1a65: c8 5f                  beq  DONE                  ; already shown: nothing per pass
6f1b1a67: dd 64 06 37 00 80 08   call 0x6f5220cb,[d2],8     ; gate
6f1b1a6e: 14                     extbu d0
6f1b1a6f: a0 00                  cmp  0,d0
6f1b1a71: c9 53                  bne  DONE                  ; display not in state 5/6: try next pass
6f1b1a73: 80 64 f8 93 04         mov 100,d0 ; movhu d0,(4,sp)    ; x = (320-120)/2
6f1b1a78: 80 50 f8 93 06         mov  80,d0 ; movhu d0,(6,sp)    ; y = (240-80)/2
6f1b1a7d: 80 78 f8 93 08         mov 120,d0 ; movhu d0,(8,sp)    ; w
6f1b1a82: 80 50 f8 93 0a         mov  80,d0 ; movhu d0,(10,sp)   ; h
6f1b1a87: 2c 01 1f               mov  0x1f01,d0             ; buffer id: group 0x1F #1 = 0xAEE20000, not allocated
6f1b1a8a: 85 01                  mov  1,d1                  ; one box
6f1b1a8c: 3c 20 04               mov  sp,a0 ; add 4,a0      ; box record
6f1b1a8f: 95 01                  mov  1,a1                  ; palette index 1 = white
6f1b1a91: dd 34 d8 37 00 f0 44   call 0x6f52f2c5,[d2,d3,a2,a3],68  ; clear buffer + 2 px hollow box
6f1b1a98: 80 02                  mov  2,d0                  ; kind 2 = show
6f1b1a9a: 2d 01 1f               mov  0x1f01,d1
6f1b1a9d: dd 7a f4 36 00 e0 10   call 0x6f520f17,[d2,d3,a2],16     ; palette+setup (first time), DMA8, DMA4 bit 3
6f1b1aa4: ca 20                  bra  DONE
OFF:
6f1b1aa6: fc a8 09 b9 25 60      movbu (0x6025b909),d0
6f1b1aac: a0 02                  cmp  2,d0
6f1b1aae: c9 16                  bne  DONE                  ; not shown: nothing (kind 4 must follow a kind 2)
6f1b1ab0: fc a8 69 67 26 60      movbu (0x60266769),d0
6f1b1ab6: a0 00                  cmp  0,d0
6f1b1ab8: c8 0c                  beq  DONE                  ; the face task's show, not ours
6f1b1aba: 80 04 04               mov  4,d0 ; clr d1         ; kind 4 = disable + restore
6f1b1abd: dd 5a f4 36 00 e0 10   call 0x6f520f17,[d2,d3,a2],16
DONE:
6f1b1ac4: df 00 0c               ret  [],12
```

Hook: block-0 offset **0x39E72E**, expect `3e5298fccc61d8d70a`, new `dcd21ec8ffcbcbcbcb`.
Stub: offset **0x20600**, expect 167 × `ff`, new = `stub.bin` (hex in scratch `ep1-overlay/stub.py` output).

The stub keeps no state of its own. "Shown" is 0x6025B909 == 2 while the face task does not hold the plane. So no
free-space RAM is written, and a display reset (which zeroes 0x6025B909) leads to a redraw. Cost per pass when
nothing changes: four or five byte loads.

Camera-test checks (each is an assumption above):
1. Face detection off, MF, live view: a white hollow box 120×80 with 2 px edges at the centre, live view visible
   around and inside it (index 0 transparent; plane geometry full screen).
2. S-AF or C-AF: the box goes; back to MF: it returns (0x601F79A5 coding).
3. MENU, playback, power-saving sleep in MF: the box goes and does not show over them (hide at THROUGH_END, the gate
   passes at that moment).
4. Face detection on in MF: stock face frames only, no box. Off again: the box returns.
5. Magnify x7/x10 and movie recording in MF: no hang (the box may stay; that is fine).
6. Photos, AF, start-up as on the base build; then the OK-held card update still runs.

## Risks

| Risk | What the camera would show | Likelihood |
|---|---|---|
| Something uses 0x6F1B1A20–0x6F1B1AC6 through a computed address (U, code-space-hooks.md) | crash or hang as soon as the mov task starts its loop (at start-up) or later at random | low; this is the first test of code that must stay in place all session |
| Index 0 is opaque | black screen with a white box in MF live view; normal again in S-AF | low (I) |
| The plane geometry is not full screen (area registers copied from another plane) | box shifted, scaled or cropped | medium, harmless |
| Gate fails at THROUGH_END (display state already left 5/6), so the hide is skipped | box stays over menu or playback until the next live-view start (then the OFF path hides it, or MF shows it again) | medium, cosmetic |
| Face detection turned on while our box is shown: its show(1) sets 0x6025B909 = 1, its next show(2) saves the already-configured registers, and its later hide restores those | after face detection off, some VSC registers stay in the plane's set-up values (the plane itself is disabled). Effect U, possibly none. Avoid in the first test | low, uncertain |
| Race with the face task starting (it sets 0x60266769 = 0 only after its first draw) | a face frame may disappear until its next draw | low, cosmetic |
| Mov-task stack: the show path is about 300 B deep (0x6F522103 frame 100, …). It runs at the top of the loop, which is shallower than the frame path the task already runs (frames 420 + 336) | stack overflow → hang at the first MF live-view entry | low (I; stack size U) |
| `0x6F51B5D5` queued path (0x60258C5A != 1) blocks | live view freezes at MF entry | low: the face task uses the same path |
| The 60 ms check: 0x6025D328 might be 60 outside visible live view (for example movie or buffering modes) | box shown in a mode without live view, only if 0x601F79AD is also 1 | low |

**Card updater:** unchanged. The decision at 0x6F1BB018 and the updater task 0x6F1EB9A7 run before seg B is copied
(V). The only changed bytes they could reach are 0xFF in an unreferenced kernel range. The hook site is in seg B and
the mov task is created only on the normal path, so the stub cannot run on the update path (V). If the build hangs
after start-up, power off and hold OK at power-on with the previous file on the card: recovery works as for the
canary.

Scratch (`/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/ep1-overlay/`):
`stub.py` (builds and self-checks stub and hook bytes), `dis.sh`, `rd.py` (RAM/ROM word reader), `up.py` (caller walk).
