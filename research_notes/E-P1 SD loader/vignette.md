# E-P1 per-slot Pin Hole vignette for stills, from the look file (2026-12-05)

Static study of the E-P1 firmware 1.4 (`OLY_E_068_1402_0000_0000.BIN`, block 0 at 0x6F191420). Read-only: nothing
built, flashed or committed. Labels: **V** verified from bytes or disassembly, **I** inferred, **U** unknown.
Block-0 offset = address − 0x6F191420. The stub and site bytes below were assembled and checked by disassembly on a
scratch copy of block 0 (scratchpad `vig/asm/`: `vig.s`, `fix.py`, `sites.py`, `l3.s`), not in the repo.

## Short answer

- **Feasible (I), with a 210-byte stub, 10 small site patches, 1,216 bytes of data and about 140 bytes more in
  the SD loader.** Every patched site was checked against the stock bytes and the loader3/pasm-a2/v22 builds. No
  build edits these sites, except the v21 "gentle" table at 0x6F2F7B60, and that table is no longer read once the
  getter is patched (V).
- **The vignette is not on a path that every filter takes (V).** Soft Focus, Pin Hole and Grainy Film (codes
  69/73/74, and 78/82/83) are **"buffered"**: a post-pass develops the RAW into a YCbCr 4:2:2 buffer at
  0xA1C0D260, works on it, and the JPEG is then encoded from that buffer. Pop Art, Pale&Light and Light Tone are
  developed and encoded in one hardware pass, and no full image is ever exposed to the CPU. So to vignette those three, the
  still has to be sent down the buffered path. Pin Hole's own post-pass does just that (develop to buffer →
  vignette → previews), and nothing in it depends on the code being 73 (V). Four `{69,73,74,78,82,83}` tests in
  the still pipeline must agree: dispatcher, main JPEG, second encode and rec view. Two more such tests are in the UI.
- **Design:** one predicate `VH(code)` replaces those six-compare chains. It returns 1 for Soft Focus and Grainy
  (stock) and for any art code whose slot has the vignette on. So Pin Hole with the vignette **off** goes down
  Pop Art's direct path (no vignette, no buffer pass, faster). Any slot with it **on** goes down Pin Hole's path.
  The table getter 0x6F1ED575 is changed to read a RAM pointer that the stub sets to the slot's table. Soft Focus
  and Grainy get the same vignette tail just before their preview step.
- **Cost (I):** at 12 MP the CPU pass is ~1.5 M map entries × ~100 instructions, plus 6.1 M uncached 32-bit loads
  and 6.1 M stores (≈150 M instructions). A map rebuild (~95 M instructions) is needed on the first shot after
  any change of filter, size or aspect, and on **every** Soft Focus/Grainy shot. The CPU clock is unknown, so
  the time in ms is unknown. It is probably most of the extra time a Pin Hole shot takes over a Pop Art shot.
- **Live view (V):** v22 sends Pin Hole's LV entries 73 and 82 to Pop Art's handler. So the LV vignette pass never
  runs, for any slot. Adding it to other slots would cost ~5 fps (Pin Hole's stock LV), so it is not reasonable.

## Q1. The still Pin Hole path

### Where the code is tested (V)

The still stage 0x6F574EF7 calls 0x6F5752CD for every art still (0x6F56F3E6: 69–74, 78–83). That function works out
the WB gains (0x6F2027DA, 0x6F2028BE). Then it calls the **art post-pass dispatcher 0x6F56EB62** (one caller,
0x6F575334). Afterwards 0x6F56F408 stores a cache key: 0x602682F0 = code (ctx[28216]), 0x602682F2 = size
(ctx[28220]) and 0x602682F4 = aspect (ctx[28274]).

```
6f56eb6b  movhu (a2),d1 ; and 256 ; bne done     ; ctx[28192] bit 8: post-pass already done
6f56eb74  movhu (28216,a1),d1                   ; code
6f56eb78  69/78 -> call 0x6F56F72A  (Soft Focus)
6f56eb80  73/82 -> call 0x6F56F8A3  (Pin Hole)
6f56eb88  74/83 -> call 0x6F56FA08  (Grainy Film)
6f56eba5  set bit 8, return d0
```

The JPEG side makes the same choice at three places (V): **0x6F57212E** (main JPEG: 0x6F56EBAF encodes from
0xA1C0D260, else 0x6F572495), **0x6F5725BD** (a second encode when obj[108] ≠ 0: 0x6F56EF53 vs 0x6F574BDE) and
**0x6F576647** (the rec-view image: 0x6F56F146, made from the 640×480 preview, vs 0x6F57668D). All of them test the
set {69,73,74,78,82,83}.

### Pin Hole post-pass 0x6F56F8A3 (V)

Entered by `call …,[d2,d3,a2,a3],48` with a0 = the stage object (obj). ctx = (76,obj).

1. Sets up the vignette struct on its own stack. The struct starts at sp+8 (d3 = sp+8). (8,sp) = map 0x633E4A60.
   (28,sp) = (4,obj), the cancel-flag pointer.
2. **The map cache test** (0x6F56F8C2). The map is rebuilt (0x6F1ED57E clears its header) unless the *previous*
   still was Pin Hole (key code 73/82) with the same size and aspect.
3. 0x6F56F446 builds the hardware develop job 0x602682F8. Its output is 0xA1C0D260 (0x60268308). The size is
   4032×3024 for 69/74/78/83, else the record size. The grain flag (0x60268391) is set for 74/83 only. Then
   0x6F5748BE runs if obj[114] > 2304, and 0x6F1ECD84(0x602682F8) runs the develop.
4. 0x6F56F92F–0x6F56F9D5 fill the struct: w = 0x6F57533D(1, ctx[28220]) and h = 0x6F575351(1, ctx[28220]) (the
   record size). cw/ch is the aspect crop of ctx[28274]: 2 → ch = 2cw/3, 3 → 9cw/16, 8 → 5cw/7, 4 → cw = ch,
   5 → 5ch/4, 6 → 7ch/6, 7 → 6ch/5, 9 → 3ch/4. Stride = 2w.
5. **0x6F56F9D9: `call 0x6F1ED58F`, which builds the map.** It returns 0 at once if the header (w,h,cw,ch) matches.
   It returns 1 for bad dims (w,h ≤ 4032×3024, cw ≤ w, ch ≤ h, none 0) and 2 if cancelled. The table comes from the
   getter 0x6F1ED575, i.e. **the stock 0x6F2F7B60 itself, not a copy**. The getter's only caller is the builder,
   and the builder is shared with LV (0x6F534C02).
6. (12,sp) = image 0xA1C0D260. **0x6F56F9F0: `call 0x6F1ED8FA`, which applies it.** The apply returns 1 if the map
   header does not match the dims, 2 if cancelled.
7. 0x6F56F9FD: 0x6F56F682 makes the 640×480 preview at 0xA334EA60 and the 160×120 thumbnail at 0xADADAE00 from
   the buffer. Then `ret [d2,d3,a2,a3],48`.

### The struct and the data (V)

| Struct | Field |
|---|---|
| +0 | map pointer 0x633E4A60 (cached alias of 0xA33E4A60). Header u16 w, h, cw, ch, then (w/4)·(h/2) u16 Q10 gains |
| +4 | image 0xA1C0D260 (uncached alias, I: the UNC = 0x40000000 convention of the loader) |
| +8, +10 | u16 w, h of the buffer |
| +12, +14 | u16 cw, ch: the crop that sets the radius |
| +16 | u32 stride in bytes (2w) |
| +20 | cancel-flag pointer |

- **Image format:** YCbCr 4:2:2 interleaved, 2 B/px. The apply scales bytes 0 and 2 of each 32-bit word
  (`×g >> 10`) and keeps bytes 1 and 3 (`and 0xFF00FF00`). So it darkens luma only (I: bytes 0/2 = Y, otherwise
  the corners would tint, not darken). One map entry covers one word (2 px) in each of the 4 quadrants (mirror
  symmetry). Byte 2 uses the mean of this entry and the next one.
- **Map index:** `idx = r² · 0x60E60000 / ((cw² + ch²)/4) >> 26`, i.e. **idx ≈ 24.2 · (r/R)²** where R is the
  half-diagonal of the crop. **Entry 24 is the crop corner at every aspect.** Pixels outside the crop reach up to
  ~43 (3:4) and are cropped away later (I). The builder reads table[idx] and table[idx+1] and interpolates
  linearly. If table[idx+1] ≥ 1024 the entry is 1024. A ±7 xorshift dither (0x6F1ED554) is added, then the value is
  clamped to 0..1024. **Gains above 1024 are impossible (V).**
- **Stock table** 0x6F2F7B60: 1024 1024 1024 1023 1012 994 967 931 888 840 786 729 668 605 540 474 409 347 288 233
  184 140 102 71 47 31 20 15 12 11 10 9 8 8 7 7 6 6 5 5 5 4 4 4 3 3 3 3 2 2 2 2 2 2 1 1 1 1 1 1 1 1 1 1 (V). The
  corner is 47/1024. The loader3/v21/v22/pasm-a2 builds replace it with a gentler table (34 % depth).
- **Map buffer and lifetime:** 0x633E4A60 is the cached alias of **0xA33E4A60, which Soft Focus and Grainy use as
  scratch** (the blurred image and the grain texture, rewritten on every such shot: V, 0x6F56F81F/0x6F56F84E,
  0x6F56FB83). That is why the cache key includes the code. The key is written after every still (0x6F574F67) and
  cleared by 0x6F56F429 (callers 0x6F52FC51 and 0x6F54CAC2, probably at mode changes: I). The map is
  (w/4)·(h/2)·2 + 8 = 3,048,200 B at 4032×3024.

## Q2. Which stage, and where to add it for each filter

| Filter (code) | Still path | Image the CPU can reach | Safe point for the vignette |
|---|---|---|---|
| Pin Hole (73/82) | post-pass 0x6F56F8A3 | 0xA1C0D260, record size | stock: 0x6F56F9D9 / 0x6F56F9F0 |
| Soft Focus (69/78) | post-pass 0x6F56F72A: develop 4032×3024 → 2 resizes → blend 150/106 into 0xA1C0D260 (0x6F56F88C) | 0xA1C0D260, **always 4032×3024** | after the blend, i.e. at the preview call 0x6F56F89A |
| Grainy Film (74/83) | 0x6F56FA08: grain texture (0x6F56FB20, 0x6F56FB83) → develop → blend → resize into 0xA1C0D260 (0x6F56FAFE) → free temp (0x6F56FB07) | 0xA1C0D260, **always 4032×3024** | at the preview call 0x6F56FB15 |
| Pop Art, Pale&Light, Light Tone (70–72/79–81) | no post-pass; the direct hardware develop+encode 0x6F572495 / 0x6F574BDE / 0x6F57668D | none (I) | none on this path: they must be routed to Pin Hole's post-pass |

The preview call is the right point for Soft Focus and Grainy because the preview, thumbnail and rec view are made
from the buffer after it, so they show the vignette too (V for the order).

Routing a light filter through 0x6F56F8A3 needs nothing filter-specific (V): 0x6F56F446 uses the record size and no
grain for codes other than 69/74/78/83. The develop parameters come from the same 0x6F215392/0x6F200057 the direct
path uses (0x6F57218E). 0x6F56EBAF, 0x6F56EF53, 0x6F56F682 and 0x6F56F146 only special-case 69/74 (4032×3024).
That the developed image is the same in both paths is **I**.

## Q3. Hook design

### Data (all in free space, 0xFF in stock, no references: V by an immediate scan; not used by the loader3 or pasm-a2 ops: V)

| Address (offset) | Size | Content |
|---|---|---|
| 0x6F1B3A00 (0x225E0) | 6 × 192 | slot records, ART1..ART6 at +0, +0xC0, +0x180, +0x240, +0x300, +0x3C0. Record: u16 enable, u16 table[64]. **The image must hold 0 here** (stock 0xFF would read as "on") |
| 0x6F1B3E80 (0x22A60) | 4 | VPTR, initial `60 7B 2F 6F` (0x6F2F7B60) |
| 0x6F1B3E84 (0x22A64) | 60 | RECTAB[code − 69], codes 69..83 → record: `c03a1b6f 003a1b6f 803b1b6f 403c1b6f c03d1b6f 003d1b6f 00000000 00000000 00000000 c03a1b6f 003a1b6f 803b1b6f 403c1b6f c03d1b6f 003d1b6f` (69→ART2, 70→ART1, 71→ART3, 72→ART4, 73→ART6, 74→ART5; 75–77 none; 78–83 = 69–74) |
| 0x6F1B3EC0 (0x22AA0) | 210 | stub below, to 0x6F1B3F92 |

### Stub (0x6F1B3EC0; external jumps/calls fixed up as rel32; disassembly checked)

```
VH  (0x6F1B3EC0)  call VH,[a2],4. d0 = code -> d0 = 1 if the still takes the buffered path. Only d0 changes.
      cmp 69/74/78/83,d0 ; beq Y            ; Soft Focus, Grainy: always (stock)
SEL (0x6F1B3ED0)  call SEL,[a2],4. d0 = code -> d0 = slot enable. If on, VPTR = slot table.
      add -69,d0 ; cmp 15,d0 ; bcc N ; asl2 d0 ; mov RECTAB,a2 ; mov (d0,a2),a2 ; cmp 0,a2 ; beq N
      movhu (a2),d0 ; cmp 0,d0 ; beq N ; add 2,a2 ; mov a2,(VPTR)
  Y:  mov 1,d0 ; ret [a2],4
  N:  clr d0 ; ret [a2],4
TA  (0x6F1B3EFA)  from the dispatcher (d1 = code, a0 = obj, d2 = 256, a2 = flag ptr, d0 = 0)
      mov d1,d0 ; call VH,[a2],4 ; cmp 0,d0 ; beq 1f ; jmp 0x6F56EB99 (Pin Hole post-pass)
  1:  jmp 0x6F56EBA5 (no post-pass, d0 = 0)
P   (0x6F1B3F0E)  from 0x6F56F8C2 (d0 = last code, d2 = ctx): the key test with "same code" instead of "was 73/82"
      mov d2,a0 ; movhu (28216,a0),d1 ; cmp d1,d0 ; beq 1f
      mov d1,d0 ; call SEL,[a2],4 ; jmp 0x6F56F8E6      ; invalidate
  1:  mov d1,d0 ; call SEL,[a2],4 ; jmp 0x6F56F8CA      ; stock size/aspect test
VIG (0x6F1B3F2D)  call VIG,[d2,d3,a2,a3],48 with a0 = obj. Builds Pin Hole's frame, then reuses its tail.
      mov a0,(4,sp) ; mov (76,a0),d2 ; mov (4,a0),a1 ; mov a1,(28,sp) ; mov 0x633E4A60,a1 ; mov a1,(8,sp)
      mov sp,a1 ; mov a1,d3 ; add 8,d3
      mov d2,a0 ; movhu (28216,a0),d0 ; call SEL,[a2],4 ; cmp 0,d0 ; beq OFF
      mov d3,a0 ; call 0x6F1ED57E,[],0                  ; always rebuild: the map area was their scratch
      w = cw = 4032 -> (16,sp),(20,sp) ; h = ch = 3024 -> (18,sp),(22,sp)
      mov sp,a2 ; add 16,a2 ; mov sp,a1 ; add 20,a1 ; jmp 0x6F56F95A   ; aspect crop, build, apply, previews, ret
OFF:  jmp 0x6F56F9FD                                     ; previews, ret [d2,d3,a2,a3],48
TS  (0x6F1B3F7E)  call VIG,[d2,d3,a2,a3],48 ; jmp 0x6F56F89F    ; Soft Focus
TG  (0x6F1B3F88)  call VIG,[d2,d3,a2,a3],48 ; jmp 0x6F56FB1A    ; Grainy
```

Bytes: `a045c82fa04ac82ba04ec827a053c82328bba00fc62254fcde843e1b6ff3a2ba00c815f062a000c80f2202fc88803e1b6f8001df200400df200484cdc5ff2004a000c807dc95ac3b00dc9cac3b00f1e8fa64386ea4c80d84cdb8ff2004dcc9b93b0084cdadff2004dca2b93b004304f8084cf82404471cfcdd604a3e6347083df1d72b08f1e8fa60386ecd86ff2004a000c828f1ecdd2996030000002cc00ff89310f893142cd00bf89312f893163e22103d2114dce6b93b00dc84ba3b00cdaffff030dc1cb93b00cda5fff030dc8dbb3b00`

**Frame check (V):** VIG is entered with the same `call …,[d2,d3,a2,a3],48` as 0x6F56F8A3. So the stock tail
0x6F56F95A…0x6F56FA05 runs on an identical frame. It needs d2 = ctx, d3 = struct (sp+8), a2 = sp+16 (w),
a1 = sp+20 (cw), (4,sp) = obj, (8,sp) = map and (28,sp) = cancel. It sets a0 = sp+22 and (24,sp) = stride
itself, and (12,sp) = image before the apply. It ends with `ret [d2,d3,a2,a3],48`. VH/SEL use only d0 and a2, and
a2 is saved by their own call. So every site keeps a0, a1, d1, d2, d3 and a3.

### Sites (stock bytes checked in `p1.bin`; patched copy disassembled)

| # | Site (offset) | Stock | New | Live regs, notes |
|---|---|---|---|---|
| A | 0x6F56EB80 (0x3DD760) dispatcher | `a549c817 a552c813 a54ac816 a553c812 ca15` | `a54ac81e a553c81a dc7253c4ff cbcbcbcbcb` | 74/83 → Grainy as before, then `jmp TA`. 69/78 tests at 0x6F56EB78 kept. a0 = obj, a1 = ctx, a2 = flag ptr, d2 = 256, d0 = 0, d1 = code |
| B | 0x6F57212E (0x3E0D0E) main JPEG | `a045c816a049c812a04ac80ea04ec80aa052c806a053c92b` | `dd921dc4ff2004 a000 c838` + 13 × `cb` | `call VH,[a2],4; cmp 0,d0; beq 0x6F57216F`. d0 = code. Both paths reload d0 |
| C | 0x6F5725BD (0x3E119D) 2nd encode | `a045c816…a053c90e` (same chain) | `dd0319c4ff2004 a000 c81b` + 13 × `cb` | beq 0x6F5725E1. a0 = obj+72 is dead; d2 (aligned size) is kept |
| D | 0x6F576647 (0x3E5227) rec view | `a045c816…a053c909` | `dd79d8c3ff2004 a000 c816` + 13 × `cb` | beq 0x6F576666. **a0 = obj must be kept** for `call 0x6F56F146`: it is |
| P | 0x6F56F8C2 (0x3DE4A2) Pin Hole key test | `a049c806a052c91e` | `dc4c46c4ff cbcbcb` | `jmp P`. 0x6F56F8CA (`mov d2,a0`) stays a boundary |
| S | 0x6F56F89A (0x3DE47A) Soft Focus preview call | `cde8fdf03c` | `dce446c4ff` | `jmp TS`. A 5-byte jmp in place of the 5-byte rel16 call keeps 0x6F56F89F a boundary (it is the target of `bne` at 0x6F56F897) |
| G | 0x6F56FB15 (0x3DE6F5) Grainy preview call | `cd6dfbf03c` | `dc7344c4ff` | `jmp TG`. Keeps 0x6F56FB1A |
| T | 0x6F1ED575 (0x5C155) table getter | `fcdc607b2f6f` | `fca0803e1b6f` | `mov (0x6F1B3E80),a0; retf`. Also used by the LV builder, which v22 never reaches |
| U1 | 0x6F3D2650 (0x241230) UI | `a045c816…a053c975` | `dd7018deff2004 a000 c90f cc8000` + 10 × `cb` | `bne` heavy, `jmp 0x6F3D26DB` (`beq` is out of range). d0 = setting 37 |
| U2 | 0x6F3DFB16 (0x24E6F6) UI | `a045c80aa049c806a04ac926` | `ddaa43ddff2004 a000 c827 cb` | beq 0x6F3DFB46 |

No branch from outside lands inside any replaced range (V, scan of the whole block-0 disassembly). A, B, C, D,
P, S, G and T are the core. U1/U2 are the only other stock tests of the buffered set (V, scan for `cmp 73` near
69/74). U1 sets 0x6023F3A1 = 30 → … → 100 around some drawing (I: the busy/progress screen). U2 sets 0x60244851 to
1, or to 3 when setting 34 is 4097 (I: a drive-mode restriction). With them, the UI treats a still the way the
pipeline does. Their meaning is **U**. Take them in for the first test, so a vignette slot behaves like stock Pin
Hole everywhere we can see.

**Map caching with per-slot tables (I):** the table is fixed per boot, and the key now means "same code". So
consecutive shots in one slot skip the rebuild, as stock Pin Hole does. Soft Focus/Grainy always rebuild in VIG,
and any shot in another slot changes the key. A conservative variant keeps Pin Hole always buffered: VH mask
+73/82 (`cmp 73`, `cmp 82` → Y). It then needs one more gate at 0x6F56F92F (`8001 273c6e` → `jmp GATE`, and GATE
jumps to 0x6F56F9FD when off). Not recommended: it only keeps the slower path.

### Loader (stage 3) addition

File: flags **bit 3** → **+574: 64 × u16 Q10 gains, 0..1024** (entry 0 = centre, entry 24 ≈ corner, r² spacing; keep
it non-increasing). The file must then be ≥ 702 B (it fits the 1024-B read). Without bit 3 the slot's vignette is
**off**, and slots with no file or a bad file stay off (image default 0). To get the stock Pin Hole look, put the
stock table above in the ART6 file.

In `loader3.s` (checked in a scratch copy: 814 B, below the 0x6F1B3400 limit, all rel8 in range):

```
V3:  ... beq V4                    ; was: beq COPY
     chk 570, 2, -64, 959
V4:  movhu (BUF+6),d0 ; and 8,d0 ; beq COPY
     need 8, 702
     chk 574, 64, 0, 1024
     bra COPY
...
DONE: mov a3,d2 ; add -DESC,d2 ; asl 3,d2 ; add 0x6F1B3A00,d2   ; record = 0x6F1B3A00 + slot*192
     clr d3 ; movhu (BUF+6),d0 ; and 8,d0 ; beq VS
     mov BUF+574,a0 ; mov d2,d0 ; add 2,d0 ; copyd d0, 64 ; mov 1,d3
VS:  mov d2,a0 ; movhu d3,(a0) ; add UNC,a0 ; movhu d3,(a0)
     mov (52,sp),d0 ...            ; stock DONE
```

## Q4. Cost

Loop bounds are V. Times are I, because the CPU clock is U.

- Apply (0x6F1ED8FA): (w/4)·(h/2) entries. 12 MP: 1,524,096 entries. An active entry is ~100 instructions with
  8 multiplies, 4 loads and 4 stores, on uncached 0xA1C0D260. An entry with both gains = 1024 is ~12 instructions.
  The share of active entries is ~86 % with the stock table, ~80 % with the gentle one. Total ≈ 130–150 M
  instructions + 12 M uncached word accesses. **Every buffered shot with the vignette on pays this.**
- Build (0x6F1ED58F): ~60 instructions per active entry, including the dither call. ≈ 95 M instructions at 12 MP,
  into the 3 MB cached map. Paid on the first shot after a change of filter, size or aspect, and on every Soft
  Focus/Grainy shot.
- A light filter with the vignette on also pays Pin Hole's develop-to-buffer and encode-from-buffer. Those are
  hardware jobs, and their time is U. So such a shot should take about as long as a stock Pin Hole shot (I).
- Busy bar: U1 is the stock heavy-art UI branch, and it is the likely source of the busy/progress screen (I). It
  shows for all three stock buffered filters. Pin Hole's extra time over Soft Focus and Grainy is most likely the
  CPU pass (I). With U1 patched, Pin Hole with the vignette off should lose the busy screen, and a vignette slot
  should gain it (I).

## Q5. Live view

- v22 (and loader3, pasm-a2): 0x6F595AA8 and 0x6F595ACC (codes 73 and 82) → 0x6F531DAD (V, build ops `0x404688`
  and `0x4046AC` `ea → ad`). Pin Hole LV then sets flag 8 only: no flag 32, so no art-task message, and 0x6F534A7C
  (map build 0x6F534C02 + per-frame 0x6F1ED781) never runs. **No slot has an LV vignette (V for the table, I for
  the run-time path, from `pin-hole.md`).** Patch T changes the table the LV builder would use, but nothing
  reaches it.
- Adding LV vignette to any slot means sending it to the art task (flag 32) with the 180 ms cap or without it. The
  CPU pass costs ~2 M instructions per 640×480 frame (6 M in HD) (`pin-hole.md`). That is the stock Pin Hole ~5 fps.
  **Not reasonable.** A cheap stand-in (a darkening OSD overlay) would be a separate project (U).

## Open (U)

- The CPU clock, so the real ms of the pass.
- What U1/U2 do exactly (busy screen, drive restriction). Also whether sequential shooting with a buffered
  light filter is safe: the buffers at 0xA1C0D260…0xA4B26260+ are fixed, and whether they overlap the burst RAW
  pool is U. First camera test: single frame. Then sequential and buffer-full.
- Whether a light filter's image down the buffered path is identical to its direct-path image (I: yes, same develop
  parameters). Compare a Pop Art JPEG with the vignette on but a flat table (all 1024).
- Whether the D-cache can write stale map lines back over Soft Focus/Grainy scratch (the stock Pin Hole → Soft Focus
  sequence has the same pattern, so I: handled).
- RAW DATA EDIT uses the same pipeline (I), so it would use the slot vignette too. Not checked.
- The route-A P/A/S/M build: the codes reach ctx[28216] through the redirected getter, so this should work there
  too (I). U1/U2 read setting 37, which route A does not redirect, so in P/A/S/M the UI would not follow.

## Camera checks

1. No look files: ART6 (Pin Hole) has no vignette and saves about as fast as ART1. ART2 and ART5 are as in stock.
   No busy screen in ART6.
2. ART6.LUT with bit 3 and the stock table: the photo, rec view and playback thumbnail match the stock Pin Hole
   vignette.
3. ART1.LUT with bit 3: Pop Art with a vignette in the JPEG and the rec view. Shot time is about Pin Hole's. The
   colours otherwise match ART1 without the vignette.
4. ART2/ART5 with bit 3: vignette on Soft Focus/Grainy at every record size and aspect (16:9, 6:6, 3:4: the corner
   at entry 24).
5. Switch slots between shots: there should be no stale vignette (cache key). Then try sequential drive and RAW+JPEG.

No repository code changed (only this note), so mutation testing and CRAP do not apply.
