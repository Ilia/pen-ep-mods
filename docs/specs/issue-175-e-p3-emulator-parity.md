# #175 [E-P3][2.7][P0] Emulator parity for E085: start-up, live view, menu rows and Fn checks

Research and host tooling for [issue #175](https://github.com/Ilia/pen-ep-mods/issues/175), 2026-12-23/24. Body: E-P3, stock
1.6 (`firmware/OLY_E_085_1600_0000_0000.BIN`, E085, TruePic VI, block 0 at **0x6E601420**). No firmware built or staged for a
camera. Labels: **V** verified (disassembly, a twin match, or an emulator run, named), **I** inferred (reason given), **U** unknown
(what settles it). The E-P2 counterpart is #174 (`docs/specs/issue-174-e-p2-emulator-parity.md` on board/174); this spec keeps
its layout and check names.

## 1. Summary

### Cold boot comparison, 2026-12-28

The old no-card report inherited E101 switch levels. It indicated a
card on E085, reported `[HLS]: Media Error!` and logged damage `0x1301`.
With the old levels the 2.7 build took 413 events against stock's 410.
The difference was one each of 2261, 4818 and 27488. Correcting just
card presence gave 399 against 398. `resetInputs` now sets the cold
levels for both drivers: port 2 high only with a card, no lens, both
shutter contacts released and flash folded. It does not raise a change
interrupt. The no-card port value is `0x1A`.

With these levels stock took 393 application events. The earlier
combined build and the isolated reader took the same 394 IDs in the
same order. The last event was at 334.7 ms, far from the 2,000 ms
deadline. The difference was one fewer 2261 and one more each of 3381
and 4676. At the three constructors the observed calls came from
`0x6EC0917C`, `0x6EC2084E` and `0x6EC76FEB`. Stock constructed one
3381 at 261.877 ms; the candidate constructed two at 261.878 and
262.820 ms. Both went to the same destination. Two 4676 events
followed at 265.0–265.2 ms.

For a stock-only scheduling control, keep the default 20,000-instruction
slice except from 253 to 268 ms of guest time. In `e.onTime`, after
advancing the lab clock, set `e.slice` to 1,000 in that interval and
back to 20,000 outside it. Stock then took all 394 events with the
same ordered IDs at each of 78 destinations as the candidate. The
same result held at 500, 250 and 100 instructions. Deliveries to
different objects interleaved differently around 266 ms. At indices
331–338 the finer stock trial delivered `4818 27488 26800 2202 2202
2203 -9 -9`. The candidate delivered `4818 2202 27488 2203 26800 -9
-9 2202`. Putting just these eight deliveries into stock order (relative
indices 0, 2, 4, 7, 1, 3, 5, 6) before numbering the destinations gave
identical ID and destination pairs across the entire trace. This was a
diagnostic comparison. The normal gate uses the default slice throughout
and does not reorder any deliveries.

The fixed-IS control is different. In a separate stock trial, changing
only `d0` from 1 to 0 at the type store `0x6E70C20F` produced no BC
traffic and added 27539 at 94.872 ms. Its complete event order matched
both camera-tested BODY 1.7 and the 1.P probe in the emulator. A count
of 394 alone cannot distinguish this from the combined image.

The report numbers destinations (`a2+24` at `0x6EE1EAEA`, getter
`0x6EE1B417`) in order of first receipt. It hashes the JSON array of
`[signed event ID, destination number]` pairs in delivery order.
This preserves repeats and cross-task order without tying the test to
heap addresses. It cannot detect replacing one object with another
that receives exactly the same deliveries. `check_e085.py` checks the
stock signature first. The stabiliser mode selects the alternative
except for the two exact 1.V files below.
The ordered API starts and posts, without timestamps, must still agree,
as must the other report fields except the two stabiliser fault lines.
This driver stands in for TAKE `0x19`. Only the separate live replay
tests the real request, first matching reply, stream and frame wakes.

**BODY 1.V, 28 December.** The first lettering build passed seven
feature tests but failed the boot comparison. The selectable IS check
expected stock or the combined trace. Replaying the camera-tested
original 1.V and the [lettering revision](issue-145-e-p3-aspect-ratios.md#body-1v-lettering-revision)
with the same driver gave identical reports except for host elapsed time.
Both ran 27,652,504 and 2,967,313 instructions on the two cores and
delivered the same 394 events to 78 destinations as 1.P (`f644e6f3…`).
Both had zero BC transactions and zero refused accesses. The gate now
requires this precise trace for the two file hashes, together with
selectable IS hooks and the committed IS replay. The stock and combined
traces fail for those files. Other images retain their original checks.

The instrumented stock, 1.P and 2.7 preflight passed all four checks
for each comparison. Changing just the first API start from `19` to
`18` or a post from `f0000000` to `f0000001` failed the comparison.

**Combined staging, 28 December.** With the ordered checks from
`afe1386`, [BODY 2.7](issue-201-e-p3-min-shutter.md#builds-reproduce-and-rebuild)
passed 21 distinct named replays, 10/10 boot and updater checks and
77/77 live checks in one run. The candidate made one native `0x19`
request, received one reply and started one stream at 268.3 ms. It
had 283 frame wakes, the last 13 ms before the deadline. The stock
updater accepted the image, rollback restored all four blocks and
the damaged control left flash untouched. The source manifest stayed
unchanged and both local files matched the independent pack. This
does not test the physical first-stage loader.

Switching to a finer slice after the fourth or sixth API log entry
gave the same stock signature `7fc0a578…` at 250, 500, 1,000, 8,000,
12,000 and 16,000 instructions. None of the 22 API-triggered runs
matched the combined order. A separate 4.026 ns/instruction control
from 253 to 268 ms reproduced the eight deliveries at indices 331–338
in candidate order, but moved 4541 later and 3932 earlier in the trace.
Neither control changes the default 4 ns/instruction gate.

The 17 host tests passed with 98% aggregate Python coverage. The
comparison checks caught 16/16 mutations, the event observer 15/15,
cold inputs 18/18 and the two driver integrations 15/15. No mutations
survived. The highest Python CRAP score was 24 in `main`. The highest
JavaScript score for the changes was 14.52 in `bootReport`.

**Startup review, 2026-12-27.** A primary CPU can reach its lab deadline
after a secondary fault. The live check now requires CPU 1 to have started
and executed instructions. A normal idle halt is allowed. A parked core,
a recorded core problem or refused MMIO fails the check even if the primary
reaches the expected frame, idle stop or service return. The service
harness restores the registers before reporting the failure. The boot
and updater drivers also require evidence of CPU 1 execution. Staging
clears the research variables for these drivers as well as the named
replays: an inherited `E085_EXTRA` could otherwise hide refused MMIO
by enabling a trial register block for both stock and candidate.

Twelve targeted host tests passed. Both drivers rejected eight injected
failures each, including a secondary CPU that never started or executed
zero instructions. The tests caught 14/14 core-status, 20/20 boot and
updater and 8/8 environment mutations. `startupChecks` scored 19 CRAP,
`replayFor` 3, `callAt` 5 and both machine checks 4. These checks do not
model a physical watchdog or explain the E-PL8 camera resets.

**Restart and stall controls.** With the dial and keys untouched, require
one native live-view request, one successful reply and one stream start.
A second successful start used to pass. The last MOV frame wake must
also fall within 100 ms of the end of the run (six nominal video ticks).
A later return with only a non-frame event does not count. Five targeted
host tests passed, including a stall after 101 wakes and an extra stream
start. All 30 targeted CPU and live-start mutations were caught. Maximum
CRAP was 20 in `startupChecks`.

The reply observer at `0x6E85CD82` used to leave the request pending
on a non-zero status. A later success with the same ID then counted
as a good start. It now consumes the first matching reply and rejects
an error immediately. The host replay checked unrelated IDs, a late
success, an overlapping request and a subsequent independent start.
It caught 12/12 mutations. CRAP was 2 for the reply callback.

**Combined review, 2026-12-27.** The [combined candidate](issue-201-e-p3-min-shutter.md#mf-frame-updates)
uses three corrections prompted by camera findings on E-PL8: the
immediate review uses display units rather than JPEG rounding, Fn opens
the native one-row Picture Mode choices from either panel, and SCP uses
separate aspect bitmaps that survive recolouring. A further E-P3 failure
at `eed3722` required native frame updates when face detection is off.
The replacement passed the original 16 replays. After correcting the
stock metering control, all four expanded groups passed (1, 13, 2 and 1
replays) without skips, cancellations or TODOs. The [matrix](pen-emulator-coverage.md)
records emulator results only.

**Default buttons and exposure.** In a dark scene the M-mode scale
sometimes swung from −3.0 to +3.0 after HALF. Delaying the first key
by 3 ms reproduced it on stock. The guest read `FFFFFFFF` in a recycled
metering buffer: descriptor `packet+12`, DMA base `0xA020E2C0`, first
sample `0xA02106C0`. The reader at `0x6E87D804..0x6E87D900` uses
18×18 words, a 32-word stride and the fifth plane. The lab now supplies
dark samples there before the command 7 callback at `0x6E8787C1`.
It leaves the other planes and padding intact and posts the callback
without writing on packets with no descriptor. Submission timing and
the 170-command Drive threshold are unchanged.

`stock-buttons.test.mjs` passed on stock and the replacement using
the same committed flash without restored RAM. At 0, 3, 17 and 101 ms
it checked 14 pairs of key edges, GUI states, Picture Mode, aspect and
both default assignments. At +101 ms both first Fn screens were still
opening (`4/9`) and both reached `4/6` on the next key. Each run sampled
40 complete LCD frames after the keys. All samples matched exactly at
0, 17 and 101 ms. At +3 ms only the stock blink phase varied by up to
one 100 ms sample. The check requires the four inspected full frames,
the same icon fade and the same number of blink transitions. All
eight runs saw at least 200 fresh grids and 14 native exposure results
in the four seconds after the keys: −2969 before clipping and −30 in
the LCD record. This checks a synthetic dark scene, not optical metering.
The DMA test caught 24/24 mutations, including duplicate completion,
and the button replay caught 41/41. The blink comparison caught 18/18
after testing extra and missing transitions and checking the first
sample. An inverted indicator can change at all the right times.
No survivors. Maximum CRAP was 18 for the mechanism handler and 8 for
the replay.

The later `15818364…` packed run failed at **+101 ms**. A separate
timing replay found 334 stock and 333 candidate grids over the last
four seconds, no gap over 25 ms and 15 native results of −2969 each.
All 40 display readings on each image were −30. The key deliveries
and GUI states agreed, but two shooting frames after HALF and the blink
timing differed. At samples 26–29 (zero-based), the candidate showed
IS 1 without the −3.0 digits. The full frame SHA-256 was
`cd7898dba98792b7c15d34e673be12fc7b5a658f2e15c7abd98a5623c5510744`.
The IS pixels are in (577,64)–(614,85) and the exposure digits in
(305,429)–(374,462). Combining the two stock regions reproduced the
hash, but that alone cannot prove that stock shows the same frame.
The other three delays passed the original comparisons.

**Stock redraw control.** Fresh stock replays at +18 and +22 ms both
produced that exact full LCD hash. At +102 ms stock also opened in
`4/9`, reached `4/6` on the second key and matched the +101 ms candidate
through all 14 key screens and 40 subsequent samples. Each had 333
grids and 15 native bias results. All 54 bitmap draws observed near the
indicators had the same source addresses and destinations in order.
Relative to the start of sampling, candidate draws were 2–3 ms later
than this stock trace. The first observed draws were at 162 and 164 ms;
the fade drew at 2,585 and 2,587 ms respectively.

The +101 ms gate now runs stock at both +101 and +102 ms from the same
committed flash. It checks the two recorded sequences independently
and requires the candidate to match one **whole** stock sequence,
including the two HALF screens. The split phase is confined to samples
26–29 of the second sequence. The other delays retain their previous
checks. This change does not establish the physical camera's blink timing.

Startup and key replay now limit guest instructions as well as lab
time and host CPU time. At four nanoseconds per instruction the
five-second startup budget is 1,250,000,000 instructions plus one
20,000-instruction slice. Host suspension consumes neither the
120-second startup CPU budget nor the 60-second replay CPU budget.

**RAW stills.** The E085 encoder setup at `0x6EB09BFD` stores a job
pointer at `0x60642380`. The model supplies one synthetic 4080×3040
strip of 12,403,200 bytes. It schedules completion five lab milliseconds
after the start register write. IRQ 100 depends on the current mask;
write-one-to-clear and reset can withdraw it. The native handler at
`0x6EB09D95` reads the status and acknowledges it. The guest checks
capacity, records the count and runs its own writer. There is no encoder
or pixel DMA. This tests the metadata and file path only.

The stock 1.6 and revised virtual MAIN replays saved Natural as one ORF
and ART 1 and 5 as ORF/JPEG pairs. The ORF size was 13,839,360 bytes,
including the 1,436,160-byte header. The replay checks the strip tag,
paired filenames, both CameraSettings effect pairs, aspect, bounds and
the 5,120-byte colour record. The two formats can reuse one record, so
the replay snapshots each one separately during serialisation. The
[combined build](issue-201-e-p3-min-shutter.md#isolated-sd-reader-and-recorded-film-names)
also checks the six-file card and the delayed-reader path.

Stock and packed `15818364…` each completed Natural followed by ART 1–8,
saving 17 files. On the packed image the six accepted files set mask
`0x3F`. The replay checked both serialisations for each pair against
the six card names, stock Diorama and `Portra 400`. It checked the WB,
matrix, wheels and chroma gains in each record and rehashed every earlier
file after each shutter release.

The [ART 5 crop replay](../../research_notes/E-P3%20emulator%20parity/raw-aspects.test.mjs)
selects RAW and walks backwards through Live Control. The first pass
saved 18 files on `15818364…` and 10 on stock. For the five native
ratios the bounds agreed across both images. Both files in each pair
had `TRI-X 400` on the candidate and `OLYMPUS DIGITAL CAMERA` on stock.
The ORF `0x1112` value was `[id,1]`; the JPEG value was `[id,id]`.
The new `0x1113` bounds were:

| Aspect | ID | ORF, inclusive in 4032×3024 | JPEG, inclusive after cropping |
|---|---:|---|---|
| 5:4 | 5 | 128,0–3903,3023 | 0,0–3775,3023 |
| 2:1 | 6 | 0,504–4031,2519 | 0,0–4031,2015 |
| 21:9 | 8 | 0,648–4031,2375 | 0,0–4031,1727 |
| 65:24 | 7 | 0,768–4031,2255 | 0,0–4031,1487 |

Run separately from staging with the same packed input:

```sh
E085_EXIF_IMAGE=build/e-p3-v27/OLY_E_085_1600_0000_0000.BIN \
  build/node/bin/node --test 'research_notes/E-P3 emulator parity/raw-aspects.test.mjs'
```

The descriptor and saved-file controls caught 53/53 mutations. Three
initial survivors led to controls for a strip directory before the
payload, a capacity extending past DRAM and a damaged saved strip count.

File creation alone does not establish success. With status 8 instead
of 4, `0x6EB09E61` stored error 35344. The stock writer still saved
`P1010001.ORF` with the unchanged capacity (19,845,120) as the strip
count and a matching colour record. The file was 21,281,280 bytes.
The replay therefore checks the native result **before** the guest
reuses the job, as well as the strip length on the card.

The [stock error controls](../../research_notes/E-P3%20emulator%20parity/raw-error.test.mjs)
exercise ten handler cases, including simultaneous completion and error,
exact capacity, a partial third strip and one-byte overflow. The fourth
length is a guard. The handler checks and the separate error-IRQ shutter
replay passed. The handler controls caught 25/25 guest mutations.

**Movie remains unverified.** The stock 1.6 record-button experiment
reached the AVCHD initialisation code. Storing CPU 1 window registers
and allowing the reads at `0x99500004` and `0x99500068..98` avoided
the earlier CPU stop. The next failure was `[MOV_BRIDGE] DTQ Over`.
The two paths at `0x6E8A6DB3` and `0x6E8A6E1B` send through
`0x6E8AD451` to queue `0x9005`. A negative return on either path calls
`0x6E8A7639`, which writes `0x2001` at `0xA081BE4C` and posts that
error to the result queue. The `AVSCA_ERR_SEVERE` message therefore
does not by itself indicate a codec register fault. Audio also logged
`0x06106002` and `0x06106004`. Recording, stop and a saved movie need
separate evidence.

The stock trace isolated the overflow to the video input path. Task
`0x9006` took the first two type `0x100` messages, then blocked at
`0x6E8A4C19` waiting for the video release event (`0x6E697EB4`).
The type 2 input callback signals it at `0x6E8A51C7`. The first 34
sends at `0x6E8A6DB3` returned zero. The 35th returned −2 at
5,806 ms, with 32 queued messages. The consumer resumed at 6,245 ms.
No send at `0x6E8A6E1B` ran. The first submission was at 5,244.084 ms.
The type 2 dispatch at `0x6E6CA411` ran at 6,244.740 ms. The path
through `0x6E6BFE89` requests a 1,000 ms wait, consistent with the
observed delay. The missing timely release remains open;
the emulator does not inject the release or suppress the queue error.

The register trace found the encoder start at 5,244.161 ms. The guest
wrote `0xB806` then `0xB807` to `0x99400000` at `0x6E7045EE` and
`0x6E7045FB`. The IRQ 101 callback and argument were `0x6E6BF4F3` and
`0x6082D560`. Without an IRQ, the wait returned `0x9A000207` at
6,244.721 ms. Only `INDEX.BDM` and `MOVIEOBJ.BDM` were present.

With IRQ 101 scheduled five milliseconds after each encoder start,
the first handler ran at 5,249.721 ms. The guest released input
`0xA681EE00` at 5,259.869 ms and the consumer resumed at 5,260.039 ms.
There were 67 starts and 67 acknowledgements, but only 32 releases.
`AVSCA_INF_CODESIZE_OVER` appeared at 5,254.818 ms and send 67
returned −2 at 6,339.823 ms. The same two index files were present.
The result reader at `0x6E7010EB` selected bank zero. In four stock
diagnostics I varied only its first length (`0x99404380` low word,
`0x99404384` high word), retaining the same five-millisecond IRQ.

| Synthetic length | Starts / acknowledgements | Native input releases | Result |
|---:|---:|---:|---|
| 0 | 67 / 67 | 32 | Code-size message, then queue overflow |
| 8,192 | 67 / 67 | 32 | Code-size message, then queue overflow |
| 160,000 | 66 / 66 | 32 | No code-size message, same overflow |
| 388,800 | 2 / 2 | 1 | Encoder error, file close and stop |

The first two lengths set the retry flag at `sp+52` on the path
through `0x6E6BFEDA` (length at most 155,000). Both returned 3 after
the second attempt. The 160,000 case returned zero after one attempt.
It still entered the release wait 33 times and returned only 32 times.
At 388,800 the length equalled the guest limit at `0x6E6C009D`.
No trial saved a movie. The code-size message alone does not explain
the stalled consumer. These trials supplied no encoded data or audio.

The 160,000-byte trace narrowed the stop to the output port. On start
66, at 5,782.794 ms, context `0x60858F40` held `0x60865BBC` at +212
and `0x60865C98` at +300. By 5,782.818 ms, +212 was zero, +300 was
unchanged and the mode at +304 had changed from 1 to 2. The availability
check returned zero at `0x6E6C41C0`. Task `0x9006` was still waiting for
the 33rd release. The audio errors `0x06106002` and `0x06106004` were
logged later, at 7,046 ms. That order does not rule out missing audio
as a cause of the earlier stall.

For a separate audio trial, the guest supplied a CPU ring at
`0xACD2EBC0` and DMA offset `0x0CD2EBC0`, 16 buffers of 1,024 bytes
each, two channels at 16 bits and 48 kHz. The first simulated transfer
at 5,249.721 ms reached IRQ 13 at `0x6EB7B053` and callback
`0x6EB6E687`. The callback then accessed unmodelled CPU 0 range
registers at `0x98100044`, `0x98100048` and `0x98100010`.

With a provisional 1 µs clear of control mask `0x10`, eight simulated
transfers used the first eight ring addresses in order. The guest set
seven consecutive 1,024-byte ranges from `0xA94F1E00` to `0xA94F3A00`
exclusive and cleared each pair. The last logged transfer was at
5,289.116 ms to `0xACD307C0`. The process kept consuming CPU without
logging an eighth range, so the run was stopped. This does not prove
the interrupt sequence, ring wrap, release of the 33rd buffer or a
saved movie.

**BODY display.** The emulator now loads the MAIN header before reset.
Without it, the stock screen read 0.0. The replay compares the 32 header
bytes, the updater version `0x1600`, the three other component formats
and the input pair 1, 6. It checks the full eight-byte terminated BODY
draw at offset 928 of the 936-byte object and the inspected 720×480
English LCD composites. Stock and `38cae74` passed with 1.6 and 2.7
respectively. The test rejected 15 damaged controls and caught all
28 targeted mutations. Maximum CRAP was 7.

| Check (E-P1 2.7, board/49) | E085 state | Where |
|---|---|---|
| Strict start-up to live polling (`check_e068.mjs` + `ep1/startup-*.mjs`, external lab) | **Implemented.** Both cores run from reset. The [interactive lab](issue-180-e-p3-interactive-emulator.md) now requires the successful native TAKE_FUNC 0x19 reply, an image buffer, the shooting display and MOV_TASK frame wakes. | `emulator/check_e085_lv.mjs`, `emulator/e085/lv.mjs`, `emulator/e085/frames.mjs` |
| Live-view hook replay (`ep1/widgets.mjs`) | Stock runs the nine displaced bytes and returns to `0x6E89AF70`. Both images check stack, saved registers, getters and 40 battery cases. BODY 1.Z passed film name, meter, battery, peaking, zebra, AF handoff and clean INFO. The lab supplies video and raw ADC samples. | `emulator/e085/{lv,overlay.test,meter.test,aids.test,custom-menu.test}.mjs` |
| Crop borders (`ep1/crop.mjs`) | All nine crop masks in the linked code. Fn changes on clipped video also check both published buffers and the LCD. The shutter replay checks the actual chain of review rectangles. | `emulator/e085/{overlay-abi.test,actions.test,recview}.mjs` |
| Menu rows (`ep1/rows.mjs`) | Staging checks the native Image Aspect pages, both wraps, portrait selection and the resulting photo metadata. The six private rows and stock MF Assist are selected with keys and verified after a flash-only reboot. | `emulator/e085/{session.test,custom-menu.test}.mjs` |
| Fn picture mode / aspect (`ep1/fnar.mjs`) | Both button assignments, saved 5:4 and the direct choices from cached Live Control and SCP cursors. Physical mapping still needs a camera check. | `emulator/e085/{actions.test,control-panel}.mjs` |
| EXIF, film looks, SD look loader | Six custom looks and captures, fallback after restart, late reads, built-in names, full TIFF controls and the firmware's table selections. RAW checks cover metadata and card writes. Optical colour and compression remain unverified. | `emulator/check_pen.mjs`, `emulator/e085/{description,looks,bank-abi,late-look,raw-capture}.test.mjs` |
| Boot, updater, way back | #166 gate runs (`check_e085.py`, 10 checks) | |
| Staging | `tools/make.py` runs `check_pen.mjs`, `check_e085.py` and now `check_e085_lv.mjs` on a private snapshot of every E085 candidate; any failure refuses staging | `tools/make.py` |

## 2. E-P1 reference

E-P1 2.7 = `e-p1-v27-overlays14` (board/49): hooks `.lvhook` 0x6F52FB4E (9 B, replay `3e5298fccc61d8d70a`, back 0x6F52FB57),
`.battcap` 0x6F1E0FA5, `.battmark` 0x6F37CFD2; SDK `sdk/` (`fw_api.toml`, `layout.toml`, `hook/entry.S`, `features/{ov,film,meter,batt}`),
specs #17 #41 #42 #49 #50 #51 #57 #66 #89 #163 #169. Checks: `emulator/check_e068.mjs` with `ep1/widgets.mjs` (compositor, real
`sa_body`, film name / meter / battery in the camera fonts, battery capture and mark, flicker), `ep1/crop.mjs`, `ep1/rows.mjs`,
`ep1/fnar.mjs`, `ep1/startup-run.mjs` + `startup-fixture.mjs` (strict start, 13 checkpoints, live polling > 1000, glyphs, bitmaps),
`ep1/replay.mjs`, all against the external Nostalgia-OM lab (E068 only).

## 3. Which emulator core runs E085 code, and how far

**Core: om-emu's boot lab** (`third_party/om-emu` at 291b4ab, unchanged), the E-PM2 (E101) body module ported to E085 by
`emulator/gen_e085.py` (`emulator/e085/e085.mjs`, `e085dev.mjs`, every E101 address translated by om-emu's cross-build matcher,
`emulator/xlate.json`; #166). The E-P3 and E-PM2 are the same TruePic VI generation (same kernel family, same device blocks,
same GUI library); the E-P1 lab cannot run E085 (other kernel, other base). The E068 -> E085 code twin search finds nothing
for the E-P1 kernel and mov wrapper (V: `twin.py find 0x6F52FB4E 20`, 0 hits; the E-P1 kernel stubs `81 80 34 cd` have no E085
occurrence), so every E085 address below comes from E085's own code, the E-PM2 (`twin.py --src 101`) or #147 / #138.

Initial measurements, 24 December (`research_notes/E-P3 emulator parity/explore.mjs` and the original `check_e085_lv.mjs`,
stock, 5000 ms of lab time). These predate the interactive lab. **The original run issued the request but did not
finish starting live view.** The 815 count included other S-CAM commands, and time-outs could wake the loop.
Use the current T2 and T7 checks below for completion and frame delivery.

| Stage | Lab time | Evidence |
|---|---|---|
| Reset, loader copies (32 flash reads), both kernels, Usr1 .. Usr1_3, `:-)` | to ~30 ms | console, boot marks 130 |
| Camera application, 127 tasks named (task names `{u16, char[24]}` at 0x6E6497AC, name of task id n = record n-1) | 30 ms | `explore.mjs` task list |
| Live view's start `api_tft_Start_Through` (TAKE_FUNC queue 113, command 0x19), **native** | 267.9 ms | S-TAKEAPI log, not FAKED |
| Through start: the mov task's wait time-out 0x60605E70 := 1000 (0x6E89B14D) | 271 ms | observer |
| MOV_TASK (task 0x1f, entry 0x6E89AD71) passes its wait wrapper 0x6E89AF67 | 12 passes after 271 ms | observers, `lv-wait` |
| Per-frame exposure requests to the mechanism sequencer (S-CAM command 7, answered one frame later) | 815 in 5 s | S-CAM count |
| GUI event loop keeps taking events (live polling) | 75 events after 271 ms | OXF observer |
| GUI battery model computed (0x6EB8BD4F -> 0x6EBC88C3) | 4 times | observer |
| OSD engine | 24 runs, 1 bitmap | OSD model |
| Error log | only the three stock `0x2a001001` (also on the E-PM2 lab); no refused MMIO, no fault | |

With S-TAKEAPI's default (0x19 faked), the start is the same but the mov task never leaves its first wait (time-out -1): the
#166 boot report and the stand-in choice of om-emu. `check_e085_lv.mjs` therefore runs with `takeFake: []`.

**Gaps at the time of that run:** the [interactive lab](issue-180-e-p3-interactive-emulator.md) now models
frame notifications, populates the image shadows, composes overlays and drives the key scanner. The sensor,
touch panel and processing of real pictures are still missing.

| Gap | Effect | Label / what would settle it |
|---|---|---|
| IMG engine (S-IMG answers jobs at once; 0 jobs seen), sensor, live frames | the shown YUYV buffers hold no picture; the img1/2/3 shadows 0x6034CB10/14/18 read 0 in the lab | V (lab). Frame content is a RAM model in the checks (5.2), as on the E-P1 |
| Display composition of the E-P3 planes | om-emu's E101 composer finds the 8-bit OSD plane at 0x9A90004C = 0xAE457A00 and the OSD engine fills it, but composes 0 pixels: the E-P3 palette / alpha format is not the E-PM2's | U: compare the palette words at 0x9A900400.. with the E-PM2's; a screenshot is not needed by any check (they read plane bytes) |
| Keys (om-emu `e101keys.mjs` not ported) and the touch panel | no menu navigation yet | port via `gen_e085.py` (xlate.json already covers `e101keys.mjs`); I that the key ladder and pins carry over (the E-P3 key codes are the E-PL3's, #144) |
| Four stand-ins translated to the no-hook pc 0xFFFFFFF0 (S-DMA reserve / start / finish, S-DIV0) | off; the boot needs none of them (V: no fault) | V |
| Four MMIO blocks beyond the E-PM2's (0x99100000, 0x98A00000, 0x9A800000, 0x9AC00000) | plain storage (#166 `boot-e085.mjs`) | V |
| The RAM hole 0x6EA6C974.. is not loaded at reset unless op R (#138 s12, #147 2.1) | a code build's region is present only if the build's load-range edit runs in the lab too (H-FAITHFULLOAD) | V for the lab model; #147 E1 checks it |
| Battery thresholds (adjustment data absent, 0xff) | S-BATT supplies power during boot and key replay. The two direct calls temporarily remove it, run the firmware classifier, then restore the supply and both battery cells. | V |

## 4. Addresses (E085 1.6)

Independently found here and in #147 (board/140, section 2): every row below agrees with #147 where both list it.

| Role | E-P1 (E068) | E085 | Label / evidence |
|---|---|---|---|
| Settings getter (d0 tag, d1 index, a0 0) | 0x6F1C0401 | **0x6E630D6B**, 1,986 callers all `[d2,d3],12` | V: same instructions as E-P1 0x6F1C0401 and E-PM2 0x7E457C75 (`87 82 b0 00 c9 12 1c cd`) |
| Settings setter | 0x6F1C044E | **0x6E630DB8** | V: `96 87 82 b0 00 c9 0f 1c cd`; the battery level store 0x6E734FF1 calls it with prm 4978 |
| Info getter / setter (setting id) | 0x6F34CA1E (`[d2,d3],12`) | **0x6E85E1D8** (`[d2,d3],16`, 1,678 callers) / 0x6E85E22A | V: E-PM2 body 0x7E67F82B twin; ids < 6000 via 0x6E85E302 (id -> tag 0x6E9B2B60, #166) |
| MOV_TASK loop | 0x6F52F9A3 | **0x6E89AD71** (task 0x1f) | V: E-PM2 mov loop 0x7E6C33B5 shape (`0c cd .. .. 00 0c 82 ae c9`), task table row 0x6E6925FC |
| Wait wrapper = live-view hook site | 0x6F52FB4E | **0x6E89AF67**, one caller 0x6E89AD7C `call ..,[],12`, no word reference | V |
| Replayed bytes (whole instructions) | `3e5298fccc61d8d70a` | **`004208fca4705e6060`** = `clr d0; mov d0,(8,sp); mov (0x60605E70),d0` | V; no branch into 0x6E89AF68-6F (function read; #147 scanned d16/d32) |
| Back (LV_BACK) | 0x6F52FB57 | **0x6E89AF70** | V |
| Wrapper return in the loop | 0x6F52F9B3 | 0x6E89AD81 | V |
| Time-out cell | 0x6025D328 (60 / -1) | **0x60605E70**: -1 at 0x6E89AB48 (init), 0x6E89B163, 0x6E89C234; **1000** at 0x6E89B14D (through start, V lab), 0x6E89C2B1 | V |
| Battery level / power source | 0x601F349E / 0x601F34A0 | **0x6055F46A** u16 (getter 0x6E734FDD) / **0x6055F46C** u16 (getter 0x6E735001) | V: E-PM2 0x60503A3A / 3C twins (`twin.py find 0x7E53A340 24 --src 101`) |
| Level / power APIs | | 0x6E86B83D / 0x6E86B820 | V |
| GUI battery state (E-P1: the mark) | 0x6F37CFD2 (100/75/50/1/255) | **0x6EBC88C3** `[d2],8`, caller 0x6EB8BD4F (GUI data 0x10A02): battery (0x200/0x400) -> level <= 1: 4, <= 50: 3, <= 75: 2, else 1; otherwise 0 | V (disassembly, 40 cases run) |
| GUI accessors | | level -> state 0x6EE153A5 -> 0x6EE154CE; power 0x6EE153CA (vtable words 0x6EEFE9A4 / 0x6EEFE97C) | V |
| Battery check (#42 capture site) | 0x6F1E0FA5 | **0x6E73440E** `[d2],8` (S-BATT in the lab) | V (#147 2.6; lab call) |
| Mechanism requests (frame cadence) | | 0x6E818246 (S-CAM) | V (gen_e085) |
| Context cells (#147 2.3-2.5) | | disp_dev 0x60604754, gate 0x60604755, gui_sm 0x607147A8, camtop 0x605AED0D, flip index 0x6060650C, img shadows 0x6034CB10/14/18, take_focus ptr 0x60575E04 (+5) | V addresses (#147); **lab values in live view: 1, 2, 2/3, 0, 1, nonzero/0/nonzero, MF 0** (stock, 64 MiB card) |

## 5. Checks: entry points, modelled services, expected results, judging

General method (implemented): `openLab(bin)` boots the candidate in the boot lab with live view's start native; `runStart`
observes the checkpoints; `stopAtIdle` stops CPU 0 at a kernel idle loop; `callAt(fn, [regs, frame], args)` calls a stock or
candidate function from a RAM stub at 0x00030000 (`call d32,[regs],frame`, the frame of the stock callers), on a private stack
0x0003F000, interrupts off, every register restored afterwards. The stock image is run first as the **control**, with the
replay trampoline at the hook site; the candidate's direct-call results must equal the control's.

### 5.1 Start-up to live polling (implemented)

| # | Checkpoint | Stock result (control) |
|---|---|---|
| T1 | stop `labtime`, CPU 1 not parked, `Usr1_3`, `:-)`, no `[usr]firmup` | pass |
| T2 | TAKE_FUNC 0x19 issued and acknowledged with matching event ID, not faked; img1 nonzero, GUI 2/3 | 1 request, 1 reply, shooting display |
| T3 | through start: 0x6E89B14D reached and 0x60605E70 = 1000 at the end | 269 ms, 1000 |
| T4 | wait-wrapper entries after T3 >= 5 | 295 |
| T5 | every return at 0x6E89AD81 has sp, d2, d3, a2, a3 as at the call 0x6E89AD7C; >= 4 returns | 296 / 296 |
| T6 | entries at 0x6E89AF67 = arrivals at 0x6E89AF70 (> 0) | 297 = 297 |
| T7 | mechanism command 7 >= 100 **and** MOV wait returns with frame bit set >= 100 | 813 requests, 283 frame wakes |
| T8 | GUI events after T3 >= 10 | 108 |
| T9 | GUI battery model calls >= 1 | 5 |
| T10 | settings getter > 1000 and info getter > 1000 calls | 86,721 / 6,744 |
| T11 | OSD engine runs > 0 and bitmaps > 0 | 42 / 164 |
| T12 | no refused MMIO; error log only `0x2a001001` | 0; 3 x 2a001001 |

A candidate is judged by the same rows (thresholds, not equality: a code build changes instruction counts). E-P1 checkpoints
without an E085 counterpart in this lab: `parameter-division`, `calibration-return`, `camera-ramp-callback`, `image-completion-irq`
(the E-P1 lab's own stand-in points; here S-CAM / S-IMG answer those seams). `batteryMarks` at start (#42 overlays13) = T9 with
the stored value: specified for the candidate as the GUI data 0x10A02 value at each 0x6EB8BD56 (after the call), stock 0 (S-BATT
reports class 0x100, AC).

### 5.2 Live view (skeleton implemented; candidate part specified)

Implemented on every image:

| # | Entry | Expected (stock, V) | Judging a candidate |
|---|---|---|---|
| L1 | hook site 0x6E89AF67 through the replay trampoline (control only: `jmp` 0x00030100, replay `004208fca4705e6060`, `jmp 0x6E89AF70`) | taken at every pass (297), T5 balanced | a candidate brings its own `jmp`: T5 / T6 must hold with its chain in place; #147 E2 adds the chain's marker byte (below) |
| L2 | getter 0x6E630D6B, tags 0x9481, 0x3081, 0x3151, 0x30D1, 0x9A21, 0xC011, 0x8321, 0x81F1, 0x30C1 | 2, 1, 1, 0, 0, 6, 1, 0, 1 | equal to the control |
| L3 | info getter 0x6E85E1D8, ids 169 / 392 / 425 | = getter of 0x9481 / 0x3081 / 0x3151 (2 / 1 / 1) | same consistency |
| L4 | GUI battery state 0x6EBC88C3, power 0x100 / 0x200 / 0x400 / 0x300 / 0 x level 100 / 76 / 75 / 51 / 50 / 2 / 1 / 0 (cells written, restored) | the table of section 4 (40 cases) | stock table, or the build's hook rule (E4) |
| L5 | wait wrapper 0x6E89AF67 called directly with 0x60605E70 = 0 (poll) | returns 0, stack kept | same |
| L6 | battery check 0x6E73440E (S-BATT off), raw 700, mode 1 and 0 | 512 and 512 | equal to the control (#147 E3: d0 unchanged by the capture stub) |
| L7 | context cells in live view | disp_dev 1, gate 2, gui super 2 / state 3, camtop 0, time-out 1000, MF 0 | equal to the control (the img shadows are recorded, not compared) |

Specified, per build of #140 / #141 / #146 / #147 (entry points from their specs; run in the same lab after `stopAtIdle`):

| # | Build | Entry and set-up | Expected |
|---|---|---|---|
| E1 (#147) | every E-P3 code build | boot (`check_e085.py`) and T1-T12; RAM 0x6EA6C980-0x6EA7FFFF equals the file bytes after the reset loader (op R) | equal; T rows pass |
| E2 (#147) | code builds | the live passes (T4-T6) with the build's `jmp lv_entry`; read the build's `.data` marker (its map) after the run | marker = number of passes (or +1 per pass while live view), T5 balanced, (8,sp) = 0 and d0 = 1000 at 0x6E89AF70 (observer) |
| E3 (#147) | battery % | `callAt(0x6E73440E, [0x80,8], {d0 700, d1 1 / 0})` | the build's capture cells (its map) = 700 / mode / seq+1; d0 = control (512) |
| E4 (#147) | battery % | BATTERY % row ON / OFF through the info setter 0x6E85E22A (the row's id from #147 / #138 R1), 0x6055F46C = 0x200, level 75 / 1, `callAt(0x6EBC88C3, [0x80,8])` | ON, 75: 0; OFF: 2; level 1: 4 |
| E5 (#147) | plane path A | control: a stock `0x6E888ADE(1, 0)` call in the running lab, then 200 ms; candidate: its `plane_show` | the img3 shadow 0x6034CB18, 0x9A900040 and bit 0x08 of 0x9A900030 hold the buffer address in the stock form; DISPLAY queue message as the stock one |
| S1-S3 (#140), Z1-Z3 (#141) | peaking / zebra | `sa_e085` with the RAM model: a 1600-pitch YUYV buffer at an address the img1 shadow 0x6034CB10 points to, flip entry 0x606065B0 x = y = 0, settings through the getter cells | as #140 s5 / #141 s5 (edge column = index 5; Y = 240 -> index 6; img3 owned by another buffer -> nothing drawn) |
| W1 (#17) | film name | getter 0x9481 = 100 .. 105 (ART 1-6: LEICA M, PRO-MIST, ORANGE & TEAL, EVERYTHING, TRI-X 400, CINE 800; #142 s2.1) and the P/A/S/M route; pass the hook 3 times | the name box on the 448-pitch plane = the glyphs decoded independently from the E-P3 font (`gpi_get_glyph` 0x6EFD30EB source, #147 2.7, or 5 x 7 per D3); a stock Picture Mode hides the plane (kind 4) |
| W2 (#41) | focus meter | MF (take_focus +5 = 1); RAM frames flat / sharp / soft as on the E-P1 (`partly()`, `picture()`) | bar 0 / full / between; REL caption in the chosen font |
| W3 (#42) | battery % | samples through the capture stub (E3), then passes | the E-P1 sequence (97 %, median of three, never up, OFF / AC / Live Control hide) with the E-P3 scale |
| W4 (#49) | flicker | slice each pass (`e.run({maxInsns: 300})` loop inside the hook) with peaking on | no pixel of the widgets' rectangles changes during a pass |

### 5.3 Crop borders (specified)

Entry: the hook chain with peaking on, aspect through the getter tag 0x3081 = codes 1-9 (#145: same codes as the E-P1;
the AF / face area tables 0x6E9B9552 / 0x6E9C8468 hold the E-P1 rows in 320 x 240, row = code). Control: the stock tables
read from the image (each row `{x0, x1, y0, y1}`). Expected: on the 360 x 240 plane, scaled from 320 x 240 (factor 9/8 in x,
I until P0 fixes the picture rectangle), no peaking mark outside the row's window and the border lines on its edges, for all
nine codes; codes the aspect build re-points (6, 7, 8) use the build's rows. Code 9 stays portrait 3:4.

### 5.4 Menu rows (specified)

Use `emulator/e085/session.mjs` to feed the E-P3 key scanner. The physical Fn1/Fn2 mapping remains unverified.
Control: a stock OFF / ON row of the Custom Menu (item table 0x6F1DAAAC, 16-byte rows; e.g. tab A row "Face Priority",
texts 131 / 132; the menu state machine SS_MENU_MAIN 0x6F1BB054, #138 s14.2), driven by keys from live view: select, change,
leave, and read back with the info getter. Candidate (#138 route R1 or R2, decision D-M1): each new row (PEAKING, PEAKING LVL,
ZEBRA, FILM NAME, FOCUS METER, BATTERY %, MIN SHUTTER) selects, wraps, saves into the 0x85D4 store indices 10,736-10,799
(#138 s14) and reads back with the getter (d0 0x85D4, d1 index) as the stock row does; the row-state array (0x6F0DF21A, 73 rows)
and the group sizes (RAM 0x60353688) consistent. Expected values come from the stock control run.

### 5.5 Fn: picture mode and aspect (stock control tested)

The [interactive replay](issue-180-e-p3-interactive-emulator.md#what-runs) establishes the stock
control. On 1.6, Live Control remembers its last row. The two cursor parameters `0x3162` and `0x92B2`
(settings 426 and 383) both read 11 for White Balance and 169 for Picture Mode. With fresh settings
press OK and wait for GUI `4/2`, then UP. Advancing from Natural (2) gives 3, 4, 5, 6, 100–109, 7, 1
and 2 again. A separate CLI boot with saved settings reopened on Muted (3) after selecting it.
`CUSTOM` on stock opens Live Guide, not the Picture Mode strip. A key event reaching the application
is insufficient: require the right cursor, the selected picture and the strip pixels.

The [constructor probe](issue-180-e-p3-interactive-emulator.md#constructor-and-card-probes) installed
the callback in slot `0x605FD608` on boot. CUSTOM through the key scanner produced OK press and release
at `0x6E85BEEB`. Both cursors read 169, the Natural strip matched the stock RGB reference and RIGHT
selected Muted. CUSTOM in the menu passed through unchanged. The probe does not use the Fn assignment
(id 72 / parameter `0x8612`). A candidate must also check assignment, mode restrictions and a separate
aspect cycle in order `1, 3, 2, 4, 9, 5, 6, 8, 7` that leaves Picture Mode untouched.

The [BODY 1.W replay](issue-145-e-p3-aspect-ratios.md#body-1w) uses
both assignment orders in the guest's Button Function menu. Fn2 cycled
the list without changing Natural, and Fn1 opened Picture Mode. In the
other order, Fn1 selected 5:4 after Fn2 changed Natural to Muted. Both
assignments, Muted and 5:4 survived the flash-only boot. The photo then
had the expected 3776×3024 EXIF dimensions. Separate checks cover the
immediate RGB icon, both hidden INFO layouts and the P/A/S/M dial.

**Combined 2.7:** start with the cursor on a different setting. Fn must
open the [one-row Picture Mode choices](issue-144-e-p3-fn-film-looks.md#7-emulator-results-and-camera-questions)
in GUI `4/5` with either layout. A fresh `4/2` success missed the cached
row defect, and `4/3` opens only the grid. Ordinary OK must remember
the row or tile. The same packed replay checks the nine highlighted
Super Control Panel tiles, the nine size strips, both wraps and the
unselected XPN tile. Physical control wheels remain unmodelled.

### 5.6 EXIF, film looks, SD look loader

See the [interactive lab checks](issue-180-e-p3-interactive-emulator.md#film-tables) for the 1.6–1.10
selectors, the known 1.10 Y curve mismatch and the example EXIF hook. With that hook, Picture Modes
102, 103 and 107 selected through Live Control produced Velvia, Tri-X and Portra 400 in each new file's
IFD0 description. The guest writes the file and metadata; the emulator supplies no encoded image.
The [card probe](issue-180-e-p3-interactive-emulator.md#constructor-and-card-probes) also checks the
firmware's mounted file service and both ART2 selectors with valid and malformed curve-only files.
The final 2.7 names, tables and loader need their own candidate checks.

- EXIF: #166 runs the serializer 0x6E8D7B5D on every candidate (ImageDescription at +1448). #143's film name: the template
  fill 0x6E8D84AF with the name pointer at 0x6E8D8519; expected the slot's name for prm 0x9481 = 100 .. 105.
- Film looks (#142): call the tone selector chain 0x6E7632A4 and the look-curve stubs (jump table 0x6E967F6C) for each main code
  70, 69, 71, 72, 74, 73 (LV codes + 9); expected: the table pointers each build declares (stock: the records 0x6E9677D4 /
  0x6E9677F4 / 0x6E967814..), the saturation hash 0x6E967DEC and six-axis hash 0x6E967BEC entries per code (like #166's E108
  chroma check).
- SD loader (#126 / #119): the lab's card model (S-CARD, FAT16) with `LOOKS/ART2.LUT` valid and non-monotone, as the E-P1
  `card` / `fallback` cases; the loader reads through the file RPC (fread 0x6E7B75D8, queue id 0x6E697D0A) once `fat_mounted`
  0x6059C92C is set; expected: valid file copied into the slot tables, invalid file keeps the built-in look.

### 5.7 Probe builds of the other E-P3 issues

| Probe | Check here |
|---|---|
| #138 P1 `e-p3-v27-loadprobe` (segment-1 copy raised to 0x6EA80000) | `check_e085.py` and T1-T12 equal to stock (same thresholds), plus RAM 0x6EA6C974-0x6EA7FFFF = the file bytes after the reset copy |
| #147 P0 `e-p3-v27-p0` (diagnostic) | E1-E3, T1-T12, L2-L7 equal to the control |

## 6. Implementation

| File | Role |
|---|---|
| `emulator/e085/lv.mjs` | address table `A`, `LV_ENTRY`, call frames, tags / ids, `stockBattState`, the 40 battery cases, call / jmp encodings; pure judging `startupChecks`, `probeChecks`, `verdict`; lab parts `openLab` (model registration as `boot-e085.mjs`, optional replay trampoline), `runStart`, `stopAtIdle`, `callAt`, `probes`, `readCells` |
| `emulator/check_e085_lv.mjs` | the command: control (stock, trampoline) and candidate, each in its own process (`--run` mode, JSON), PASS / FAIL lines, exit 0 only when all pass; `--json OUT` |
| `emulator/e085/replay.mjs`, `photo.mjs` | [Interactive staging check](issue-180-e-p3-interactive-emulator.md#tests). A failed or missing replay fails the command. The JSON carries each page's code and RGB hash or the replay error. |
| `emulator/e085/raw-engine.mjs`, `raw-capture.mjs` | RAW register and IRQ model, native completion and paired-file checks. |
| `research_notes/E-P3 emulator parity/raw-error.test.mjs` | Independent stock controls for the handler's capacity boundary and the error file. Requires the decoded 1.6 MAIN in `build/OLY_E_085_1600_0000_0000/b0.bin`. |
| `emulator/check_e085_lv.test.mjs` | unit tests of the pure parts; with `E085_LV_INTEGRATION=1` the emulator controls: stock passes, each broken image fails the row it targets, the command on stock, a failing child refused |
| `emulator/e085/broken.py` + `emulator/test_e085_lv.py` | five deliberately broken images (repacked stock, one change each) and their tests |
| `tools/make.py`, `tools/test_tools.py` | E085 staging runs `check_e085.py` then `check_e085_lv.mjs` on the same snapshot (per-body command table in #174's form) |
| `research_notes/E-P3 emulator parity/` | `twin.py` (masked E068 / E101 -> E085 search), `explore.mjs` (the start's report, any stand-in choice), `crap_js.py` (CRAP from node lcov), `test_tools175.py` |

Run (from the worktree root, `build/node`, `build/toolchain`, `firmware/*.BIN`, `third_party/om-emu` in place as in #166):

```sh
.pen-heavy-tools/heavy.sh build/node/bin/node emulator/check_e085_lv.mjs build/<name>/OLY_E_085_1600_0000_0000.BIN
build/node/bin/node --test emulator/check_e085_lv.test.mjs                       # pure, no emulator
E085_LV_INTEGRATION=1 .pen-heavy-tools/heavy.sh build/node/bin/node --test --test-concurrency=1 emulator/check_e085_lv.test.mjs
../.pen-heavy-tools/heavy.sh build/node/bin/node --test --test-concurrency=1 --test-reporter=tap emulator/e085/raw-engine.test.mjs emulator/e085/raw-capture.test.mjs "research_notes/E-P3 emulator parity/raw-error.test.mjs"
python3 -I emulator/test_e085_lv.py; python3 -I "research_notes/E-P3 emulator parity/test_tools175.py"; python3 -I tools/test_tools.py Make
```

## 7. Results

### Interactive staging review (27 December)

Stock 1.6 and archived BODY 1.10 passed **77/77** after the direct battery
classifier check restored the lab supply. Both runs had 813 command 7
submissions, 283 frame wakes, both menu wraps and a guest-written portrait
file with 2272×3024 EXIF. This check does not compare the film tables:
BODY 1.10 still fails the separate strict Y-content check in section 5.6.

The 54-test integration run had no failures or skips. The fifth broken
image, `portrait-wrap`, changes the reverse limit at `0x6F0F1ACA` from
4 to 3. Only the interactive row failed, with `Image Aspect wrap`. The
targeted replay and power-supply mutations caught 14/14 and 7/7 changes
respectively; the Python negative-control tests caught 6/6.

### Original startup and direct-call results (24 December)

- Stock as candidate: **75/75 passed** (control 3.7 s, candidate 3.5 s of wall time); values in 5.1 and 5.2.
- Negative controls (`emulator/e085/broken.py`, each a valid repacked file with one change): `battery-75` (`cmp 75` -> `cmp 76`
  at 0x6EBC88EE) fails L4; `id-425-tag` (setting 425's tag 0x3151 -> 0x9481 at 0x6E9B3204) fails L2 (0x3151 = 0, IS no longer
  initialised) and L3; `wait-frame` (`ret [],12` -> `ret [],8` at 0x6E89AF90) fails T1, T3-T5, T7, T8 and the idle stop;
  `through-1000` (`mov 1000` -> `mov 999` at 0x6E89B14A) fails T3 and L7 (time-out 999). A first version of the battery break (75 -> 76) passed
  because the case list had no level 76: the boundary levels 76, 51, 2 were added (40 cases); a first `id-425` break to tag
  0x3150 passed (an unknown tag reads like the old one), replaced by an existing tag.
- Tests: `check_e085_lv.test.mjs` 9 (6 pure + 3 emulator), all pass; `test_e085_lv.py` 4; `test_tools175.py` 6; `test_tools.py
  Make` 13.
- Coverage (node V8, child processes included; final run 2026-12-24): `lv.mjs` lines 225/225, functions 40/40, branches
  107/115; `check_e085_lv.mjs` lines 61/61, functions 7/7, branches 20/22. **CRAP** (comp^2 (1-cov)^3 + comp, threshold 30):
  JS 47 functions, max **19.0** (`probeChecks`, complexity 19, fully covered), none over 30; Python (coverage.py 7 via uv,
  branch) max **16.4** (`crap_js.blank`, complexity 16, 89 %), `twin.main` 12 -> 100 % after its CLI tests (was 54.7 at 33 %);
  `broken.py` max 2.
- **Mutation testing not run: owner decision** (2026-12-23). Not needed before ready in my judgement: every row has a broken
  image or a unit case that flips it, and the four emulator negative controls exercise the judging end to end.
- The final emulator run was suspended by heavy.sh under load for about 18 minutes; the wall-clock timeout of the child
  process (then 900 s) fired during the pause and failed one test. The wall-clock limits are now 2-3 h safety nets (lab time
  bounds every run); the test passes in 3.9 s.
- Evidence scripts without tests: `explore.mjs` (a report printer used to find the stages of section 3; nothing judges with it).

## 8. Open items and camera-only questions

- None of the implemented checks needs the camera. The camera-only questions belong to the builds: #147 P0 (plane path A/B,
  frame byte order and picture rectangle, gui states, font legibility, whether battery state 0 hides the icon), #144 F1 (Fn path),
  #138 P1 (segment-1 copy).
- The palette matches all 256 entries in RAM. Physical display blending and the Fn1/Fn2 mapping still need confirmation.
  Test native live-view timing again on each candidate (the T thresholds allow for timing changes).
- For other agents: the lab **does** run live view's start natively (TAKE_FUNC 0x19 with `takeFake: []`), so #147's RAM-model
  cells can be read live (L7 values). The proposed overlay, peaking and zebra checks still need candidate code.

## 9. Builds: reproduce and rebuild

No firmware build or build spec belongs to this issue (host tooling only). The broken images of section 7 are written to a scratch
folder under `build/` by the integration test and removed by it; they are never staged. The checks are reproduced by the commands
of section 6; the stock file is `python3 -I tools/fetch.py e-p3` (sha256 `1fb43cbd…2a1e13`, `firmware/SHA256SUMS`).
