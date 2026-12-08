# Spec: issue #118 (PF-01), firmware performance: where the time goes, a timer probe (`e-p1-v26-perf`, `-perfw`, `-perfk`), and which speed-ups are safe

Issue: https://github.com/Ilia/pen-ep-mods/issues/118 (PF-01 "Firmware performance: start-up, write speed and live view", P2). Earlier study: `research_notes/E-P1 performance/README.md` (2026-12-07). Date 2026-12-09. Static research. Nothing built, flashed or run on the camera. Nothing in the repo was changed except this file.
Labels: **V** read from the bytes (address given) or from a camera-passed note, **I** inferred, **U** needs a camera measurement or an owner decision.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`, block 0 = `build/OLY_E_068_1402_0000_0000/b0.bin`. Base for the probes = the 2.6 release `builds/e-p1-v26.json` (pinned, camera-tested 2026-12-08), never edited.

**Framing (owner, 2026-12-07):** features are built into the firmware; there are no runtime plugins in 2.x. The probe is a **diagnostic build** (status `probe` in #84's table), a client of #84 (C layer, tick registry), #86 (overlay PROBE widget) and #88 (`sd_put`), optionally #95 (`log_ev`) and #90 (stage timing). It is never part of a release.

## 0. Verdict

| Question | Answer |
|---|---|
| Feasible? | **Yes for measuring, and the missing piece is found.** A free-running timer exists: `get_time()` at **0x6F2A4326** (V) reads the 30-bit down-counter at MMIO **0x99200050** and returns `0x3FFFFFFF - reg`. It has 135 call sites in stock (V), so reading it from our code is the stock way. The PF-01 study said "not located"; this spec locates it. Unit is most likely 1 microsecond (I, section 2.1); step T0 below proves it. |
| Speed-ups? | **Only after the numbers.** The PF-01 conclusion stands: nothing safe is left in SD clock, CPU clock, cache or code location (V negative). What this spec adds is the way to decide #3-#6 of the issue table with real milliseconds, and a rule for how large the #89 seg-A raise may be (section 6). |
| Does it need hardware facts we lack? | Three, all answered by the probe: the timer unit (U), the CPU-bound share of the boot copy (U), and the real MB/s of the card path (U). The image writer's own chunking stays **U** unless the optional kernel tap (stage K, owner decision) is approved. |
| Effort | **M** for P0 (about 1.5 KB of C and 60 B of asm, one flash). P1 (SD write bench) **S** on top of #88 stage B. K **S** but kernel range, owner decision D6. |

## 1. Goal and acceptance (from the issue)

| ID | Issue wording | Pass if (this spec) |
|---|---|---|
| AC1 | M1-M4 "need no build" | The owner can run section 3 with a phone and a stopwatch and fill the result table (section 3.3) without any new firmware. Each row says what number it gives and what it decides. |
| AC2 | M5 "timing probe on the 2.6 overlay" | `e-p1-v26-perf` shows, on the live-view overlay, the boot stamps T1-T3 and the first-pass stamps T4-T6, the per-pass period, and the cost of the SD, overlay-tick and peaking/zebra bodies (section 4.3). Timer unit proven in step T0. |
| AC3 | candidates #3-#6 get a go / no-go | Section 6 gives the threshold for each, from the probe numbers (thresholds are proposals, D8). |
| AC4 | "safe" | Probe is read-only: it writes no setting and no stock byte except the two `uS2_2` sites and the shared hook that stage 0 already owns. P1 writes only files under `PERF/` and only if that folder exists (opt-in, like #95 D1). Recovery path untouched (section 7). |
| AC5 | no regression | `docs/camera-checklist.md` rows 1-13 with the probe flashed; start-up time within noise of `e-p1-v26-s0` except the probe's own few microseconds. |

Non-goals: changing the SD clock, UHS, FAT, CPU PLL or cache (ruled out in PF-01, V negative); overclocking; a speed-up inside any kernel-range routine the updater runs (B risk, no upside found); anything in a release build. P0 and P1 change **no** behaviour of the camera.

## 2. Facts

### 2.1 The timer (new, all V from block 0 unless marked)

| Fact | Address | Label |
|---|---|---|
| `get_time()`: `call 0x6F2A47A4,[],0; ret [],4`. The leaf 0x6F2A47A4 is `mov (0x99200050),d1; mov 0x3FFFFFFF,d0; sub d1,d0; retf`, so it returns an **up-counting 30-bit value** (counter counts down from 0x3FFFFFFF). Uses d0 and d1 only. | 0x6F2A4326 (stub bytes `cd7e040000df0004`), 0x6F2A47A4 | V |
| 135 stock callers, **all** `call 0x6F2A4326,[],4` (127 `dd`, 8 `cd`), in about every task (boot, SD, watchdog, AF, UI) | scan of `b0.bin` | V |
| `get_period()`: returns the wrap constant **0x3FFFFFFF** (15 callers add it when `now < start`, the stock wrap rule). So elapsed = `(now - start) & 0x3FFFFFFF`. | 0x6F2A432E, 0x6F2A47B5 | V |
| Busy-wait helper `0x6F2A4336(d0 = start or -1, d1 = timeout)` loops on `get_time` until elapsed > timeout. Its callers use timeouts 10000 and 20000 (`2d1027`, `2d204e`) and small values (5-25) | 0x6F2A4336 (10 callers) | V values, **I** that the unit is microseconds (10 000 = 10 ms) |
| Stock compares an accumulated elapsed value with **1,000,000** (1 s) at 0x6F1BA45A and with **1,001,000** at the 1 s watchdog check 0x6F28F721 (a 1000 ms timer re-arm sits right under it, 0x6F28F77F) | 0x6F1BA45A, 0x6F28F721 | V compare, **I** unit = 1 us |
| Counter wrap at 0x3FFFFFFF = 1,073.7 s (17.9 min) if the unit is 1 us | | I |
| The counter is **started by `Usr` / `uS2`**: 0x6F1BACA5 `call 0x6F2A41EB` (timer-module init) -> 0x6F2A421F `call 0x6F2A47BE` (timer 5: reload 0x3FFFFFFF, start via 0x6F2A4678; enable word 0x99200058, config 0x99200054 = 128). So t = 0 is at that call, **after** the reset copy of the kernel range and the IPL. | 0x6F1BACA5, 0x6F2A41EB, 0x6F2A47BE | V code, **U** that nothing earlier started it |
| Software timers are separate: 0x6F29E528(kind, ms, cb, arg), kind 0 = 1 ms list, kind 1 = 10 ms list, 16 slots. They are one-shot countdowns, not a clock | 0x6F29E528, 0x6F29E574 | V |

Consequences: boot stamps count from `Usr`. Anything before (IPL, the reset copy of 1,877,408 B) is not seen by the timer; it equals (240 fps video, power switch to first live-view frame) minus (probe stamp T5) (I). The unit proof is camera step T0 (a stopwatch on a second screen against two readouts 60 s apart).

### 2.2 Start-up copies and the points the probe uses

| Step | Address | Size | Label |
|---|---|---|---|
| Reset copy 1: kernel range 0x6F1A0000-0x6F34A000 from flash 0x4006EC00 to 0xAF1A0000 via 0x6F19B569, call at 0x6F1915BC | 0x6F1915BC | 1,744,896 B | V |
| Reset copy 2: 1,440 B (call 0x6F1915DA); reset copy 3: 128 KB adjustment area 0x43DA0000 -> 0x6FFBA000 (call 0x6F1915FB) | 0x6F1915DA, 0x6F1915FB | 1,440 B, 131,072 B | V |
| `Usr` task: timer init 0x6F1BACA5, ..., decision `call 0x6F1EBB33` at 0x6F1BB018; no update: task `uS2_2` entry 0x6F1BB092 (never created on the update branch) | 0x6F1BAC82, 0x6F1BB018 | | V |
| uS2_2: `call 0x6F1BB875` at 0x6F1BB0A4 (flash service, prm load), then `mov 0x6F5CC82C,d2` at **0x6F1BB0A9** (`fcce2cc85c6f`) | 0x6F1BB0A9 | | V |
| Seg A copy: `mov 0x6F4BE850,d0` (imm32 at 0x6F1BB0C3), `add 0x90CB6000,d0` = length 0x174850 = **1,525,840 B**, src 0x80218C00 (block-0 offset 0x1B8BE0), dst 0xAF34A000, `mov 259,d1`, `call 0x6F1BE54D,[d2,a2],80` at 0x6F1BB0D0 | 0x6F1BB0C1-0x6F1BB0D0 | 1,525,840 B | V |
| Between the copies: `mov 0xAF50C000,a0` at **0x6F1BB0D5** (`fcdc00c050af`) | 0x6F1BB0D5 | | V |
| Seg B copy: len = d2 = 0x6F5CC82C - 0x6F50C000 = **788,524 B**, src 0x803DAC00, dst 0xAF50C000, same helper at 0x6F1BB0E5 | 0x6F1BB0E5 | 788,524 B | V |
| Start-up stub call `call 0x6F52072E,[],4` at 0x6F1BB0EA, replaced by every build since v23 with `call 0x6F1B1A00` (7 B) | 0x6F1BB0EA | | V |
| The copy helper 0x6F1BE54D builds a request on the stack, posts it to the flash-service queue 0x226680B8 and **blocks** for the reply (0x6F1A0551 / 0x6F1A04C5 / 0x6F1A04BA). One big synchronous RPC per segment | 0x6F1BE54D-0x6F1BE607 | | V |
| #89 M0 raises the seg A end to 0x6F4D0000: length 0x186000 = 1,597,440 B, **+71,600 B** (0x117B0; the memprobe README says 71,088, the subtraction gives 71,600) = +3.1 % of the uS2_2 copy (2,314,364 B), +1.7 % of all three boot copies (4,191,772 B) | 0x6F1BB0C3 | | V arithmetic |
| Total copied at every start: 1,877,408 (reset) + 2,314,364 (uS2_2) = 4,191,772 B, as PF-01 | | | V |

All uS2_2 sites are class **NORM** in `issue-6-stock-restore.md` 2.3: executed only on the no-update branch (the update path never loads A or B), so a bad stub there is recovered by the OK-held updater (I, as for 0x6F1BB0EA in 67 builds).

### 2.3 The file task, the SD layer and where each can be timed

| Fact | Address | Label |
|---|---|---|
| 0x6F1BC9E7 is the **generic** RPC client (d0 = queue, d1 = command, a0 = request) with **342 call sites** (V scan), not only the file task. File-task queue 0x22660EA5, cmd 0x71 write, 0x72 read, 0x67 mkdir | 0x6F1BC9E7; #88 2.1 | V |
| Timing the RPC itself from the stock side would need a kernel-range patch (0x6F1BC9E7 < 0x6F34A000, loaded on both paths) | | V |
| **Our own** `sd_put` / `sd_get` (#88, entry 0x6F341D40 / 0x6F341D48) are code we link: timing around them needs **no stock byte** | #88 4.1 | V design |
| Photo writes: PF-01 says the image writer's chunking was not traced; #88 2.1 says other tasks call the directory layer directly. So photo writes may **not** go through 0x6F1BC9E7 at all | | U |
| TMIO command start `0x6F22B77F`: sets ARG (0x9A002008/0C) and writes the command word to **CMD 0x9A002000** at **0x6F22B7E7** (`fc89 0020 009a`, 6 B, block-0 0x9A3C7); flag 0x2000 = multi-block when the count at (44,a0) > 1 (0x6F22B7BC). Every SD command of every writer (photo, loader, DPOF, updater) passes this one store | 0x6F22B7E7, 0x6F22B7BC | V |
| 0x6F22B77F is reached from the submit 0x6F22B6D3 (callers 0x6F22DC1B, 0x6F22DC73, 0x6F22DCD1) and from the IRQ handler 0x6F22B7F0 (next block), so the store can run in interrupt context | 0x6F22B6D3, 0x6F22B7F0 | V code, I context |
| The SD layer is kernel range and the updater mounts and reads the card through it (cmd 0x61 at 0x6F1EBD32, cmd 0x53 at 0x6F1EBE25) | | V |

### 2.4 The per-pass chain and the cost model

| Fact | Address | Label |
|---|---|---|
| Wrapper 0x6F52FB4E (9 B `3e5298fccc61d8d70a`, hook of every build since v23): replays 4 instructions, then **waits** with the mov-task time-out (0x6025D328 = 60 in live view) via 0x6F53652D. A "pass" = hook entry to hook entry = our chain + the wait + the event handling in between | 0x6F52FB4E-0x6F52FB8E | V |
| 2.6 release chain: `jmp 0x6F1B3000` -> `call 0x6F1B300C` (SD canary body) -> `jmp 0x6F1B1F20` -> `call 0x6F1B1F35` -> `jmp 0x6F1B5F00` (sa_body, 561 B: peaking every 2nd pass in MF, zebra, sensitivity) -> replay -> `jmp 0x6F52FB57` | `builds/e-p1-v26.json`, v26 bytes | V |
| Stage-0 chain (`e-p1-v26-s0`, camera-passed): `s0_lv` at 0x6F334200: `call SD_BODY` (0x6F1B300C), `call s0_tick`, `call PEAK_BODY` (0x6F1B1F35) only if the tick returned 0, replay 9 B, `jmp 0x6F52FB57` | #49 3.4; stage 0 README | V |
| PF-01 counts: peaking draw 19,200 cells, about 420 k instructions, 57,600 uncached byte loads and 38,400 uncached halfword stores per drawn pass (every 2nd pass in MF); sa-both2 adds about 12 instructions per cell for zebra and also runs the full loop in AF live view with ZEBRA on | PF-01 s4; screen-aids README | V counts, **U** time |
| Live-view buffer index 0x6025D664 (triple buffer; zebra and peaking read table[(idx+2) mod 3]) | #84 2.4 data cells | V |
| Tick registry: `SDK_PRE_TICK(fn)` runs `void fn(void)` once per pass before the owner tick; **no post-tick exists** | #84 3.3 | V design |

## 3. What can be measured without a build

The owner needs a phone filming at 240 fps, a stopwatch app on a second screen, a stock card and a fast card, and a Mac.

### 3.1 Methods (M1-M4 of the issue, tightened)

| # | Measure | How | Resolution | Decides |
|---|---|---|---|---|
| M1 | Power switch to first live-view frame; to "shots remaining" shown | 240 fps video of the camera and the switch, 10 runs per case: IS OFF/ON; no card/card; `LOOKS` present/renamed; small card/full 32 GB card; kit lens/manual lens/cap. Count frames. | 4 ms, switch bounce adds about 20 ms | Boot split (with the probe: reset copy = M1 - T5). Whether the card or the LOOKS folder is on the critical path. |
| M2 | Save time: shutter sound to card lamp off | 240 fps video + phone microphone. Cases: LF JPEG; RAW+JPEG; ART1 no vignette / vignette / flat-centre table; ART2, ART5, ART6; stock P-mode burst (frames until full, lamp-on time). Two cards, both benchmarked on the Mac. MB/s = file bytes / lamp-on time. | 4 ms | Cost of the buffered path (#2, #3, #5); real in-camera MB/s. |
| M3 | Live-view cadence | Film the LCD at 240 fps showing a stopwatch; count distinct frames per second. P mode; MF with PEAKING OFF / R; ZEBRA on/off; x7 magnify; each ART slot; AF live view with ZEBRA on (new in 2.6). | 4 ms per frame edge | #4 (peaking cost), the 2.6 zebra cost, LV rate. |
| M4 | AF baseline | Half-press to the beep, 10 runs | 4 ms | Nothing to change; baseline only. |
| M6 | **Burst rate from file times** | Shoot a 10 s burst, then read EXIF `DateTimeOriginal` (1 s resolution, no SubSecTime: V from PF-01) or the FAT time (2 s). rate = (N-1) / (t_last - t_first); error about +-1/span, so use spans of 10 s or more (+-10 %). `tools/photo_check.py` for integrity only. | 10 % at 10 s | Stock burst rate; whether a 2.6 look/aspect changes it. Cannot time single shots. |
| M7 | **Directory time field** | Read a DCIM directory entry of a camera-made photo on the Mac (`xxd`): byte 13 (creation time, 10 ms units) and the 2-s time words. If byte 13 is non-zero the files carry 10 ms creation stamps (U that stock fills it) | 10 ms | Whether file times can time bursts better than EXIF. |
| M8 | Card benchmark on the Mac | `dd` / Blackmagic style on the same card, 1 MiB and 8 MiB writes | | Upper bound for the camera (the camera is slower, FAT32 and 4-bit bus). |

### 3.2 What needs the probe

| Quantity | Why no build cannot give it | Probe field |
|---|---|---|
| Time from `Usr` to the first copy, seg A copy time, seg B copy time, hook time | not visible from outside; the screen is dark | T1, T2, T3 (section 4.1) |
| First mov pass, first live-view pass, first pass with the card mounted | only the 4 ms video says "first picture" | T4, T5, T6 |
| Pass period and its jitter; chain cost; peaking/zebra cost per pass | needs a clock inside the camera | section 4.3 |
| Real card write MB/s through the stock file layer | EXIF cannot time shots; the lamp gives +-10 % at best | stage P1 bench |
| Cost of the vignette apply stage per shot | only the busy bar is visible | optional #90 events |
| Time of every SD command of a photo write (chunking, busy gaps) | the image writer path is not traced | stage K only |

### 3.3 Result sheet (the owner fills it; the probe fills the right-hand column)

| Quantity | Camera, no build | Probe |
|---|---|---|
| Power switch to first LV frame (ms) | M1 | T5 (ms from timer start) |
| Reset copy + IPL (ms) | M1 - T5 | not visible |
| uS2_2 prep before the copy (ms) | | T1 |
| Seg A copy (ms), MB/s | | T2 - T1, 1.526 MB / that |
| Seg B copy (ms), MB/s | | T3 - T2, 0.789 MB / that |
| Card mounted at (ms) | | T6 |
| LV pass period (ms): min / avg / max | M3 | P0 line 7 |
| Peaking+zebra body (ms) | M3 difference | P0 line 9 |
| Write MB/s, 4 KB / 64 KB / 256 KB file via the file task | M2 (images only) | P1 lines |

## 4. Design

### 4.1 Boot stamps (stage P0)

Three new stamps and the existing start-up stub give four points. Each stub is entered by a `dc rel32` jump that replaces the stock instruction (the stub replays it), and uses d0 and d1 only (V: the next instructions rewrite d0/d1; a2, d2 and the stack are kept).

```
perf_t1:  call 0x6F2A4326,[],4        ; d0 = now
          mov d0,(PERF_T1)            ; fc 81 abs32, 0xAF alias, the only store
          mov 0x6F5CC82C,d2           ; replayed (fc ce 2c c8 5c 6f)
          jmp 0x6F1BB0AF
perf_t2:  call 0x6F2A4326,[],4
          mov d0,(PERF_T2)
          mov 0xAF50C000,a0           ; replayed (fc dc 00 c0 50 af)
          jmp 0x6F1BB0DB
```
`T3` is taken by `perf_init` (an `SDK_INIT` entry named `00_perf`, so it runs first in `s0_startup`, which stage 0 and #84 call from the existing start-up stub 0x6F1B1A00 that every build already wires at 0x6F1BB0EA). The stamp area starts as 0xFF (image fill), and no real stamp equals 0xFFFFFFFF (30-bit), so "not stamped" needs no flag.

| Stamp | Meaning | Derived |
|---|---|---|
| T1 | after `Usr` init, the decision, the flash-service call 0x6F1BB875, before the seg A copy | T1 = time since the timer started (about the whole `Usr` to `uS2_2` work) |
| T2 | seg A copy finished | segA = T2 - T1 |
| T3 | seg B copy finished (start-up stub entry) | segB = T3 - T2 |
| T4 | first mov-task pass (first `perf_pre`) | T4 - T3 = time to the app's first pass |
| T5 | first pass with live view on the LCD: 0x601F79AD == 1 and 0x6025D328 == 60 | first picture |
| T6 | first pass with the card mounted (u16 0x602090CC == 1, V #88) | mount time |

### 4.2 Per-pass stamps (stage P0)

`perf_pre` (registered `SDK_PRE_TICK(perf_pre)`, linker name `00_perf`, so it runs first) reads `get_time` and keeps:
- `period = (now - prev) & 0x3FFFFFFF` of consecutive passes **in live view only**, with last, min, max, sum and count;
- `idx_changes`: passes in which the buffer index 0x6025D664 differs from the previous pass. `idx_changes / passes` near 1.0 means a pass is about one frame; below 1 the pass loop is faster than the frames (U);
- the body costs, with a **post stamp**: the stage-0 rig has `s0_lv` in its own `entry.S` (a throwaway for this diag build, like ringprobe's); the probe adds `perf_mark(k)` calls between the calls of the chain. Marks: m0 before `SD_BODY`, m1 after it, m2 after `s0_tick`, m3 after `PEAK_BODY`. SD = m1 - m0, tick = m2 - m1, peak/zebra body = m3 - m2. D3: either that local `entry.S`, or add `SDK_POST_TICK` to #84 (6 B per entry, one loop); the diag build chooses the local file.
- the cost of the probe itself: two back-to-back reads at start-up, shown as `OVH`.

### 4.3 Screen (PROBE rect of #86: 8..208 x 40..168, scale 1, 33 columns x 16 rows; I, design)

| Line | Text (all times in ms with one decimal; 6 characters) | Source |
|---|---|---|
| 1 | `PERF e-p1-v26-perf T 123456789` | raw `get_time` now (step T0) |
| 2 | `T1 0123.4 A 0150.2 B 0080.1` | T1, segA, segB |
| 3 | `T3 0356.0 T4 0356.9` | T3, T4 |
| 4 | `T5 0612.3 T6 0460.0` | first LV, card mounted |
| 5 | `PASS 000123 IDX 000121` | pass count, index changes |
| 6 | `PER last 060.0` | last period |
| 7 | `PER min 016.5 avg 033.1 max 061` | period stats (max is the pass that ran the LOOKS loader, if it is slow) |
| 8 | `SD 00.01 TK 00.02` | last cost of `SD_BODY` and the tick |
| 9 | `PK last 012.3 max 018.4` | `PEAK_BODY` (sa_body) cost, only passes where it drew (cost above 1 ms) |
| 10 | `PK avg 005.1 n 000099` | mean cost and count of drawn passes |
| 11 | `OVH 0.003 CFG PK 1 ZB 1 MF 1` | probe overhead, settings seen (peaking colour, zebra, MF) |
| 12-16 | reserved for P1 (write bench) | section 4.4 |

The widget is `gfx_probe` of #86 (kind GFX, bit 6 PROBE, diag builds only). Until #86 exists the throwaway rig draws with stage 0's glyph routines as ringprobe does.

### 4.4 SD bench (stage P1, `e-p1-v26-perfw`)

Needs #88 stage B (the write canary `sdiow`: B1-B7) to have passed. Opt-in: runs only if `PERF/` exists on the card (the owner creates it on the Mac), once per boot, when `sd_idle(200)` is true.
- Job J8 `perf_bench`: for size in {4 KB, 64 KB, 256 KB}: `t = get_time; st = sd_put(&io); dt = get_time - t` into the stamp area; then `sd_get` of the written 4 KB file (read latency, as the LOOKS loader reads). Names `PERF/B004K.BIN`, `B064K.BIN`, `B256K.BIN`. Buffer = caller buffer, not `SD_BUF`: bytes from 0xAF5CD000 (RAM-only scratch of the large free region 0x6F5CC830-0x6F625200, U that it holds no live data in this build; D5). 512-aligned, uncached alias as the request needs.
- Output: P0 lines 12-16 show `W4K 0012.3 W64K 0045.0 W256K 0160.0` (ms) and MB/s; the same numbers are written once to `PERF/RESULT.TXT` (48 B + 4 lines of 24 B) so the owner reads them on the Mac without a photo.
- Optional: if #95 is built, `log_ev(0x60 + n, dt & 0xFFFFFF)` per measurement (event codes 0x60-0x6F are claimed here, section 9).
- 256 KB at 10-20 MB/s is 13-26 ms (I), which the 1 us timer resolves; larger tests are not possible with the 353 KB scratch run, so a sustained 8 MiB rate is not measured (D5: if it is wanted, four 256 KB files in a row give about 1 MiB).

### 4.5 Stage K (optional, owner decision D6): every SD command of a photo write

One stub at the TMIO command store **0x6F22B7E7** (6 B `fc890020009a` -> `dc rel32` + `cb`): `mov d2,(0x9A002000)` is the only place a command word reaches the card. The stub (about 40 B) stores `{get_time, d2}` into a 32 x 8 B ring with a wrapping index through the 0xAF alias, replays the store and jumps back. Output: the distribution of CMD words (CMD25 multi-block write, CMD12 stop, CMD13 status) and the time between them, which is the image writer's real chunking and busy gaps. It answers the one PF-01 unknown that nothing else can (unknown 4).
**Risk:** this is **kernel-range code that the updater also runs** (V 2.3): a faulty stub could break the OK-held recovery. It runs in IRQ context (I). Rules as #95 stage B: counter-only canary first (`perfkc`), fixed absolute addresses, no pointer from the stock side, owner decision before anything is flashed. Default: **not built** unless P1 and M2 disagree by more than 30 %.

## 5. Patch sites

Base: `builds/e-p1-v26.json` (the release) plus the ops of `builds/e-p1-v26-s0.json` (stage 0), merged with `tools/merge_specs.py` the way `e-p1-v27-probe1` merged ringprobe and memprobe. Stage 0 replaces two ops the release also writes (the start-up stub op 0x205E0, 23 B against the release's 18 B, and the wait-wrapper op 0x39E72E): declare `e-p1-v26-s0` as the `--take` part. Check that the merge reports 0 conflicts before anything else. Never edit a pinned spec.

| # | Address | Block-0 offset | Stock -> new | Size / budget | Stage |
|---|---|---|---|---|---|
| 1 | 0x6F1BB0A9 (uS2_2, after the flash-service call) | 0x29C89 | `fcce2cc85c6f` -> `dc` + rel32(perf_t1 - 0x6F1BB0A9) + `cb` | 6 B | P0 |
| 2 | 0x6F1BB0D5 (between the copies) | 0x29CB5 | `fcdc00c050af` -> `dc` + rel32(perf_t2 - 0x6F1BB0D5) + `cb` | 6 B | P0 |
| 3 | stubs `perf_t1`, `perf_t2` | in `core` | 0xFF -> asm | 2 x 24 B | P0 |
| 4 | `perf` unit (C): `perf_init`, `perf_pre`, `perf_mark`, `fmt_ms`, `gfx_probe`, rodata | in the shared `.text` of #84, region `core` 0x6F334200-0x6F335FFF | 0xFF -> code | **<= 1,536 B** (estimate 900-1,300 B, I) | P0 |
| 5 | RAM: stamps, stats, bench results | 0xAF339F40-0xAF339FBF (inside #84 `data_b` 0xAF339E90-0xAF339FBF, above #86's 0xAF339EC0-0xAF339F3F, below #46's 0xAF339FC0) | 0xFF -> `.data` init | **<= 128 B** (P0 uses about 92 B, P1 about 112 B) | P0, P1 |
| 6 | `fw_time` row in `sdk/fw_api.toml` | thunk generated | | name `fw_time`, addr 0x6F2A4326, regs [], frame 4, args 0, ret u32, status `probe`, src #118 | P0 |
| 7 | `perf_bench` job J8 and its `sd_put` / `sd_get` calls | in `core` | | **<= 512 B** more | P1 |
| 8 | 0x6F22B7E7 (TMIO command store) | 0x9A3C7 | `fc890020009a` -> `dc` + rel32(perf_k) + `cb` | 6 B + stub 40 B + ring 256 B | K only |

Replaced from stage 0 (`REPLACED = {0x205E0, 0x39E72E}`) and the rest of stage 0 / #84 are not repeated. Rows 1-2 are 6-byte instructions replaced by a 5-byte jump and one `nop` (0xCB), the form already used at 0x6F52FB4E. The stock `expect` bytes are the ones in the table (read from `b0.bin`, offsets 0x29C89 and 0x29CB5). The sites do not overlap 0x6F1BB0C3 (#89 M0, 4 B) or 0x6F1BB0EA (7 B, every build).

New settings, menu rows, texts, element ids, Fn values, palette entries: **none**. Only #86's PROBE bit (diag builds) is used.

### 5.1 Free-space check (2026-12-09, after `git pull` at 922de8b; every file of `docs/specs/` and the README table read)

| Resource | Claim | Clash |
|---|---|---|
| Code, 1,536 B (+512 B P1) | inside #84's shared `.text` `core` (0x6F334200-0x6F335FFF, assert 0x1E00). The perf unit is linked **only in builds whose spec is marked diag**; in a release the unit is absent and the 1,536 B are free again. | None in a probe build (stage 0 uses 859 B). A merged "everything + perf" diag build may overflow 0x1E00: overflow goes to `core_cold` 0x6F336200-0x6F3367FF, as #84 says. **Listed in D2.** |
| RAM 128 B | 0xAF339F40-0xAF339FBF | #86 0xAF339EC0-0xAF339F3F ends one byte below; #46 0xAF339FC0-FF starts one above; #53 0xAF339E80-8F, #52 0xAF339E60-7F, #88 0xAF339E70-7F, #95 0xAF339E7A-7F are all below 0xAF339E90. No clash. U: windows beyond 0xAF339E01 are untested on the camera (#84 C1). |
| Sites 0x6F1BB0A9 (6 B), 0x6F1BB0D5 (6 B) | only #118 | None: no `builds/*.json` op overlaps 0x6F1BB000-0x6F1BB0FF except 0x6F1BB0EA (7 B) and, in memprobe / probe1, 0x6F1BB0C3 (4 B) (V scan of all 68 builds). Specs #6, #83, #89, #101, #103 name 0x6F1BB0C1-0x6F1BB0C3 / 0x6F1BB0EA only. |
| Hook 0x6F52FB4E | none: the probe is a pre-tick | One dispatcher, as the README says. |
| PROBE widget rect (#86) | exclusive per diag build | #117 stage P, #49, #51, #46, #82, #34, #32 also name it: **one probe per diag build**; builder refuses two PROBE users. D4 |
| Event codes for `log_ev` | 0x60-0x6F | #95 reserves 0x01-0x07, 0x10-0x11, 0x30-0x5F; 0x60-0x6F is unclaimed. |
| Stage K | 40 B stub + 256 B ring | **No unclaimed run exists** (README: none left). D6 asks the coordinator for a home; do not build before. |
| Seg-A tail 0x6F4D0000+ | none | The A/B comparison uses the existing memprobe raise, not a new one. |

## 6. Safe speed-ups, with the number that decides each

All risk codes: B brick or recovery, C file corruption, D dust or wear, H heat or battery, none = none.

| # | Candidate | Gain (I) | Risk | Effort | Decided by | Rule (D8, proposed) |
|---|---|---|---|---|---|---|
| S1 | Data only: grain-free "fast" look in ART3/4, flat-centre vignette (PF-01 #2) | save like a plain JPEG; apply pass about halved | none | S | M2 | Do it as soon as M2 shows the buffered save costs more than 1 s extra. No build. |
| S2 | Keep the seg-A raise as small as the data needs (#89 M0, #27, #35, #83, #102, #103) | each 64 KB of tail costs 64 KB / 2.31 MB = 2.8 % of the uS2_2 copy, e.g. 71.6 KB about 3.1 % (V arithmetic; ms U) | none | S (decision) | T2 - T1 from the probe, once on the stock end, once on memprobe's end | If seg A copies at R MB/s, the raise costs 0.0716 / R seconds; accept if under 10 ms, otherwise raise only to the highest address a spec really uses (the claims end 0x6F4CFFFF; code from the tail is still U). |
| S3 | Bursts back for direct-path looks without a vignette (PF-01 #3) | burst for 3 of 6 looks and SD looks | C | M | M2, M6 | Only after M6 shows a burst gain worth it and `photo_check.py` passes RAW+JPEG bursts per slot. |
| S4 | Peaking: store only changed cells; load words not bytes; every 3rd pass (PF-01 #4) | up to 38 k fewer uncached stores per drawn pass | low (seg B body, recovery safe) | S-M | probe line 9 and M3 | Do it if the body averages 8 ms or more, or the pass period min rises by more than 25 % with PEAKING on. Otherwise leave. |
| S5 | 2.6 zebra in AF live view (full loop every drawn pass) | same loop cost as S4 | low | S | probe line 9 with ZEBRA on in AF vs off; M3 | If ZEBRA-on AF live view loses cadence, limit the AF case to every 4th pass (the 2.5 zebra cadence). |
| S6 | Faster vignette apply loop 0x6F1ED8FA (PF-01 #5) | 30-60 % of that pass | C | M-L | M2 plus optional #90 stage-timing event | Only if the apply pass is more than 40 % of the buffered-save time. No cache-maintenance routine exists (V negative), so keep the uncached alias. |
| S7 | Skip or shorten power-on sensor cleaning (PF-01 #6) | U | D | M | T5 - T3 with the cleaning animation visible or not | Look only if T5 - T3 is above 500 ms; the driver is not located (U). |
| S8 | Waits on the boot path (`call 0x6F1A0441`: 0x6F1BA081, 0x6F1BA8A0, 0x6F1BA9CD (60), 0x6F1BABA9, 0x6F1BB934, 0x6F1BCD47 (6)) | at most their value | B (kernel range) | S | T1 | Inspect only if T1 is above 150 ms. Values of four of them are not decoded (U). 0x6F1BA9CD is off the critical path (I). |
| S9 | SD clock, UHS, FAT, CPU PLL, cache | none | B / H | - | - | **Ruled out** (V negative, PF-01). Do not measure for the purpose of changing it. |
| S10 | Shorten the reset or uS2_2 copy | none: lengths are linker constants; every byte copied is code or data in use, and our added code sits in runs that are copied anyway | B | - | - | Not recommended (V for the lengths, I for use). |

## 7. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| A stub at 0x6F1BB0A9 / 0x6F1BB0D5 clobbers d2, a2, a0 or the stack | hang or black screen at boot, no photo harm | I (class NORM). Recover: hold OK at power-on with the stock `E068*.BIN` on the card (the update path never runs uS2_2); flash the previous build the usual way |
| Calling `get_time` before its init | wrong stamp, no crash (it is one MMIO read) | V that init precedes uS2_2 (0x6F1BACA5) |
| Stamp area not preserved (RAM window beyond 0xAF339E01 not held) | stamps show `--` or garbage | U, #84 C1 answers it first |
| Probe changes cadence | hides the thing it measures | OVH line; 5 reads and about 20 instructions per pass (I), compare with `e-p1-v26-s0` by video (M3) |
| P1 writes to the owner's card | unexpected files | Opt-in by the `PERF/` folder; files of 4-256 KB; spare card for the first run |
| P1 stalls live view | missed picture | `sd_idle(200)`; one run per boot; 256 KB is about 13-26 ms (I) |
| Stage K stub faults in IRQ context | updater broken | rejected by default (D6) |
| The scratch run at 0xAF5CD000 is not free | corrupted heap | U, D5; fallback: a 4 KB array in `.data`, written 64 times for 256 KB (certain, a little slower) |

Rollback: `tools/make.py` of `builds/e-p1-v26.json` (the release) over the card, or the OK-held updater with the stock file. The probe never changes a setting, so no settings cleanup is needed. Delete `PERF/` on the card.

## 8. Build specs, builder, tests

| Spec | Starts from | Adds |
|---|---|---|
| `builds/e-p1-v26-perf` (P0) | `e-p1-v26` merged with `e-p1-v26-s0`'s two taken ops (see section 5) | rows 1-6 |
| `builds/e-p1-v26-perfw` (P1) | `e-p1-v26-perf` + #88's `sdio` | row 7, #86 PROBE lines 12-16 |
| `builds/e-p1-v26-perfk` / `perfkc` (K) | `e-p1-v26-perf` | row 8; `perfkc` counts only. Not built without D6 |

Names are new files, written by the coordinator; never edit a pinned or existing spec. Builder: `research_notes/E-P1 performance/build_perf.py` (later `sdk/features/perf/` + `sdk/specs/e-p1-v26-perf.toml`), modelled on `research_notes/E-P1 lens ring/build_ring.py`: asserts every `expect`, the ranges 0xFF in stock and in the base, no overlap with any op or README range, the two site rel32 recomputed from the final stub addresses, `.bss` empty, RAM init bytes, code size <= 1,536 B.

Tests (pytest + simulator, as #84 / #95):
1. Builder: op list = base ops + rows 1-6 exactly; refuses a base whose 0x6F1BB0A9 / 0x6F1BB0D5 bytes differ; refuses a build that also selects another PROBE user; refuses sites that overlap 0x6F1BB0C3 or 0x6F1BB0EA; rel32 equals target minus site start (checked against the 0x6F52FB4E op, `dcb234c8ff`).
2. Simulator (`mn10300-elf-run`, #84 harness; fake `fw_time` returning a scripted sequence): stubs preserve d2, a2, a3 and sp and replay the stock instruction (compare the executed bytes); `perf_pre` computes `period` with the wrap `(now - prev) & 0x3FFFFFFF` across a wrap, with `now == prev` (0), and with the first pass (no delta); min / max / sum / n; idx change counter; marks m0..m3 give SD / tick / peak costs in order and never a negative value; `fmt_ms` golden strings for 0, 99, 100, 999 999, 1 073 741 823 us and the 6-character limit; stamps not shown as numbers when 0xFFFFFFFF.
3. Host model (`-DHOST`, gcov): the same stats against a Python model on 2,000 random timestamp streams including wraps.
4. Mutation: `build_perf.py` and the model with `mutmut`, target at least 95 %; each survivor named missing test or equivalent (strings, padding). The C with `sdk/tools/cmut.py` over `perf.c`: no survivor in the wrap mask, the min / max updates, the sum, the post-minus-pre order, the `idx` compare, the state gate (live view only). **Not run here (nothing built).**
5. CRAP (threshold 30): `perf_pre` about 9, `perf_mark` about 2, `fmt_ms` about 6, `gfx_probe` about 8, `perf_init` about 3, `perf_bench` about 8 (I; split `perf_pre` if over 12). Coverage from gcov. **Not measured here.**

## 9. README rows (for the coordinator; this task writes only this file)

Clash bullet:
- **Timer and stamps (#118):** the free-running timer is `get_time()` 0x6F2A4326 (reads 0x99200050, 30-bit, up-counting, wrap 0x3FFFFFFF via 0x6F2A432E; V). Use it (fw_api row `fw_time`) for any elapsed time; #95 3.3 "no tick counter found" and #32 2 are superseded. Boot sites 0x6F1BB0A9 and 0x6F1BB0D5 are written only by #118 (diag builds); 0x6F1BB0C3 stays #89's M0. #118's unit is linked only in builds marked diag and shares the PROBE widget: one probe user per diag build. `log_ev` codes 0x60-0x6F belong to #118.

Claimed free space row:

| 0x6F334200-0x6F335FFF sub-budget **perf unit <= 1,536 B (+512 B for the bench)** inside the shared C image, boot stubs 2 x 24 B in the same `.text`; RAM **0xAF339F40-0xAF339FBF (128 B)** in #84 `data_b`; patch sites 0x6F1BB0A9 (6 B) and 0x6F1BB0D5 (6 B); `fw_time` row; PROBE widget (diag only); `log_ev` codes 0x60-0x6F. Stage K (optional, owner decision): 0x6F22B7E7 (6 B, kernel range) + 40 B stub + 256 B ring, **home not found** | #118 performance probe (`e-p1-v26-perf`, `-perfw`, `-perfk`) |

## 10. Camera test checklist (owner; flash with OK held at power-on; one build per flash; spare card for P1)

| # | Do | Pass if |
|---|---|---|
| T0 | Flash `e-p1-v26-perf`. FIRMWARE screen. Live view in a dim scene. Put a stopwatch (second screen) next to the camera: read line 1 (`T`) at stopwatch 0 s and 60 s | **BODY 2.6**; the probe screen shows; the two `T` readings differ by 60,000,000 +- 1 % (unit = 1 us). If the ratio differs, **stop**, record the ratio (it is the unit) and fix every constant in section 4.3 |
| T1 | Power-cycle 10 times, 20 s off each. Photograph the probe screen each time (after 3 s) | T1, A, B, T3-T6 appear, same order each time, spread under 10 % between runs; write the ten rows into the result sheet |
| T2 | Same with the card removed; with `LOOKS` renamed; with a full 32 GB card | T6 absent without a card; T5 and the rest as T1. Differences = the cost of the card, the loader and the mount (decides D8 rules for S7, S8) |
| T3 | M1 on the same build: 240 fps video, switch to first LV frame, 10 runs | video minus T5 gives the reset-copy + IPL time (I); record it |
| T4 | Stay in live view 60 s in P: read lines 5-8 | PASS rises about once per frame or per 60 ms wait; PER min / avg / max recorded; IDX / PASS ratio recorded (1.0 = a pass per frame) |
| T5 | MF with PEAKING off, then R, then ZEBRA on, then both; AF live view with ZEBRA on | line 9 shows the body cost with each setting; the numbers feed rules S4 and S5. With both off, line 9 shows no drawn passes |
| T6 | ART1-ART6 and the x7 magnify | cost lines unchanged apart from the setting (the body gates on MF / settings, V) |
| T7 | Take 3 photos (JPEG, RAW+JPEG), a burst, play back, open the menu and return | no hang; screen text only in live view; `tools/photo_check.py` 0 errors on the new files |
| T8 | Flash `e-p1-v26-perfm` (perf + the #89 M0 raise, D7), then `e-p1-v26-perf` again; 10 power cycles each | T2 - T1 (seg A) grows by 4.7 % (71,600 / 1,525,840 B), A + B together by 3.1 %; about 4-7 ms if the copy is 10-20 MB/s; the measured rate decides S2 |
| P1a | (P1) With `PERF/` created, flash `e-p1-v26-perfw` on a spare card; live view 30 s | lines 12-16 appear; `PERF/B004K.BIN` 4,096 B, `B064K.BIN` 65,536 B, `B256K.BIN` 262,144 B exist; `diskutil verifyVolume` / `fsck.vfat -n` clean; `RESULT.TXT` matches the screen |
| P1b | Repeat on the old and the fast card, three times each | write time per size recorded; MB/s compared with the Mac benchmark (M8) and the lamp time (M2): within 30 % |
| P1c | Card without `PERF/` | no file or folder created; no stall |
| R | Regression: `docs/camera-checklist.md` rows 1-13; OK-held updater runs; start-up time against `e-p1-v26-s0` by video | all pass, within noise |

Pass/fail summary: T0 decides everything (unit). T1 decides whether the boot numbers are stable enough to base S2 and S8 on. T5 decides S4 and S5. P1b decides whether stage K is ever needed (it is if the two disagree by more than 30 %).

## 11. Decide before build

| ID | Question | Default |
|---|---|---|
| D1 | The timer unit is U until T0; the section 4.3 formats assume 1 us | Keep; T0 first |
| D2 | Code home: the probe unit inside #84's `core`, built only when #84 S1/S2 exist, or a throwaway copy of `research_notes/E-P1 2.6 stage 0/` (as #88 / #95 do) until then. A "full diag" build may overflow 0x1E00: overflow to `core_cold` | Throwaway rig now, `sdk/features/perf/` later |
| D3 | Post-stamp for the chain: local `entry.S` in the diag rig, or `SDK_POST_TICK` in #84 | Local `entry.S` |
| D4 | One PROBE user per diag build (#117 stage P also uses the rect); a combined probe pack would need rows split between probes | One per build |
| D5 | SD bench source buffer: the scratch run 0xAF5CD000 (U) or a 4 KB `.data` array written repeatedly; and the bench's maximum size (256 KB) | `.data` array if U is not settled |
| D6 | Stage K (kernel tap 0x6F22B7E7): approve? If yes it needs a home for 296 B (none unclaimed) and a counter-only canary first | No |
| D7 | Spec `-perfm` (perf + #89 M0 raise) for the A/B copy comparison, or reuse `e-p1-v27-memprobe` plus perf in one merge | Separate spec `e-p1-v26-perfm` |
| D8 | The go / no-go thresholds in section 6 (10 ms, 150 ms, 500 ms, 8 ms, 25 %, 40 %, 30 %, 1 s) | Proposed values; owner may change |
| D9 | The probe clash with the `s0 + zebra` behavioural conflict noted in the README (rc1: s0 + zebra break ZEBRA outside MF + peaking): the probe on top of s0 shows the stage-0 behaviour, not the release's | Measure the release by video (M3) as well; the probe numbers are for the s0 chain |

## 12. Dependencies

- Hard: #84 (C layer or its throwaway rig), #86 (PROBE widget; or the rig's glyph routine), the 2.6 stage-0 canary (camera-passed).
- P1: #88 stage B (`sdiow`: write, replace, write-protect, full, power loss) must have passed.
- Optional: #95 (`log_ev`, codes 0x60-0x6F); #90 `PIPE` (a stage-timing event pair around the stock apply at 0x6F56F9F0, codes 0x30-0x3F are #90's own); #89 (the M0 raise for T8).
- Informs: #25 / #113 (buffered path), #27 (tail size), #98-#105 (stage cost), PF-01 candidates S1-S8.
