# E-P1 FL-08 (#16): active film look name in the Exif ImageDescription (2026-12-07)

Static study + emulated stub test, fw 1.4 block 0 (address = 0x6F191420 + offset). **V** verified from bytes/disassembly/emulator, **I** inferred, **U** unknown. Nothing built into `builds/`, flashed or committed. Op list: scratchpad `s1/e-p1-v26-fl08.json` (v25 ops + 2), passes `make.apply`/`make.verify`; v25 alone reproduces the pinned sha.

## Findings
- **Exif serialiser 0x6F567151** (V): called `call ...,[d2,d3,a2,a3],36` from 0x6F538315, 0x6F552908, 0x6F57247D, 0x6F575C2C with a0 = shot ctx, a1 = output. It branches on ctx[28144] (0/1 JPEG, 2 ORF), so JPEG and ORF share it. It copies ctx[0..2360) into the TIFF as the data area (I: IFD0 template 0x6F5A7320 values equal the ctx offsets the builder 0x6F56785A fills: Make 0x588=ctx+1416, Model 0x5A0=1440, Software 0x5B2=1458).
- **ImageDescription** (tag 0x10E, 32 B, TIFF 0x568 = ctx+1384, V by template entry at 0x6F5A733C): filled by the builder from the literal "OLYMPUS DIGITAL CAMERA" (0x6F5AD008), copied into the template at boot and into every shot's ctx by 0x6F567136 (called at 0x6F218016/0x6F553064). So it is per-shot writable.
- **prm 0x8F11** (32 B, default "OLYMPUS DIGITAL CAMERA", ctx+2400) is the maker-note CameraID (0x0209), not ImageDescription (I). Left alone.
- **Maker note already decodes the slot** (V): 0x6F569186 (maker-note filler) reads ctx[28218] (= the route A art code, also for Picture Mode 7-12) and writes ArtFilter 0x0529 = {1..6, 1280?..} via jump table 0x6F5AD180 (69 Soft Focus=1, 70 Pop Art=2, 71 Pale&Light=3, 72 Light Tone=4, 73 Pin Hole=5, 74 Grainy=6), ImageProcessing tag 0x520 at ctx+3278. No change needed. ART1=POP ART(2), ART2=SOFT FOCUS(1), ART3=PALE(3), ART4=LIGHT TONE(4), ART5=GRAINY(6), ART6=PIN HOLE(5). Picture Mode 7-12 records PictureMode NATURAL (route A getter) plus ArtFilter.
- ctx[28216] = art code, set per shot by seg A 0x6F21819C / seg B 0x6F5531D7 through the route A getter stub (V).

## Design
- Hook: 0x6F567151 (offset 0x3D5D31), 5 bytes `430c2c4949` -> `jmp 0x6F33A000`; nothing branches into the replaced bytes (V).
- Stub 0x6F33A000-0x6F33A066 + table 0x6F33A080 (152 B, `desc.s`, built by `fix.py`): code = ctx[28216]; 69-74 or 78-83 -> index 0-5 -> RAM text-table entry (0xAFE8F234 + 16*text 58/61/60/62/59/63) -> record {u16 n, u16 1, UTF-16, 0} (the same one the menu shows, SD-loaded names included, as the loader repoints that entry) -> ctx+1384: name, spaces, NUL at byte 31 (as the stock copy). n must be 1-31, non-printable-ASCII chars become '?'. Otherwise nothing is written (stock bytes). Uses d0,d2,d3,a2,a3 only (d2,d3,a2,a3 saved by the caller's call), replays the 5 hooked bytes, returns to 0x6F567156.
- Free space (V): 0x6F33A000-0x6F33B000 is all 0xFF in stock and v25; no v25 op touches it; no 32-bit word in any block of stock or patched v25 points into it (scan with 0x6F/0xAF/0x2F/0xEF aliases, all alignments).

## Tests
`emu_desc.mjs` runs `desc.bin` on the om-emu MN10300 core: 26/26 cases (non-art codes 0,3,68,75,77,84,0xFFFF untouched; each of 69-74 and 78-83 to its slot; 1, 15, 31 chars; 32 and 0 chars refused; non-ASCII; no write outside the 32 B; d0=0x4949, d1/a0/a1/sp preserved). Negative control (corrupted stub) fails 17/26. Not tested: the real serialiser, a real card, a real camera.

## Camera checks (U until done)
1. Shoot in ART 1 and 2 (built-in names), then with an SD look named e.g. KODAK 200: `exiftool -ImageDescription -ArtFilter -PictureMode -Software *.JPG *.ORF` should show ImageDescription = the menu name, ArtFilter Pop Art / Soft Focus; same for Picture Mode 7-12 in P/A/S/M.
2. Normal P/A/S/M with a stock Picture Mode: ImageDescription "OLYMPUS DIGITAL CAMERA", exposure/lens tags unchanged.
3. ORF opens in LibRaw/Lightroom; JPEG decodes; `tools/photo_check.py` passes.
4. Non-English camera language: names may show as '?' where the language table has non-ASCII (I).

## Risks
- Hook runs for all 4 serialiser callers, including any non-still use; a stray art code there only changes the text (I).
- Movie AVI header ("OLYMDigital Camera", 0x6F596CF8) is not covered.
- ImageDescription is 31 chars max; SD names are 15.
- Text table addresses are v25 specific (pinned base).

## Independent verification (Opus)
2026-12-07, adversarial re-check from the bytes (stock block 0 via `oe.py` unpack, base 0x6F191420; block 1 for the text table). **Verdict: CONFIRMED WITH CHANGES** (bytes unchanged; two op notes corrected; two behaviour notes added). Op list: scratchpad `s1-opus/e-p1-v26-fl08.json` (same bytes as `s1/`, sha256 a0219e71…846d911, `make.verify` clean; v25 alone still gives its pinned 840790c4…).

1. **Hook (V).** 0x6F567151 is a function entry (the previous function ends `ret [],4` at 0x6F56714E). Hooked bytes `43 0c` mov a0,(12,sp) + `2c 49 49` mov 0x4949,d0, replayed exactly; `dc af 2e dd ff` = jmp 0x6F33A000, stub ends jmp 0x6F567156. All 4 callers are `dd … f0 24` = call …,[d2,d3,a2,a3],36. Scan of every jmp/call/calls/Bcc form and absolute words (0x6F/0xAF/0x2F/0xEF) finds nothing into 0x6F567152–55 (one byte-pattern hit, 0x6F565867, is inside the call at 0x6F565865). Stub clobbers d2,d3,a2,a3 + flags: a3 is set at 0x6F56715A, d2/d3/a2 before any use on types 0/1/2; flags are set by the cmp at 0x6F567163 before use. Only the ctx[28144] ∉ {0,1,2} path (0x6F567193 → 0x6F5675A7) reads d2/d3/a2 undefined, which it already does in stock (the caller's values). No writer of another type value seen (0x6F538334, 0x6F570BCA, 0x6F570C15 write 0/2), so this is equivalent.
2. **ImageDescription reaches the file (V, emulated).** IFD0 lists 0x6F5A892C/0x6F5A88FC (type 0, by ctx[28234]), 0x6F5A8F20/0x6F5A8ECC (type 1), 0x6F5A94A8 (type 2 ORF) all contain entry 0x6F5A733C {0x010E, ASCII, 32 B, ctx 0x568}. IFD writer 0x6F567626 writes count = 32 (size >> type shift, table 0x6F5A9B40) and value = 0x568 + data base (692 / 668 / 644); 0x6F5675EC copies ctx[0..2364) (591 words) to TIFF + base after all IFDs. Nothing in the serialiser, 0x6F567626 (special tags 0x9286/0x100/0x201/0x101/0x1103/0x1104/0x111/0x117 read ctx only) or 0x6F1BD26C writes ctx+1384…1415. Count is fixed at 32; stock fill 0x6F56AB3D (from the builder at 0x6F5678C4) = 32 spaces, string, NUL at byte 31, which is the format the stub writes.
3. **ctx[28216] freshness (V writers, I purpose).** Only writers: seg A 0x6F2181A5 and seg B 0x6F5531E5 (plus seg B's switch 0x6F553429/31). Both start by the template refill 0x6F567136 (28640 B, covering 1384 and 28216), so a stock shot after an ART shot gets the stock text again (no stale name). The template is written only by the builder at boot (no absolute refs to template+28216), so template-only inits (0x6F53831F, 0x6F552BB2) keep stock text (I). v25 route A getter 0x6F1B2200 maps Picture Mode 7–12 to 70,69,71,72,74,73 (table 0x6F1B2260) at both seg A/B getter calls. The still pipeline tests the same ctx[28216] in about 20 places, so the name follows the look that is actually rendered. **Additions:** (a) seg B, when its arg[14]==1, rewrites 69–74/78–83 to 3 (67 to 9) before serialising, so no name there (consistent with the maker note). (b) **0x6F570BB9 with d0=0** (from 0x6F571AF1 when ctx[28146]==5, then d0=1 for the JPEG; I: RAW+JPEG) sets type 2 and, for an art code, ctx[28218]=3 but leaves ctx[28216]. The stub reads 28216, so **that ORF gets the film name while its maker note shows no art filter**. This is harmless, and arguably useful, but it differs from camera check 1's expectation for the ORF. Movie (AVI) and playback edits: not traced to a serialiser caller (U). Any re-serialisation goes through a refilled ctx, and gets a name only when seg A/B set an art code from the current setting.
4. **Text table (V address/format, I language).** 0xAFE8F234 = block 1 offset 0x21F914 (RAM base 0xAFC6F920, from text 350's pointer 0xAFE8D508 ↔ 0x21DBE8). Entries are 16 B with word 0 = record pointer, record {u16 n, u16 1, n UTF-16, u16 0}. Stock 58–63: SOFT FOCUS, PIN HOLE, PALE&LIGHT COLOR (16), POP ART, LIGHT TONE, GRAINY FILM. Stub table order matches route A, the maker-note decode and the v25 SD loader descriptors (ART1→61 … ART6→59). **Correction:** it is the *live* entry, not "the English" one. A second language table (block 1 0x2B5A60) points into the same RAM (text 58 → 0xAFE8B92A), and the SD loader repoints only when the entry still holds the stock English pointer. In another camera language, the description is the built-in look's name in that language (non-ASCII → '?'), never the SD name. `desc.s`'s comment and the op note were updated accordingly.
5. **Clamp/bounds (V).** Codes 69–74 / 78–83 → 0–5, everything else out (unsigned compares checked: bcc/bcs/bhi/bls). 1 ≤ n ≤ 31; chars < 0x20 or > 0x7E become '?'; exactly 32 bytes written (pad to byte 31, NUL); d0 = 0x4949; d1/a0/a1/sp untouched; no setlb loop (LIR/LAR untouched).
6. **Free space (V).** In v25, 0xFF runs from 0x6F3341F1 to 0x6F342000. FL-08 uses 0x6F33A000–0x6F33A066 and 0x6F33A080–0x6F33A097. Stage 0 (`s0.ld`) uses code 0x6F334200–0x6F339E00 and data 0xAF339E00–0xAF33A000 (the same RAM as 0x6F339E00–0x6F33A000). The two are adjacent with no overlap; stage 0's hooks (0x6F1B1A00, 0x6F52FB4E) are not FL-08's. Pointer scan of all 4 blocks finds only false positives: block 0 0x6F1D8F37 is inside `mov 0x6F2F33A4,a1`, and block 3 0x956A0 is an aligned word 0xAF33A73C inside high-entropy data (so "no word in any block" is literally false, but harmless).
7. **Tests.** `emu_desc.mjs` on the op's stub bytes: 26/26. New `emu_serialiser.mjs` (args: block-0 file, block-1 file, optional `stock`) runs the **real serialiser** from a `call …,[d2,d3,a2,a3],36` with the real block-1 text table and parses the TIFF: 37/37 on v26 for types 0/1/2, codes 2/3/75 (stock text), 69–74, 78, 83 (built-in names), an SD-style record (KODAK 200) and 0x7F/0x1F → '?'. Stock block 0 with `stock` gives 37/37, without it 9/37 (negative control). Whole 32 KiB output stock vs v26: identical for non-art codes; for art codes, differences only inside TIFF base+1384…+1415.

Camera checks to add: RAW+JPEG in ART (expect the ORF to carry the name with ArtFilter Off); a non-English language (expect a translated built-in name or '?', no SD name); a stock Picture Mode shot right after an ART shot (expect "OLYMPUS DIGITAL CAMERA").

## Emulator check, non-English language (#164, 2026-12-24): FAULTS, blocks the 2.7 beta

**Verdict: the stub faults on a look shot in every non-English language the lab can load, and so does #17's film name on
screen (FILM NAME ON). English passes.** This also holds for the shipped 2.6 (same stub bytes). It corrects the
"Independent verification" point 4 above ("it is the *live* entry"): that was inferred, and it is wrong.

Check: `emulator/ep1/textlang.mjs` (harness), `emulator/ep1/textlang-run.mjs` (runner), tests `emulator/ep1/textlang.test.mjs`.
Each language: the lab's real start-up (`applicationProbe`, `divResult:0`, 38 M instructions, the `camera` scenario's inputs)
with `language`, which lets the camera's own loader read that pack from flash into RAM; then, in that RAM, (a) the stub
0x6F33A000 called directly as the serialiser's jmp enters it (a0 = a guard-filled context with ctx[28216] = the code), stopped
at its jmp back 0x6F567156, for codes 69..74 and 78..83 and ten codes it must leave alone; (b) the build's live-view hook
0x6F52FB4E with FILM NAME ON (stock services stood in as `widgets.mjs` does) in ART 69..74 and in P with Picture Mode 7..12.
Pass = no fault, the stub returns with d0 0x4949 and d1/a0/a1/sp kept, writes only ctx+1384..1415 and exactly what its rule
gives for the live record; the hook returns with its registers, nothing written past the plane, and the name box holds exactly
what film.c's rule gives (or nothing).

```sh
python3 -I tools/make.py builds/e-p1-v27-overlays16.json   # or apply the ops only: the file must have the pinned sha256
heavy.sh node emulator/ep1/textlang-run.mjs --out DIR                          # ja, en, zh-CN, zh-TW
heavy.sh node emulator/ep1/textlang-run.mjs --languages en --break --out DIR   # negative control
```

Results, `e-p1-v27-overlays16` (sha256 077f4fb7...a157), evidence in `textlang/`:

| Language | pack loaded (V) | table the camera uses (V) | stub: 12 look codes (V) | screen: 12 cases (V) |
|---|---|---|---|---|
| Japanese (a fresh camera's) | JPN, 712480 B at 0xAFE5F100 | 0xAFF0A5F0 | 10 fault, 2 (code 73/82) write nothing | 10 fault at pc 0x6F334A90, 2 draw nothing |
| English | ENU | 0xAFE8F234 | 12 write the name (PRO-MIST ... TRI-X 400) | 12 draw the name |
| Simplified Chinese | CHS | 0xAFF46274 | 12 fault | 12 fault |
| Traditional Chinese | CHT | 0xAFF4DF60 | 12 fault | 10 fault, 2 draw nothing |

The ten codes the stub must leave alone return with the stock text in every language (V). Start-up reached live polling in
every run (liveAt about 27.95 M instructions) (V).

- **Why (V):** both readers take word 0 of the fixed address 0xAFE8F234 + 16 * text. That is the English pack's table. In
  another language the camera loads that language's pack over the same RAM from 0xAFE5F100 on: the Japanese pack is 712480
  bytes, so 0xAFE8F234 is inside it, and the six words there are pack data, not pointers. In Japanese, ART 2's look (text 58)
  reads 0x76777F52 (outside RAM: fault 2, bus error). Texts 61, 60, 62 and 63 read odd addresses (0xFF515CFF, 0x7E771477,
  0x77167777, 0x133335CF), so the stub's `movhu` faults (fault 3, misaligned). Text 59 reads 0x67130102, where n = 0, so
  nothing is written. The stub faults at 0x6F33A023, `movhu (a2),d3`, the load of n. film.c reads the record bytewise, so
  only the addresses outside RAM fault there (pc 0x6F334A90).
- **Which shots (V by the code paths above; I for the camera):** any still whose ctx[28216] is an ART code: ART 1 to 6 on the
  mode dial, and P/A/S/M with Picture Mode 7 to 12 (the route A getter gives 69..74). Movie codes 78..83 likewise, if a movie
  path reaches the serialiser (U). The screen fault needs FILM NAME ON (default OFF) and a look active in live view.
- **On the camera (I):** the emulator maps 256 MiB at 0x60000000 and its 0xA0000000 alias. A read outside that, or a misaligned
  halfword, faults there. The record words are the real pack bytes, loaded by the camera's own loader (V). Whether each one
  faults on the real bus, and what a fault does in that task (crash, lock-up, reset), is U until a camera test. Even where
  nothing faults, the readers take pack data as a record, so they write or draw garbage or nothing; never the translated name.
- **Negative control (V):** in English, with the entry of text 58 pointed at 0x30000000 after start-up, exactly codes 69 and 78
  (stub) and ART 69 and P with Picture Mode 8 (screen) fail: 4 failures (`textlang/overlays16-en-break.json`).
- **2.6 (V):** `e-p1-v26` (sha256 772f95cd...1f1d) in Japanese: the same 10 stub faults (`textlang/v26-ja.json`). 2.6 has no
  film-name widget, so its screen rows only show that the hook returns. Its "fail" for a missing name there is expected.
- **Fix direction (I, not built):** take the table from the loaded pack's header, the word at 0xAFE5F110 (pack base + 16). It
  held 0xAFE8F234 / 0xAFF0A5F0 / 0xAFF46274 / 0xAFF4DF60 in the four runs above (V); the lab's `selectedExif` and
  `activeLabel` read it the same way. Or act only while that word is 0xAFE8F234 (English), which is where SD-loaded names
  exist. With the header table, the Japanese text 59 is トイフォト (lab test `boot-language.test.mjs`), so the EXIF would read '?????'.
  Each change needs a new build, this check passing in all four languages, and a camera test in Japanese.
- Not added to `check_e068.mjs`: there it would fail every E-P1 2.6 / 2.7 build, `make.py` included, until the fix exists.
  That is the owner's call. Tests: `textlang.test.mjs` 9/9 (fake core). CRAP (V8 coverage, `research_notes/E-P2 emulator/crap.mjs`):
  34 functions, highest 10 (`screenCases`), none over 30. Mutation testing not run (owner decision, 2026-12-23).

## State for 2.8 (#178, 2026-12-24)

Owner decision: the language fix moves to E-P1 2.8. The 2.7 beta ships overlays16 unchanged, with a warning. The fix work stopped
at the point below.

**Audit** (`research_notes/E-P1 language audit/`, all 34 language packs of block 1, both builds; emulator for ja/en/zh-CN/zh-TW):
- **Signal (V):** each pack's header word at 0xAFE5F110 is its own text table. Only English holds 0xAFE8F234. In the emulator
  it is 0 until the first pack is loaded: the lab's language test reads 0 at the pack base at 7 M instructions. A pack is copied
  whole over the previous one, header first (V for the copy: one flash read of the whole pack, ja then the chosen language in the
  same start-up; I that the copy runs forward).
- **EXIF stub (2.6 and 2.7):** faults on at least one look in 25 of the 33 other packs (static prediction; emulator V for ja and
  zh). It reads RAM outside its pack in 6 (U) and stale RAM in German (U). In Swedish it writes wrong words.
- **#17 screen name (2.7, FILM NAME ON):** faults in 23 packs (prediction; emulator V for ja and zh); Swedish draws wrong words.
- **SD loader:** writes nothing in any other language (V).
- **Menus:** nothing faults (I: each pack's own table, the stock path; the lab cannot open MENU). The rows and the 2.6 aspect
  values show unrelated stock texts: PEAKING = "EYEPIECE SHUTTER", FOCUS METER / FILM NAME / BATTERY % = "B1" / "B2" / "B3",
  XPN / 21:9 / 5:4 / 2:1 = print sizes and "A9", and so on (audit README).
- **2.6 exposure:** the same EXIF stub, so a shot in ART 1-6 or P/A/S/M with Picture Mode 7-12 in another language. 2.6 has no
  screen name. 2.6 also has the wrong aspect and peaking labels.

**Design:** English only. Both readers act only while (0xAFE5F110) == 0xAFE8F234. In any other language: EXIF stock text, no
name on screen. Menu labels: the 33 other packs' entries of the 14 rewritten texts point to English records in block 0.

**Built (WIP, not tested end to end), branch `board/178-wip`, commit 1a76f94 (local, on top of this section's commit):**
- `desc_en.s`: 2.6's stub with the guard, 3 instructions at its start; code ends 0x6F33A075, before the table. Assembles with
  `fix.py desc_en.s`.
- `fix.py`: now path-independent; it still gives overlays16's stub bytes exactly from `desc.s` (checked).
- `sdk/features/film/film.c`: `english()` guard in `film_code` and `film_name`. `FILM_PACK` is set in `sdk/bodies/e068`
  (0xAFE5F110) and in e070 (0 = never: the E-P2 pack header is U). Simulator test cases 151-154 in `t_widgets.c`;
  `run_all.py` WIDGETS defines `FILM_PACK`; golden body files updated.
- `build_rows.py`: NAME overlays17, `english_stub` (replaces the stub op, asserting the old one is 2.6's) and `english_labels`
  (the pack repointing). Not built: the first build was stopped.
- Not done: `builds/e-p1-v27-overlays17.json`; `textlang-run.mjs` on overlays17 (it must pass in all four languages: the
  stub writes nothing, the screen draws nothing); textlang as a `check_e068.mjs` gate for builds that carry the guard; test_rows
  and test_batt updates (pinned name, new ops); the SDK suites; test_repro (e-p1-v26-ov / batt-diag do not compile film.c, so
  they should not change: I); specs and a camera test sheet in Japanese.

**Next command** (on `board/178-wip`, with the 2.8 base merged):
```sh
heavy.sh python3 -I "research_notes/E-P1 overlay toggles/build_rows.py" <scratch> --write
heavy.sh node emulator/ep1/textlang-run.mjs --build e-p1-v27-overlays17 --out <dir>
```
