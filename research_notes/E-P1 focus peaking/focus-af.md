# E-P1 focus state, magnify and AF contrast (static study, fw 1.4)

Scope: block 0 of `firmware/OLY_E_068_1402_0000_0000.BIN`, runtime base 0x6F191420, read-only. Labels: **V** verified
from bytes/disassembly, **I** inferred, **U** unknown. Getter calls are written `get(prm[, idx])` = `call 0x6F1C0401`
with d0 = prm id, a0 = 0, d1 = index (default 0).

## Short answer

1. The focus mode is the same setting id as on the E-PM2: **prm 0xC021** (0 S-AF, 1 MF, 2 C-AF), read with the
   settings getter 0x6F1C0401. TakeFcs keeps a copy at **0x601F79A5** and a live-view flag at **0x601F79AD**, so
   "MF and live view on" is two byte reads (V).
2. The AF statistics ("CONTRAST") unit is MMIO **0x9AE00000**, ISR **0x6F272D7F** (IRQ 11). Each frame it latches
   per-HPF-channel summary registers into RAM **0x602164A4–0x60216517** and DMAs the per-area grid to a buffer
   whose address the client gives (regs 0x9AE00180–0x18C) (V).
3. The unit only runs while an AF client is attached (S-AF scan, C-AF/IAF). With MF no client was found. fenykl
   proves the same for the E-M10 II ("in manual focus the firmware runs no contrast client"). So **a focus meter in
   MF needs its own contrast client, as fenykl does**. Doable, but it is medium-hard work, not a cheap read (I).
4. Magnify is a setting pair: **prm 0x98D1** (on/off) and **prm 0x9812 idx 1** (ratio ×100: 700 = x7, 1000 = x10).
   It goes into the expose packet (+86) and switches the exposure module's live-view mode. A clipped sensor readout
   (EXP_MODE_CLIP_LV) is likely (I). The GUI key handler was not found (U).
5. No focus-ring callback was found. TakeFcs's mf_start/mf_end are mode-level messages, not per ring turn (I).
   No reusable OSD bar or gauge routine was identified (U). A live histogram overlay exists (disp_histogram).

## Q1 Focus mode and "MF + live view"

| What | Address / value | Evidence | Label |
|---|---|---|---|
| Focus mode setting | prm **0xC021**; 0 = S-AF, 1 = MF, 2 = C-AF | TakeFcs mode_start 0x6F20C80A: `get(0xC021)` → struct +1; then 0 → reads prm 0x8DF1, 2 → reads prm 0x8E01 (the S/C release-priority pair), else 1. `take_focus_manual` 0x6F20ED53 takes the MF path when +1 == 1 | V |
| S-AF+MF | prm **0x8DE1** = 1 (with 0xC021 = 0), copied to TakeFcs +2 `mode_saf_mf` | 0x6F20C851, dump label "mode_saf_mf" 0x6F20FA63 | V |
| Settings getter | **0x6F1C0401** (d0 prm, a0 0, d1 idx). Setter 0x6F1C044E (d0 prm, a0 0, d1 idx, a1 value) | 37 sites load 0xC021 before 0x6F1C0401; 0x6F253BA4 (next to the `fcs mov` debug code, so probably a debug path) writes 0xC021 / 0x8DE1 with 0x6F1C044E then posts to TakeFcs | V (setter args I) |
| TakeFcs context | pointer (0x601F79A0) → static struct **0x601F79A4**: +0 mode_lock (prm 0x8C61), +1 mode_focus, +2 mode_saf_mf, +3 mode_movie (prm 0x8551), +4 release priority, +5 state, +6 manual, +9 focus_lv, +10 focus_preview, +11 focus_limit, +21 af_result, +116 fcs_pkt.mode | dump 0x6F20FA1C names every field; init 0x6F20C36F sets the pointer | V |
| focus_lv | **0x601F79AD** = 1 after TakeFcs lv_start, 0 after lv_end (only when state != 0) | handlers 0x6F20E81B / 0x6F20E84F | V |
| TakeFcs messages | queue 0x23459873; table 0x6F30636C; **message id = table key − 1** (dispatcher 0x6F20C43A adds 1). mode_start 0, lv_start 0x700, lv_end 0x701, mf_start 0x800, mf_end 0x801 | table dump + dispatcher | V |
| Cheapest "MF and LV on" test | `*(u8*)0x601F79A5 == 1 && *(u8*)0x601F79AD == 1`. TakeFcs refreshes the copy at mode_start/mode_update, so `get(0xC021) == 1` is the authoritative form | above | I (that the copy is never stale) |
| E-PM2 match | same prm 0xC021, same 0/1/2 coding (EPM2Mod 2026-11-21-peaking-mf §2) | – | V (both bodies) |
| AF-mode menu id | the E-PM2's stored menu value 0x5021 has no immediate load in the E-P1. Which prm the E-P1 menu writes before 0xC021 was not traced | grep of the disassembly | U |

## Q2 Focus ring and MF events

| What | Address | Evidence | Label |
|---|---|---|---|
| MF start/end to the focus driver | `take_focus_manual` **0x6F20ED53**: cmd 256 = MF start, 257 = MF end, 259 = MF update; each sends packet {cmd, prm 0x8481} through **0x6F23D886**, which maps 256/257/259 to 1/2/3 and posts type-17 message with reply event 0xA61CC6D | disassembly | V |
| Who sends mf_start / mf_end | 0x6F215FA8 (in 0x6F215EB6, rec-mode code) posts 0x800 when the half-word at 0x601F87A8 (field +0x208 of struct 0x601F85A0) != 0. Event handler 0x6F216118 (event 0x15 of table 0x6F305034) posts 0x801 | disassembly. The table holds pairs {event id, handler} | V for the sites; what event 0x15 is: U |
| A per-ring-turn event or callback | not found. No "ring" string; the lens polling dump 0x6F1D2D4D shows ZM_ENC (+48), **FC_ENC (+50)**, OBJ_DST (+44), AF_POS[6] (+52), but it is a debug path (command `polling`) | strings + xrefs | U |
| Interpretation | mf_start/mf_end bracket an MF framing session. The focus driver task drives the lens from the ring during that session. There is no stock hook point "ring moved" comparable to the E-PM2's MF Assist trigger | the E-P1 has no MF-assist strings (caller verified) | I |
| Usable trigger for a focus aid | poll the mode (Q1) each frame, as EPM2Mod's peaking-mf does, rather than hook a ring event | – | I |

## Q3 Magnify (x7 / x10) in live view

| What | Address / value | Evidence | Label |
|---|---|---|---|
| Magnify on/off | prm **0x98D1** == 1 | fcs_movie 0x6F2534F9: `get(0x98D1)==1` → "LiveView_is_x10/x7", else "x1" | V |
| Ratio | prm **0x9812 idx 1**, ×100 (>700 → x10, else x7; S-AF log also knows 500/540) | 0x6F25350E, 0x6F2530FD (default 100 when off), 0x6F25B8C5 | V |
| Into the expose packet | `get(0x98D1)` → packet +86 `mode_through_zoom_onoff` | packet builders 0x6F219B6F (fn 0x6F2198B9, called from 0x6F21720B) and 0x6F235A85 (debug `stbd expose`); dump label 0x6F232B9B | V |
| Exposure module use | 0x6F565BCA passes +86 to 0x6F56662C (selects a parameter record); 0x6F561E85 and 0x6F565401 branch on +86 == 1 | disassembly | V (meaning I) |
| How the crop changes | LV modes `EXP_MODE_NORMAL_LV / CLIP_LV / MULTI_LV / MOVIE_LV` (debug text 0x6F5A5963). Magnify is most likely CLIP_LV, a 1:1 sensor window (the E-PM2's "CLIP … MF zoom" sensor record). Camera-core debug prints `MOV_CLIP`, `CLIP_X/Y` (0x6F2750BE) | strings | I |
| AF areas follow the zoom | fcs code prints "Zoom: clip_x / y_area / single_area" and "C-AF Zoom: …" (0x6F30D2B3–0x6F30D50C) | strings | I |
| GUI entry (the button handler that sets 0x98D1) | no immediate-operand writer of 0x98D1; it is written through a table or pointer | grep of 0x98D1 loads: 4 readers only | U |

## Q4 Contrast AF: where the values are

| What | Address | Evidence | Label |
|---|---|---|---|
| AF statistics unit | MMIO **0x9AE00000** (+0 enable bits: 0x1 and 0xE; +8 IRQ enable; +C IRQ status; +18/1C mode) | all users are in 0x6F272C6B–0x6F273480 | V |
| ISR | **0x6F272D7F**, attached by 0x6F272C6B with `0x6F1A05D6(2, 11, isr)` | disassembly | V (that 11 is the IRQ number: I) |
| Window, HPF and DMA setup | 0x6F272F02 writes 0x9AE00020–0x190. **0x9AE00180/184/188/18C = DMA addresses**: base = setting +104, 4 channel blocks (stride rows × 32 B) | 0x6F27325B–0x6F27327B | V (the layout: I) |
| Per-frame summary registers | ISR → 0x6F273364 copies them to RAM: IRQ bit 0x40000 → 0x9AE00200/20C/218/224/230 → **0x602164A4/A8/AC/B0, 0x602164D4**; 0x80000 → 204/210/21C/228 → **0x602164B4–C0**; 0x100000 → 208/214/220/22C → **0x602164C4–D0**; frame end 0x10000 → 0x240–0x25C → **0x602164D8–F4** (and on to 0x27C) | disassembly | V |
| Three channels | the debug text names HPF1/HPF2/HPF3 (+ HPFv) coefficients (0x6F3116..), and the S-AF log has AF[0..2] columns. The three IRQ bits are those channels | strings + structure | I |
| CONTRAST client module | init 0x6F274470; dispatcher **0x6F2746D4** (cmd 7 = attach client → 0x6F27474D, 2 slots **0x6021657C / 0x60216580**; 9 = set parameters → 0x6F2747D4; 18/19 = re-arm and stop variants); per-channel callback **0x6F274CB4** copies the summary into the client's result block +132…+180; frame callback 0x6F274D87 → +184…+244; debug dump "■CONTRAST" 0x6F274EF3 | disassembly | V |
| Request path | camera-core request table 0x6F3434B4 ({bit, handler}); bit **0x20000** → 0x6F27913A → 0x6F2746D4 (request +108). Synchronous helper 0x6F27942E (open 0x6F2745A9, dispatch, close 0x6F274640) | table dump | V |
| Update rate | once per live-view frame (frame-end IRQ bit 0x10000 re-arms enable bits 0xE) | ISR 0x6F272E73–0x6F272E9D | V per frame; the E-P1 live-view frame rate (about 30 fps?) is U |
| In MF | no client attach is reached from the MF path found here (TakeFcs MF → 0x6F23D886 only). fenykl on the E-M10 II, the same software family with the same 2-slot client and frame-callback design: "In manual focus the firmware runs no contrast client, so the AF statistics block produces nothing". It solved this with its own client (request type 7, copied setting, its own DMA buffer) | `atx/fenykl` `sdk/docs/afc.md` | I (strong) |
| S-AF lock | fenykl: "S-AF stops the statistics at lock". The E-P1 S-AF scan logs AF[0..2] per lens step in a buffer (printer 0x6F25B5CF; AF[0] at +600, AF[1] +1000, AF[2] +1400) | – | I |
| "AFE1CS / AFE2CS", "AFT_SOF" | sensor analog-front-end chip selects and sensor timing, **not** AF evaluation | strings 0x6F3204B2–0x6F3205C5 (TGCS, CAM_SERIAL_CLK), 0x6F326D68 | V |

## Q5 Drawing a bar cheaply

| What | Address | Evidence | Label |
|---|---|---|---|
| A stock bar, gauge or exposure-scale routine | not identified. No "scale/bar/gauge" debug text in the GUI layer; the OSD code (`apposd::draw_osd` 0x6F39DFCB, `draw_getarea_osd` 0x6F39ED4A, `draw_offset_text` 0x6F39FBD9) calls about 25 unnamed draw helpers | strings + call lists | U |
| Live histogram overlay | `disp_histogram` task 0x6F51F4C1 (display hardware HIST1–3 registers); data getters 0x6F51F6BE… wrapped by 0x6F34C524… and called from the app via 0x6F38F52F (callers 0x6F360228, 0x6F369C38, 0x6F3702D9, …). It is a per-frame graphic in live view, so the best model for where a meter could be drawn | xrefs | V for the chain; that it is a usable drawing hook: I |
| fenykl's way | it draws its focus meter from the stock exposure-row cells (images decoded from firmware resources) into its own HUD element | fenykl `feat_fmeter.c` | – (other body) |

## Feasibility for this part

- Telling the state is cheap: MF (0xC021 == 1), live view (0x601F79AD), magnify (0x98D1, 0x9812[1]).
- Contrast values exist in hardware and RAM, but stock firmware fills them only while AF runs. A focus meter for MF
  needs a fenykl-style own client of the CONTRAST module: attach with request bit 0x20000 / cmd 7 and a copied
  contrast setting, use a private DMA buffer, and detach before half-press or AF. The driver has only 2 client
  slots, and a bad window setup or a slot clash can stall AF. This is the main risk. Estimate: medium to hard, not a
  hook of a few bytes (I).
- Under magnify the sensor window changes. Windows copied from the unmagnified setting would then be wrong (fenykl
  notes the same risk).
- An alternative that avoids the client: compute contrast on the CPU from the live-view buffer (another part of the
  study).

## Open questions

1. Which prm the AF-mode menu writes, and who copies it into 0xC021 (E-PM2: 0x5021 → 0xC021). Look for writers
   through 0x6F1C044E with a non-immediate id.
2. Event 0x15/0x16 in rec table 0x6F305034, and what sets 0x601F87A8 (the mf_start condition).
3. The receiver of 0x6F23D886's type-17 message, and whether that driver polls FC_ENC each frame (a "ring moved"
   signal would come from there).
4. The DMA grid layout (rows × 32 B per channel?) and the contrast-setting struct offsets, from 0x6F272F02 and the
   fcs code that builds it (cmd 9 path 0x6F2747D4: setting +116 mode, +120, +124, +128/+130).
5. Whether any stock client stays attached in MF live view: confirm on the camera or the emulator by watching
   0x602164A4 and the client slots 0x6021657C/0x60216580.
6. The GUI handler of the magnify button, and a reusable OSD primitive (image draw by resource id) for a bar.

Method: the block was decoded with `tools/oe.unpack`, fully disassembled with `mn10300-elf-objdump`, and
cross-referenced with a scratch script: 4-byte absolute xrefs, `call` targets as function starts, and decimal
immediates shown in hex.
