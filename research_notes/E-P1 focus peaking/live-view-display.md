# E-P1 live view and display path (focus peaking feasibility, part: LV + display)

Date: 2026-12-04. Static reading of stock firmware 1.4 (`OLY_E_068_1402_0000_0000.BIN`), block 0, runtime
base 0x6F191420. Nothing was flashed or emulated. Labels: **V** = read from bytes/disassembly, **I** = inferred,
**U** = unknown.

## Short answer

1. The display controller ("VSC", base **0x9BE00000**) composes an image plane with several OSD planes in
   hardware. Every plane is a plain RAM buffer at a fixed address set up at boot; the CPU can read and write them.
2. Live-view frames reach the screen through **three rotating buffers** (0xAE637000, 0xAEA2B800, 0xAE242800,
   4,147,200 B each). The mov layer flips them in `0x6F5357A4`, which hands the next address to the display.
3. A **CPU-drawn overlay plane already exists**: the face-detection frame plane, **320 x 240, 8 bit palette
   index, two buffers (0xAEE20000 / 0xAEE32C00)**, drawn pixel by pixel by `0x6F52F2C5` and flipped with
   `0x6F520F17(2, id)` into VSC register DMA8. 320 x 240 is the LCD's own resolution (230k dots).
4. No edge image exists in hardware for live view (no Key Line, no line_yc; the debug filter "SENGA" is a name
   only). The contrast-AF unit has programmable HPFs but reports per-area sums, not pixels.
5. Verdict for this part: **feasible in principle as CPU peaking** — read a live-view frame, run a small edge
   filter at 320 x 240, write marks into the face plane (or a twin). The display side is ready made; the cost is
   CPU time per frame and the facts still marked U below (frame format and size, which context runs the flip).

## 1. Where live view is driven

| Fact | Evidence | Label |
|---|---|---|
| The mov task loop is `0x6F52F9A3`: it waits on event flags `0x0AD7D861` (`0x6F52FB4E` → `0x6F53652D`) with the time-out held in `0x6025D328`, then dispatches messages (bit 2, `0x6F52FB91`) or runs the frame path (bit 1: `0x6F5352C2`, `0x6F535676`, `0x6F530CAA(&0x6025D36C)`, `0x6F52FDD1`) | disassembly | V |
| Message switch: jump table `0x6F595994`, commands 1–65. `MOV_CMD_THROUGH_(RE)START` (string 0x6F595374) copies 16 B of parameters to 0x6025D26C, calls `0x6F52FD31` and sets "through active" `0x6025D264` = 1. `MOV_CMD_THROUGH_END` (0x6F595394) calls `0x6F52FD47`, `0x6F5358F5` | 0x6F52FBCE–0x6F52FC27 | V |
| Through start sets the wait time-out to **60 ms** (`0x6025D328` = 60), through end to -1 (wait forever) | `0x6F52FD31`, `0x6F52FD47` | V |
| So the mov task runs at least every 60 ms while live view runs; the real frame rate (sensor VD) was not traced | – | V for 60 ms, U for fps |
| The mov layer runs live view ("through") as on the E-PM2 | MOV_CMD_THROUGH_* in the mov command set; display flip in the mov module (§2) | I |
| Globals with names (debug dump `0x6F3E009F`): `g_mode_through` = byte 0x60244856. `through_state` = byte at `*(0x601F7328) + 6` (dump 0x6F20C14C) | dump code | V |
| Frame job set-up in the mov module: a job block with 640 (memory width), 640 x 480 in/out, and a second output 320 x 240 (`0x6F532C3F`–`0x6F532C9C`, stored to 0x6025D254/56); 1280 x 720 when an HD flag is set (`0x6F532D7B`). Job submitted with `0x6F1ECD84` | disassembly | V for constants, I that these are the live-view sizes |

## 2. Live-view frame buffers

| Fact | Evidence | Label |
|---|---|---|
| Fixed memory map, built at boot by `0x6F1FFB86`: group g has N buffers at base + i*size; lookup by id (g<<8 \| i+1) with `0x6F200057` (group table pointer 0x6018A880) or "take a free one" with `0x6F1FFFB4` | init code; `udf00 imm,dN` is used as multiply (consistent with every use, e.g. y*320 in §3) | V for the code, I for udf00 = mul |
| Group 15: 2 x 0x3F4800 at **0xAE637000, 0xAEA2B800**. Group 16: 1 x 0x3F4800 at **0xAE242800** | init 0x6F1FFC58, 0x6F1FFCEB | V |
| These three are the live-view display buffers: table `0x6F595BE0` = {0xAE637000, 0xAEA2B800, 0xAE242800}, next-index table `0x6F595BD4` = {1, 2, 0}, current index u32 **0x6025D664** | `0x6F535792` (current address), `0x6F53577A` (advance) | V |
| **Flip**: `0x6F5357A4` (when byte 0x6025D68A = 0) calls `0x6F520945(table[idx])` at **0x6F5357BD**, then advances the index. Called from 7 sites 0x6F53038F–0x6F5308E1 (frame-completion paths of the mov module) | disassembly | V |
| `0x6F520945` passes the address to the VSC driver request API `0x6F51B52D` (request block 0x6025AF60, mode 8) and enables with `0x6F51B5D5(1, 0x20)` | disassembly | V for the calls, I that this programs the image plane |
| The job that fills a display buffer takes its write address from `0x6F535792` (`0x6F53201C`, also 0x6F5321F4, 0x6F532F60) | disassembly | V |
| Buffer size 4,147,200 B = 1920 x 1080 x 2: sized for HD YC 4:2:2 | arithmetic | I |
| Frame size in live view on the LCD: 640 x 480 (from the job constants above); stride and format (interleaved YC 4:2:2, or planar) | – | **U** |
| 0xA… addresses are the uncached alias of SDRAM (as on the E-PM2) | EPM2Mod notes §16.1 | I |
| Other fixed groups that look like image buffers: group 8 3 x 0xC0C000, group 9 3 x 0x188C40, group 10 3 x 0x1818000, group 23/24 1 x 0x3F4800 (0xADE4E000, 0xAC9209C0) | init code | V for the map, U for their use |

## 3. Display / OSD path

| Fact | Evidence | Label |
|---|---|---|
| Display controller "VSC" registers at **0x9BE00000–0x9BE00264** (154 words), pointer table in RAM 0x6018B0E8 (data image at ROM 0x6F343A08, RAM = ROM - 0xF1B8920 for this region). Shadow copies at **0x60256A4C + offset** | table at 0x6F343A08; dump `0x6F51C6A2` prints base 0x9BE00000 and names (strings 0x6F58D7F2–0x6F58ECF3) | V |
| Register names: CTRL1-3, INTEN 0x0C, INTST 0x10, DMA1–26 (0x14–0x78), AREA1–24, RSZ1–34, BG, IMGPLANE1–4 (0x168–0x174), OSD1–6 (0x178–0x18C), GAM, HIST1–3 (0x1E0–0x1E8), HILIGHT1–4 (0x1EC–0x1F8), LINECNT, LPF1–6 (0x204–0x218), OSR1–5, ROT1–4, plus "VL…" copies at 0x1C20–0x1E28 | dump strings | V |
| Sub-blocks at 0x9BE002C0, …300, …340, …400, …600, …800, …A00, …C00, …D00, …E00, …1000 (palettes / LUTs?) | RAM table 0x6018B5DC | V for addresses, I for purpose |
| GUI OSD planes: OSD8, OSD16, OSD256, each **960 x 720**, 2 buffers each. OSD8 = group 0x11 (2 x 345,600 B at 0xAF0E8800), OSD16 = 0x12 (2 x 345,600 B at 0xAF03FC00), OSD256 = 0x13 (2 x 691,200 B at 0xAEEEE400): 4 bpp, 4 bpp, 8 bpp | `osddraw` init 0x6F52DC0D–0x6F52DC97 takes ids 0x1100/0x1200/0x1300 (counts 2,2,2 at 0x6F594D72); bounds 960 / 720 at 0x6F52DF05–0x6F52DF40 | V for groups, sizes, bounds; I for bpp (from size) |
| 960 x 720 = 3 x the LCD's 320 x 240; the VSC scales the OSD | – | I |
| `osddraw_exec` (0x6F52DE6E, jump table 0x6F5951A4, 30 commands): TMP_GET/PUT/DELETE/PASTE, RECTANGLE, TEXT, CHARACTER, PICTURE, BOXWRITE, AREA_COPY. The draw routines fill a request block (stride 960) and post it (`0x6F529C93` → `0x6F52ADCA`); whether the pixels are then written by the CPU or a 2D engine was not traced | disassembly | V for the API, U for the back end |
| **Face-frame plane** (the CPU-drawn overlay): `0x6F52F2C5(d0 = buffer id, d1 = count ≤ 8, a0 = boxes {x,y,w,h} u16, a1 = palette index)` clears 19,200 words (76,800 B), checks x+w ≤ 320, y+h ≤ 240, writes 2-pixel-wide rectangle edges byte by byte with stride 320 | disassembly 0x6F52F2C5–0x6F52F4xx; strings "OSD FaceDraw: …" | V |
| Its buffers: group **0x1F**, 2 x 0x12C00 at **0xAEE20000 / 0xAEE32C00**, ids in u16[2] at 0x6026676A, current index byte 0x6018C360 (toggles 0/1) | `0x6F56B8D0` (allocates with 0x6F1FFFB4(0x1F00)), `0x6F56B8FE` | V |
| Flip: `0x6F520F17(2, id)` → `0x6F200057(id)` → `0x6F5221B0` → `0x6F51B73F` → `0x6F51B17C`, which writes the address to **VSC DMA8 (0x9BE00030)**, then `0x6F51B5D5(1, 8)` | disassembly | V |
| Palette index 0 = transparent ("PaletteNo.0" error string 0x6F5950FE) | string | I |
| Face task: loop `0x6F56B6F5` (wait `0x6F56BAD9`, then draw + flip). Per detection result, not per LV frame | disassembly | V for the loop, I for its trigger |
| Live histogram: done by the VSC (HIST1–3, task strings `disp_histogram_*`, "TFT HIST EVENT WAIT ERROR", data via 0x6F51C342) | strings, register names | I |
| Highlight/shadow warning in the VSC (HILIGHT1–4, "[disp]hilight mode error" 0x6F515AB6) | strings | I |
| Grid lines, level gauge: drawn through osddraw into the GUI planes | not traced | U |
| VSC interrupt dispatcher `0x6F517684`: reads INTST, table of 13 entries {mask, one-shot, callback} at 0x6018AFD4; register with `0x6F516FAF(index, one-shot, callback)` (API 0x6F51B62C); bits 0/1 have direct setters 0x6F51B636 / 0x6F51B63E; an extra callback pointer 0x602581A0 (setter 0x6F517049) | disassembly | V for the mechanism, U which bit is vsync |

## 4. Hardware that could give edges

| Fact | Evidence | Label |
|---|---|---|
| No line/edge art filter in live view. The mov debug command "art" lists `4 : SENGA` (line drawing), but case 4 only prints the name; the real filters set setting 0xC011 to 69 (Fantastic Focus), 70 (Pop Art), 75 (Fisheye), 73 (Toy Photo), 74 (Rough Monochrome) via `0x6F1C044E` | 0x6F534637–0x6F5346D7 | V |
| Contrast-AF unit: three HPF channels plus a vertical one with programmable coefficients (k0–k3, init), cut-offs, `hpf_magnitude`; works on Bayer data (`bayer_af_w/h`) inside a window (`y_area`) with sub-areas (`single_area[]`); logs give AF[0..2] (left, centre, right) per lens step | strings 0x6F30D176–0x6F30E303, 0x6F311675–0x6F3116D8, 0x6F313D71, 0x6F30DA00 | V for the strings |
| It gives sums per area, not a per-pixel image | log layout | I |
| Its register block and data address | – | U |
| Magnified view exists (x5, x7, x10, "LV DISP ZOOM", `mode_through_zoom`) | strings 0x6F313C81–0x6F313CC8, 0x6F312F4B | V for the strings; path not traced |
| Sharpening / edge enhancement stage applied to live view | no named stage found ("sharp", "enh", "edge" give nothing relevant) | U |
| VSC LPF1–6 (display filter) and HILIGHT (threshold marking) exist. Using them as "high-pass + threshold" would change the whole picture, not overlay it | register names only | I, speculative |

## 5. Candidate per-frame hook points

| Candidate | What it gives | Label |
|---|---|---|
| **H1: the call at 0x6F5357BD** (`dd` call d32, 7 B: `call 0x6F520945,[d2],28`). Retarget to new code that gets d0 = address of the frame about to be shown, works, then calls 0x6F520945 | a finished frame, before it is displayed | V for the bytes, I for "finished" |
| H2: the face task (0x6F56B6F5 loop) as a model: a task that draws into the 320 x 240 plane and flips it | a ready draw-and-flip path, own stack, outside the frame path | V |
| H3: a VSC interrupt callback via `0x6F516FAF` | runs per display event, interrupt context | V mechanism, U which bit |
| Who runs the 7 callers of 0x6F5357A4 (the mov task or an interrupt) | decides whether heavy work may run in H1, or must be posted to a task | **U** |

Suggested shape (I): H1 only records the frame address and signals a small peaking task; the task reads the
frame (luma only, every second pixel/line to reach 320 x 240), marks pixels whose gradient is over a threshold,
and writes palette indices into a face-plane-sized buffer flipped with `0x6F520F17(2, id)`. EPM2Mod measured a
CPU loop over 640 x 480 x 3 bytes at 40 ms or more on the E-PM2 (uncached reads); 320 x 240 luma is about a
twelfth of those bytes.

## Open questions

1. Live-view frame format in the display buffers: interleaved YCbCr 4:2:2 or planar, stride, and the active
   size on the LCD (640 x 480 is the best guess). Probe: dump 0xAE637000 to card during live view, or trace
   `0x6F51BA39` (the image-plane request handler) to the IMGPLANE/DMA registers it writes.
2. Context of the flip `0x6F5357A4` (task or interrupt); trace the 7 callers back to their entry.
3. Can the face plane be shown while face detection is off, and does it conflict with it? `0x6F5220CB(2)` gates the
   flip; not read.
4. The face plane's palette (VSC sub-block at 0x9BE00400..?) and transparency of index 0.
5. Frame rate of live view (sensor VD period); only the 60 ms mov wait time-out is known.
6. Which VSC interrupt bit is vsync (table 0x6018AFD4).
7. Whether a cached alias of the frame buffers can be used for faster reads (cache invalidation cost).

## Method notes

- Strings with addresses, an xref scan for 4-byte absolute addresses, and a call index built from a full
  `objdump` of block 0. Scratch scripts: `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/ep1-lv/` (`xref.py`, `who.py`, `calls.py`, `dis.sh`).
- RAM 0x6018xxxx initial values are in ROM at RAM + 0xF1B8920 (checked on the VSC tables); RAM 0x601Fxxxx is
  filled at boot, not copied.
