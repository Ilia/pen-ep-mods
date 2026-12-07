# E-P1 2.6 stage 0: C toolchain, canary, and the overlay demo (2026-12-07)

Design and build of M0 (toolchain + canary) and M3 (overlay in all modes) from `research_notes/E-P1 E-P2 fovea port/`,
on top of `builds/e-p1-v25.json` (unchanged). **Nothing was flashed and no build spec was written**: the output is an op
list (`e-p1-s0-oplist.json` in the session scratchpad, `s0/`) that `tools/make.py` `apply` and `verify` accept. Labels:
**V** read from bytes or run in the simulator, **I** inferred, **U** unknown (needs the camera).

## 1. Toolchain (M0)

| Part | Version | How | Label |
|---|---|---|---|
| gcc `mn10300-elf-gcc` | **GCC 16.2.0**, C only, `--without-headers`, one multilib (base MN10300), sha256 `e6738e29...5c3` (fovea's pin) | `tools/toolchain/build-gcc.sh <scratch>`; about 3.5 GB of build tree, delete it after | V (built, ran) |
| as, objdump, readelf | binutils **2.43.1** (already in `build/toolchain`) | – | V |
| **ld** `mn10300-elf-ld` | binutils **2.43.1** (the old install had no linker); tarball sha256 `13f74202...2dfd` taken on first download | `tools/toolchain/build-ld.sh <scratch>` (`MAKEINFO=true`: no texinfo) | V |
| simulator `mn10300-elf-run` | GDB **17.2** sim (sha256 `1c036c0d...3228c`, fovea's pin) | `tools/toolchain/build-sim.sh <scratch>`; needs `--without-zstd --with-system-zlib` on this Mac, and drops the generated engine's `SIM_ASSERT (nr_cpus == 1)`, which trips on every program in 17.2 | V |

GCC does support mn10300 in 16.2 (checked by building it; fovea notes it still uses the old reload pass, so a later GCC may
drop it: keep 16.2.0 pinned). Flags (fovea's, plus `-fno-zero-initialized-in-bss -fstack-usage`): `-Os -ffreestanding
-mno-mult-bug -fno-common -ffunction-sections -fdata-sections`, base MN10300, no `-mam33`, no `-mrelax`.
C symbols carry a leading underscore on this target (`_s0_tick`).

**Link.** `src/s0.ld`: `.text` (+ `.rodata`) in 0x6F334200-0x6F339E00, `.data` in 0xAF339E00-0xAF33A000, two hook sections at the
base build's own sites, `--gc-sections`, `KEEP` on the entries, `ASSERT`s that `.bss` is empty and the hooks have the
right size. Position is fixed, no relocation at run time: the camera copies the image once at reset. Stock functions are
defined as symbols in the same script (`FW_PLANE_DRAW = 0x6F52F2C5;` ...), so `call FW_X` gets a linker relocation (a
`.set` constant is assembled relative to its section and is wrong). `tools/elf_ops.py` turns the ELF into ops (one per
PROGBITS section, `expect` = the stock bytes at that address).

**Calling stock** (`src/fw.S`, `src/fw.h`). What the simulator source and a looping first version taught (V):
`call F,[regs],N` stores the return address at **(0,sp) without moving sp** (and in MDR), pushes `regs` below it, then drops
sp by N (N includes the register bytes); `ret [regs],N` undoes that; `rets` jumps to (0,sp); `retf` jumps to MDR. So a
function that calls anything must own a free word at (0,sp), or its own return address is overwritten (C functions: GCC
reserves it; the v25 stubs rely on it as well). Each stock function used by C gets a thunk: `add -4,sp`, set the stock
function's other registers, `call` with the **same register list and frame as its stock callers**, `add 4,sp`, `rets`.
GCC passes only d0/d1 in registers, so thunks take at most two arguments (`fw_plane_clear(id, colour)` is the stock draw
with 0 boxes; `fw_get(prm)` the settings getter with a0 = 0, d1 = 0). Thunks now: draw 0x6F52F2C5, show 0x6F520F17, gate
0x6F5220CB, display size 0x6F5342AD, getter 0x6F1C0401 (all V from `overlay.md`). A new one is five lines.

**Tests** (`test/run.sh <scratch>`, V): the real `s0.c`, `fw.S` and `entry.S` linked with a harness and **fakes of the stock
functions that are entered the stock way, clobber every register their caller saved, and leave with the matching `ret`**,
run in the simulator: d2/d3/a2/a3 and sp preserved across the canary, the tick, the live-view hook and the start-up stub;
draw/show arguments; the "2.6" pixels against art written from the glyph shapes; every refusal; peaking yield; peaking
skipped exactly when C owns the plane; the replayed hook bytes reach `LV_BACK`. Exit 0 = pass.

**Mutation testing** (V):
- `tools/elf_ops.py` (+ `test_elf_ops.py`, in `tools/pyproject.toml`): mutmut 112/118 killed (94.9%), 6 survivors, all
  equivalent: `<H`/`<I`/`<3H` to the signed formats (the values are far below the sign bit), and three `json.dumps` indent
  variants (same data). CRAP: `sections` complexity 8, `to_ops` 4, `main` 2; branch coverage 96% (only the
  `__main__` line), so CRAP <= 9.
- `src/s0.c`: no C mutation tool is wired here; a throwaway text mutator (operators and constants, 93 mutants) against
  the simulator test: 85 killed, 8 survived. Survivors: `weights` loop `<` to `<=` (reads one byte past a 3-byte table:
  harmless, layout-dependent; not killed), `font` column loop `<` to `<=` (the extra column's mask is 0: equivalent), `sum % 10`
  to `% 11` (sum is 6: equivalent), `owned = 1` to `2` (only tested for zero: equivalent), and three digit changes in a
  comment. No missing test among them except the first, which is not worth a test.

## 2. Placement: proofs (V, `build_s0.py` re-checks them)

**Free run 0x6F334200-0x6F33A000 (24,064 B = block 0 offsets 0x1A2DE0-0x1A8BE0).**
- 0xFF in stock **and** in v25 (first non-0xFF after it is 0x6F342000, stock data image).
- No v25 op writes in it (ops end at 0x6F3341F1; the nearest are the Fn-picker key function 0x6F3341D0 and the lists below).
- Not referenced: no 32-bit word with any 0x?F alias, at any byte offset, and no `dd`/`dc` rel32, points into it in v25.
  The 7 raw hits (0x6F1BA46F, 0x6F2EFE67, 0x6F2F6D85, 0x6F50CCE2/FC, and rel32 look-alikes at 0x6F3244D6/0x6F324606)
  sit in the middle of call operands or in a repeating data record (disassembled: not instructions, not aligned words).
  Stock code ends at 0x6F32E3B2 (the old reference scan, `code-space-hooks.md`, found aligned references only to
  0xAF33C802/04 and 0x6F340032: all outside).
- Reserved ranges honoured (the build script asserts it): 0x6F1B4210-0x6F1B4AAF, 0x6F332600-0x6F332C6F,
  0x6F334098-0x6F3341F0, 0x6F33A000-0x6F33C800.

**Free RAM for C data.** No separate RAM is needed: the run is itself RAM (copied from flash at every reset with the rest of
the kernel range, V: reset code 0x6F1915BC), so mutable state sits in the **top 512 B of the same run, 0xAF339E00-0xAF33A000, read
and written through the uncached alias** (as v22's state bytes at 0xAF1B1F10 do, which ran on the camera). The image holds
the initial value (the stock fill is 0xFF, so zero-initialised variables are explicit `.data` ops: `-fno-zero-initialized-in-bss`,
`.bss` forbidden by the link script). Used: 2 bytes (`owned`, `probe`). Stack: the caller's (mov task or start-up task);
`s0_tick` uses 40 B + 4 B slot, `s0_canary` 0 B, thunks 4 B, plus the stock show path (about 300 B, the stub peaking already
runs at the same depth). **U until the camera**: that the run is never written by computed addresses; the canary's `probe` byte
is the first test of writing into this run (a failed write-back shows as BODY 2.?).

Writes outside the run: the v25 start-up stub site 0x6F1B1A00-0x6F1B1A16 (stock 0xFF, v25 wrote 18 B there; the next v25
stub starts at 0x6F1B1A20) and the 9 bytes at 0x6F52FB4E that v25 already rewrites. **Two v25 ops are replaced, the rest are
verbatim**: op "start-up stub" (offset 0x205E0, 18 B) and op "mov task wait wrapper -> jmp 0x6F1B3000" (0x39E72E, 9 B).
List: 193 - 2 + 4 new (`.startup` 23 B, `.lvhook` 9 B, `.text` 790 B, `.data` 2 B) = 195 ops, 23,737 stock bytes changed, `apply` +
`verify` pass (sha256 of the unpinned result 3ae5096c...ca1).

## 3. Canary (M0)

The v25 start-up stub (0x6F1B1A00, entered by `call ...,[],4` from task uS2_2 after both segment copies, normal path only, V) now does
`call _s0_canary,[],0; movbu d0,(0xAF36DA73); call 0x6F52072E,[],4; ret [],4`. 0xAF36DA73 is the immediate of the
FIRMWARE minor-digit instruction (the same byte v25's stub wrote). `s0_canary()` sums a `.rodata` table with a multiply, toggles a
`.data` byte and checks it, and returns `'0' + 6`, or `'?'`. The v25 op that sets the digit to 5 is untouched, so:

| FIRMWARE shows | Meaning |
|---|---|
| **BODY 2.6** | the C code ran, `.rodata` read, multiply right, `.data` write/read-back worked |
| BODY 2.5 | the stub did not write (C not reached, or the write is lost) |
| BODY 2.? | C ran but the self-check failed (the free run does not keep writes) |
| hang or no start | the stub or the run is used by something else: flash the v25/stock file (OK-held card update still runs: the stub is after the update decision) |

## 4. Overlay design (M3)

**Primitive.** The CPU-drawn plane that the face-detection frames use, which v17-v25 already drive on the camera (V camera: box in MF
live view, 8-colour palette, index 0 transparent, plane full screen, hidden in menus and playback): 320x240, 1 byte per pixel, palette
index 1 = white (index 2 is set to red by the peaking stub; 3-7 are RGB black, shown as black or transparent: **U**), buffer id 0x1F01 =
0xAEE20000. Calls, all through thunks: `fw_plane_clear(0x1F01, 1)` (stock draw with 0 boxes zeroes the 76,800 B),
CPU pixel writes (own 5x7 font `src/font5x7.h`, 43 glyphs: space % + - . / 0-9 : A-Z, scale 2 here), `fw_plane_show(2, 0x1F01)`
(first show loads the palette and sets DMA8/DMA4 bit 3), `fw_plane_show(4, 0)` to hide (the peaking stub's off path already does it).
Conditions to draw (the same as the peaking stub's, minus MF): mov wait time-out 0x6025D328 == 60 (live view through-run, any
mode: set by THROUGH_START), face task not holding the plane (0x60266769 != 0), LCD (0x6F5342AD == 0), gate 0x6F5220CB == 0 (display state 5/6).
**Mode independence (I)**: none of these reads the shooting mode; P, A, S, M, ART and iAUTO all run the same mov task and through-run.

**Hook and frequency.** The mov task's wait wrapper 0x6F52FB4E runs once per pass: per frame, and at least every 60 ms in live
view (V). It runs only on the normal path (seg B). The chain was `jmp 0x6F1B3000` (SD loader) -> `jmp 0x6F1B1F20` (peaking) -> replay -> back.
Now `jmp s0_lv` (0x6F334200): `call SD_BODY`, `call s0_tick`, `call PEAK_BODY` **only if s0_tick returned 0**, the 9 replayed bytes
(asserted equal to stock), `jmp 0x6F52FB57`. The old trampolines stay as dead code. Idle cost: three byte reads, one compare.

**Coexistence with stock overlays (what `s0_tick` returns).**
- *Peaking (MF, PEAKING colour on):* the tick yields (returns 0, drops ownership); peaking draws its marks. The text is absent there in stage 0 (M6, the
  focus meter, moves peaking's loop into C so one compositor owns the plane: marks, then text, one show).
- *Nothing to show / leaving live view / menu / playback:* returns 0, so peaking's own off path hides a plane that is still shown (ours too).
- *Face task holds the plane (iAUTO or face detection on, when faces are found):* returns 0, no text. M3b: hook the face task's show call 0x6F56BA0F
  (`call 0x6F520F17,[d2,d3,a2],16`, 7-byte `dd`) with a wrapper that stamps the text into the buffer first, so the text shares its frames.
- *Any pass where something else overwrote the plane while the "shown" byte (0x6025B909) still says 2:* not detected in stage 0; ownership is
  dropped on every refusal, so the next owned pass redraws. A per-pass cheap check of a corner pixel would close it.
- *Stock GUI planes (OSD 8/16/256, 960x720, drawn by the osddraw task from queued requests, Live Control rows, level gauge):* untouched; the
  plane is composed by the VSC and its z-order against them is **U** (the box was hidden by MENU because the stub hides it, not shown to be under it).
  osddraw has TEXT/CHARACTER commands with the stock font (`osddraw_exec` 0x6F52DE6E, jump table 0x6F5951A4) but they are message-driven and
  redrawn by the GUI at its own times (so they would need a redraw hook): not traced, **U**; the own-font plane is the choice for stage 0.
- Magnify x5-x10, movie, HDMI/EVF: the gate or display-size test refuses (HDMI/EVF), or the plane stays (magnify, as the v17 box did): **I**.

**Demo.** "2.6", white, scale 2 (glyphs 10x14 px, string 34x14 px), top-left corner at plane (8, 108): left edge, vertically centred, clear of the
top and bottom info rows (`TEXT_X/Y/SCALE` in `s0.c`). Drawn once per entry into live view (and again after any refusal).

## 5. Camera checks (first flash: unmodified stock or v25 first, as always)

1. FIRMWARE: BODY 2.6 (table in section 3). Start-up time as v25.
2. P mode, AF, face detection off: "2.6" at the left edge in live view, sharp, image visible around it. Then A, S, M, ART 1-6, iAUTO (with and without a face).
3. MF with PEAKING off: text stays. MF with peaking on: peaking marks as in v25, no text (expected). Back to AF: text returns within a pass or two.
4. MENU, playback, Live Control (OK), half-press AF with a lock, a photo, a burst, power-save sleep and wake: no text over menus, no hang, photo saved, **text not in the JPEG**.
5. Position and legibility (white over a bright scene: if poor, an outline needs index 2-7 shown as black: test that too).
6. Magnify x7/x10, movie button: no hang. HDMI: no text.
7. Recovery: hold OK at power-on with the card: updater still runs.

## 6. Risks

| Risk | Effect | Likelihood |
|---|---|---|
| The free run is written through computed addresses by stock | wrong digit (2.?) or crash at first live view | low (static scan clean) |
| mov task stack too small for tick + show path | hang on entering live view | low (same depth as peaking's, 44 B more) |
| `rets`/`ret` frame rules differ on real silicon from the simulator | hang at start-up (stub) | very low: the stub and hook use v25's proven call/ret forms; only the C and thunk `rets` are new, and they are what GCC and the sim agree on |
| Plane visible outside MF but z-ordered over the stock OSD | text over Live Control rows | medium, cosmetic |
| Face task starts while we own the plane | a face frame may be missing until its next draw | low (v17 notes) |
| Index 0 not transparent outside MF | black screen | very low (was proven in MF) |
| The plane's mapping to the LCD (red zebra showed as fine vertical stripes) | glyphs look stretched or striped | medium, cosmetic: adjust scale |

## 7. Files

`src/s0.c`, `src/s0.ld`, `src/entry.S`, `src/fw.S`, `src/fw.h`, `src/font5x7.h`; `build_s0.py <scratch>` (compile, link, ops, merge, prove);
`test/run.sh <scratch>` + `harness.c`, `fake.S`, `crt0.S`, `test.ld`; `tools/elf_ops.py` + `tools/test_elf_ops.py`; `tools/toolchain/build-{gcc,ld,sim}.sh`.
Reproduce: the three build scripts, then `python3 -I "research_notes/E-P1 2.6 stage 0/build_s0.py" <scratch>` and `research_notes/E-P1\ 2.6\ stage\ 0/test/run.sh <scratch>`.

## Independent verification (Opus)

2026-12-07, adversarial re-check against the bytes (stock block 0 via `tools/oe.py`, base 0x6F191420; `objdump -m am33-2`),
the v25 and v26-fl08 specs, and the simulator. Nothing flashed, nothing written to `builds/`. Corrected files and op list in
the session scratchpad `s0-opus/` (`s0.c`, `harness.c`, `e-p1-s0-oplist-opus.json`, `stage0/` = this directory with them).
**Verdict: confirmed with changes** (two code changes, README corrections below).

**Reproduced (V).** `build_s0.py` gives a list byte-identical to `s0/e-p1-s0-oplist.json` (195 ops, sha256 3ae5096c...ca1);
`test/run.sh` exit 0; `test_elf_ops.py` 7 passed.

**Confirmed (V unless marked).**
- Thunks match each stock function's own `ret` and register use: draw 0x6F52F2C5 `ret [d2,d3,a2,a3],68` (all three exits),
  show 0x6F520F17 `ret [d2,d3,a2],16`, gate 0x6F5220CB `ret [d2],8` (result `extbu`'d, so the 32-bit compare in C is safe),
  display size 0x6F5342AD `retf [],0` (uses only d0/d1; the thunk's `call` sets MDR), getter 0x6F1C0401 `ret [d2,d3],12`.
  None of the five reads a stack argument above its frame (highest draw local (48,sp) < 68). Draw clears 19,200 words to 0
  before the count test, so `fw_plane_clear`'s colour argument is ignored (harmless).
- GCC side: base MN10300, no `setlb`, callee-saved d2/d3/a2/a3 saved by `movm`, MDR used as scratch (call-clobbered; the
  hooked function ends `mov (4,sp),d0; ret [a2],12` at 0x6F52FB8C, never `retf`). The mov loop's caller keeps d3 = 0 across
  `call 0x6F52FB4E,[a2],12` (0x6F52F9AD-B4): preserved by every callee in the chain.
- Hook: `.lvhook` = `jmp 0x6F334200` + 4 nop; replay = stock `3e 52 98 fc cc 61 d8 d7 0a`; return 0x6F52FB57. Order SD body ->
  (tick) -> peaking body -> replay is v25's. Both v25 bodies take no register input. Tick returns 0 in every state where
  peaking's on-path would draw (its MF/prm test sits after the same time-out/face/LCD refusals), so peaking is unchanged
  where it draws; skipping it only skips its off-path hide (intended) and its colour-cache store (one extra off pass later).
- Start-up stub: v25's op was exactly `mov 0x35,d0; movbu d0,(0xAF36DA73); call 0x6F52072E,[],4; ret [],4` (no IBIS or other
  behaviour); stage 0 keeps the call and the `ret [],4` that match the caller `call 0x6F1B1A00,[],4` at 0x6F1BB0EA. The runtime
  write into the FIRMWARE digit immediate is camera-proven: v20's predecessor `peaking-menu` showed BODY 1.H (start-up 'H' over
  the static '5'), bodies/e-p1/NOTES.md. 0x6F1B1A17-1F stay 0xFF.
- Free run: reset path 0x6F1915BC copies flash 0x4006EC00 -> 0xAF1A0000, 0x1AA000 bytes (byte count: 0x6F19B569 reads 512-B
  sectors and compares against it), so RAM 0x6F1A0000-0x6F34A000 is restored at every reset and contains the whole run. The 7
  reference-scan hits are mid-instruction bytes or the zero-filled record pair at 0x6F3244D6/0x6F324606 (re-disassembled).
- Plane pixels at 0xAEE20000 written uncached after a stock clear: the same as the camera-tested v25 peaking body (a1 =
  0xAEE20000 at 0x6F1B2044).
- Stack: the mov task is created at 0x6F1BB27D with entry 0x6F52F9A3 and a **2,368 B** stack (`mov 2368,d0; mov d0,(4,sp)`).
  Deepest new path ~ 12 (loop) + 12 (wrapper) + 40 (tick) + 4 + 16 (show) + ~300 (show internals) ~ 390 B, vs the existing
  frame path 420 + 336: headroom ample (I for the show-internals figure).
- Allocation: s0 uses 0x6F334200-0x6F334516 (corrected: -0x6F33454B), 0xAF339E00-01, 0x6F1B1A00-16, 0x6F52FB4E-56. No overlap
  with FL-08 0x6F33A000-0FF, aspect ratio 0x6F33A100-0x6F33B800 / 0x6F1B4B00-0x6F1B5F00, screen aids 0x6F33B800-0x6F33C800 /
  0x6F1B5F00-0x6F1B6CF0. Merge with `e-p1-v26-fl08.json`: its only conflict is the start-up stub op 0x205E0 (FL-08 changes the
  digit to '6'); taking the s0 `.startup` op and dropping v25's 0x39E72E op gives 197 ops, `apply` + `verify` clean. Note both
  builds call themselves BODY 2.6, so the digit no longer tells them apart once merged.

**Discrepancies.**
1. **The canary tested almost nothing it claims** (0x6F33427A, original build). GCC folded the `weights` sum to the constant 6
   and kept the toggled `probe` in d0: no `.rodata` read, no multiply, no read-back. It proved only that the C code runs and that
   0xAF339E01 holds the image's 0xA5. Fix (scratchpad `s0.c`): `probe` volatile, `weights` const volatile; the corrected canary
   reads three `.rodata` bytes through 0x6F.., multiplies, divides (`divu`, MDR), writes and re-reads 0xAF339E01. Harness check 43
   added (the byte is 0x5A after the run). `.text` 843 B.
2. **The draw guard was not "the peaking stub's minus MF"**: peaking also requires the focus-side live-view flag 0x601F79AD == 1
   (0x6F1B1F88), the second guard overlay.md (risk row "0x6025D328 might be 60 outside visible live view") relies on. Fix: s0_tick
   refuses unless 0x601F79AD == 1, in every mode (harness checks 41/42). U: that the flag is 1 in AF live view (focus-af.md: set
   by TakeFcs lv_start, not MF-specific, I). If the text shows in MF with peaking off but never in AF, remove this guard.
3. **Face detection**: 0x60266769 is 0 from the face task's first draw until it is turned off (overlay.md), not only "when faces
   are found". Expect no text at all with face detection on (iAUTO included), faces or not.
4. **Latent ABI trap** (not a bug today): GCC spills d0/d1 into the caller's (4,sp)/(8,sp) (checked: `int f(int a,int b){g(&a);...}`
   -> `add -12,sp; mov d0,(16,sp); mov d1,(20,sp)`). From `s0_lv` those words are the wait's out-slot and the **mov loop's saved a2**;
   from `s0_startup`, (4,sp) is the stub's **return address**. Both entries take no arguments, so nothing is written. Rule for
   later stages: a C function entered from a hand-written hook is `void f(void)`/`int f(void)`, or the hook reserves 12 B
   (`add -12,sp` ... `add 12,sp`), not one word.
5. **VSC save/restore** (risk, U): if the face task starts while this plane is shown, its `show(1,0)` sets 0x6025B909 = 1, so its
   next `show(2)` re-runs the first-show register save 0x6F51AEF5 over registers already reprogrammed by our show, and its later
   `show(4)` "restores" the reprogrammed values. v25 had this only in MF with face detection; stage 0 has it in every mode.
6. Minor: in live view every pass makes two stock calls (display size, gate), not "three byte reads"; `fw_plane_clear`'s
   colour is unused; whether the FIRMWARE font has '?' is U (letters are proven).

**Mutation / CRAP (corrected s0.c).** Same throwaway mutator against the simulator test: 85/93 killed. Survivors, all
equivalent or layout-only: `i < 3` -> `<=` (reads the byte after `weights`, layout-dependent), font column `<` -> `<=`
(mask 0), `% 10` -> `% 11` (sum 6), `owned = 1` -> `2` (tested for zero only), four digits in a comment. CRAP: no C coverage tool
in the simulator; s0_tick (text inlined) has complexity ~18, so it stays under 30 only at full branch coverage, which the
kill pattern suggests but is not measured.

**Camera checks, in order.** (1) FIRMWARE BODY 2.6 (2.? now also means the `.data` write was lost). (2) P, AF, face detection
off: "2.6" at the left edge; then MF with PEAKING off (if MF shows it and AF does not: discrepancy 2's flag is MF-only).
(3) MF with PEAKING on: marks as v25, no text; back to off: text. (4) Face detection on, and iAUTO: no text; turn it off with the
text showing before and after: live view geometry, colours, MENU and playback unchanged (discrepancy 5). (5) MENU, playback,
Live Control, half-press, photo, burst, rec view, sleep/wake: no text over menus, no hang, **no text in the JPEG**. (6) Movie
mode and a clip, magnify x7/x10, HDMI: no hang, no text in the movie. (7) OK-held recovery.
