# #174 [E-P2][2.7][P0] Emulator parity for E070: start-up, live view, menu rows and Fn checks

Issue: https://github.com/Ilia/pen-ep-mods/issues/174. Host tooling only: **no firmware image, build spec or camera patch** is made
here. Research and implementation 2026-12-23 on branch board/174 (from board/49). Labels: **V** verified (E070 bytes, a twin match
of the instructions, or an emulator run), **I** inferred (one method; reason given), **U** unknown (what settles it is given).

## 1. Summary

This table records the initial stage. The [full E070 replay](issue-176-e-p2-emulator-full.md) now runs through
live polling. See the [2.7 beta results and reproduction commands](issue-136-e-p2-sdk-port.md#builds-reproduce-and-rebuild).

| Check (E-P1, board/49) | E070 state | Where |
|---|---|---|
| Strict start-up to live polling (`check_e068.mjs` + `ep1/startup-*.mjs`, the external lab) | **Stage 1 implemented**: reset, the loader's 7 flash reads, flash-init-return, the E070-only handler register, the kernel's KCB and CPU-local cells, then a deterministic stop in the kernel's interrupt-control poll. **Stage 2 (to live polling) specified, not runnable yet**: needs the E101-family kernel model (section 3) | `emulator/ep2/startup*.mjs`, `e070-boot.mjs` |
| Live-view hook replay (`ep1/widgets.mjs`) | **Skeleton implemented** on stock: the wait wrapper, the INFO getter / setter with prm get / set, the GUI battery mark over 72 cases, the battery check's two continuations, the hook sites' stock bytes. The candidate part (compositor, sa_body, film name, meter, battery stub, flicker) is **specified** (section 5.2) | `emulator/ep2/liveview.mjs` |
| Crop borders (`ep1/crop.mjs`) | specified (5.3) | |
| Menu rows (`ep1/rows.mjs`) | specified (5.4); every function twins (V) | |
| Fn aspect / Fn picture mode (`ep1/fnar.mjs`, assisted Fn) | specified (5.5); every function twins (V) | |
| EXIF, film looks, SD look loader | #166 gate runs (EXIF); the rest specified (5.6) | `emulator/check_pen.mjs` |

`tools/make.py` now runs `emulator/check_e070.mjs` on a private snapshot of every E070 candidate after the #166 gate, before the card
file is written (as #166 does for E085). The pinned `e-p2-no-ibis-v14` candidate (sha256 `272004208976...9e9c`, equal to its pin)
passes both new checks (run on its bytes from `make.apply`, nothing staged).

## 2. E-P1 reference

E-P1 2.7 = `builds/e-p1-v27-overlays14.json` (572 ops, sha256 `f46cb690...d220`, board/49). Its host checks: `emulator/check_e068.mjs`
with `emulator/ep1/{startup-run,startup-fixture,widgets,rows,crop,fnar,fnar-run,replay,sega,clean}.mjs` and the external lab
`build/ep1-lab` (Nostalgia-OM `8ca4f8f`, om-emu fork `9d0c5c6`), specs #169 (strict start-up), #163 (crop), #42 / #17 / #41 (widgets),
#50 (rows), #66 (Fn aspect). Its hook sites (from the spec): `.lvhook` 0x6F52FB4E (9 B), `.battcap` 0x6F1E0FA5 (6 B), `.battmark`
0x6F37CFD2 (7 B), rows `.hget/.hset/.hlink/.hwga/.hwsa/.hwgb/.hwsb/.hfa/.hfb`, Fn release 0x6F3B7A67, OK handler 0x6F3C6DC7, start-up
site 0x6F1BB0EA, EXIF 0x6F567151.

## 3. Which emulator core runs E070 code

- **Core:** the pinned submodule `third_party/om-emu` at `291b4ab` (the #166 gates' core): its MN10300 CPU, interpreter and memory
  (`emu/src/core`). It runs E070 code unchanged (V: every check below). The E-P1 lab's fork core (`9d0c5c6`) differs only in decode-cache
  bookkeeping and a strict mode (diffed); it is not needed.
- **The E-P1 lab's boot model (`tools/emulator/dual/boot.mjs`) on E070:** loaded unchanged from the pinned lab, its E068 constants rewritten
  in memory by `emulator/ep2/e070-boot.mjs` (a missing row refuses the port; the lab checkout stays clean). Result (V, emulator run):
  - **The loader stage twins.** E070's reset code differs at the start (it zero-fills BSS and copies 0xAC4 B of initial data to
    0x60000000, which E068 does not), then reaches the same flash reader (E068 0x6F19B569 = E070 0x6F18B46A, same bytes) with the same
    arguments: 0x1E1000 B from flash 0x4006EC00 to 0xAF190000 (E068 0x1AA000 to 0xAF1A0000), then 1,440 B from 0x40561A00 to
    0xAF682E00 and five reads of the erased NAND service area (0x43D60000-0x43DE0000, 0 bytes backed, the lab's existing stand-in).
  - **The kernel does not.** E068's kernel uses TRAP syscalls (vector page +0x10 `jmp 0x6F1A1150`, stubs 0x6F1A6B44-0x6F1A6B58) that the lab
    dispatches. E070 has no TRAP stubs (the 40 `f0 fe` byte pairs in block 0 are all inside other instructions) and its vector page holds
    `jmp 0x6F1A3E20` per level. Its kernel keeps the KCB pointer of CPU 0 at **0x8FF00004** (written at 0x6F1A44C5 with 0x6F1AC98C), a
    CPU-local halfword at 0x8FF00000 and an interrupt-control byte at 0x8FE00000: **the same layout as om-emu's E-PM2 (E101) boot lab**
    (`src/boot/e101.mjs`: "the KCB pointer per CPU at 0x8ff00004 + 4 cpu"), V by the bytes. So the E070 kernel is the E101 family, not E068's.
  - The run then waits in a poll at 0x6F1A43E3-0x6F1A43EA (`setlb; movhu (a0),d0; and d2,d0; cmp d1,d0; lne` on an interrupt control
    register 0x8900 + 4n) for a request flag only an interrupt controller sets. The lab's board has no E070 interrupt controller, so this is
    as far as the E-P1 model goes: **stage 1**.
- **What is missing for stage 2 (to live polling), U until built:**
  1. the kernel model: om-emu's boot lab for the E101 family (`src/boot/bootlab.mjs`, `e101.mjs`, as `emulator/boot-e085.mjs` registers
     E085 at run time) with an E070 entry: image base 0x6F181420, vector page 0x6F190000, the 0x8F space, the interrupt controller
     (0x8900 + 4n ICRs, the lab's 0x9A400000 level table), timer 0 / idle. E070's idle loop and the task-switch points are not located yet;
  2. the memory map: DRAM as the lab (0x60000000 and 0xA0000000 views, 256 MB), E070 data moved up (most cells +0x200000..+0x214000, e.g.
     0x601F349E -> 0x603F3C62, 0x6025D328 -> 0x60470930; table in section 4), OSD planes -0x2FC00 (0xAEEEE400 -> 0xAEEBE800 and the five
     others, data votes I);
  3. peripherals: the lab's E068 windows serve E070 up to the kernel (V, run); one E070-only register so far, 0x99A00140 (written with
     0x6F18B608 at 0x6F18162D). Further ones are found the same way (`E070_DISCOVER=1`, research only);
  4. the application checkpoints: the 13 #169 milestones have E070 counterparts by the pair map (section 4, I); each needs a twin check
     before use, then the expected values (live-polling instruction, polls, glyphs) come from the first stock run.

The E-P3 agent (#175) has the same split for E085 (om-emu boot lab, E101 family, `emulator/boot-e085.mjs`); a stage-2 E070 boot should share
that model rather than extend E068's.

## 4. Addresses (E068 -> E070)

Produced by `emulator/ep2/xlate.mjs` (om-emu `buildMap`, seeded with every address in the lab's boot path, the E-P1 checks and
`sdk/fw_api.toml`; 166 of 253 translated, `emulator/ep2/xlate-e068-e070.json`, pair map `build/xmap-e068-e070.i32`, about 25 s) and
checked by `research_notes/E-P2 emulator/twin.py` (same instructions to the first ret, numbers masked, code targets through the pair map).
Agrees with the #127 2.7 addendum (board/127 `6833715`, sections 0.2 / 0.3) wherever both list a row.

### 4.1 Used by the implemented checks (all V)

| Role | E068 | E070 | Evidence |
|---|---|---|---|
| block-0 base / reset | 0x6F191420 | 0x6F181420 | header, check_pen |
| loader flash read / its ret / flash-init-return | 0x6F19B569 / 0x6F19B697 / 0x6F191591 | 0x6F18B46A / 0x6F18B598 / 0x6F18156D | same bytes; twin call site |
| vector page | 0x6F1A0000 | 0x6F190000 | RESET + 0xEBE0; E070 reset writes 0x8000.. with 0x6F190020.. |
| first flash read | 0x4006EC00 -> 0xAF1A0000, 0x1AA000 | 0x4006EC00 -> 0xAF190000, **0x1E1000** | run |
| live-view wait wrapper (hook site) | 0x6F52FB4E | **0x6F559FF4** | #127 s4 (the pair map's 0x6F55A037 is wrong) |
| wrapper's only call | 0x6F52F9AE | 0x6F559EB8 `cd 3c 01 00 0c` (`call 0x6F559FF4,[],12`) | bytes; one caller in block 0 |
| wrapper replayed bytes / back | `mov sp,a2; inc4 a2; mov a2,a0; mov 0x0AD7D861,d0` / 0x6F52FB57 | `00 42 08 fc a4 30 09 47 60` = `clr d0; mov d0,(8,sp); mov (0x60470930),d0` / **0x6F559FFD** | bytes |
| wrapper's wait | event flags 0x0AD7D861, `call 0x6F53652D` | **message receive** `call 0x6F562AB4,[a2],16`: d0 = queue id (u16 cell 0x6F1AC790 = **51**), a0 = buffer (wrapper sp+8), d1 0, a1 3, time-out at wrapper (4,sp); returns the message when the receive returns 0, else 0 | bytes + run |
| mov time-out cell | 0x6025D328 | 0x60470930 | replayed operand |
| INFO get / set | 0x6F34CA1E / 0x6F34CA65 | 0x6F373A3A / 0x6F373A81 | twin 24 / 24 |
| prm get / set | 0x6F1C0401 / 0x6F1C044E | 0x6F1C1124 / 0x6F1C1171 | twin 17 / 17; `ret [d2,d3],12` / `ret [d2,d3,a2],16` |
| id -> tag table | 0x6F3E4850 | 0x6F40E774 | paired |
| id 6000 RAM cell base | 0x6023DE5C | 0x604516D8 | twin of the getter's `add` |
| GUI battery mark / back / class getter / level getter / power-on flag getter | 0x6F37CFD2 / D9 / 0x6F351CD4 / 0x6F351CE4 / 0x6F362651 | **0x6F3A5374** / 0x6F3A537B / 0x6F378DFE / 0x6F378E0E / 0x6F38A52F | twin 24 / 3 / 3 / 3 |
| battery class / level / power-on flag cells | 0x601F34A0 / 0x601F349E / 0x6023F378 | 0x603F3C64 / 0x603F3C62 / 0x60452C30 | the getters' bytes |
| battery check / EQ1 / NE1 / their callees | 0x6F1E0FA5 / AB / B3, 0x6F1E09B9 / 0x6F1E1CB0 | **0x6F1E2120** / 0x6F1E2126 / 0x6F1E212E, 0x6F1E1B34 / 0x6F1E2D4B | twin 24; entry `82 15 a5 01 c9 0a` |

### 4.2 For the specified checks (V = twin, I = pair map or votes only)

| Role | E068 | E070 | Label |
|---|---|---|---|
| plane clear / show / gate / LCD | 0x6F52F2C5 / 0x6F520F17 / 0x6F5220CB / 0x6F5342AD | 0x6F5594CB `ret [d2,d3,a2,a3],28` / 0x6F54E2EF `[d2,d3,a2],16` / 0x6F54F803 `[d2],8` / 0x6F55E9CA `ret [d2],16` | V address (#127), **bodies differ** (twin refused): modelled services only; epilogues as listed |
| SHOWN_KIND / FACE_OWNER / LV_BUF_IDX / PALETTE | 0x6025B909 / 0x60266769 / 0x6025D664 / 0x6025D1CC | 0x6046F5C6 / 0x6046D1C5 / 0x60470E64 / 0x604707AC | V (#127) |
| TAKEFCS_MF / TAKEFCS_LV | 0x601F79A5 / 0x601F79AD | 0x603F85E1 / 0x603F85EA | I (#127 s5.4; the live-view agent settles) |
| live-view plane / frame | 0xAEE20000 / 0xAE637000 | 0xAEDF0400 / 0xAE607400 | I (votes 4/4 each) |
| screen-aids top row cell | 0x6025D25A | 0x60470836 | I (votes 4/4) |
| fixed live-view fonts | 0xAFC9AD5C (common 0xAFC84320) | 0xAFCB72A4 | I (votes 4/4); block-1 base 0xAFBF4660 (#127 0.1) |
| English pack RAM | 0xAFE5F100 | 0xAFE8FE40 | I (votes 12/12) |
| OSD planes (lab display probe) | 0xAEEEE400, 0xAEF97000, 0xAF03FC00, 0xAF094200, 0xAF0E8800, 0xAF13CE00 | 0xAEEBE800, 0xAEF67400, 0xAF010000, 0xAF064600, 0xAF0B8C00, 0xAF10D200 | I (votes) |
| rows: link, find, kind, shown, select, next, previous | 0x6F39BB98, C268, C041, 0x6F394668, 46E0, 0x6F39BC2A, BBEF | 0x6F3C48BC, 0x6F3C4F8C, 0x6F3C4D65, 0x6F3BCFF0, 0x6F3BD068, 0x6F3C494E, 0x6F3C4913 | V |
| rows: wga, wsa, wgb, wsb, open, cursor, down, up, ok | 0x6F39AFB8, AF50, B089, B021, 0x6F394A6C, 4D5C, 4A7E, 4B53, 4A5A | 0x6F3C3CDC, 3C74, 3DAD, 3D45, 0x6F3BD43A, D72A, D44C, D521, D428 | V |
| rows services: ISO id 9 pair, allowed x2, redraw | 0x6F1BC9B0/B4, 0x6F396D4D, 0x6F396DB2, 0x6F3A01BF | 0x6F1BCACB/CF, 0x6F3BF88B, 0x6F3BF8F0, 0x6F3C8EA5 | V |
| rows tables | 275 records at 0x6F4A40A8; ids 0-430; slot*862 | **289** records; ids **0-451**; slot*904 + bank*452 (#127 0.3) | V (#127) |
| Fn: release handler / return point / tail / stock | 0x6F3B7A3C / A67 / A9C / A6C | 0x6F3E0C9A / 0x6F3E0CC5 / 0x6F3E0CFA / 0x6F3E0CCA | V (handler twin 24) |
| Fn services: info get, shown, grey, table, allowed, write, post | 0x6F34CA1E, 0x6F394668, 0x6F35D71F, 0x6F3BA35A, 0x6F396D4D, 0x6F39524F, 0x6F32E35D | 0x6F373A3A, 0x6F3BCFF0, 0x6F3851BE, 0x6F3E35E1, 0x6F3BF88B, 0x6F3BDC1D, 0x6F3383D5 | V |
| Fn data | ctx 0x60244248, bucket base 0x60242AB4, depth 0x6018DD3C, element table 0x6F45AA0C | 0x60457CC4, 0x604564B8, 0x6038F5B4, 0x6F487FF0 | I votes / V (#127) |
| setting ids (tag) | 30 ZEBRA, 35, 40 INFO, 65, 71 Fn, 168, 174 PICTURE MODE, 264 PEAKING, 362 FACE, 396 ASPECT, 399, 429 | 30, 35, 40, 65, 71, **169, 175, 266, 364, 398, 401, 431** | V (same tag in both tables) |
| value records | 71 0x6F4A4800, 174 0x6F4A4328, 396 0x6F4A5408 | 71 0x6F4D4E40, 175 0x6F4D4954, 398 0x6F4D5B38 | V (id word + list) |
| stock Fn list (record 71) | 362 162 121 2123 129 33 2097 178 418 2000 | **364 163 122 2123 130 33 2097 179 420 2000** | V (bytes) |
| Picture Modes | 6 (looks 7-12) | **7** (looks 8-13) | V (#127 0.1) |
| EXIF serializer | 0x6F567151 | 0x6F59364C | V (#166 gate) |
| start-up site / callee | 0x6F1BB0EA / 0x6F52072E | 0x6F1BB2FB / 0x6F54DB08 | V (#127) |
| #42 start-up mark stores (#169 probe) | 0x6F3DB3AB, 0x6F3DED61, 0x6F3DEECC | 0x6F405129, 0x6F408BE2, 0x6F408D4D | I (paired) |
| #169 milestones (stage 2) | 0x6F207817 DIV, 0x6F34BD23 GUI return, 0x6F3B9B19 startup wait, 0x6F2119F4 ramp, 0x6F3B9AF1 resumed, 0x6F28B514 seq IRQ, 0x6F28F697 frame, 0x6F1F3130 image IRQ, 0x6F52DE5E OSD submit, 0x6F529C93 OSD job, 0x6F3BA22A live poll | 0x6F20BD53, 0x6F372D9D, 0x6F3E2D8E, 0x6F217625, 0x6F3E2D66, 0x6F293A0F, 0x6F297F02, 0x6F1F4445, 0x6F557F70, 0x6F553BAF, 0x6F3E34B1 | I (paired); U: 0x6F211EDE command wait, 0x6F56502D exp completion, the kernel rows (SYSCALL, IDLE, kernel-entry, scheduler-init, initial-task, TRAP stubs, current task 0x60028E70) |

## 5. Checks: entry points, modelled services, expected results

Common rules (as E-P1): bounded runs on synthetic RAM and stack, a `call entry,[regs],frame` stub in RAM, callee-saved registers and SP
must come back, services answered at their entry by the epilogue of their call form. Stock is the control; a candidate must give the
same observable results through its hooks. Each check has a deliberately broken image that fails (section 6).

### 5.1 Start-up (implemented: stage 1)

`emulator/ep2/startup.mjs` runs `startup-child.mjs` (one process per run) on the candidate container, `boot()` of the ported lab model,
limit 4,000,000 instructions. Expected on stock (V, run): checkpoints in order `reset` (0) > `flash-init-return` (1,829,998) >
`e070-handler-register` (1,937,477) > `kernel-kcb` (1,937,633) > `kernel-cpu-local` (1,937,872) > `icr-poll`; 7 flash reads, the first
0x4006EC00 -> 0xAF190000 0x1E1000 B fully backed; status `blocked`, reason `Instruction limit`, final pc inside 0x6F1A43E3-0x6F1A43EA
(stock: 0x6F1A43E6). A candidate that changes the loader, the reset path or the kernel init fails it; E-P2 2.7 builds do not touch these
(the start-up hook site 0x6F1BB2FB runs later, in task uS2_2). Stage 2 (to be added with the E101-family kernel model, section 3): the
#169 milestones of 4.2, live polling, OSD bitmaps and glyphs, `report.batteryMarks` at the three mark stores, expected values from the first
stock run; the candidate must reach the same milestones (no common final pc or glyph count required, as #169).

### 5.2 Live view (implemented skeleton; candidate part specified)

Implemented (`emulator/ep2/liveview.mjs`, stock expectations V by run):
- L1 wrapper: `call 0x6F559FF4,[],12`; the receive 0x6F562AB4 modelled (`ret [a2],16`); for time-outs 60, -1, 60, 1 and receive results
  0, 0, -5, 1 the receive sees queue 51, d1 0, a1 3, buffer = wrapper sp+8 and the time-out cell's value; the wrapper returns the message
  (0x1234ABCD, 7) or 0.
- L2 INFO: set then get ids 40, 71, 175, 401, 431 through 0x6F373A81 / 0x6F373A3A with prm set / get modelled: tags 0x8321, 0x8612,
  0x9481, 0x30C1, 0x3151; the value reads back; id 6000 reads its RAM cell without prm get.
- L3 battery mark: `call 0x6F3A5374,[],4` over levels 100 75 50 1 0 99 x classes 512 256 0x300 0 x flags 0 1 2 (72 cases): stock answer
  `!(cls & 512) ? 255 : level == 100 ? (flag == 1 ? 100 : 255) : level in {75,50,1} ? level : 255`.
- L4 battery check: entry 0x6F1E2120 with raw in d0, mode in d1: low byte of mode 1 reaches EQ1 0x6F1E2126 with raw in d2, else NE1
  0x6F1E212E.
- Sites: the stock bytes the candidate's hooks replace and must replay: wrapper call `cd3c01000c`, wrapper `004208fca430094760`, mark
  `dd8a3afdff0004`, battery check `8215a501c90a`.

Candidate (specified, to add when the #129 / #130 / #135 / #136 build exists; same structure as `ep1/widgets.mjs`): MAIN at 0x6F181420,
regions 0x60000000 8 MB, MAIN cached/uncached, plane 0xAEDF0400 (I) + 76,800 B and a 64-B canary, frame 0xAE607400 (I, stride 3,840),
block-1 common bank and fonts (0xAFCB72A4, I), English pack at 0xAFE8FE40 (I); services modelled: prm get 0x6F1C1124 (`dfc00c`) from a
settings map (tags 0x9A21 PEAKING, 0xC011 mode, 0x9481 look, 0x81F1, 0x30C1, 0x8321 INFO style; rows tag 0x85D4 slots), plane clear
0x6F5594CB (`dff01c`), show 0x6F54E2EF (`dfe010`, stores d0 at SHOWN_KIND 0x6046F5C6), gate 0x6F54F803 (`df8008`), LCD 0x6F55E9CA
(`df8010`), and the candidate's SD loader body if it has one. Entry: the hook at 0x6F559FF4, entered as its caller does
(`call 0x6F559FF4,[],12` from a stub, with the receive modelled as in L1), stop at the stub's return; judged as L1 (same receive arguments,
the timeout cell's value, the same return value) plus the E-P1 widget assertions with E070 values: film names in the camera's font 9
(E070 Picture Mode codes 8-13 for the looks), the focus meter bar flat 0 / sharp 96 / soft in 10..48, the battery box from samples through
the capture stub at 0x6F1E2120 (EQ1 0x6F1E2126, NE1 0x6F1E212E), the mark hook over the 72 L3 cases with the BATTERY % row (255 only with the
row ON outside the warning band), no write past the plane, no pixel of ours changing during a pass with peaking (flicker), Live Control
(layout cell: E068 0x60240464 -> **0x60453D24**, I votes 24/24) and the INFO picture-only style. TAKEFCS cells I until the live-view agent
re-reads them.

### 5.3 Crop borders (specified)

As `ep1/crop.mjs`: the candidate's peaking body called from a stub; services prm get / show / gate / LCD as 5.2; cells MOV_TIMEOUT
0x60470930 = 60, FACE_OWNER 0x6046D1C5 = 1, TAKEFCS 0x603F85E1 / 0x603F85EA = 1 (I), top row 0x60470836 (I), palette 0x604707AC + 8
(entries at +4n, V), the LV frame pointer cell (E068 0x6F595BE8) **U** on E070 (not paired; the live-view agent's spec must give it); the
ratio table is the candidate's own data (E-P1 0x6F33A230; E070 placement from the #129 / #135 spec). Expected: the E-P1 oracle per pixel
for all eight ratios, sensitivities and zebra levels, flat pictures clean, edges +-2 rows clean, the widget holes, AF / leaving live view
hides peaking. The 2.6 control has no E070 counterpart (no released E-P2 2.6): the control is stock (plane hidden throughout).

### 5.4 Menu rows (specified)

As `ep1/rows.mjs` with the 4.2 rows addresses (all V): link 0x6F3C48BC, find, kind, shown, select, next, previous, wga / wsa / wgb / wsb,
open, cursor, down, up, ok; prm get / set modelled; services 0x6F1BCACB / CF (id 9), 0x6F3BF88B / 0x6F3BF8F0 (allowed), 0x6F3C8EA5
(redraw). E070 values: **289** value records (table from the link function's `cmp 289`), working-table ids 0-451, model row BULB FOCUSING
= item **269**, tag 0x85D4 slots 4928-4935 (outside stock's 0-4519, V #127), the id-6000 cell 0x604516D8, the copy end the image loads
(E070 seg A end imm32 at 0x6F1BB2D4, stock 0x6F4EF77C; #89 raises it to 0x6F4F7000) for the link-under-cleared-tail check. Expected: as
E-P1 (stock row reference `[2,0,...]`, pop-up `[0,1,1,1,1,0,0,0]`, junk reads OFF, writes only to the row's own slot, tables equal to the
reference image with stock's bytes back at the hook sites hget 0x6F373A3A, hset 0x6F373A81, hlink 0x6F3C490A, hwga 0x6F3C3CDC, hwsa
0x6F3C3C74, hwgb 0x6F3C3DAD, hwsb 0x6F3C3D45, hfa 0x6F3C3AF3, hfb 0x6F3C3B71).

### 5.5 Fn: picture mode and aspect (specified)

As `ep1/fnar.mjs`: release hook at the return point 0x6F3E0CC5 (tail 0x6F3E0CFA, stock path 0x6F3E0CCA), services as 4.2, ctx
0x60457CC4, value bucket of setting **398** at 0x604564B8 + 4*(398 & 127) -> record 0x6F4D5B38. Expected on E070: Fn list = stock
`364 163 122 2123 130 33 2097 179 420 2000` plus the build's 175 (PICTURE MODE) and 398 (ASPECT); key results 175 -> the picker
(E-P1 35), 398 -> the stepper (E-P1 150), others 65535; aspect order `1 3 2 4 5 6 8 9` with the same 15 blocked cases and the native skip;
picker list counts and element ids from the E-P2 Fn agent's spec (#127 0.3 moves element ids >= 4846). The assisted Fn -> Right -> OK
write of PICTURE MODE (E-P1 `confirm` scenario) needs stage 2 of the start-up (the GPIO key fixture runs in the booted machine).

### 5.6 EXIF, film looks, SD look loader (specified)

The #166 gate already runs the stock EXIF serializer 0x6F59364C (ImageDescription marker). For a film-look build: the candidate serializer
with the film name (E-P1 `exif` 63/63 cases) once the build exists; the SD look loader (#131: queue id from the u16 cell 0x6F1AC86C, card
ready flag 0x60415CF8, RPC client 0x6F1BCBCE, cache clear 0x6F1FC964, all from the parked port, V there) needs stage 2 plus the lab's
virtual card, so it stays specified.

## 6. Implementation (this issue)

| File | Role |
|---|---|
| `emulator/check_e070.mjs` | the gate: live view, then start-up; one PASS line each |
| `emulator/ep2/machine.mjs` | pinned-core machine, call stub, modelled services |
| `emulator/ep2/liveview.mjs` | L1-L4 and the site bytes |
| `emulator/ep2/port.mjs`, `e070-boot.mjs`, `profile.mjs` | in-memory port of the lab's boot model (rows, windows, checkpoints, block identity) |
| `emulator/ep2/startup.mjs`, `startup-child.mjs` | start-up run and verdict |
| `emulator/ep2/oe.mjs` | container reader (and `patch` for the broken test images) |
| `emulator/ep2/xlate.mjs`, `xlate-e068-e070.json` | address translation (research) |
| `emulator/ep2/probe.mjs` | research probe (`E070_DISCOVER=1`, `E070_TRACE=1`); no verdict |
| `research_notes/E-P2 emulator/twin.py`, `crap.mjs` | twin evidence, CRAP |
| `tools/make.py`, `tools/test_tools.py` | E070 specs run `check_e070.mjs` on a private snapshot before staging |

Run (from the repository root; symlinks as the brief: `build/node`, `build/toolchain`, `build/ep1-lab`, `firmware/*.BIN`, om-emu files):

```sh
python3 -I tools/oe.py unpack firmware/OLY_E_068_1402_0000_0000.BIN firmware/OLY_E_070_1302_0000_0000.BIN
build/node/bin/node --test emulator/ep2/units.test.mjs                       # 12 tests, no emulated CPU
heavy.sh build/node/bin/node --test --test-concurrency=1 emulator/ep2/e070.test.mjs   # 14 tests, stock + broken images
heavy.sh build/node/bin/node emulator/check_e070.mjs firmware/OLY_E_070_1302_0000_0000.BIN
heavy.sh build/node/bin/node emulator/ep2/xlate.mjs > emulator/ep2/xlate-e068-e070.json   # regenerate the table, about 25 s
python3 -I tools/test_tools.py Make
```

Broken images (each fails, V): wrapper time-out cell operand (0x6F559FFA), receive mode (0x6F55A00B), returned word (0x6F55A019),
PICTURE MODE tag (table entry 175), id-6000 cell (0x6F373A4B), mark class bit 512 -> 256 (0x6F3A5381), mark level 75 -> 76 (0x6F3A5392),
battery check mode 1 -> 2 (0x6F1E2123), each site's first byte, loader read length (0x6F181596), handler register moved
(0x6F181629), and `check_e070.mjs` refuses a broken candidate and an E085 container.

## 7. Results (2026-12-23)

- Unit tests 12/12, integration 14/14 (stock and broken), `test_tools.py Make` 13/13.
- Stock E070: `PASS E070 live view: wrapper queue 51 x4, info tags {40: 0x8321, 71: 0x8612, 175: 0x9481, 401: 0x30C1, 431: 0x3151},
  72 battery marks, battery check eq1 ne1 ne1 eq1`; `PASS E070 start-up: reset > flash-init-return > e070-handler-register > kernel-kcb >
  kernel-cpu-local > icr-poll; 7 flash reads; blocked: Instruction limit at 0x6f1a43e6 after 4000000 instructions`. The same on the
  pinned `e-p2-no-ibis-v14` candidate.
- CRAP (V8 coverage of the two test files, merged over all processes; complexity counted per function): 144 functions, highest
  **8.0** (`checkStartup`, complexity 8, 100 %), then `isE068` / `blockProfile` 6.0; none over 30. Not covered by tests: the
  translator's main block (the heavy run itself) and `probe.mjs` (research only).
- **Mutation testing not run: owner decision** (2026-12-23, no mutation runs in this session). Needed because: not for readiness. The
  broken-image tests exercise each checked assertion on the real code path; a scoped StrykerJS run (command runner on the two test files)
  is recommended later for `port.mjs`, `startup.mjs` (verdict) and `liveview.mjs`; StrykerJS is not installed in this repository.
- Heavy jobs: the translator (1), two research probes, the integration suite (twice, once with coverage), the no-IBIS candidate check.

## 8. Open items and camera-only questions

- Stage 2 start-up (U): build the E101-family kernel model for E070 (section 3), then the #169 milestones; owner decision whether that is
  a follow-up issue. Until then a candidate's application-level start-up (hook site 0x6F1BB2FB, the #89 raised copy end) is not
  exercised by the host; the #89 canary stays a camera step.
- I rows to confirm by twin before the candidate checks use them: TAKEFCS cells, plane / frame / fonts / pack addresses, the LV frame
  pointer (U), the layout cell 0x60453D24.
- No camera-only question for this issue itself (host tooling). Every host pass remains "host model only: no LCD, sensor, timing or card".

## 9. Builds: reproduce and rebuild

No firmware build spec belongs to this issue. The gate runs on every E070 spec through `tools/make.py`; the commands in section 6
reproduce every result above. Builds checked: `e-p2-no-ibis-v14` (not rebuilt or staged; its bytes from `make.apply`, sha256
`272004208976f0a276ee604bf99357184b5a53623e0b146525eb15e209627e9c` = pin): both checks pass.
