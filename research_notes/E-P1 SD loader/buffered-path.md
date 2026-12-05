# E-P1 1.4: why ART1 came out black and white on the buffered (vignette) path, and the fix (2026-12-05)

Static study of firmware 1.4, block 0 (runtime = 0x6F191420 + offset), stock `p1.bin` and the stage-5 build's
block 0 `l5b0.bin` (scratchpad). Read-only: nothing built, flashed or committed. The fix bytes below were
assembled on a scratch copy only (`$SCRATCH/bp/asm/`). Labels: **V** verified from bytes or disassembly,
**I** inferred, **U** unknown.

The bug: ART1 (code 70, image look = ep1-film-mod LEICA M: Pop Art matrix 0x6F302AB6 = mono rows [102,128,26],
wheel saturation 0x6F302D20 = 6 x −128). The loader writes a neutral curve, a zero wheel and an identity matrix
over it in RAM. Stages 3/4 (direct path): colour. Stage 5, ART1 with a vignette (buffered path): black and white.
ART6 in stage 5 (direct path): colour.

## Short answer

- **The caller's hypothesis (a boot-time copy feeds the buffered develop) is wrong (V).** The buffered develop
  runs the same parameter code as the direct path, from the same per-shot still context, and reads the matrix,
  wheel and curve from the live RAM tables the loader writes. The boot-time template 0x6025F750 holds copies of
  those tables, but only the maker-note record reads them, and the develop never does.
- **Only one thing on this path can carry the image's values past the loader: the parameter caches (V).** The
  6-axis wheel, the global saturation pair, sharpness and noise filter are recomputed only when their inputs
  (slot, picture mode, colour space, ISO, ...) change. The caches are cleared once, at boot (0x6F1F74F7, one
  caller). The loader runs later, from the live-view (mov) task. The live-view caches are certainly filled with
  the image's tables before the loader runs (V for the mechanism, I for the order). That gives live view in the
  boot slot the built-in look until the slot changes. A stale −128 wheel is the only path in the code that
  gives a fully monochrome image with the loader's tables in place (the matrix is recomputed every job, V).
- **Why only the buffered still shows it: U.** I found no code difference between the paths for colour. The two
  develops differ only in job type (4 instead of 1), and both go through 0x6F1F75DC, the same cache and the same
  tables (V). So either an earlier still-pipeline job filled the still cache with code 70 before the loader ran,
  or the buffered develop inherits live view's stale hardware state. Neither one is proven.
- **Smallest fix (V bytes, I effect): the loader clears all three parameter caches once its tables are written.**
  It is one 7-byte call at the end of loader5, `call 0x6F1F74F7,[],4` = `dd bf 40 04 00 00 04` at 0x6F1B3438.
  It is safe from the mov task, because 0x6F1F74F7 only stores 60 bytes of RAM. It certainly fixes the stale
  live-view look, and it fixes the still too if the cause is a cache filled before the loader ran. One camera
  check (below) tells the two cases apart before a build.

## Q1. Where the buffered develop gets its parameters (V)

Call chain for code 70 with the vignette on: dispatcher 0x6F56EB62 → TA stub 0x6F1B3EFA → `call 0x6F56F8A3`
(Pin Hole post-pass) → 0x6F56F446 builds job 0x602682F8 → 0x6F1ECD84 → 0x6F1ED19F → 0x6F1F2BE3 →
0x6F1FCB12 (module chain and flags) → job dispatcher 0x6F1F751B (table 0x6F302FF0) → **0x6F1F75DC** (types
0/1/4) → 0x6F1F7B0F (c struct) + 0x6F1F7E00 (parameters into 0x601F5F54) → 62 words copied to hw ctx
0x601F4B9C+612 → 0x6F1F2C57 (programs the hardware, uploads curves 0x6F1F47FA).

The direct path (0x6F572495 → job 0x602687A4 built by 0x6F571C38, type 1 → 0x6F1ECDDB → 0x6F1ECD84) reaches
the same 0x6F1F75DC. Both build their parameter block with **0x6F5737CB(d0 = 0)** from the same ctx = (76,obj).

| Parameter | Source in both paths | Live table or copy |
|---|---|---|
| Art index c27 | block[87] = ctx[28216] = 70 → table 0x6F303084 → 10 | – |
| Mono flag c38 | job[153]. Buffered: 0x6F56F446 writes 1 for 74/83, else 0 (0x60268391). Direct: from ctx[28332] (prm 0x84B1) | – |
| Base matrix c4 | block+12 = ctx+28092 (identity 128) | per shot |
| Saturation matrix | `*(0x6018A36C + 20 + 4·idx)` → 0x6F302990 + 18·(idx+5) | RAM pointer table → live table |
| **Pop Art matrix** | immediate 0x6F302AB6 at 0x6F1F9903, if c32 = 70/79 | **live, recomputed every job** (0x6F1F98C2 is called unconditionally by 0x6F1F9770) |
| **6-axis wheel** | `*(0x6018A41C + 76·c36 + 4·c27)` = 0x6F302D20 (sat), `*(0x6018A4DC + …)` = 0x6F302D2C (hue); both c36 rows checked in l5b0 | live table, but **cached**: recomputed only if c36, c37 or c27 differs from cache 0x601F665C bytes 15/16/7 |
| Global saturation pair | `*(0x6018A574 + 20 + 4·idx)` → 0x6F302DB0 (stock, not loaded) | cached on (c37, c33) |
| Stage-2 curve | immediate 0x6F2FE574 at 0x6F1FA55D (0x6F1FA4C6) | live, rebuilt every job |
| Sharpness, noise filter | 0x6F1F9F03/9F67, 0x6F1FA690/A6AC | cached on (c29, c37, c24, c34, c32) and c35 |
| WB gains | 0x6F5752CD → 0x6F2027DA + 0x6F2028BE (art pair 0x6F302988 for 71/80, 0x6F30298C for 73/82), before the dispatcher, for every art still | live |

**0x6F567F08** is in the boot-time template builder 0x6F56785A (called once, from 0x6F56710A ← 0x6F1BB555). It
copies the 17 matrices 0x6F302990…0x6F302AC8, all 30 wheels 0x6F302AC8…0x6F302DA4, the gsat pairs and other
tables into a record at **ctx+10136** (magic at +0/+4, data from +12) of the template 0x6025F750. Every shot's ctx
starts as a copy of it (0x6F567136). Readers of ctx+10136: 0x6F1F7FA1 *writes* parts of it per shot (sharpness
and NR fields from 0x6F302E58…, for ctx[28144] = 2/5), and 0x6F56918A reads it (the maker-note writer, I). The
develop path reads none of it (V: no other reference to 10136 or the record offsets). **So the template does not
feed the JPEG, but the maker note (ORF/JPEG) records the image's look, not the loaded one (I).** If that matters,
the loader can also patch the template: Pop Art matrix copy 0x602621F0 (18 B), art wheel copies sat_k at
0x602622CC + 24·k and hue_k at +12 (k = 0 Soft … 4 Pin Hole; Pop sat 0x602622E4, hue 0x602622F0).

The pointer tables 0x6018A36C…0x6018A620 (RAM, copied at reset from 0x6F342C8C…) only point at the live tables
0x6F3029xx/0x6F302Dxx, which the loader writes. They are not copies of the data (V, dumped from l5b0).

Other jobs on the buffered path, none of which recolour the image:

- Main JPEG (0x6F56EBAF) and rec view (0x6F56F146): type 21 from 0xA1C0D260. The chain is [2, (5), (7), (8),
  {13,5}, 16, 15]. It has no module 4, so flag 32 is never set and the colour step 0x6F1F951A does not run (V,
  0x6F1FDFE3 + 0x6F1FCB24). In that job, job[153] is stack garbage ((169,sp) is never written). It is harmless only
  because the colour step does not run. Do not add a colour module to type 21.
- Preview and thumbnail (0x6F56F682 → 0x6F572BE0): type 23 with job+52 bit 29 (art), so the YCC colour step runs
  with job[153] = 0 (written from the caller's struct, (36,sp) = 0). That gives an identity matrix and a neutral
  wheel (V).
- Vignette apply 0x6F1ED8FA scales bytes 0 and 2 of each word, unsigned, and keeps 1 and 3 (V). It cannot remove
  the chroma at the centre, where the gain is 1024.

## Q2. Why fully monochrome

All rows of the image's Pop Art matrix are equal ([102,128,26] three times), which gives R = G = B. A −128
saturation on all six axes also gives zero chroma (the MONO look file uses this). Either one alone gives HSV
saturation 0. Of the two, **only the wheel can survive the loader's writes**: the matrix product is rebuilt from
0x6F302AB6 on every develop (V), but the wheel output in 0x601F5F54 (+136…+156) is reused until its key changes
(V). The image has −128 only at 0x6F302D20 (V, every wheel table dumped). So a B/W image with the loader's tables
in place means the hardware used a Pop Art wheel computed while 0x6F302D20 still held the image's values (I).
Grainy's mono comes from job[153] = 1 → `*(0x60189FF8 + 4·c39)`. That flag is 0 for code 70 in both paths (V).

## Q3. Fix

**Primary: clear the parameter caches at the end of the loader.** In loader5.s, after `DIG:`:

```
c2:	.byte 0xdd,0,0,0,0,0x00,0x04	# call 0x6F1F74F7,[],4: clear the still/LV parameter caches
```

and in fix5.py add `'c2': (0xdd, 0x6F1F74F7)`. Assembled on a scratch copy: the loader grows from 1086 to
**1093 B** (0x6F1B3000–0x6F1B3444). The bytes before it are unchanged, the bytes after it are 0xFF in l5b0, and
the new instruction is `dd bf 40 04 00 00 04` at **0x6F1B3438** (between `movbu d0,(0xaf36da73)` and `add 60,sp`).
The build op for 0x21BE0 needs a new `new`/`expect_sha256`.

- What it does (V): 0x6F1F74F7 calls 0x6F1F7549 on 0x601F665C (still, types 0/1/3/4/5), 0x601F6670 (types
  10–14) and 0x601F6684 (live view, types 8/9). That writes the boot "invalid" keys (c27 key = 19, the others
  0xFF) and the first-run byte 19 = 1. The next job of each kind then recomputes the wheel, gsat, sharpness and NR
  from the live tables, just as after boot.
- Safety (I, strong): it is a leaf that stores 60 bytes of RAM, with no lock, no hardware access and no other
  call. It clobbers d0 and a0 only (the loader already clobbers a0, a1, d0 and d1, and its `ret` restores d2, d3,
  a2 and a3). It runs in the mov task, which submits the live-view jobs (I), so no live-view computation can be
  half done. No still is in flight at boot. Its only cost is one recomputation, as after boot.
- What it certainly fixes (V mechanism, I order): live view in the boot slot shows the image's look until the
  slot, picture mode or colour space changes, because the live-view cache was filled before the loader ran.
- What it fixes if the still cause is a cache filled before the loader ran: the B/W ART1 still.

**Not needed:** patching the template 0x6025F750 (maker note only), re-copying the pointer tables, or rebuilding
the parameters inside the post-pass.

**If the camera check below shows the B/W still survives a slot change** (that is, the cause is not a stale
cache), a per-shot clear is the next step. It costs 9 more bytes in the free space after the stub
(0x6F1B3F92–0x6F1B3FFF is 0xFF): TA's `jmp 0x6F56EB99` becomes `jmp TB`, and
`TB: mov a0,a1; call 0x6F1F74F7,[],4; mov a1,a0; jmp 0x6F56EB99` (a1 is dead at that point, d2 and a2 are
kept). If that does not help either, the cause is outside the parameter computation (U). The next step is then a
RAM dump of 0x601F5F54 (248 B) and hw ctx+612 (0x601F4E00, 248 B) after a buffered ART1 shot.

## Q4. Effect on the other loaded items, all slots, buffered path

| Item | Buffered path (69/74 always, others with a vignette) | Label |
|---|---|---|
| Tone curve (stage 2) | rebuilt every job from the immediates 0x6F2FE374 + 0x200·k. The curve buffers 0x601F6A98/0x601F6898 are always re-uploaded (0x6F1F47FA forces a re-upload for those pointers) | V |
| Grainy curves | still develop: c34 is 0/1 for stills (block[103] = ctx[28272] ≠ 0), so not 0x6F2FF374 (that needs c34 = 2) but the flat 0x6F2FB774. 0x6F2FED74 is the art curve of YCC passes whose block has bit 0x100 (0x6F1F95E7, set by 0x6F572BE0 when the caller's flag bit 1 is set). The loader writes both | V code, I which pass |
| 6-axis wheel | live table, cached on (c36, c37, c27): stale only if computed before the loader | V |
| Matrix (Pop Art only) | live, every job | V |
| WB pair (ART3 0x6F302988, ART6 0x6F30298C) | 0x6F2028BE in 0x6F5752CD, before the dispatcher, both paths | V |
| Settings overrides | read per shot through the getter stub (seg B 0x6F55319C/0x6F55321F/0x6F55324D) into ctx, both paths. Derived tables cached on their inputs | V |
| Per-slot vignette | SEL sets VPTR per shot. The builder reads it live and the map is cached on (same code, size, aspect). The table is fixed after the loader, so the map is never stale | V |
| ART2 Soft Focus (69) | c27 = 9 → wheel 0x6F302D08, curve 0x6F2FE374: the loaded look applies, as in the direct path | V |
| ART5 Grainy (74) | develop job[153] = 1 → mono matrix: always B/W whatever is loaded. c27 = 0 (no art wheel), sharpness from the zero tables 0x6F302E42/4A. The curve applies as above | V |
| Maker note (all slots) | template copy from boot = the image's look | I |

## Camera checks (no build needed for 1–3)

1. Power on in ART1 with the stage-5 files. **Does live view look B/W (LEICA M)?** If yes, this confirms the stale
   live-view cache (predicted by the code).
2. Still in that boot session: switch to ART6 and back to ART1 (that forces a recompute), then shoot ART1. If it is
   **colour**, a stale cache is the cause and the fix above is enough. If it is still B/W, the cause is specific to
   the buffered path (U): try the per-shot clear.
3. Boot in ART6 and shoot ART6, then switch to ART1 and shoot: the same discrimination for the still cache.
4. After the fix: ART1 live view right after boot shows the loaded look, and ART1 (vignette) stills are colour on
   the first shot.

## Open (U)

- Which job, if any, fills the **still** cache 0x601F665C with code 70 before the loader runs. I found none.
  The jobs that set types 0–5: 1 at 0x6F572531/0x6F574C5B, 4 at 0x6F56F643/0x6F573544/0x6F573C4F/0x6F570411,
  5 at 0x6F5749FF, all still-capture code. Others go through the generic wrapper 0x6F554FD5 (playback edits,
  types 22/23).
- Whether a type-4 develop can inherit live view's colour registers. 0x6F1F2C57 skips the per-module register
  programming (0x6F1F4505/0x6F1F4468) when flags & 0x1800, which is set when job+52 bit 23 = ctx[6194]&7 == 3.
  That happens the same way for types 1 and 4, so it does not explain a difference between the paths by itself.
- The meaning of the module-chain sub-bytes ({10,5} buffered vs {11,6} direct).

No repository code was changed (only this note), so mutation testing and CRAP do not apply.
