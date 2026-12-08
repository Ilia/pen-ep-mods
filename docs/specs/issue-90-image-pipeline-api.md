# Spec: issue #90 (PL-08), the one in-firmware image pipeline contract; build `e-p1-v26-pipe`

Issue: https://github.com/Ilia/pen-ep-mods/issues/90 (PL-08, P2, moved to P2 by the owner on 2026-12-07: "features are built into the firmware, not loaded as plugins; kept for later"). Date 2026-12-08. Static research: nothing built, nothing flashed.
Labels: **V** read from bytes, code or a cited spec / camera-passed note (address given), **I** inferred, **U** needs a camera measurement. Block-0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`. Base = `builds/e-p1-v25.json` (193 ops, release 2.5).
Read for this spec: every file in `docs/specs/` (pulled 2026-12-08, repo at bcb07b6, plus the untracked #88 draft), notably #25, #27, #65, #119, #86, #88; `research_notes/E-P1 art filters in PASM/`, `E-P1 art filter live view/pin-hole.md`, `E-P1 SD loader/` (`vignette.md`, `buffered-path.md`, `picture-params.md`, `release-2.3/loader6.s`, `setstub6.s`), `E-P1 performance/README.md`. Bytes re-read this session from `v25` and stock block 0 are marked "V (re-read)".

## 0. Framing (owner rule, 2026-12-07)

There are no runtime plugins. #90 is not an ABI for loaded code and not a service with a dispatch API. It is the **source-level and link-level contract** that every feature touching the still or live-view (LV) image pipeline is written against, so that one build can hold #25, #27, #65, #119 and AP-01..AP-09 (#98-#106) without two of them owning the same stage, table, buffer or hook. It is the pipeline twin of #86 (overlay contract), #87 (key events) and #88 (SD access).

What the contract fixes, in one place: (1) how a feature learns the slot (the route-A getter), (2) where per-slot data lives and what "neutral" is, (3) which stage runs where (LV, still direct, still buffered), (4) the one seam where new software stages run, with buffer format, ownership, cost and cancel rules, (5) cache and alias rules, (6) what each AP issue plugs into.

What #90 adds to the camera, as a build: one 7-byte hook, about 110 bytes of dispatcher, a 192-byte per-slot table (all zero) and a canary stage. **No setting, menu row, element id, text, Fn value or palette entry.** With the table all zero the camera behaves like v25.

## 1. Goal and acceptance (from the issue)

| Id | Criterion (PL-08) | How this spec meets it |
|---|---|---|
| FR1 | Define the service only for verified safe stages, with buffer ownership, format / stride, capture state and processing budget; preserve untouched RAW | sections 3.3-3.5: the verified stages, `pipe_img_t`, ownership rules, budget rule; RAW never passes the seam (V, section 2 row F6) |
| FR2 | Stock behaviour and stored settings kept when disabled; no new persistent setting | PX table is RAM, image bytes 0 = neutral; no setting; flags 0 = the seam calls the stock apply and nothing else |
| FR3 | Validate before changing state; fallback, never partial unsafe mutation | stage ABI returns 0 / 1 / 2; bad record or dims = skip, stock result |
| AT1 | No-op and bounded test effect on a documented JPEG stage, valid RAW / JPEG, no out-of-bounds, no simultaneous buffer ownership; unsupported stages return unavailable | canary stage (section 4.3), `avail` mask (`pipe_avail`), camera steps C1-C6 |
| AT2 | Negative and fallback | C7 (no card / bad look / slot without PX), simulator cases |
| AT3 | Regression: COMMON.md gates, P/A/S/M, ART, menu, playback, capture, power cycle, file decoding | section 9; `tools/photo_check.py` on every new file |
| AT4 | Evidence: hashes, inputs, expected v actual, open items | camera table in section 8 records each row; failed or unrun rows stay open |

Non-goals: any new look section or effect (each AP issue), more than six looks (#27), reload (#26), LV software stages (not reasonable: Pin Hole's CPU pass cost about 5 fps in stock, `pin-hole.md`), bursts with software stages (stay blocked, ST-07), movie.

## 2. Facts the contract stands on (collected; cited, not re-derived)

| # | Fact | Address / source | Label |
|---|---|---|---|
| F1 | Art code lives in prm 0xC011 (setting 35, runtime copy of 37); P/A/S/M = 3-6; art 69-74 for stills, 78-83 in LV and movie (LV start 0x6F531CCA maps 69-74 to 78-83) | `PASM/README.md` Q1; `pin-hole.md` s2 | V |
| F2 | Route-A getter stub (102 B) at 0x6F1B2200 answers the shooting-mode and Picture-Mode getters; 14 call sites redirected, all `dd rel32 c0 0c`, all land on 0x6F1B2200: 0x6F21819C, 0x6F5531D7, 0x6F530E13, 0x6F531CD5, 0x6F53D15B, 0x6F1FEE3E, 0x6F20682D, 0x6F206B96, 0x6F206E4B, 0x6F2182BE, 0x6F553274, 0x6F530EA4, 0x6F530FF2, 0x6F5692D7. Table `TBL` 0x6F1B2260 = `46 45 47 48 4A 49` (70 69 71 72 74 73). Exposure code reads 0xC011 at other sites and must keep seeing 3-6 | v25 (re-read), `PASM/README.md` | V |
| F3 | Per-slot settings getter stub 0x6F1B4000 (sharpness 0x8119, saturation 0x8889, noise 0x9719; plus the CUSTOM twins 0x9CC9 / 0x9CD9): 11 call sites, all land on 0x6F1B4000: 0x6F21809A, 0x6F55319B, 0x6F530F9E, 0x6F530EF9, 0x6F2181E2, 0x6F55324C, 0x6F530FDD, 0x6F530F38, 0x6F2181B6, 0x6F55321E, 0x6F530E28. It reads the mode through F2's stub. Overrides `SETU` 0xAF1B3960 + 4 s = {sharp, sat, noise, 0}, 0x80 = keep the camera value | v25 (re-read), `setstub6.s` | V |
| F4 | `C2S` 0x6F1B3980 = `01 00 02 03 05 04 ff ff ff ff ff ff`: (code - 69) or (code - 78) -> slot s (0..5): 69 SOFT -> 1, 70 POP -> 0, 71 PALE -> 2, 72 LIGHT -> 3, 73 PIN HOLE -> 5, 74 GRAINY -> 4 | v25 (re-read) | V |
| F5 | Slot descriptors DESC 0x6F1B4100, 6 x 44 B (section 3.2). Loader `C` (0x6F1B300C) copies each file section to the cached **and** uncached alias of the field's pointer, only if the pointer is non-zero | v25 (re-read), `loader6.s` | V |
| F6 | The buffered still develops into **0xA1C0D260** (uncached), YCbCr 4:2:2 interleaved **Y0 Cb Y1 Cr** (bytes 0 and 2 luma, bytes 1 and 3 chroma, neutral chroma 0x80; the grain expander ORs 0x80008000), 2 B/px, stride 2w; size 4032 x 3024 for codes 69 / 74 / 78 / 83, else the 4:3 record size of the chosen JPEG size (`vignette.md` Q1 step 3). Main JPEG, second encode, rec-view, 640x480 preview (0xA334EA60 = buffer end) and 160x120 thumbnail (0xADADAE00) are all made **from this buffer, after the post-pass**. The RAW path is separate (job code 1 for RAW, ORF is the full sensor frame) | `vignette.md`, `buffered-path.md`, #65 s2.4; 0xA1C0D260 + 4032 x 3024 x 2 = 0xA334EA60 (computed) | V (code), U (ORF tags) |
| F7 | Dispatcher 0x6F56EB62: `ctx[28192]` bit 8 = post-pass already done; 69/78 -> Soft Focus 0x6F56F72A, 73/82 -> Pin Hole 0x6F56F8A3, 74/83 -> Grainy 0x6F56FA08. Vignette predicate `VH` 0x6F1B3EC0 (v25) routes slots with a vignette to Pin Hole's post-pass; 5 `dd` call sites of VH in v25: 0x6F3D2650 (UI), 0x6F3DFB16 (UI), 0x6F57212E, 0x6F5725BD, 0x6F576647; plus `TA` 0x6F1B3EFA. Slot record 0x6F1B3A00 + 192 s = `{u16 enable, u16 table[64]}`, the loader writes it | v25 (re-read), `vignette.md` | V |
| F8 | Pin Hole post-pass tail builds the stock vignette struct on its stack at sp+8 and calls the map builder 0x6F1ED58F at 0x6F56F9D9, then the **apply 0x6F1ED8FA at 0x6F56F9F0** (`dd 0a df c7 ff f0 48`, frame `[d2,d3,a2,a3],72`, a0 = struct), then the previews 0x6F56F682 at 0x6F56F9FF. Struct: +0 map (0x633E4A60, cached alias of 0xA33E4A60), +4 image, +8 w, +10 h, +12 cw, +14 ch (aspect crop, centred), +16 stride, +20 cancel-flag pointer (a non-zero word = return 2). Apply returns 0 ok, 1 header mismatch, 2 cancelled; it polls the flag once per row. Same bytes at 0x6F56F9F0 in stock and v25; no `builds/*.json` op touches it (scanned 2026-12-08, 0 hits). In the tail a2 = ctx from 0x6F56F962 on | disassembled this session; `vignette.md` | V (re-read) |
| F9 | Soft Focus / Grainy reach the same tail only through v25's stubs TS 0x6F1B3F7E / TG 0x6F1B3F88 -> VIG 0x6F1B3F2D, whose **sites S 0x6F56F89A and G 0x6F56FB15 are not patched in v25** (bytes = stock). #25 stage B / #113 patches them. VIG OFF (`jmp 0x6F56F9FD`) skips map and apply | v25 (re-read), #25 s3.2 | V |
| F10 | Vignette map = (w/4)(h/2) x 2 B + 8 = 3,048,200 B at 0xA33E4A60 at 12 MP; Soft Focus and Grainy use the same area as scratch, so the map is cached on key (code, size, aspect) at 0x602682F0 / F2 / F4, written after every still (0x6F574F67) and cleared by 0x6F56F429 | `vignette.md` | V |
| F11 | Grainy: texture = stock asset read by service 10 (`call 0x6F293250`, d0 = 10, 2,359,296 B) into 0xA4FA6260 and expanded to 0xA4B26260 by 0x6F56FB20; scratch from the **stock heap** `0x6F2001A6(d0 = w x h x 2, d1 = 0)` at 0x6F56FAA5 and freed by `0x6F200224(ptr, 0)` at 0x6F56FB07; blend `0x6F5666E1` with one weight word `mov 256,d0` (imm16 at **0x6F56FAB1**) stored twice and flag 16 (`mov 16,d0` at 0x6F56FAB9). LV Grainy (0x6F534C64): same weight as `mov 256,d1` (imm16 at **0x6F534D21**) and flag 16 at 0x6F534D35. Soft Focus still weights `mov 150,d0` 0x6F56F878 (v25: 218) | disassembled this session; #25 L7 / L8 | V; what the weights mean: U |
| F12 | Hardware parameter path shared by LV and still: c-struct builder 0x6F1F7B0F, parameters 0x6F1F7E00, kernel 0x6F1F9770; matrix 0x6F1F98C2 (every job); stage-2 Y curve 0x6F1FA4C6 (rebuilt on every call, slot curve by art code); 6-axis wheel 0x6F1FA141 / 0x6F1FA1A1 (cached on c36, c37, c27); sharpness 0x6F1F9F67 / 0x6F1F9F03, noise filter 0x6F1FA690 / 0x6F1FA6AC (cached); WB tint 0x6F2028BE (7 callers) | `picture-params.md`, #25 s2 | V |
| F13 | Hardware curve upload 0x6F1F47FA writes **two** 256-entry u16 tables into the ISP at 0x9B610000 (A, pointer in 0x601F4EE0) and 0x9B612800 (B, pointer in 0x601F4EE4; B is fed from 0x601F6898, the per-ISO remapped stage-2 curve, 0x6F1FA67F), one 16-bit value per entry; three more small tables (128 / 64 / 64 entries) at 0x9B611000-0x9B611C00. No third curve and no per-channel layout found | disassembled this session (0x6F1F47FA-0x6F1F495D) | V code; A = stage 1: I |
| F14 | Parameter caches 0x601F665C / 0x601F6670 / 0x601F6684 are cleared by `call 0x6F1F74F7,[],4` (60 B of RAM, no hardware access); it is **not** a CPU-cache call. After a slot table write, the wheel, saturation, sharpness and noise tables are stale until that call or a change of c36 / c37 / c27 | `buffered-path.md`; #83 s2.3 | V |
| F15 | RAM 0x6F1A0000-0x6F34A000 is restored from flash at every reset through the uncached alias 0xAF (0x6F1915BC); segments A / B are copied to 0xAF34A000 / 0xAF50C000. 0x6F = cached view, 0xAF = the same RAM uncached (+0x40000000); 0x6F... / 0xA... buffers likewise (0x633E4A60 is the cached alias of 0xA33E4A60). The only CPU-cache driver (CHCTR, 0x6F298E65 invalidate) has no caller; no write-back / purge entry exists; whether the D-cache is write-through is **U**. Camera 2.3: tables written after boot to both aliases are used by the next shot | `issue-83` s2.3; `release-2.3`; NOTES 2026-12-05 | V / U |
| F16 | Cost: apply = 1,524,096 entries at 12 MP, about 100 instr, 8 multiplies, 4 uncached loads and 4 uncached stores per active entry (about 12 instr when both gains are 1024), about 130-150 M instr per shot; map build about 95 M instr when code, size or aspect changed. CPU clock **U** | `vignette.md` Q4, `E-P1 performance` | V counts, U time |
| F17 | Bursts: v25 blocks sequential for every look (12 P/A/S/M rules + 6 ART rules, op 0x1A23E0); rc2 hung TRI-X bursts and truncated every second RAW at 1,449,472 B (the buffered path) | NOTES 2026-12-05, `burst-block.md` | V |
| F18 | Nothing is free at the 0x6F1B2C00 spot: **0x6F1B2C00-0x6F1B2FFF is 0xFF in stock and v25, no 32-bit word in v25 block 0 points into it (either alias), no op of any `builds/*.json` (62 files) overlaps it**; no spec names it except #27 D12 as an RAM-hole fallback ("3 KB, not enough for N = 30") | scanned this session | V |

## 3. The contract

### 3.1 Slots and the route-A getter (rules G1-G7)

| Rule | Text |
|---|---|
| G1 | The **art code** is the only key. A pipeline function gets it from the structure the stage already holds (`ctx[28216]` in the still tail, c32 / lv[87] in LV), which the ctx builders filled through the route-A stub (F2). It never calls the stock getter 0x6F1C0401 for tags 0xC011 or 0x9481, and it adds no 15th call site |
| G2 | `slot = pipe_slot(code)`: `C2S[code - 69]` if code - 69 < 6, else `C2S[code - 78]` if code - 78 < 6, else "none" (0xFF). Slot "none" = P/A/S/M without a look, scenes, movie codes 75-77: the seam does nothing |
| G3 | With #27 the stub may refill the slot tables (lazy `APPLY`) before it answers. So: read the code, then the slot data, in that order, in the same pass; do not cache a slot index or a record pointer across shots or across a getter call |
| G4 | Settings that the user can change per slot (sharpness, saturation, noise) go through F3's stub, not through PX. The stock exposure reads stay on the stock getter |
| G5 | `PXBUSY` (byte 0xAF1B2CC4) is set while the seam runs stages. #27 `APPLY` and #26 reload must not rewrite slot tables or PX records while it is set (decision D6) |
| G6 | A look file never selects a stage that the build does not link: `flags & avail` (section 3.2). An unsupported stage is skipped and the stock result stays (PL-08 "unsupported stages return unavailable") |
| G7 | A new feature adds **no hook of its own** at the getter sites, at 0x6F56F9F0 or at VH. It adds a stage function, a stage id, a record layout and (if its data comes from a card) a `KNOWN[]` row of #119 |

### 3.2 Per-slot table layout

Existing tables, all V (v25 block 0 re-read this session). Slot order is the descriptor order (ART 1..6 = slot 0..5):

| s | ART (code still / LV) | Stage-2 curve +4 | curve2 +8 | Wheel +12 (12 x s16: 6 sat, 6 hue) | Matrix +16 (9 x s16 Q8) | WB +20 (2 x u16 Q8) | Settings +24 (`SETU`) | Vignette +28 (`{u16 enable, u16 t[64]}`, 192 B stride) | Name buf +32 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | ART 1 POP (70 / 79) | 0x6F2FE574 | 0 | 0x6F302D20 | 0x6F302AB6 | 0 | 0x6F1B3960 | 0x6F1B3A00 | 0xAF1B4210 |
| 1 | ART 2 SOFT (69 / 78) | 0x6F2FE374 | 0 | 0x6F302D08 | 0 | 0 | 0x6F1B3964 | 0x6F1B3AC0 | 0xAF1B4238 |
| 2 | ART 3 PALE (71 / 80) | 0x6F2FE774 | 0 | 0x6F302D38 | 0 | 0x6F302988 | 0x6F1B3968 | 0x6F1B3B80 | 0xAF1B4260 |
| 3 | ART 4 LIGHT (72 / 81) | 0x6F2FE974 | 0 | 0x6F302D50 | 0 | 0 | 0x6F1B396C | 0x6F1B3C40 | 0xAF1B4288 |
| 4 | ART 5 GRAINY (74 / 83) | 0x6F2FED74 | 0x6F2FF374 | 0 (no art wheel, c27 = 0) | 0 | 0 | 0x6F1B3970 | 0x6F1B3D00 | 0xAF1B42B0 |
| 5 | ART 6 PIN (73 / 82) | 0x6F2FEB74 | 0 | 0x6F302D68 | 0 | 0x6F30298C | 0x6F1B3974 | 0x6F1B3DC0 | 0xAF1B42D8 |

DESC is `0x6F1B4100 + 44 s`: +0 file name 0x6F1B3810 + 16 s ("ARTn    LUT"), +4 curve, +8 curve2, +12 wheel, +16 matrix, +20 WB, +24 settings row, +28 vignette record, +32 name buffer (uncached), +36 text-table entry (uncached), +40 stock text pointer. A zero pointer means "the slot has no such table" (the loader skips it; ART 5 has no wheel; in v25 ART 2-6 have no matrix and ART 1 / 2 / 4 / 5 have no WB; #25 stage A fills the holes with identity records). Neutral values: curve = a rising ramp from the look, wheel 12 x 0, matrix 256 0 0 0 256 0 0 0 256, WB 256 256, vignette enable 0 (**the image must hold 0 here; stock 0xFF reads as "on"**), settings 0x80 x 3.

**Grain: no per-slot table exists (V negative).** ART 5's grain is a build constant (F11). There is no halation, extended wheel, per-channel curve, Colour Chrome or 3D LUT table either.

**New: the PX table (the only new per-slot table), 6 rows x 32 B at 0x6F1B2C00 (I, design):**

| Offset | Size | Field | Neutral |
|---|---|---|---|
| +0 | u16 | `flags`: bit i = stage i enabled for this slot (stage ids in 3.4) | 0 |
| +2 | u16 | reserved | 0 |
| +4 + 4 i | u32 x 7 | record pointer of stage i (kernel-range RAM, 0 = none); the record's layout belongs to the stage's spec; the record body is neutral (identity) when no look sets it | 0 |

Header at 0x6F1B2CC0 (16 B): +0 u16 version (1), +2 u16 `avail` (bit i set by the build when stage i code is linked), +4 u8 `busy` (RAM, accessed through 0xAF1B2CC4), rest 0. Stage table `STAB` 0x6F1B2CD0 = 8 x u32 stage entries (0 = not linked). Index of the row = slot. Rows 0x6F1B2C00 + 32 s. The loader (#119 loader7 + #27 APPLY) fills a row only through a non-zero pointer, to both aliases, as it does for DESC (F5).

Routing rule (R0, proposed): **a slot whose look has any PX stage must take the buffered path.** Reuse the existing predicate: when a look sets `flags != 0` and has no vignette, the loader sets the slot record's `enable` = 1 and a flat table (64 x 1024). VH / SEL / VIG / the UI tests (VH's two UI callers) then all agree with no code change. Cost: a map build (stock cost, once per code or size change) and an apply over a flat table (about 12 instr per entry, F16). Alternative VH2 in D1.

### 3.3 Which stage runs where

"Direct" = ART 1 / 3 / 4 (and P/A/S/M looks mapped to them) without a vignette: one hardware develop + encode, the CPU never sees the image. "Buffered" = ART 2, ART 5 always, plus any slot with `enable` = 1.

| Stage | Where (V) | LV | Still direct | Still buffered | Notes / cache |
|---|---|---|---|---|---|
| Mode, slot, look name | F2, F4, ctx builders 0x6F21800F / 0x6F55305E | yes | yes | yes | getter cost: tens of instr |
| Stage-1 curve (ART 3 / 4; neutral in v25) | selector 0x6F1FA30F -> table A 0x9B610000 (F13) | yes | yes | yes | rebuilt per call; re-upload forced for buffer 0x601F6A98 |
| Stage-2 Y curve = the look's curve | 0x6F1FA4C6 -> table B 0x9B612800 | yes | yes | yes | rebuilt on every call: a table edit applies to the next frame |
| 6-axis wheel | 0x6F1FA141 / 0x6F1FA1A1 | yes | yes | yes | **cached**: call 0x6F1F74F7 after a write |
| Colour matrix (ART 1 only in v25; #25 -> 1, 2, 3, 4, 6) | 0x6F1F98C2, site 0x6F1F98F5 | yes | yes | yes | every job |
| WB tint (ART 3 / 6 in v25; #25 -> all six) | 0x6F2028BE, site 0x6F2028C3; 3 still callers 0x6F570DFF, 0x6F575320, 0x6F576BE1, 4 LV / metering callers 0x6F1FEE4F, 0x6F206839, 0x6F206BA2, 0x6F206E57 | yes (I) | yes | yes | every call |
| Sharpness, noise filter, saturation | F3 stub -> 0x6F1F9F67, 0x6F1FA201, 0x6F1FA690 | yes | yes | yes | cached; LV picks up at the next LV restart |
| Mono (ART 5) | job byte 153 / colour nibble 0x6F1F7ED6 | U | yes | yes | #25 L4 |
| Glow (ART 2) | LV art task 0x6F53484D (3 hardware jobs + blend); still 0x6F56F72A | yes | n/a | yes | weights F11 |
| Grain (ART 5) | LV 0x6F534C64; still 0x6F56FA08 | yes (ART 5 code 83) | n/a | yes | texture and weights F11 |
| Vignette | stock apply 0x6F1ED8FA at 0x6F56F9F0 | **no** (v22 reroute; #25 L10) | no | yes | map cached on key (F10) |
| **PIPE seam (new)** | 0x6F56F9F0 | **no** | no | yes | software stages: stock apply first, then stages 0..6 |
| Previews, thumbnail, rec-view, JPEG encode | 0x6F56F682, 0x6F56EBAF, 0x6F56EF53, 0x6F56F146 | no | hardware | **from the buffer, after the seam** | so every effect shows in the preview and the thumbnail |
| RAW (ORF) | job code 1 | no | full frame | full frame | never touched by any stage |

Rule L1: **no software (CPU) stage in LV.** LV shows the hardware-parameter stages and the stock art-task blends; a feature that needs LV feedback uses only those.

### 3.4 The seam, `pipe_img_t`, stage ABI, budget (rules S1-S9)

Seam = replace the stock apply call at **0x6F56F9F0** (block-0 0x3DE5D0, 7 B `dd 0a df c7 ff f0 48`) by `dd <rel32 PIPE> f0 10` (frame 16 B, I; the stub chooses its own frame class). Every route to the post-pass tail passes it: Pin Hole, slots with a vignette (VH), and Soft Focus / Grainy once #113's sites S / G are patched (F9). VIG-OFF skips the tail, so a slot with stages and no vignette must use R0 (3.2).

```c
typedef struct {                 /* the stock vignette struct (F8), unchanged */
    void              *map;      /* +0  vignette map (cached alias 0x633E4A60), do not touch */
    uint8_t           *img;      /* +4  0xA1C0D260, uncached, Y0 Cb Y1 Cr, 2 B/px */
    uint16_t           w, h;     /* +8, +10 buffer size */
    uint16_t           cw, ch;   /* +12, +14 aspect crop, centred: x0 = (w-cw)/2, y0 = (h-ch)/2 (I) */
    uint32_t           stride;   /* +16 = 2 w */
    volatile uint32_t *cancel;   /* +20 non-zero = stop and return 2 */
} pipe_img_t;
int stage(pipe_img_t *img, const void *rec);   /* C ABI (#84): d0 = img, d1 = rec, result d0 */
```

| Rule | Text |
|---|---|
| S1 | **PIPE** (about 110 B): if `busy` or no slot or `flags & avail == 0`, call the stock apply and return its result (bit-identical to v25). Else: stock apply first (vignette, map and header checks unchanged); if it returns non-zero, return that. Set `busy`; for i in 0..6 with `flags` bit i and `STAB[i] != 0`: `r = STAB[i](img, rec_i)`; stop at the first non-zero r; clear `busy`; return r (0 ok, 1 bad dims or record, 2 cancelled). A non-zero return skips the previews exactly as in stock |
| S2 | A stage works **only inside the crop rectangle** (the JPEG crops there at encode time, F6), never outside `[img, img + stride x h)`, and reads `w, h, cw, ch, stride` from the struct (the buffer size follows the JPEG size: a small JPEG is a small buffer, so cost scales with it) |
| S3 | Luma stages touch bytes 0 and 2 of each 32-bit word only; chroma stages bytes 1 and 3 (neutral 0x80, signed offset). A stage that needs both says so in its spec |
| S4 | **Scratch** comes from the stock heap: `0x6F2001A6(bytes, 0)` and `0x6F200224(ptr, 0)` (Grainy allocates w x h x 2 = 24,385,536 B this way while the main buffer and the texture are alive, F11; null check: U, stock does not test). Never use 0xA33E4A60 (map, glow and grain scratch): if a stage must, it calls 0x6F56F429 afterwards so the map key is dropped (F10). Small tables on the stack (frame 72 B for the stock apply; PIPE's own frame is its choice) |
| S5 | **One owner of the image buffer at a time:** the seam runs inside the still task between the develop and the previews; stages run serially; `busy` stops a second entry; the buffer is not read or written after the stage returns. Bursts stay blocked (F17); a stage never runs for two shots at once |
| S6 | **Cancel:** poll `*img->cancel` at least once per row (the stock apply does) and return 2; leave the buffer as is (a cancelled shot is discarded, as in stock) |
| S7 | **Budget:** each stage states instructions per pixel and passes over the crop. Reference: the stock vignette is about 130-150 M instr at 12 MP (F16). Proposed limit: one stage <= the vignette, the sum <= 3 x the vignette until M5 gives the CPU clock (D7). A stage with a neutral record is not called (flag clear) |
| S8 | **Order** (stage ids = execution order, proposal D3): 0 CANARY, 1 HALA (AP-03), 2 LUT3D (AP-07), 3 RGBC (AP-05), 4 WHEEL2 (AP-06), 5 CHROME (AP-04), 6 GRAIN (AP-01 / AP-02). Vignette (stock apply) runs before stage 0 |
| S9 | Neutral and unsupported must be silent: flags 0 or a missing stage code returns the stock path with no side effect; a bad record is rejected **by the loader** (validate whole file, then copy) so PIPE never sees a half record |

### 3.5 Cache and alias rules (rules A1-A8)

| Rule | Text | Label |
|---|---|---|
| A1 | Tables in kernel-range RAM (0x6F1A0000-0x6F34A000: slot data, PX, records) are written **through both aliases** (cached 0x6F and uncached 0xAF = +0x40000000), as the loader does (`copyd` / `copyb`); the camera accepted this (2.3). Verify a build by reading the file back through the uncached alias | V |
| A2 | State bytes that two tasks read (`busy`, FLAG, counters) are accessed through the uncached alias only | V (same as FLAG 0xAF1B3920) |
| A3 | Hardware-shared pixel buffers (0xA1C0D260, LV frames 0xAE637000 / 0xAEA2B800 / 0xAE242800, the plane 0xAEE20000, scratch from the heap) are accessed **uncached only**. A CPU pass costs uncached loads and stores (F16); do not copy a row into cached RAM and write it back: no purge exists (F15) | V / I |
| A4 | A cached view of a region that hardware later writes (as the vignette map 0x633E4A60 over 0xA33E4A60) can write stale lines back. The map is CPU-only and rebuilt on key change; a new stage must not add another such overlap | I |
| A5 | After any write to a slot table that a cached parameter reads (wheel, saturation, sharpness, noise, matrix), call `0x6F1F74F7` (clears the three parameter caches; leaf, 60 B; safe from the mov task) | V |
| A6 | No code is generated at run time and no code is loaded from the card (owner rule; no I-cache maintenance exists, F15). New code arrives in the image like stock code | V |
| A7 | Image bytes of every new table and record are **0** (neutral), never 0xFF (stock reads 0xFF as "on" / "huge") | V (vignette records) |
| A8 | Slot data, PX rows and records are only valid in the task that runs the pass (mov task for the loader, still task for the seam); do not keep pointers to a stage record after `busy` clears | I |

### 3.6 What AP-01..AP-09 plug into

| AP (issue) | Stage id / seam | Record (sketch, I) | Plugs into (V addresses) | LV | What is U |
|---|---|---|---|---|---|
| AP-01 (#98) grain amount | ART 5: edit the two weight immediates (still 0x6F56FAB1, LV 0x6F534D21) through a stub reading `PX[4]` (still site = 6 B `2c0001 f8931e`, the `mov 256,d0` and its first store, -> `jmp` stub that repeats the store); other slots: stage 6 GRAIN | `{u8 amount, u8 size, u16 flags}`, amount 0 = off = stock | F11; stage 6 with the stock heap and a generator, texture 0xA4B26260-style (YCC, chroma 0x80) | ART 5 only (weight 0x6F534D21, a 3 B `2d0001` site: AP-01 picks a longer site) | what the (256, 256, flag 16) blend does; whether LV and still use one amount scale |
| AP-02 (#99) grain size and intensity | same stage, size = texture scale | as AP-01 | the texture is a 2,359,296 B stock asset (service 10, F11); size by a resize job (0x6F533AD8 job 23 hardware resize, as LV uses) or by an own generator | ART 5 only | tiling of the texture in the blend; quantisation |
| AP-03 (#100) halation | stage 1 | `{u8 threshold, u8 radius, u8 strength, u8 r, g, b}` | highlight mask + blur + tinted add on the buffer. Soft Focus (0x6F56F72A: 2 resizes + blend 0x6F5666E1) is the hardware recipe for the blur; scratch from the heap (S4) | no | whether the hardware blend can threshold; heap size at that moment |
| AP-04 (#101) Colour Chrome | stage 5 | `{u8 strength, u8 knee, u8 axis mask}` | chroma bytes 1 and 3 of the crop, gain by chroma magnitude and luma; one pass over the crop, no scratch | no | cost; the E-P1 6-axis wheel cannot do magnitude-dependent gain (V: wheel is 6 x sat + 6 x hue) |
| AP-05 (#102) per-channel curves | stage 3, software | `{3 x 256 x u16}` (1,536 B) or 3 x 256 x u8 | hardware has two single-channel 256-entry curve tables only (F13): no known R / G / B table. Software = YCC -> RGB -> curve -> YCC per pixel | no | whether stage 1 (table A) is per-channel; cost per pixel |
| AP-06 (#103) extended wheel | stage 4, software | `{12 x (sat, hue, light) s8}` | the hardware wheel is 12 x s16 at 0x6F302D08 + 0x18 k (V); lightness and 12 sectors need a CPU pass on the buffer | no | any extra hardware wheel fields |
| AP-07 (#104) 3D LUT | stage 2, software | 9 x 9 x 9 x 3 u8 = 2,187 B per slot (fits #119 `maxFile` 4,096 with the 1,024 B legacy block, I) | the buffered image only; trilinear / tetrahedral per pixel over the crop; at 12 MP the cost is several times the vignette | no | CPU clock (M5); whether a smaller JPEG size is the only feasible case |
| AP-08 (#105) RAW redevelopment | **no new stage**: the look arrives through the route-A getter | none | playback RAW DATA EDIT likely develops through the same buffered post-pass (I: job wrapper 0x6F554FD5, types 22 / 23; not traced, `buffered-path.md` Open). The seam and PX apply unchanged | n/a | does the edit path call dispatcher 0x6F56EB62 via 0x6F5752CD (one caller 0x6F575334)? which settings does it read? |
| AP-09 (#106) several looks per RAW | none | none | AP-08 in a loop: per look `APPLY` (#27), `0x6F1F74F7` (A5), one develop, one JPEG, `busy` serialises; the buffer is reused; `cancel` stops between files | n/a | whether the edit path can be re-entered without a mode change |

Hooks AP-01..AP-07 must not write: 0x6F56F9F0, the 14 + 11 getter sites, VH callers, the map key. They add a function to `STAB`, a bit to `avail` and a record layout. The data comes from #119 sections (`KNOWN[]` row `{type, max version, handler}`; types are U until #119 D0).

## 4. Implementation: build `e-p1-v26-pipe`

New spec `builds/e-p1-v26-pipe.json` (never edit another), written by `research_notes/E-P1 image pipeline/build_pipe.py` (pattern of `build_sa.py`, #25 `build_artslots.py`). Base: `builds/e-p1-v25.json`. A variant `e-p1-v26-pipec` differs by one image byte (PX row 5 `flags` = 1, canary on for ART 6).

### 4.1 Patch sites

| # | Address | Block-0 offset | Stock -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F56F9F0 | 0x3DE5D0 | `dd0adfc7fff048` (V re-read, same in v25) -> `dd` + rel32(PIPE - 0x6F56F9F0) + `f010` | 7 B (4 B + 1 B change) |
| 2 | 0x6F1B2C00 PX | 0x217E0 | 0xFF (V) -> 192 x `00` | 192 B |
| 3 | 0x6F1B2CC0 header | 0x218A0 | 0xFF -> version `0100` (u16 1), `avail` `0100` (bit 0 = canary), 12 x `00` | 16 B |
| 4 | 0x6F1B2CD0 STAB | 0x218B0 | 0xFF -> u32 [CANARY entry] + 7 x 0 | 32 B |
| 5 | 0x6F1B2D00 PIPE | 0x217E0 + 0x100 = 0x218E0 | 0xFF -> asm (S1) | <= 256 B (about 110 B) |
| 6 | 0x6F1B2E00 stage code | 0x219E0 | 0xFF -> `canary` (about 120 B) | <= 512 B (0x6F1B2E00-0x6F1B2FFF) |
| 7 | version digit | 0x205E0 | v25 `mov 0x35,d0` -> next digit (owner, D10) | 1 B |

`expect` of ops 2-6 = 0xFF x length (checked against stock and v25: all 0xFF). The builder asserts: ranges 0xFF in the base and in every base op; no overlap with any other op or any README range; rel32 of op 1 recomputed from the final PIPE address; PIPE and canary disassemble to the listing; `0x6F1B2FFF` is the last byte (0x6F1B3000 is the loader). **Written here, not built: bytes of PIPE and canary come from `mn10300-elf-as` and a disassembly check, like #25's stubs.**

### 4.2 PIPE listing (I; assemble and check)

```
PIPE:   ; call PIPE,[d2,d3,a2,a3],16 from 0x6F56F9F0; a0 = struct, a2 = ctx (V: set at 0x6F56F962)
  mov  a0,a3
  call 0x6F1ED8FA,[d2,d3,a2,a3],72        ; stock apply first (vignette)
  exthu d0 ; cmp 0,d0 ; bne OUT
  movbu (0xAF1B2CC4),d1 ; cmp 0,d1 ; bne OUT       ; busy
  movhu (28216,a2),d0                              ; art code (V: dispatcher reads this field)
  d0 - 69 < 6 ? : d0 - 78 < 6 ? : OUT              ; C2S[...] -> slot, 0xFF -> OUT
  slot x 32 + 0x6F1B2C00 -> a2 ; movhu (a2),d2 ; movhu (0x6F1B2CC2),d1 ; and d1,d2 ; beq OUT   ; flags & avail
  mov 1,d1 ; movbu d1,(0xAF1B2CC4)
  d3 = 0 ; loop i = 0..6: bit i ? STAB[i] ? call (d0 = a3, d1 = (4+4i,a2)) ; r != 0 -> break
  clr d1 ; movbu d1,(0xAF1B2CC4)
OUT:  ret [d2,d3,a2,a3],16                          ; d0 = 0 / 1 / 2
```
The stage call is the C ABI (d0, d1; d2 / d3 / a2 / a3 survive). Check at implementation: a2 = ctx at the site (disassemble 0x6F56F962-0x6F56F9F0 on the build, V in stock), and the frame class `[d2,d3,a2,a3],16` returns correctly (as VIG's 48).

### 4.3 Canary and timing probe (AT1)

`canary(img, rec)`, stage id 0, `rec` = 4 bytes `{u8 mode, u8 amount, u16 0}` stored at PX row's pointer 0 (image bytes for the test slot):

| mode | Effect | Purpose |
|---|---|---|
| 1 | add `amount` (default 40) to luma bytes 0 and 2 (saturate 255) of a 64 x 64 block at the top-left of the crop | bounded visible effect; checks crop geometry, uncached addressing, cancel poll, preview and thumbnail follow |
| 2 | full-crop pass, reads and writes each luma byte back unchanged | skeleton cost: loads and stores only (about 12 instr per word pair) |
| 3 | full-crop pass with one multiply and shift per luma byte, result written back (identity gain 1024) | cost of a vignette-like stage (about 100 instr per entry, F16) |

Modes 2 and 3 are the **CPU clock probe (M5)** for every AP estimate: time the busy bar (phone, 240 fps) of a canary-off and canary-on shot of the same size and aspect. Remove them in the release build (D11).

## 5. Dependencies and merge order

| With | Effect |
|---|---|
| #119 loader7 | PX rows are filled by the loader from PLX1 sections (KNOWN[] rows per AP); `maxFile` 4,096 B bounds a record set (about 3 KB of payload). #90 itself needs no loader change (image bytes set the canary) |
| #27 | APPLY must also copy PX rows and records of the picked look, and test `busy` (G5, D6). Its look store stride 736 B holds the 722 B LUT1 only; extension records need their own store (D5) |
| #25 stage A | the matrix and WB identity records and the eight DESC fields are independent of PX. Stage B (#113) patches S and G: needed for stages on ART 2 / ART 5 stills. #90 does not write S and G |
| #65 | the crop (cw, ch) per aspect (codes 2-9) is computed in the tail before the seam; a stage uses the struct, never the aspect code. Aspect 21:9 / XPAN crops are cheaper |
| #88 | one SD contract; a stage never touches the card. SD_BUF is not a scratch for stages |
| #84 | stage code in C goes into the shared `.text` (assert 0x1E00 is full) or `core_cold`: each AP spec asks #84 for its bytes; #90's own code is asm in 0x6F1B2D00-0x6F1B2FFF |
| ST-07 (burst block) | every software stage inherits the v25 block (F17) |
| #86 / #87 | no relation (LV overlay and keys); LV stages do not exist |

## 6. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | Route a slot with stages to the buffered path by R0 (loader sets `enable` and a flat table; no code) or a `VH2` wrapper (5 VH `dd` sites + TA retargeted) | owner; R0 proposed. Camera C4 shows the cost of a flat vignette |
| D2 | Range 0x6F1B2C00-0x6F1B2FFF (1,024 B) for PX, header, STAB, PIPE and the canary. Clash: #27 D12 lists it as a possible RAM-hole fallback (3 KB, not enough for N = 30) | coordinator; confirm #27 uses 0x6F4BF000 (D12 there) |
| D3 | Stage order (S8) and whether the stock apply runs first (proposed: lens vignette, then film effects) | owner / AP-03 spec |
| D4 | Record-body RAM for AP-05 (1.5 KB x 6), AP-07 (2.2 KB x 6) and others: about 25 KB. Candidate 0x6F5CC830-0x6F625200 (#83: 0xFF, no reference, **RAM-backed U**); #27's R1 / R2 / R2b are full | measure: T0-style probe (write, power cycle, read) in a later build |
| D5 | Extension store of #27 looks (a look = LUT1 722 B + PLX1 sections up to 4,096 B; 30 looks x 4,096 B = 120 KB) | #27 + #119 D3 |
| D6 | `busy` rule for `APPLY` / reload: wait with a bound, or defer the look change to the next getter call | #27 camera step C6 |
| D7 | Processing budget (S7): the CPU clock is U; limit "sum <= 3 x vignette" is a guess | M5 (canary modes 2 / 3) |
| D8 | ART 2 and ART 5 stills: in scope only after #113's S / G patches | owner |
| D9 | LV: no software stage (L1); any LV approximation uses hardware parameters | accepted unless the owner asks |
| D10 | Version digit | owner |
| D11 | Keep canary modes 2 / 3 in the release (no) or only in `pipec` (proposed) | owner |
| D12 | Heap allocation failure: stock does not test; the stage must (return 1) | implementer |
| D13 | Stage code in C (#84) or asm | per AP spec |
| D14 | ART 5 is monochrome by job byte: colour stages (AP-04, 05, 06, 07) are meaningless there unless #25 L4 lands | owner |

## 7. Tests before the camera

1. Builder `build_pipe.py` + pytest `test_build_pipe.py`: op list = v25 + 6 new ops + 1 site op (+ digit op); every `expect` asserted; ranges 0xFF in stock and every base op; no overlap with any `builds/*.json` op and any README range; rel32 recomputed; `python3 -I tools/make.py builds/e-p1-v26-pipe.json` differs from v25 only at the listed ranges; refusal on another base; CLI test.
2. **Simulator** (`mn10300-elf-run`, rig of `E-P1 screen aids/test/` and #119): fake `0x6F1ED8FA` (recorder returning 0 / 1 / 2), a buffer with a canary pattern, a stage table with a recording stub. Cases: code 69..74 and 78..83 pick the slot of C2S, all other codes (0..255) skip; flags 0 skips; flags bit i calls `STAB[i]` with `d1 = rec_i`, in order 0..6; `avail` masks a missing stage; non-zero stage result stops the loop and is returned; stock apply result 1 and 2 are returned without stages; `busy` set on entry blocks, cleared on exit and on a stage failure; d2 / d3 / a2 / a3 / sp preserved; **canary**: mode 1 changes exactly the 64 x 64 block's luma bytes and no other byte of the buffer (compare the whole 4032 x 3024 buffer), at crop offsets for 4:3, 3:2, 16:9, 6:6, 5:4, 21:9, XPAN; chroma bytes unchanged; saturates at 255; cancel word set mid-pass returns 2 within one row; modes 2 and 3 leave the buffer unchanged.
3. **Mutation**: throwaway text mutator over `pipe.s` and `canary.s` (flip each branch, change each constant including 69, 78, 6, 7, 32, 64, 0xFF, drop each test) against the simulator tests; `mutmut` over `build_pipe.py` as in `tools/pyproject.toml` (expect >= 95 %). Report the score and every survivor, each as a missing test or an equivalent mutant (say why).
4. **CRAP**, threshold 30: PIPE complexity about 8, canary about 5, builder functions <= 5; derived from the simulator coverage map (no maintained CRAP tool for asm).
5. `python3 -I tools/release_check.py` for the new build. Read the file back through the uncached alias before flashing.

## 8. Camera test checklist (owner; Picture Mode to a stock entry, aspect 4:3, shooting mode P before every flash; flash with OK held; one build at a time)

Set up: English, RAW+JPEG, tripod, fixed light, a grey card. Card A: no `LOOKS/`. Card B: `ART6.LUT` with the stock Pin Hole vignette table (`docs/look-files.md`, entry 24 about 47) and `ART1.LUT` with a vignette (colour check, `docs/camera-checklist.md` row 4). Card C: `ART6.LUT` with a flat vignette table (64 x 1024).

| # | Do | Pass if |
|---|---|---|
| C0 | Flash `e-p1-v26-pipe`; MENU > FIRMWARE | BODY shows the new digit; camera starts |
| C1 | Card A: shoot ART 1, 3, 4, 6, P, and ART 2, ART 5 | all as v25 (photo_check 0 errors); busy time as v25 (same stopwatch method) |
| C2 | Card B: ART 6 and ART 1 stills, 4:3, JPEG L and 640, RAW+JPEG | looks and busy time as v25 (stock vignette, ART 1 in colour); the seam runs with flags 0 |
| C3 | Flash `e-p1-v26-pipec` (canary on ART 6). Card C: ART 6 still | a bright 64 x 64 patch at the top-left **of the crop** in the JPEG, rec-view and the playback thumbnail; nothing else changed (compare against a canary-off shot: mean difference outside the patch within sensor noise) |
| C4 | Same at 3:2, 16:9, 6:6, 5:4, 21:9, XPAN and at JPEG L, M, S, 640 | the patch sits at the crop corner each time, same pixel size; no band, no stripe; busy time same as C2 |
| C5 | The RAW of C3 and C4 | decodes (photo_check); the patch region is not brighter than the same region of a canary-off RAW (the RAW never passes the seam) |
| C6 | 20 single shots alternating ART 6 and ART 1 with the vignette; sequential drive | no hang, no stale vignette, no truncated file; sequential stays greyed with a look (ST-07) |
| C7 | Canary mode 2 and mode 3 builds (`pipec` variants): ART 6 flat vignette at L, M, S | busy time recorded: off / mode 2 / mode 3; the CPU-cost scale for the AP specs |
| C8 | Power off with the canary slot selected, power on; card out at start; bad `ART6.LUT` | normal start; built-in look; no hang |
| C9 | Flash v25 back with OK held | updater works; v25 behaves as before |
| C10 | `docs/camera-checklist.md` rows 1-13 on `pipe` | all pass |

## 9. Regression list

Rows 1-13 of `docs/camera-checklist.md`; Pin Hole stock look; vignette slots (ART 1, 3, 4, 6) and ART 2 / ART 5 unchanged; map cache across aspect changes; the getter stubs (F2, F3) and VH untouched; film name (FL-08); peaking and zebra; Fn menu; aspects (#65: 5:4, 21:9, XPAN); bursts blocked; `tools/photo_check.py` 0 errors on every new file; stock restoration.

## 10. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| a2 is not ctx at the seam, or the frame class differs | wrong slot or a crash at the first buffered shot | I; V in stock for the tail (0x6F56F962-0x6F56F9F0); simulator + disassembly check |
| A stage runs while a look is applied (#27 lazy APPLY) | one frame with a mixed record | I; `busy`, D6, #27 C6 |
| CPU cost of a software stage (busy bar, battery) | slow save, UI wait | U; M5, budget S7 |
| Heap scratch fails or the pool is smaller than assumed | stage returns 1, stock result | D12; stock Grainy uses 24 MB at the same time (V) |
| A stage scribbles on 0xA33E4A60 | wrong vignette on the next shot | S4 rule; test C6 |
| ART 2 / ART 5 never reach the seam (F9) | stages silent there | by design until #113 |
| 0x6F1B2C00-0x6F1B2FFF used by another spec | corrupted data | V today (F18), D2 |
| RAW or ORF changed | corrupt RAW | design: the seam is after the JPEG develop; C5 |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`; the seam is pipeline code, not the updater path (0x6F1BB018, V). Set Picture Mode to a stock entry before flashing other firmware.

## 11. Effort

M. PIPE and canary are about 230 B of asm; the builder and simulator rig are copies of #25 / #119; the work is the verification, plus the C7 timing probe that the AP issues need.

## 12. For `docs/specs/README.md` (the coordinator adds these; this spec writes no other file)

Clash index:
- **Pipeline seam 0x6F56F9F0 (block-0 0x3DE5D0, 7 B `dd 0adfc7fff048`, the stock vignette apply call):** only #90 writes it (`call PIPE`). #25 stage B / #113 (sites S 0x6F56F89A, G 0x6F56FB15), #65 (crop chains) and AP-01..AP-07 feed it and never hook it. AP-01..AP-07 add a stage function, a bit in the `avail` mask and a record layout (`issue-90-image-pipeline-api.md` 3.4, 3.6).
- **PX per-slot table 0x6F1B2C00 (6 x 32 B), header 0x6F1B2CC0, STAB 0x6F1B2CD0, `busy` 0xAF1B2CC4:** the one place for per-slot data of new stages. Image bytes 0. #119 loader7 / #27 APPLY fill rows through non-zero pointers to both aliases; #27 APPLY and #26 must test `busy`.
- **Buffered-path routing:** the slot record enable word (0x6F1B3A00 + 192 s) is the only routing flag; a look with a PX stage and no vignette sets it with a flat table (R0). VH 0x6F1B3EC0 and its five `dd` callers (0x6F3D2650, 0x6F3DFB16, 0x6F57212E, 0x6F5725BD, 0x6F576647) stay as in v25.
- **Scratch rule:** no stage uses 0xA33E4A60 (vignette map, glow and grain scratch) without calling 0x6F56F429 afterwards; scratch comes from the stock heap 0x6F2001A6 / 0x6F200224.
- **#27 D12 fallback 0x6F1B2C00-0x6F1B2FFF is taken by #90.** #27 keeps its data at 0x6F4BF000 (D12 there).
- **LV has no software stage** (#25 L10, #90 L1): no spec adds a CPU pass to LV.

Claimed free space (add to the table):

| Range | Spec |
|---|---|
| 0x6F1B2C00-0x6F1B2FFF (1,024 B: PX 0x6F1B2C00-0x6F1B2CBF, header 0x6F1B2CC0-CF, STAB 0x6F1B2CD0-EF, PIPE 0x6F1B2D00-FF about 110 B used, canary 0x6F1B2E00-0x6F1B2FFF about 120 B used; RAM `busy` 0xAF1B2CC4; hook 0x6F56F9F0, 7 B) | #90 shared image pipeline contract (`e-p1-v26-pipe`, `e-p1-v26-pipec`) |
