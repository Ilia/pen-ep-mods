# E-P1 1.4 (BODY 2.5): can the firmware run faster? Static study (2026-12-07)

This was a read-only study by an Opus agent at high effort, tracked as GitHub issue PF-01. It used:
- **Stock block 0** of `firmware/OLY_E_068_1402_0000_0000.BIN`, decoded with `tools/oe.py`. Runtime address =
  0x6F191420 + offset.
- **The v25 image**, rebuilt with `tools/make.py`, to read our own stubs.
- **Disassembly** with `mn10300-elf-objdump -m am33-2`.

Labels: **V** read from the bytes or disassembly, **I** inferred, **U** unknown (needs a camera measurement).

## Short answer

There is **no meaningful speed-up** where people usually look:
- **SD bus:** already at the fastest mode the hardware has.
- **CPU, PLL and cache:** set up outside the update file.
- **Code location:** all code already runs from RAM.

The real time goes into four places. Three of them are our own additions or choices of look data.

1. **Start-up.**
   - The stabiliser start-up check. 2.5 already skips it with IS OFF.
   - The power-on sensor cleaning (SSWF) state: found, but its driver is not traced.
   - SD card initialisation, whose timing is set by the SD spec.
   - About 4.2 MB of code copied from flash at every start. The amount is fixed.
2. **Film-look saves.**
   - Any look on the **buffered post-pass** pays three extra costs:
     - a develop to a buffer;
     - a CPU pass over 12 MP of *uncached* memory;
     - a second encode.
   - That covers ART2 (Soft Focus), ART5 (Grainy/TRI-X) and any slot with a vignette.
   - Part of this can be avoided with **look-file data alone**.
3. **No bursts with film looks.** This is our own 2.3 block, which is only needed for buffered-path looks.
   - Re-allowing bursts for direct-path looks is the biggest throughput gain available.
   - The risk is file corruption, which has been seen once already, on the buffered path.
4. **Focus peaking in MF.** It makes about 96 k uncached memory accesses on every second pass.
   - This is our only per-frame cost that is not negligible.
   - Whether it costs frames is unknown (U).

Everything else we add costs tens of instructions per call (V counts), with no measurable effect (I):
- the mov-task hook when idle;
- the IS mask;
- the Exif hook;
- the getter redirects;
- the IBIS boot stub.

## Ranked opportunities

Risk codes: B brick/recovery, C file corruption, D dust or hardware wear, H heat or battery.

| # | Candidate | Expected gain | Risk | Effort | Label |
|---|---|---|---|---|---|
| 1 | **Measure first**: camera timings M1–M4 need no build; M5 is a timing-probe build | Turns every U into a number and decides #3–#6 | None beyond a seg-B hook | S–M | – |
| 2 | **Fast saves from data alone**: (a) put looks that need speed in direct-path slots ART1/3/4 without a vignette, e.g. a "TRI-X fast" look (wheel −128, no grain) in ART3/4 instead of the Grainy slot; (b) vignette tables with a flat (1024) centre | (a) saves like a plain JPEG instead of a buffered pass (I); (b) roughly halves the CPU vignette pass when entries 0–8 are 1024 (I) | None | S | V path, I time |
| 3 | **Bursts back for direct-path looks**: codes 70–72 whose loaded look has no vignette, and the P/A/S/M looks that map to them | Bursts with LEICA M, ORANGE & TEAL, EVERYTHING and SD looks without a vignette | C (the rc2 truncation was on the buffered path; direct-path bursts are untested) | M | V rules, I safety |
| 4 | **Peaking: store only changed cells**, using a 2.4 KB cached shadow of the 160×120 grid; or fewer loads; or redraw every 3rd pass | Cuts about 38 k uncached stores per drawn pass down to the changes. Matters only if MF live view drops frames | Low (seg B, recovery-safe) | S–M | V cost, U effect |
| 5 | **Faster vignette apply**: rewrite the loop at 0x6F1ED8FA, or run it through the cached alias with a D-cache write-back before the encode | Maybe 30–60 % of the pass (I); ms U | C, not B | M–L | U |
| 6 | **Skip or shorten the power-on sensor cleaning** (`apppwron::sensor_cleaing`) | U; only helps if it is on the critical path to live view | D; seg A, so recovery-safe | M | V state, U driver |
| 7 | SD card choice (no code) | The firmware already uses 4-bit 50 MHz when the card supports CMD6 HS | None | – | V |
| 8 | SD host clock, UHS, FAT changes | **None**: no faster divider exists, UHS needs 1.8 V hardware, FSInfo is already used | **B** (this is kernel-range code the card updater uses) | – | V/I |
| 9 | CPU PLL, clock, cache | **None from this file** (not set here) | B/H | – | V negative, I |
| 10 | Live-view frame rate, contrast-AF loop | **None safe**: AF evaluates once per sensor frame, so it is bound by sensor readout | H/C, AF hunting | L | I |
| 11 | Menu/UI latency | None found. Overlay features (DPOF, USB, …) load up to 200 KB from flash on first use | – | – | V/I |

## 1. Start-up (power-on to live view)

| Step | Where | Size or cost | Label |
|---|---|---|---|
| IPL (flash below 0x40060000, not in the file) | – | U; this is where the PLL, SDRAM and cache are set up | I |
| Reset copies the **kernel range 0x6F1A0000–0x6F34A000 (1,744,896 B)** via 0x6F19B569, called from 0x6F1915BC; then 1,440 B (0x6F1915DA) and a **128 KB** adjustment (0x6F1915FB). The flash controller at 0x8001E4xx is polled per page (0x6F19B4CC–0x6F19B562) | about 1.87 MB | V sizes, U time |
| `Usr`/`uS2` 0x6F1BAC82: IS setter, synchronous prm load, **39 task creations** (0x6F1BBAB0), update decision 0x6F1BB018 | – | V |
| `uS2_2` copies **seg A 1,525,840 B + seg B 788,524 B** via the flash-service task (0x6F1BE54D → queue 0x226680B8, option 259) | about 2.3 MB | V sizes, U time |
| App power-on state machine (`apps_poweron` 0x6F3B555E): `damage_state` (event 0x040B0080 → 0x6F3B5DC4) and **`sensor_cleaing`** (event 0x040B0094 → 0x6F3B5E28, state 109). The app posts it at 0x6F3BBADB, after which 2000 goes to 0x60243EEC | U | V handlers |
| BC (stabiliser) start-up check, request 1 (0x6F1E6103 → 0x6F1E86AA). It runs **only if the IS type is 1** | U; skipped with IS OFF in 2.5 | V gate |
| SD init, FAT mount, LOOKS loader | see below | V/U |

**Flash copy.**
- About 4.2 MB is copied from flash at each start. At an assumed 10–20 MB/s that is 0.2–0.4 s (I).
- It can't be reduced: the copy lengths are linker constants.
- **Our new code adds no copy time**, because the free space we use lies inside the copied ranges (V).

**Fixed waits.** These use the kernel delay `0x6F1A0441(d0)`, service 24. It has 122 call sites, 46 of them with a value of `1`.

| Site | Wait | What | Change? |
|---|---|---|---|
| 0x6F22C2F5 | 15 | SD power-on ramp | No: required by the SD spec, about 10 ms at best |
| 0x6F22C331 | 18 | SD power-off | Not on the power-on path |
| 0x6F22C7AA–0x6F22C7ED | `2` × up to 160 | ACMD41 loop (0x769, HCS 0x40000000 if CMD8 answered, window 0x00300000) | No: it exits as soon as the card is ready (V) |
| 0x6F1BA9CD | 60 | debug-shell task start | Off the critical path (I) |
| 0x6F1BCD47 | 6 | loop on (0x60192030), next to the IS setter | U |

The tick unit of 0x6F1A0441 is unknown (U). It is probably milliseconds: 160 × 2 ms matches the ACMD41 timeout in the
spec.

**Our start-up additions.**
- **IBIS boot stub** (0x6F1B4800):
  - It makes one settings-getter call, which is hashed by `tag>>4` (0x6F1BFB67, table 0x60192114). That is about 50
    instructions (V).
  - With IS OFF it *removes* the BC check. The v15 test log already notes "Start-up is faster than before".
- **LOOKS loader** (0x6F1B3000):
  - It runs once in the **mov (live-view) task**, after the mount flag 0x602090CC is 1.
  - It makes up to 6 synchronous whole-file reads (2 sectors each), plus a walk of the `LOOKS` directory.
  - Live view probably doesn't draw meanwhile (I). The cost is tens of ms, once (I, U).

**Card mount.**
- FSInfo is read at mount (V): 0x6F224943 checks `RRaA`/`rrAa`/0xAA550000.
  - The free count (+488) and next-free hint (+492) are stored at 0x602090C0/0x602090C8.
  - FSInfo is written back at 0x6F2249B0.
- So no full-FAT free-space scan is needed (I).

**Sensor cleaning (SSWF).**
- The app state was found (above). The driver was not: there are no SSWF or dust strings.
- PTP `X3C_SelfCleaning` (0x6F3A07C1) goes through generic GUI calls.
- Whether live view waits for the cleaning is unknown (U).
- Measure it (M1) before any build. Skipping it gives up dust protection.

## 2. Shot-to-shot and card write

**The SD bus is already at the hardware's best mode (V).**

- **Host:** TMIO-style. The wrapper/DMA is at 0x9A000000 and the core at 0x9A002000. Register names are at
  0x6F307963…0x6F307CA3.

  | Register | Offset |
  |---|---|
  | CMD | +0 |
  | ARG | +8/+C |
  | SECCNT | +0x14 |
  | INFO1/INFO2 | +0x38/+0x3C |
  | **CLK_CTRL** | **+0x48** |
  | SIZE | +0x4C |
  | OPTION | +0x50 |

- **Init sequence** (0x6F22C100…0x6F22CA00):
  - CMD8 0x80000408/0x1AA.
  - ACMD41 0x769, with HCS set for SDHC.
  - ACMD51 0x473 (SCR); CMD6 is sent only if the SCR spec version is above 0.
  - **CMD6 0x80001C06 with arg 0x00FFFFF1, then 0x80FFFFF1**: this switches to High Speed (0x6F22C92D–0x6F22C9A2).
    The speed index is 2 before the switch and **3 after a successful switch** (0x6F22C9A2).
  - **ACMD6 0x446 with arg 2 = 4-bit bus**, with OPTION bit 15 cleared (0x6F22B675).
  - CMD16 0x410/512, ACMD13 0x44D, ACMD42 0x46A.
  - The multi-block flag 0x2000 is set when the block count is above 1 (0x6F22B7BC).
- **Clock table** at 0x6F307E74, entries `{div, sel, timeout}`:
  - `{0x20,0,3}`, `{0x01,0,8}`, `{0x00,0,9}`, `{0x00,1,10}`.
  - 0x6F22B63B writes `CLK_CTRL = div | sel<<10 | en<<8` (V).
  - In TMIO coding, 0x20 is /128, 0x01 is /4 and 0x00 is /2. Bit 10 bypasses the divider (divide by 1) (I, Panasonic
    UniPhier family).
  - Since /128 gives at most 400 kHz, the host clock is at most 51.2 MHz. That gives **400 kHz for init, 25 MHz
    default, 50 MHz high speed**.
  - Index 3 is the top entry and undivided, so **there is no faster setting** (V).
- **UHS-I** needs 1.8 V hardware (I).
- **Recovery risk:** this code is on the card-recovery path. The updater (0x6F1EBD32/0x6F1EBE25) uses the same layers.
  So the risk is B, with no upside.

**FAT.**
- The whole-file write is command 0x71 (0x6F2259DE): delete, allocate, write, then the directory entry.
- It uses the FSInfo next-free hint. There is no sign of a slow strategy (I).
- How the image writer chunks its writes was not traced (U).

**Buffered post-pass** (from `vignette.md`, re-checked):

- **Direct path:** codes 70–72 (ART1/3/4) without a vignette get one hardware develop and encode.
- **Buffered path:** 69 (ART2) and 74 (ART5) always, plus any slot with a vignette.
  - It develops to **0xA1C0D260 (uncached)**, does the CPU work, makes the previews, then encodes again.
  - Grainy adds a texture and a blend at 4032×3024.
- **Apply loop** (0x6F1ED8FA):
  - 1,524,096 entries at 12 MP.
  - An active entry takes about 100 instructions, 8 multiplies, 4 uncached loads and 4 stores.
  - An entry whose two gains are both 1024 takes about 12 instructions.
  - The map is rebuilt (about 95 M instructions) only after a change of code, size or aspect.

**Gains from look data alone (I, strong):**

- **Flat vignette centre:**
  - The table index is about 24.2·(r/R)². An entry takes the fast path when `table[idx+1] ≥ 1024`.
  - For 4:3, the share of the image inside ρR is about 1.64·ρ² (for ρ ≤ 0.6).
  - With entries 0–8 at 1024 (flat out to ρ ≈ 0.6), about 60 % of entries take the fast path, against about 20 % for
    the stock table (entries 0–2). The apply time is roughly halved.
  - Make this the look-file tool's default.
- **Look placement:**
  - ART2 and ART5 always take the buffered path.
  - A grain-free black-and-white look (wheel −128, like the MONO test file) in ART3 or ART4 saves like a plain JPEG.
  - So offer two TRI-X looks: "TRI-X (grain, slow)" and "TRI-X fast".

**Code changes (U):**
- No cache-maintenance routine was located: block 0 never accesses the AM33 CHCTR register at 0xC0000070 (V
  negative). So a cached apply loop is not ready to build.
- A tighter loop would replace stock still-path code. The risk is C, not B.

**Bursts with looks:**

- **Stock** blocks sequential shooting only for codes 69/73/74 (`burst-block.md`, item 2053 rules 0–2 and 22–24, V).
- **v25 blocks all looks** with 12 P/A/S/M rules plus 6 rules for ART 70/71/72 (op 0x1A23E0, V).
  - The reason: a loaded vignette moves 70–72 to the buffered path, where rc2 truncated every second RAW at
    1,449,472 B (V, test log).
- **Candidate:** a rule-condition getter that returns "buffered path" by reusing the existing `VH` predicate
  (0x6F1B3EC0).
  - Rule conditions are `{u16 item, u16 value, ptr getter}` (V), so this is data plus a few bytes.
  - The risk is C until RAW+JPEG bursts in each slot pass `photo_check.py`. **Direct-path bursts with our tables have
    never been tested.**

## 3. Live view and AF

- **The mov task** waits on 0x0AD7D861 with time-out (0x6025D328) = 60 in live view (V; unit U). Our hook runs on
  each wake-up.
- **AF:**
  - AF statistics are latched once per sensor frame (frame-end IRQ 0x10000, `focus-af.md`, V). So AF speed is bound by
    the sensor readout and the lens.
  - Scan-speed parameters exist only on debug paths ("Lens Scan Speed --> speed [0-9]"). Changing them risks hunting
    (I).
  - The E-P3's faster AF came with a faster sensor readout (I, public information).
  - **No safe gain.**
- **Live-view frame rate:** unknown (U). The only frame-rate strings are the movie ones (15/30/60 fps).
- **Pin Hole live view:** its 180/230/470 ms cap was already removed in v22 (V).

## 4. Our hooks: cost per call

| Hook | When | Cost | Label |
|---|---|---|---|
| 0x6F52FB4E → SD trampoline 0x6F1B3000 | Every mov pass | After the one-time load: 1 uncached byte load, a compare and a call/ret (about 10 instructions) | V |
| → peaking trampoline 0x6F1B1F20 | Every mov pass | Getter for setting 264 (about 50–80 instructions) plus byte compares | V |
| **Peaking draw** 0x6F1B2029–0x6F1B20AD | MF + live view + PEAKING not OFF, every 2nd pass | 19,200 cells × about 22 instructions ≈ 420 k instructions; **57,600 uncached byte loads** from the live-view buffers 0xAE637000/0xAEA2B800/0xAE242800 (table 0x6F595BE0) and **38,400 uncached halfword stores** to the plane at 0xAEE20000 | V counts, U time |
| IS mask 0x6F350C34 → 0x6F1B4840 | Per UI status read (6 callers) | One extra getter call | V |
| Exif ImageDescription hook (2.6 FL-08) 0x6F567151 | Per Exif or ORF header | About 50 instructions | V (study) |
| Route-A and per-slot getter redirects | Per shot or parameter read | Tens of instructions | V |
| IBIS boot stub | Once | One getter call | V |

**Peaking cost:**
- Assuming about 10–30 cycles per uncached access (I) and a 100–200 MHz CPU (U), one drawn peaking pass takes about
  5–30 ms inside the mov task.
- Possible reductions, in order:
  1. A shadow bitmap, storing only the cells that changed.
  2. Fewer loads.
  3. Using the redraw counter (0xAF1B1F11) to draw every 3rd pass instead of every 2nd.
- Only worth doing if M3 shows dropped frames.

## 5. CPU, clock, cache, memory

| Question | Answer | Label |
|---|---|---|
| PLL and clock registers | Not in this file. The reset code at 0x6F191420–0x6F191665 only sets the vectors, sp and BSS, and copies code. The "pll" strings belong to the WM8980 audio codec (0x6F599A1A) | V negative, I |
| Run-time throttling | None found; the kernel idle is `set_proc_0_sleep` only | V strings, U |
| Cache mode | Block 0 never accesses CHCTR (0xC0000070) | V negative, I (set by the IPL) |
| Address aliases | 0x6… cached, 0xA… uncached (`SDRAM_BASE_CACHE/NOCACHE`); flash at 0x4…/0x8… (0x6F1A53AB `xor 0xC0000000`) | V |
| Where hot code runs | **RAM**: the kernel at reset, seg A/B via uS2_2, and overlays 0x6F625200/0x6F650E00 loaded on demand via 0x6F1BB410 | V |
| Hot data | The live-view buffers, the plane and the art buffer are used uncached. That is correct for buffers shared with hardware, but slow for CPU passes | V/I |

Overclocking and cache-policy changes are not possible from this file, and would risk heat, instability or a failed
boot. **Not recommended.**

## 6. Measurement plan (M1–M4 need no build)

**Tools:**
- A phone filming at 240 fps, aimed at the LCD and the card lamp.
- The phone's microphone: the shutter sound gives ms timing.
- A stopwatch on another screen as a moving target.
- `tools/photo_check.py`, for file integrity only. EXIF DateTime has 1 s resolution and the Exif template has no
  SubSecTime (I), so file times are too coarse for timing.

**Tests:**
- **M1 start-up:** 10 runs per case, with the camera off for at least 10 s before each. Time from the power switch to
  the first live-view frame, and to shots-remaining being shown. Cases:
  - (a) v25 with IS OFF vs ON;
  - (b) no card vs a card;
  - (c) `LOOKS` folder present vs renamed;
  - (d) a 2–4 GB card vs a full 32 GB card;
  - (e) kit lens vs manual lens vs body cap.
- **M2 saves:** time from the shutter sound to the card lamp going off.
  - Shots to time:
    - a single LF JPEG;
    - RAW+JPEG;
    - ART1 without a vignette file, with one, and with a flat-centre table;
    - ART2, ART5 and ART6.
  - P-mode stock burst: frames until the buffer is full, and lamp-on time.
  - Use two cards, an old class 4/6 and a modern UHS-I, both benchmarked on the Mac. In-camera MB/s = bytes ÷ lamp-on
    time.
- **M3 live view:** film the LCD at 240 fps while it shows a stopwatch, and count distinct frames per second. Cases:
  - P mode;
  - MF with PEAKING OFF vs R;
  - ×7 magnify;
  - each ART slot.
- **M4 AF baseline:** half-press to the focus-confirm beep, 10 runs.
- **M5 timing probe (needs a build):**
  - A seg-B diagnostic on the 2.6 stage-0 framework, showing digits on the overlay.
  - It times reset to the first mov pass, a peaking pass and a vignette apply.
  - It needs a free-running timer, which is not located yet (U).

## 7. Ruled out

- **SD:**
  - Clock above 50 MHz, UHS and bus width: already at the maximum (V).
  - Card-init waits: bound by the spec, and they exit early (V).
- **FAT free-space scan at mount:** FSInfo is used (V/I).
- **Code running from flash:** none (V).
- **Our hooks other than peaking:** negligible (V).

## Unknowns, in order of impact

1. The CPU clock and SDRAM latency. Every ms figure above depends on them.
2. Whether the sensor cleaning and the BC check are on the critical path to live view.
3. The live-view frame rate, and whether peaking costs frames.
4. How the image writer chunks its writes, and the real in-camera MB/s.
5. The tick unit of 0x6F1A0441.
