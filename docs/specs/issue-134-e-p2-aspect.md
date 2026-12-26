# #134 [E-P2][2.7] Aspect ratios 5:4, 2:1, 21:9 and XPN, aspect on Fn, the crop table for peaking: spec (research, 2026-12-24)

Labels: **V** verified, **I** inferred (reason), **U** unknown (what settles it). E-P2 (E070) fw 1.3, block 0 base 0x6F181420.
Porter: `research_notes/E-P2 port/area_aspect.py` (+ `port_ep2.py` core), board/127. Run `python3 -I area_aspect.py` for the full list of the
246 ports (E-P1 op, E-P2 address, label, rule, evidence).

## 1. E-P1 reference

| | |
|---|---|
| Features | E-P1 2.6 aspect (#54-#64, `ar7b`): IMAGE ASPECT 4:3, 16:9, 3:2, 6:6, **5:4, 2:1 (#57), 21:9, XPN**; own live-view frame (bars, AF / face areas), cropped JPEG, full RAW, playback framing, Live Control strip and icons; E-P1 #66 aspect on Fn (2.7, `fnar`, step mode); #163 crop-aware peaking reads the LCD rectangle table |
| E-P1 2.7 ops | xpn21 ops 182-427 (`e-p1-v27-overlays14` 177-469, identical bytes); Fn aspect: v27 ops 482-497 (with #133) |
| Research | `research_notes/E-P1 aspect ratios/README.md` (ar3-ar7b, `build_ar7.py`, `icons.py`), `docs/specs/issue-57-panoramic-2to1.md`, `issue-66-aspect-fn.md`, `issue-163-crop-border-peaking.md` |

## 2. E-P2 mapping (246 ports: 222 V, 12 I, 12 dropped with reasons; no U)

| Rule (area_aspect.py) | Ports | What it checks |
|---|---|---|
| same: #127 row or pair map, E-P2 stock bytes equal the E-P1 stock | ~120 | size lists, W / H rows, size sets, A-H / T tables, area % rows; code patches are relocated (`code_site`), pointer words translated; V when the row is V, two methods agree, or >= 24 B around the site are identical |
| neighbour run (`run_port`) / table delta | ~25 | the delta of a resolved site nearby with >= 24 identical bytes; AF area rows at **+0x37C50** (reader 0x6F56B791 twins to 0x6F5E4F8C, 100 B equal), crop box bytes at **+0x37AD0** (readers of 0x6F5AD8EC twin 2/2 to 0x6F5E53BC) |
| element field (`element_port`) | 23 | the same record / field of the aligned E-P2 element; GUI fields mapped (text GUIs +58 by string, image GUIs by bitmap), list pointers through the registry |
| compare chains (`setup_maps`) | 10 | the three crop chains on the ctx aspect byte: E-P1 0x6F56EC85 / 0x6F56EFEF / 0x6F56F967 -> **E-P2 0x6F59C005 / 0x6F59C34A / 0x6F59CFFA** (ctx offset **28474** = 28274 + 200, the only chains of that skeleton, 3 on each body); the tails the stubs jump to matched by instruction text (0x6F56ECBB -> 0x6F59C03B, ...); the E-P2 chains allocate registers differently, so the code-8 / code-6 / code-9 edits are applied to the E-P2 case blocks (case entry = beq target) |
| skeleton windows | 8 | LV chains 0x6F532389 / 0x6F532468 -> **0x6F55C7FB / 0x6F55C92D** (cmp k,a3 -> cmp k,d2), class list 0x6F5767D3 -> **0x6F5A4863**, still crop 0x6F5567A4 -> **0x6F5829AC**, LV chains 0x6F5331E6 / 0x6F533726 -> 0x6F55D898 / 0x6F55DDD8 (struct offsets 34 / 36 -> 38 / 40 on the E-P2); one-byte branch edits re-targeted (`rel8_port`) |
| jump tables (`jt_port`) | 7 | LV tables 0x6F595B28 / 0x6F595AD8 -> **0x6F5CBE90 / 0x6F5CBE40**, AspectFrame 0x6F5ADB58 -> **0x6F5E56A4**, AF / face margins 0x6F3E57E0 -> **0x6F40F778**; handlers map entry by entry |
| curated | 5 | rect-table references 0x6F532B64 / 0x6F532CB9 -> **0x6F55D220 / 0x6F55D371** (the two aligned E-P2 references to the table 0x6F5CB4C4), IMAGE ASPECT value record (setting **398**, 0x6F4D5B38: item checked), element-table slot 2773, the op-161 icon list (the 9 icons found by bitmap at one E-P2 place) |
| new data | 6 | Live Control strip element 2773 (E-P2 records + the E-P1 change), the 8-value list {1,3,2,4,5,6,8,9}, strip / text / icon lists (codes kept, GUIs mapped), at **0x6F33DDA0-0x6F33DF33**; stubs (still crop, 3 crop chains, 2 playback caps, 2 LV chains) at their pocket-A addresses **0x6F1B4B00-0x6F1B4BCA** |
| block 1 | 3 + 9 | texts 534 / 535 / 537 -> E-P2 549 / 550 / 552 ('XPN', '21:9', '5:4' in place), 547 / 548 -> 562 / 563 ('2:1' + the moved record); icons below |

Image ids are renumbered on the E-P2 (images 749-1480, E-P1 730-1563; class function 0x6F555FB3): aspect icons E-P1 1172-1179 / 1389 ->
**1114-1121 / 1286** (identical bitmaps), ART icons 1348-1353 -> 1247-1252, blank 730 -> 749. Image table **0xAFCA7A94** (block 1 0x23774),
records at the same load base 0xAFC84320 as the E-P1 (V: the table at that base decodes 719 valid records).

### 2.1 Dropped (with reason, `area_aspect.py`)

- Face-frame area rows (E-P1 ops 219, 220, 324, 350): the E-P1 table (0x6F5AD390 / 0x6F5AD43C, readers 0x6F569419, 0x6F56CD7E, 0x6F56D706)
  has **no E-P2 counterpart**: none of its 16-B rows occurs in E-P2 block 0, the readers do not twin. Effect: face frames are not clipped to
  the new windows (cosmetic; face detection is off in MF, #135). Decision D2, camera C-A7.
- Help pictures of codes 6 / 8 / 9 (192, 193, 339): the E-P2 elements already show the blank picture 749 (no aspect help pictures).
- Five image-table / record ops merged into the icon design (2.2).

### 2.2 New icons (design, I)

The E-P1 build rewrites icons 1176 / 1178 / 1179 in place, using the data of help pictures 1242 / 1244 next to them. The E-P2 packs
1286, 1117-1121 back to back (124-B small slots, no help pictures between) and the new XPN small picture needs 128 B. E-P2 design: the six
new pictures (the E-P1 bitmaps, same format and size) and six 12-B records go to **E-P2 pocket B 0x6F344000-0x6F3444E3** (block 0, records
point at the 0xAF.. alias like the stock table); the image-table entries of E-P2 images 1118 (XPN), 1120 (21:9), 1121 (2:1) (small + large,
3 x 8 B at block 1 0x242FC / 0x2430C / 0x24314) are repointed. **I**: the picture engine reading data from block-0 RAM is untried (the engine
gets the data address only, `icons.py` notes; the block-1 0xFF tail is not used because its loading is not known). Emulator A-E5 and camera
C-A5 settle it; fallback (D3): XPN shown as the text "XPN" (text GUIs in icon slots draw plain white text, camera-seen on the E-P1), the other
two in place (2:1 small fits its own 112-B data, 21:9 small takes 1120's slot with its record moved into 1121's freed record).

### 2.3 For the E-P2 live-view agent (#129 crop-border peaking, #136)

LCD rectangle table: E-P1 copy 0x6F33A230 (records {code, w, h, x, y}, 90 B) -> **E-P2 copy 0x6F33DE60**, rebuilt over the E-P2 table
**0x6F5CB4C4** (records 1-4 equal; 5 = (5, 304, 240, 8, 0), 6 = (6, 320, 160, 0, 40), 8 = (8, 320, 138, 0, 51), 9 = (9, 320, 118, 0, 61);
the E-P2 stock differs from byte 50: the slot of LV index 7 keeps the E-P2 value, **I**, emulator A-E4). The live-view set-ups store record
offset 8 at **0x60470836** (E-P1 0x6025D25A; V: the stores at 0x6F55D260 and 0x6F55D3F9; the record's other fields go to 0x60470830 and 0x60470834, E-P1
0x6025D254 and 0x6025D258). The value list of
IMAGE ASPECT (8 codes) is at **0x6F33DEC0**. These are the addresses #163's sampler reads on the E-P2.

## 3. Placement and conflicts

pocket A 0x6F1B4B00-0x6F1B4BCA (stubs, identical addresses, 0xFF); pocket B 0x6F33DDA0-0x6F33DF33 (strip, rect copy, lists) and
0x6F344000-0x6F3444E3 (icons). `check_free` passes (one stock data hit at 0x6F32DEBE read and recorded). The Fn aspect pieces (key 151 ->
element 714 icon 1286, picker 602 / 603, GATE' step path with 398) are built by #133's `area_fn.py`. No overlap with #131 / #132 / #128 or
the live-view agent's parked ranges.

## 4. Build recipe

```sh
python3 -I "research_notes/E-P2 port/port_ep2.py" --areas area_base,area_aspect --name e-p2-v27-aspect --out builds/e-p2-v27-aspect.json
python3 -I tools/make.py builds/e-p2-v27-aspect.json
```
Before the strip correction (`f1facbc`): **238 ops, 2,228 bytes, image sha256 `3d7d95becd19daa69667526ebdf448b978f765d591799f946a0c634434910c90`**.
Aspect on Fn: add `area_fn` (#133) to the areas. The porter refuses any site whose E-P2 bytes are not the stated counterpart.

## 5. Emulator checks (#174) and camera test

- A-E1 crop chains: enter 0x6F59C005 / 0x6F59C34A / 0x6F59CFFA with ctx + 28474 = 6 / 8 / 9 and (94,sp) / (96,sp) = 4032 / 3024 ->
  (96,sp) = 2016 (2:1), 1728 (21:9), 1488 (XPN) through the stubs and back into the stock tails (the E-P1 `test_ar7.py` expectations).
- A-E2 still crop 0x6F5829AC chain: code 9 -> h = 3024 * 32 / 65 = 1488; code 6 -> 2016; code 8 -> 1728.
- A-E3 LV chains 0x6F55C7FB / 0x6F55C92D and dispatch 0x6F55E231: index 0-8, only index 5 (2:1) and 8 (XPN) move to the height class.
- A-E4 the rectangle table copy is what the LV set-ups load (imm at 0x6F55D220 / 0x6F55D371) and record 7 (LV index 7) gives the E-P2 stock
  window for 21:9 / XPN as before.
- A-E5 the image engine draws E-P2 image 1118 from the block-0 record 0x6F344080 (or the gate records that it cannot).
- Existing #166 checks unchanged.

| # | Camera (owner's E-P2) | Pass |
|---|---|---|
| C-A1 | MENU > IMAGE ASPECT | 8 values in order 4:3 16:9 3:2 6:6 5:4 2:1 21:9 XPN, names '5:4', '2:1', '21:9', 'XPN' |
| C-A2 | Each aspect in P: live view | bars / window match the E-P1 (5:4 19:15 cell, 2:1 y 40-200, 21:9 y 51-189, XPN y 61-179) |
| C-A3 | Shoot JPEG+RAW at each | JPEG 3776x3024, 4032x2016, 4032x1728, 4032x1488; ORF full size; `tools/photo_check.py` 0 errors |
| C-A4 | Playback of each | framed as the E-P1 |
| C-A5 | Live Control aspect strip and INFO icons | new icons for XPN / 21:9 / 2:1 (or the D3 fallback) |
| C-A6 | Fn = IMAGE ASPECT (with #133) | steps through the 8 values |
| C-A7 | Face detect on, AF S, 21:9 | face frames may cross the bars (D2, cosmetic) |

## 6. Tests

`test_port_ep2.py` (56 pass): the aspect build pinned, chain / tail / table mappings, drops with reasons, icon records, `transplant`,
`identical_run`. Coverage (branch) `area_aspect.py` 87 %; CRAP highest `setup_maps` 29.5 (under 30: split it before adding a branch),
`ports` 18.0. Mutation testing not run: owner decision (2026-12-23); not needed for readiness (every site is pinned, the rules refuse on any
stock mismatch), but the rule functions are new code (the owner may want it before the merge build).

## 7. Decisions

| # | Decision | Default |
|---|---|---|
| D1 | Port all eight aspects to the E-P2 | yes (parity) |
| D2 | Face-frame rows dropped on the E-P2 | yes, cosmetic, revisit if the camera shows a problem |
| D3 | Icons from block-0 RAM (2.2) vs the in-place fallback | block-0 first; fallback only if A-E5 / C-A5 fail |

## Builds: reproduce and rebuild

**Beta 1 camera retest, 2026-12-26.** The owner confirmed that the stray squares disappeared when changing to
the new aspect ratios. The Live Control frame uses drawing 1087 instead of image 1048 (`8f60252`).
The camera ran `builds/e-p2-v27-beta1.json` (SHA-256 `fcd77e99284e0c104fa0afaa04e72f102f27771c28c8dac0c31c56ea89558212`,
pinned as `e-p2-v2.7-beta1`). See the [combined build and commands](issue-136-e-p2-sdk-port.md#builds-reproduce-and-rebuild)
and [camera test](../releases/e-p2-v2.7-candidate-test.md). The emulator checked both P and iAUTO;
the owner did not specify the dial mode.

The corrected aspect part (238 operations, 2,228 changed bytes) has SHA-256
`04444a5fd8798b8c7afdc1981b2aededd998255bc5dbd20909befb70ae689f12`. The corrected classic half
(411 operations) has SHA-256 `b849793d07e462bab7a8d53d61e6e25466c9e11a80e4b6d0aad77e79d4568247`.
Both were rebuilt and verified against stock, not pinned or flashed separately. Regenerate both strip
corrections together with `sh "research_notes/E-P2 port/make_parts.sh" builds aspect fn classic`.

The builds and results below predate the correction. Their specs are at `f1facbc`.

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p2-v27-aspect` | `builds/e-p2-v27-aspect.json` (238 ops) | `3d7d95becd19daa69667526ebdf448b978f765d591799f946a0c634434910c90` | not pinned | built; E070 gate 150 / 150 (2026-12-25); not on a camera |
| `e-p2-v27-classic` | `builds/e-p2-v27-classic.json` (413 ops) | `405080e2f09453887ccc57aa1125c542a02af9004edcad8ebc6e47886d84609c` | not pinned | built; E070 gate 164 / 164, vignette run 26 / 26, Japanese KNOWN line (2026-12-25); not on a camera |

`e-p2-v27-classic` is this issue's part merged with the other five classic parts (#128 #131 #132 #133 #134 #135) by `tools/merge_specs.py`
(0 conflicts); it is the input of the final E-P2 2.7 combine with the SDK half. Neither build is staged for a card.

1. Firmware from the build spec: `python3 -I tools/fetch.py e-p2` then `python3 -I tools/make.py builds/e-p2-v27-aspect.json` (unpinned, so
   `make.py` runs the E070 gate: `check_pen.mjs`, `check_e070.mjs`, `check_e070_live.mjs`, and `artvig-run.mjs` for specs with the vignette;
   through `.pen-heavy-tools/heavy.sh`). Output `build/e-p2-v27-aspect/card/DCOLYMP/E0709999.BIN`.
2. The build spec from its sources: `sh "research_notes/E-P2 port/make_parts.sh" builds aspect classic` (through `calm.sh`), run and checked on
   2026-12-25: it regenerates both specs byte for byte. The builder is `research_notes/E-P2 port/port_ep2.py` with the areas in `make_parts.sh` (needs the #127 s0 links: `firmware/*.BIN`, `build/toolchain`, `build/OLY_E_0{68,70}_*`, `build/xmap-e068-e070.i32`; checks every E-P2 site's stock bytes, new bytes only over 0xFF inside the allowed ranges, no stock reference into them, `make.apply` + `make.verify`).
