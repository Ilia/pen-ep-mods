# Spec: issue #95 (PL-13), diagnostic log to SD: a RAM ring, a bounded two-file rotation, written through #88's `sd_put`. Builds `e-p1-v26-log` (stage A) and `e-p1-v26-logk` (stage B, kernel message tap)

Issue: https://github.com/Ilia/pen-ep-mods/issues/95 (PL-13 "Diagnostic logging to SD", P2). Prerequisites named in the issue: PL-06 (= #88) and PL-11 (plugin side, drops out under the in-firmware framing, I).
Date 2026-12-08. Static research. Nothing built, flashed or run on the camera. Nothing in the repo was changed except this file.
Labels: **V** read from the bytes (address given) or from a camera-passed note, **I** inferred, **U** needs a camera measurement or an owner decision.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`, block 0 = `build/OLY_E_068_1402_0000_0000/b0.bin`.

**Framing (owner, 2026-12-07, comment on #95):** features are built into the firmware; there are no runtime plugins in 2.x. #95 is a **client of #88's contract** (`sd_put`, `sd_idle`, `sd_tick`, one job table), linked into the shared C image of #84. It owns no request, no mount gate and no sector buffer. Read `issue-88-sd-card-access-api.md` first; this file only adds what is specific to the log.

## 0. Verdict

| Question | Answer |
|---|---|
| Feasible? | **Yes, as a client of #88.** The log itself is plain RAM and text. The only risky part is the first write by our code, and that risk belongs to #88 (stages S0 and B1-B7). No new hardware fact is needed for stage A. |
| What is "verified events and errors" here? | Stage A: only what our own code sees and can prove: boot, card mounted / removed (epoch), each #88 job result, every non-zero `sd_get` / `sd_put` status, each flush result. Stage B adds the stock kernel's own error messages (V hook, **U** how often the stock firmware prints in normal use). |
| Can it log a crash? | **No.** "Kernel Stop" (0x6F1A0DA3) ends in `bra .` (V); every flush needs the mov task and the file task. The last flush before a crash is the last thing on the card (at most 15 s old). Said plainly in the file header and the README. |
| Rotation and bound | Two files, `LOG/LOGA.TXT` and `LOG/LOGB.TXT`, 2,048 B each, one per boot, alternating. At most 4 KB on the card, ever. |
| Sensitive data | None by design: numeric codes only. No file names, no EXIF, no GPS, no serials, no RAM dump, no string is ever dereferenced (FR1). |
| Effort | **M** (stage A: about 450 B of C, one flash after #88 stage B has passed). Stage B: **S** (two stubs of about 25 B), but it patches kernel code that the updater also runs: owner decision D3. |

## 1. Goal and acceptance (issue PL-13-AT1..AT4 mapped)

| ID | Issue wording | Pass if (this spec) |
|---|---|---|
| FR1 / AT1 | bounded log, verified events, rotation, no sensitive data, safe failure | Camera L2-L9: file at most 2,048 B, two files at most, event order = real order, no file names or other card data in the text, no hang and no photo damage when the card is missing, full, write-protected or pulled. Simulator: ring wrap, duplicate merge, text golden, file choice, failure latch (section 7) |
| FR2 | native behaviour and settings kept | No setting, menu row, text, element or Fn value is added. Stage A changes no stock byte (only 0xFF runs, one pre-tick registration and the log calls inside #88's own unit). A card without `LOG/` is never written (D1). Pass: rows 1-13 of `docs/camera-checklist.md` unchanged |
| FR3 | validate inputs and state, no partial mutation | `log_ev` only stores into the ring; the flush formats into `SD_BUF` and calls `sd_put` once; a reject by `sd_put` (0x7001 / 0x7002 / 0x0D0E / 0x0E00) changes nothing but the failure latch |
| AT2 | negative and fallback | No card, `LOG/` missing, card write-protected, card full, card pulled mid-run, garbled old log file (bad header): no hang, no retry storm, no unrelated setting change; with the module absent the build equals `e-p1-v26-sdio` behaviour |
| AT3 | regression | `docs/camera-checklist.md` rows 1-13, `tools/photo_check.py` 0 errors on every photo shot during the log tests, start-up time as `e-p1-v26-sdio`, OK-held updater runs |
| AT4 | evidence | sha256 of stock and builds, simulator log, the status table the log itself fills (it records the exact write-protect and card-full codes that #88 lists as **U**), open items |

Non-goals: logging crashes, logging key presses or file names, a settings UI, a log viewer, append, more than two files, a RAM or register dump, network or USB output, a runtime on/off setting (D1 gives an opt-in by folder instead).

## 2. Facts the log stands on

### 2.1 From #88 and #84 (not re-derived; V there)

| Fact | Where | Label |
|---|---|---|
| `sd_put(sd_io *)` entry 0x6F341D40: dir (11 B + NUL), name (11 B), `buf` (NULL = `SD_BUF` 0xAF1B7000, 4,096 B), `size` 1..0x100000, `flags` `SD_MKDIR`; returns the raw file-task status or 0x7001 (rejected, no RPC) / 0x7002 (busy). Whole-file write, deletes an old file of that name first, no append | #88 4.1, 2.1 | V code, **U** never run by our code |
| `sd_idle(n)`: mounted, u32 0x6025D328 == 60 (live view through-run), byte 0x60244851 == 0, `n` consecutive quiet passes. One pass is one mov-task wake: 60 ms in live view, so n = 200 is about 12 s (I) | #88 4.4 | V terms, U (0x60244851 meaning) |
| Pre-tick registry `SDK_PRE_TICK(fn)` runs once per mov-task pass from the shared hook 0x6F52FB4E; `fn` is `void f(void)` | #84 3.3 | V (s0 hook camera-passed) |
| #88 reserves for #95: code 0x6F336E00-0x6F336FFF (512 B), ring 0x6F337600-0x6F337DFF (2,048 B, RAM through the 0xAF alias), state 0xAF339E7A-0xAF339E7F (6 B). #88 calls a weak `log_ev(code, arg)` | #88 4.7, README | V (claims) |
| Log files: `LOG/LOGA.TXT`, `LOG/LOGB.TXT`, 2,048 B, created by `SD_MKDIR` | #88 4.5 | design |
| R1: `sd_get` / `sd_put` / `SD_BUF` only from the mov-task hook | #88 4.2 | rule |

### 2.2 New in this spec (read from the bytes this session)

| Fact | Address | Label |
|---|---|---|
| Reserved ranges are 0xFF in stock: 0x6F336E00-0x6F336FFF, 0x6F337600-0x6F337DFF, and the spare 0x6F337E00-0x6F337FFF | `b0.bin` scan | V |
| None of the 63 `builds/*.json` writes any of those ranges, 0x6F339E7A-0x6F339E7F, or the three kernel sites below | scan of every block-0 op | V |
| **Kernel formatted print** at 0x6F1A0BC9: entry bytes `fa fe c4 fe 3c` (`add -316,sp; mov sp,a0`). Format string pointer at (12,sp) at entry (the body reads it as (328,sp) after the `add`, 0x6F1A0BF1). Calls the formatter 0x6F1A177A, then `puts` 0x6F1A07D7. 127 callers, all `call ...,[d2,a2],8`. d0, d1, a0, a1 are overwritten before use, so a stub may clobber them | 0x6F1A0BC9-0x6F1A0C22 | V |
| **Kernel Stop** at 0x6F1A0DA3: `mov 0x6F1AF8EF,d0` ("Kernel Stop!!\n" at 0x6F1AF8EF), prints through 0x6F1A0BC9, then `bra .` at 0x6F1A0DB0 (an endless loop). 30 callers, all `call ...,[],8` (0x6F1A02F3 ... 0x6F1A3DD8). Entry bytes `fc cc ef f8 1a 6f 42 04` | 0x6F1A0DA3-0x6F1A0DB0 | V |
| **Console sink:** `puts` 0x6F1A07D7 (15 callers) writes each character with 0x6F1A6965, which waits on the UART status register 0x98E0001C and stores to 0x98E00018. Nothing reaches the card. Whether a normal camera prints anything in normal use is **not known** | 0x6F1A6965, 0x6F1A07D7 | V code, **U** traffic |
| Strings that go through the printf path include `Queue_Write_Error!!(%d)` 0x6F1B0005, `Error in Mfree()` 0x6F1AFC2D, `OAM_Malloc Small_Heap Failed !` 0x6F1B13D9, `[ui_key.c] QW error: appevent_queue` 0x6F2DC558, `write_flash_normal_error :` 0x6F1B15F9, `[FLSH]Flash Access Guard Error!!!` 0x6F1AF981. (Some use a different sink: 0x6F1A061F, a syscall stub with 1,306 callers, **not decoded**.) | string scan | V (strings), U (sinks) |
| **Clock:** 0x6F22B019 stores the current FAT date-time word through a pointer that is the caller's first stack argument ((4,sp) of the caller, (28,sp) in the callee); frame `[a2],24`. It reads the clock with 0x6F1BD8A8 and converts with 0x6F1BDB33. #52 plans to use the same call. FAT word: bits 31..25 year-1980, 24..21 month, 20..16 day, 15..11 hour, 10..5 minute, 4..0 second / 2 | 0x6F22B019-0x6F22B033; #52 2.2 | V code; **U** whether it is safe and fast from the mov task, and whether the camera clock is set |
| The kernel range is loaded at reset on the normal **and** the updater path | file-api.md Q1 | V |

## 3. Design

### 3.1 Event record and text (decision D2 changes #88's "4-byte record" to 8 bytes)

Record, 8 B, in the ring: `{u16 t; u8 code; u8 rsv; u32 arg}`. `t` = low 16 bits of the FAT word (hour, minute, second / 2; the date is written once in the file header). `code 0xFF` = empty slot (stock fill, no init needed). `arg` uses its low 24 bits in the text.

| Code | Name | `arg` | Source | Stage |
|---|---|---|---|---|
| 0x01 | BOOT | build id (u32 CRC of the spec name) | first `log_tick` | A |
| 0x02 | CARD | `epoch << 8 \| mounted` | `sd_tick` mount change | A |
| 0x03 | JOB | `job << 16 \| status` | #88 job runner | A |
| 0x04 | SDERR | `status` of any non-zero `sd_get` / `sd_put` (0x0D0E, 0x0E00, 0x0E0C, 0x7001, 0x7002 or a raw I/O code) | `sd` | A |
| 0x05 | FLUSH | `lines << 8 \| seq` | `log_flush`, status 0 | A |
| 0x06 | FLUSHFAIL | `status` | `log_flush`, status != 0 | A |
| 0x07 | DROP | duplicates merged since the last flush (u8) | `log_flush` | A |
| 0x10 | KMSG | address of the kernel format string (24 bits) | printf tap | B |
| 0x11 | KSTOP | caller of Kernel Stop (24 bits) | stop tap (D3) | B, optional |
| 0x30-0x3F, 0x40-0x4F, 0x50-0x5F | reserved | #90 pipeline, #91 EXIF, #87 key | proposal only; a spec may log through `log_ev` when it ships, with a numeric code only | later |

A record whose (code, arg) equals the previous record is not stored; `drop` (u8, saturating) counts it. This stops an error storm from filling the ring.

File, at most 2,048 B (4 sectors): a 48-byte header, then at most **100** lines of 20 bytes, oldest first, the newest 100 events:
```
PENLOG1 SEQ=000012 B=2606A0F3 D=007 DATE=20261208   (padded with spaces to 46 B, then CR LF; exact fields D6)
HHMMSS CC AAAAAAAA\r\n        one event: time, code, arg (hex, 8 digits)
```
The ring holds 255 records, so a boot with more than 100 events keeps all of them in RAM but shows the newest 100 on the card. Numbers are decimal (SEQ, D) or upper-case hex; no other character class. There is no file name, path or string in the text.

### 3.2 Ring, mailbox, state

| Item | Address | Size | Note |
|---|---|---|---|
| Ring | 0x6F337600-0x6F337DF7 (RAM through 0xAF337600) | 255 x 8 = 2,040 B | 0xFF in the image; written only by the mov task (single writer, I) |
| Mailbox (stage B) | 0x6F337DF8-0x6F337DFF (0xAF alias) | 8 B: `u8 full, pad(3), u32 fmt` | the only thing a stock-code tap writes; lock-free, one slot, a second message while it is full is counted in `drop`. The tap never touches the ring (no atomics needed) |
| State | 0xAF339E7A-0xAF339E7F | 6 B: `head u8`, `flags u8`, `drop u8`, `seq u16`, `cool u8` | `.data` explicit init `00 00 00 0000 FF` (stock fill is 0xFF). flags: bit0 dirty, bit1 sel (0 = A, 1 = B), bit2 wrapped, bit3 failed, bits 4-7 epoch nibble at failure |

All ring and mailbox access goes through the 0xAF (uncached) alias. The ring is in the reset-copied image, so it is empty at every power-on. That the 0x6F337xxx pages take writes through 0xAF is **I**: the v25 loader wrote a 1 KB buffer at 0xAF1B4400 and a flag at 0xAF1B3920 in the same image (V camera); stage A step L1 proves this exact range.

### 3.3 Flow (all in the mov task, as a registered pre-tick `log_tick`, after `sd_tick`)

```
log_tick():
  if first call: log_ev(BOOT, build_id)
  if mailbox.full: log_ev(KMSG, mailbox.fmt); mailbox.full = 0            # stage B
  if cool < 255: cool++
  if !dirty or cool < 255: return                  # at most one flush per about 15 s (I)
  if failed and epoch_nibble == (sd_epoch() & 15): return    # no retry until the card changes
  if !sd_idle(200): return                         # live view, quiet about 12 s, no capture
  log_flush()

log_flush():
  n = min(100, records in ring); fmt header + n lines into SD_BUF    # newest 100, oldest first
  io = { "LOG        ", name = sel ? "LOGB    TXT" : "LOGA    TXT", NULL, size, 0, 0, 0 }   # flags 0: no SD_MKDIR (D1)
  st = sd_put(&io)
  if st == 0: dirty = 0; cool = 0; failed = 0; log_ev(FLUSH, n << 8 | seq)   # the FLUSH record is stored now, written by the next flush
  else:       failed = 1; epoch_nibble = sd_epoch() & 15; log_ev(FLUSHFAIL, st)

job J7 log_boot (boot job, after the other jobs, only when LOG/ exists):
  read LOGA.TXT and LOGB.TXT with sd_get (SD_TEXT); parse "SEQ=" from byte 8 on (digits only, 1..6)
  bad or missing header = seq 0;  sel = (seqB < seqA);  seq = max(seqA, seqB) + 1 (0xFFFF wraps to 1)
  # the file with the lower SEQ is overwritten; the current boot always rewrites the same file
```
Per-boot alternation (not per-flush as #88 4.7 sketches): within one boot every flush rewrites the same file, so the **previous boot's file is never touched**. A power loss during a rewrite (delete first, then write) costs the current boot's partial log, never the older one. This refines #88 4.7 (D4).

Why no timer: the flush condition counts mov-task passes (`sd_idle(200)` and `cool`), so no tick counter is needed (none found, #32 2). A camera left in menus or playback never flushes (the mov task has no time-out there, #88 2.1); events wait in the ring. Said in the README.

Wall-clock time: `fw_fat_now(&w)` is one row of `sdk/fw_api.toml` (0x6F22B019, args "block": the thunk stores d0 at its own (4,sp) and calls with `[a2],24`; the same row #52 needs, one owner). D2: if the call is slow or unsafe, `t` becomes a pass counter and the header says `T=PASS`.

### 3.4 Stage B: kernel message tap (needs owner decision D3)

| Site | Stock | New | Stub (in the spare 0x6F337E00-0x6F337FFF) |
|---|---|---|---|
| 0x6F1A0BC9 (block-0 0xF7A9), 5 B | `fafec4fe3c` | `dc rel32` (`jmp kmsg`) | `mov (12,sp),d0; movbu (MBOX),d1; cmp 0,d1; bne full; mov d0,(MBOX+4); mov 1,d1; movbu d1,(MBOX); back: add -316,sp; mov sp,a0; jmp 0x6F1A0BCE; full: (drop++) bra back`. about 30 B, clobbers d0, d1 only (V that they are dead at entry) |
| 0x6F1A0DA3 (block-0 0xF983), 6 B (optional, D3) | `fccceff81a6f` | `dc rel32 cb` (`jmp kstop`, nop) | stores the caller address (the return address) in the mailbox with a KSTOP flag, replays `mov 0x6F1AF8EF,d0`, `jmp 0x6F1A0DA9`. It never returns to anything that could flush: it only helps if a flush happened after the message and the mov task still runs (**U**) |

Both functions are kernel code that **the updater also runs** (V, file-api Q1). A faulty stub there would break the OK-held recovery path. Rules: the stubs touch only the mailbox and never fault (fixed absolute addresses, no pointer from the stock side); the first stage-B build (`logkc`) is a counter-only canary with the same patch sites; D3 asks the owner before anything is flashed. Rate control is part of stage B: the first measurement (K1) decides whether a per-format limit is needed (a 64-entry table of format address and count, +190 B, only if K1 shows more than a few messages per minute).

## 4. Patch sites and free space (new specs `builds/e-p1-v26-log.json`, `builds/e-p1-v26-logk.json`; never edit a pinned or existing spec)

Base: `e-p1-v26-sdio` (the #88 read build) **rebuilt** with `-DFEAT_LOG` through `sdk/build.py` (#88's sdio calls `log_ev` only when the feature is linked; a call to an unlinked entry would execute 0xFF bytes, so it is a build flag, not a weak symbol, D5). Until #84 S1 exists: a throwaway copy of `research_notes/E-P1 2.6 stage 0/` as #88 plans. #88's write canary build (`sdiow`, stage B of #88) must pass first.

| # | Address | Block-0 offset | Stock -> new | Size / budget |
|---|---|---|---|---|
| 1 | `log` unit: `log_ev` fixed entry **0x6F336E00**, then `log_tick`, `log_flush`, `fmt_rec`, `pick_file`, `log_boot`, rodata (header text, names) | 0x1A59E0 | 0xFF -> code | **<= 512 B** (0x6F336E00-0x6F336FFF); estimate 380-480 B (I, not compiled) |
| 2 | ring | 0x1A61E0 | 0xFF stays | 0x6F337600-0x6F337DF7 (2,040 B), no image bytes; linker symbol, `.bss` stays empty |
| 3 | mailbox (stage B) | 0x1A69D8 | 0xFF stays | 0x6F337DF8-0x6F337DFF (8 B) |
| 4 | RAM state | 0x1A8A5A | 0xFF -> `00 00 00 00 00 FF` | 6 B at 0xAF339E7A-0xAF339E7F |
| 5 | `sdio` unit calls `log_ev` (SDERR, CARD, JOB) | 0x1B0920 | inside #88's op | +30 B inside #88's 704 B (estimate 520-590 B used, I) |
| 6 | `log_tick` pre-tick registration | in the #84 image | | +6 B |
| 7 | job table row J7 `log_boot` | in #88 row 2 (`core_cold`) | | about 12 B of the 512 B (#88 estimate 300-400) |
| 8 | stage B, printf tap (section 3.4) | 0xF7A9 | `fafec4fe3c` -> `dc rel32` | 5 B + stub 30 B |
| 9 | stage B, stop tap (optional) | 0xF983 | `fccceff81a6f` -> `dc rel32 cb` | 6 B + stub 20 B |
| 10 | stage B stubs | 0x1A69E0 | 0xFF -> code | **<= 512 B**, 0x6F337E00-0x6F337FFF, claimed **only** by stage B |

Free-space check (2026-12-08, after `git pull` at 3545fa9; every file of `docs/specs/` and the README table read): rows 1-4 and 10 are 0xFF in stock and no op of the 63 `builds/*.json` writes them (V). Neighbours: #87 0x6F336C00-0x6F336DFF (ends one byte before row 1), #46 0x6F336800-0x6F336BFF, #84 `core_cold` 0x6F336200-0x6F3367FF, #74 0x6F337000-0x6F3371FF, #82 0x6F337200-0x6F3375BF + RAM 0xAF3375C0-0xAF3375FF (ends before the ring), #67 0x6F338000+. **Clashes: none.** #84 2.3 and #88 call 0x6F337E00-0x6F337FFF free; this spec claims it for stage B only. Shared with others: the RAM state is #88's spare (0xAF339E7A-0xAF339E7F, 6 B, all used, none left); the pre-tick registry and job table are #84 / #88 (sub-rows only).

## 5. What #95 changes in other specs

- **#88 4.7:** records 4 B -> 8 B (D2); alternation per boot, not per flush (D4); `LOG/` is opt-in, not `SD_MKDIR` (D1); #88's `log_ev` becomes a build flag (D5). #88's text-format sketch "16 B per line, 128 lines" is replaced by 48 B + 100 x 20 B.
- **#52 3.1:** the `sd_put` / `sd_last` note for #95 is superseded by #88. `fw_fat_now` is one row shared with #52's `fatname`.
- **#87 K2 (b) "probe log (probe builds only)":** may call `log_ev` instead of keeping its own; not required.

## 6. Test plan, mutation, CRAP

1. Builder `research_notes/E-P1 log/build_log.py` (later `sdk/features/log/` + `sdk/specs/e-p1-v26-log.toml`): asserts every `expect`, all claimed ranges 0xFF in stock and in the base, no overlap with any op or any README range, `log_ev` at 0x6F336E00 by `ASSERT`, row 1 <= 512 B, row 10 <= 512 B, `.bss` empty, state init bytes, stage B sites match the stock bytes above.
2. pytest: op list = base + rows 1-7 exactly (stage B adds 8-10); refuses a base with a changed `expect`; refuses a build that claims row 10 in stage A; `log_model.py` (ring, merge, file choice, seq parse, text) equals the host build of `log.c` on 2,000 random event streams and 500 random header bytes.
3. Simulator (`mn10300-elf-run`, #84 harness; fakes for `sd_put`, `sd_get`, `sd_idle`, `sd_epoch`, `fw_fat_now`): ring wraps at 255 and `wrapped` is set; a repeated (code, arg) is merged and counted; newest 100 lines oldest-first; header text golden; `sd_put` called with dir `LOG        `, the right name, size = 48 + 20 n, flags 0; status != 0 sets `failed` and no second call before the epoch nibble changes; success clears it; `cool` limits to one flush per 255 passes; seq parse: missing, 0 B, no `SEQ=`, 7 digits, 0xFFFF; file choice for every (seqA, seqB) pair in 0..3; d2, d3, a2, a3, sp preserved; stage B: the mailbox full flag is cleared after the drain, a second message while full only counts.
4. Mutation: `build_log.py` and `log_model.py` with the repo's `mutmut` setup (target at least 95%, every survivor named missing test or equivalent: strings, padding); the C with `sdk/tools/cmut.py` (#84 S3) or the stage-0 throwaway: no survivor in the ring index, the merge test, the 100-line limit, the file choice, the failure latch, the `cool` and `sd_idle` terms. **Not run here (nothing built).**
5. CRAP (threshold 30): `log_ev` about 4, `hex8` 2, `fmt_rec` 5, `log_flush` about 9, `pick_file` about 6, `parse_seq` about 6, `log_tick` about 9, `log_boot` about 5 (I; split `log_tick` if over 10). Coverage from the host build with gcov (as #84 3.4). **Not measured here.**

## 7. Camera test checklist (owner; flash from stock or v25 with OK held; one stage at a time; spare card; #88 S0 and B1-B7 first)

| # | Do | Pass if |
|---|---|---|
| L0 | Precondition: #88 `sdiow` passed B1-B7 (write, replace, write-protect, full, power loss) | yes, else stop |
| L1 | Flash `e-p1-v26-log`, card **without** `LOG/`. Live view 60 s. MENU > FIRMWARE | BODY 2.6, normal start, **no file or folder created** (compare the card listing). Proves D1 and, with L2, that the ring range takes writes |
| L2 | Create `LOG/` on the computer (`tools/make_card.py` once it exists). Power on, live view, do nothing for 20 s | `LOG/LOGA.TXT` exists, at most 2,048 B, header `SEQ=000001`, lines BOOT, CARD, JOB in time order, card clean (`fsck.vfat -n` / `diskutil verifyVolume`) |
| L3 | Power cycle three times, waiting 20 s each | A, B, A in turn; SEQ rises by 1; the file **not** being written is byte-identical (sha256) |
| L4 | In live view pull the card, wait 5 s, insert, wait 20 s | after the next flush: CARD removed / mounted lines, or no line if the swap is missed (records #88 A4: **U**) |
| L5 | Rename `LOOKS/` away, power on | a JOB line with status 0x0E00 for the look loader; no hang |
| L6 | Write-protect the card, power on, 30 s; then a full card; then normal again | FLUSHFAIL with the raw status in the next log (**record the exact write-protect and full codes**: fills #88 U); exactly one failed attempt per card epoch (file mtime and phone slow motion: no repeated stalls); after un-protect and re-insert the flush works |
| L7 | Burst RAW+JPEG for 10 s, then idle 20 s, repeat 5 times | no flush during or within 12 s of a capture (line times against the shot times); `photo_check.py` 0 errors on all photos |
| L8 | Phone at 240 fps across a flush | freeze time recorded (U: ms); no visible stall in the shutter path |
| L9 | Power off during a flush (spare card, repeat 5 times) | card clean; the other file intact; the current file missing or older |
| L10 | 20 power cycles | still two files, each at most 2,048 B, SEQ continuous, no growth in the stall |
| L11 | Rows 1-13 of `docs/camera-checklist.md`, OK-held updater, start-up time against `e-p1-v26-sdio` | all pass, within noise |
| K0 | (stage B, only after D3 = yes) flash `logkc`: counter-only canary, the count of printf-tap hits in the FIRMWARE-screen digit (0xAF36DA73, V pattern) | normal start; the updater still runs with OK held (do this first, on a spare card) |
| K1 | `logkc`: 10 minutes each in live view, menus, playback, a shot, a burst, zoom, power off/on; read the count | records how often the stock firmware prints; decides whether the rate table is needed |
| K2 | Flash `e-p1-v26-logk`; repeat L2, L7, L11 | KMSG lines (if any) carry format addresses that match the strings in 2.2; photos 0 errors; updater runs |

Regression list: `docs/camera-checklist.md` rows 1-13; SD look loader (ART and `Lnnnn` when ported); live-view overlay; photo files; start-up time; updater.

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| First write by our code corrupts the FAT | lost photos | I (stock DPOF uses the same requests); #88 S0, B1-B7 first, spare card, `fsck` every time |
| A flush stalls live view or delays a shot | missed picture | **U** (L8); guarded by `sd_idle(200)`, one flush per 15 s, 2 KB per write |
| The card is written when the owner did not ask | unexpected writes | removed by D1: no `LOG/`, no write |
| Another task uses the FAT layer while we write | corrupt entry | U (#88 2.1: no lock found); same guard as #88 |
| Stage B stub faults in kernel code the updater runs | no recovery | rejected by default (D3); canary first; touches only the mailbox; rollback needs the OK-held updater, so first test on a camera with the updater verified |
| Message flood fills the ring | old events lost | merge of equal records, `drop` count, optional rate table (K1) |
| Camera clock not set | wrong times | I; sequence order is still right, header carries the date |
| Log text leaks something | privacy | V by design: numeric codes, no string dereference, no file name; reviewed in the simulator (output alphabet test) |

Rollback: power off, hold OK at power-on with the previous file (stock, v25 or `e-p1-v26-sdio`) in `DCOLYMP`; the log unit sits after the update decision 0x6F1BB018 (V, s0 README) and its bytes are 0xFF runs; stage B is the exception (kernel sites), see D3. Delete `LOG/` on the computer. Pinned builds stay untouched.

## 9. Decide before build

| ID | Decision | Options / default |
|---|---|---|
| D1 | Opt-in or automatic folder | default **opt-in**: write only when `LOG/` already exists (flags 0, 0x0E00 = off for this card epoch). Alternative `SD_MKDIR` (the card always gets a `LOG/` folder) as #88 4.7 sketches |
| D2 | Record size and time source | 8 B record with the FAT time word (default); or keep 4 B (u16 time + u8 code + u8 arg) and drop 24-bit args; or a pass counter if `fw_fat_now` is slow or unsafe in the mov task (**U**, L2 shows it) |
| D3 | Stage B: patch kernel code that the updater also runs | default **no** until the owner agrees; the printf tap first (K0 canary), the Kernel Stop tap only if the mov task is shown to survive it (not testable safely; so default drop) |
| D4 | One file per boot, alternating | default yes (previous boot never touched); alternative per flush (#88 4.7) |
| D5 | `log_ev` as a build flag (`-DFEAT_LOG`) instead of a weak symbol | default flag (a missing entry would run 0xFF) |
| D6 | Header fields and date format | `SEQ`, build id, `D`, date, at most 46 B; implementer fixes the exact text and the golden test |
| D7 | Flush guards | `sd_idle(200)` and one flush per 255 passes (defaults, I); adjust after L8 |
| D8 | Build id | CRC32 of the spec name (default); or a hand-set constant per candidate |
| D9 | #87 / #90 / #91 events | none in this build; reserved code blocks only. Each of those specs adds its own `log_ev` calls if it wants them |
| D10 | Rate table for KMSG (+190 B, 64 formats) | only if K1 shows more than a few messages a minute |

## 10. For `docs/specs/README.md` (the coordinator adds these)

Clash index:

- **#95 diagnostic log (`issue-95-diagnostic-log.md`):** client of #88 (`sd_put`, `sd_idle`, job J7); no request, buffer or mount gate of its own. Ring 0x6F337600-0x6F337DF7 (255 x 8 B, single writer = mov task), mailbox 0x6F337DF8-0x6F337DFF (stage B), code 0x6F336E00-0x6F336FFF (`log_ev` fixed entry 0x6F336E00), state 0xAF339E7A-0xAF339E7F (all 6 B used). **#88 4.7 changes:** 8-B records, one file per boot (alternating A / B), `LOG/` opt-in (no `SD_MKDIR` by default), `log_ev` is the build flag `-DFEAT_LOG`.
- **Event codes:** 0x01-0x07 (module), 0x10-0x11 (kernel tap), 0x30-0x3F #90, 0x40-0x4F #91, 0x50-0x5F #87 are reserved; a feature that wants to log calls `log_ev(code, arg)` with numeric data only.
- **Stage B kernel taps:** printf entry 0x6F1A0BC9 (block-0 0xF7A9, 5 B) and Kernel Stop 0x6F1A0DA3 (block-0 0xF983, 6 B) are written only by `e-p1-v26-logk`; nobody else hooks them. Kernel code the updater runs: owner decision D3 first.
- **`fw_fat_now` (0x6F22B019, frame `[a2],24`, pointer in the first stack argument)** is one `fw_api.toml` row shared with #52.

Claimed free space:

| Range | Spec |
|---|---|
| 0x6F336E00-0x6F336FFF (512 B code, `log_ev` at 0x6F336E00), 0x6F337600-0x6F337DF7 (2,040 B ring, RAM through 0xAF alias), 0x6F337DF8-0x6F337DFF (8 B mailbox, stage B), RAM 0xAF339E7A-0xAF339E7F (6 B, #88's spare); **stage B only:** 0x6F337E00-0x6F337FFF (512 B stubs), kernel sites 0x6F1A0BC9 (5 B) and 0x6F1A0DA3 (6 B) | #95 diagnostic log (`e-p1-v26-log`, `e-p1-v26-logk`) |
