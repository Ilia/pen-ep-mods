# Spec: issue #88 (PL-06), the one in-firmware SD card contract: `sd_get`, `sd_put`, one sector buffer, one card layout. Build `e-p1-v26-sdio` (read) and `e-p1-v26-sdiow` (write canary)

Issue: https://github.com/Ilia/pen-ep-mods/issues/88 (PL-06 "Shared SD-card access API", P2). Prerequisite named in the issue: PL-03 (plugin-side, drops out under the in-firmware framing, I). Fits #95 (PL-13 diagnostic log, P2).
Date 2026-12-08. Static research. Nothing built, flashed or run on the camera. The only code written is a size sketch in the scratchpad (section 6).
Labels: **V** read from the bytes (address given) or a camera-passed note, **I** inferred, **U** needs a camera measurement.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `OLY_E_068_1402_0000_0000.BIN`.

**Framing (owner, 2026-12-07, comment on #88 and #83):** features are built into the firmware. There are no runtime plugins. #88 is therefore not a plugin service. It is the **one in-firmware contract for card reads and writes** that every feature spec (#119, #26, #27, #36, #29, #30, #59, #67 to #73, #81, #52, #95) calls instead of writing its own request, buffer and mount gate. #83 (card executable loader) stays a future idea and does not use this API.

## 0. Verdict

| Question | Answer |
|---|---|
| Feasible? | **Yes.** Read is camera-proven (cmd 0x72, v23 to v25 loaders). Write (cmd 0x71) and make-directory (cmd 0x67) are stock code paths that stock itself uses (DPOF `MISC/AUTPRINT.MRK`, section 2.2), but **our code has never run them**: U until stage B. |
| Is there a stock make-directory? | **Yes (new finding, V).** Dir-layer op 5 = make directory, reached by file-task cmd **0x67**. Stock DPOF (0x6F662D25 / 0x6F662D52) and an engineering text logger (0x6F1E49F4) send it. #52 and #36 say "no mkdir known": that is now wrong. Folders can be created by firmware on first write. Reads never create. |
| Shape of the contract | Two calls, one request block: `sd_get(sd_io *)` reads a whole file into **one 4,096-byte shared buffer** (`SD_BUF`), `sd_put(sd_io *)` writes a whole file from a caller buffer or `SD_BUF`. One idle test `sd_idle(n)`. One boot and card-change scheduler (`sd_tick` plus a job table). No handles (the stock file task has none: open, read and close is one message). |
| Effort | **M.** The module is about 0.5 KB of C (I) and one simulator rig that already exists. The cost is porting seven consumers and four camera measurements. Slice S (module plus read canary) needs one flash. |

## 1. Goal and acceptance (issue PL-06-AT1..AT4 mapped)

Provide bounded SD read and, where validated, write, with path constraints, length checks and idle / capture ownership; preserve the LUT loader (FR1). No new persistent setting (FR2). Validate before changing state, never partial mutation (FR3).

| ID | Issue wording | Pass if (this spec) |
|---|---|---|
| AT1 | exact / short / missing file; reject oversized and path escape; card removal, full, write-protected; no handle leak; no capture corruption | Simulator (fake RPC): files of 0, 1, 511, 512, 4,096, 4,097 B give the right `size`, data, `SD_TRUNC`; missing file 0x0E0C, missing folder 0x0E00, flag 0 gives 0x0D0E **with no RPC**. Every path in the reject table (4.2) returns 0x7001 with no RPC. Write over 1 MiB, unaligned or non-RAM buffer: 0x7001. `lock` is 0 after every return path. Camera: stage A3, B5, B7 |
| AT2 | invalid input, incompatible context | no card, bad folder, bad name, `sd_idle` false: no state change, no hang. Feature absent = stock bytes (only 0xFF runs and one pre-tick call change) |
| AT3 | regression | `docs/camera-checklist.md` rows 1-13, `tools/photo_check.py` 0 errors, start-up time as `e-p1-v26-s0`, OK-held updater runs |
| AT4 | evidence | sha256 of stock and builds, simulator log, status table filled from the camera (B5), open items listed |

Non-goals: plugin code from the card (#83), file handles, append, directory listing, delete, seek, long names, exFAT, a settings UI, reading the DCIM tree, anything that parses file content (each consumer keeps its own parser).

## 2. Facts the contract stands on

### 2.1 The stock file service (all from `research_notes/E-P1 SD loader/file-api.md`, V unless marked)

| Fact | Address | Label |
|---|---|---|
| RPC client `0x6F1BC9E7(d0 = queue 0x22660EA5, d1 = cmd, a0 = request)`, `call ...,[d2,d3,a2,a3],76`, returns u16 status. Blocks until the file task replies, so everything sent to the card is serialised. Safe from any task but an interrupt (I for "any task") | 0x6F1BC9E7 | V |
| Read = cmd **0x72** (114): whole file into the buffer, `min(ceil(size/512), +24)` sectors, **whole sectors**, true file size back in +28. A file larger than the buffer is cut, never overflowed. The bytes after `size` in the last sector are not zeroed | 0x6F225C9D-0x6F225CB3 | V |
| Write = cmd **0x71** (113): one whole file, deletes an old entry of that name, allocates, writes, creates the entry. No append, no partial write. The folder must exist (0x0E00) | 0x6F228F86 -> 0x6F2259BD -> 0x6F2259DE | V (code), U (never run by us) |
| Request, 48 B: +4 op (set by the handler), +6 device 0, +8 start cluster (-1 = card root), +12 path (11-byte components, `/` continues, NUL ends, pointer 0 = start directory), +16 name (11 bytes, upper case, space padded), +20 buffer (uncached 0xA..., 512-aligned), +24 sectors (0 = compute from +28), +28 bytes in / size out, +32 / +36 FAT date-time (0 = now), +40 first cluster out | file-api.md; #52 2.2 | V |
| **Wildcards on reads:** in a name pattern `?` matches any character, `#` a digit, `*` a class; only the first match is returned. So a name built from untrusted bytes can read another file. The validator must reject `? # *` | 0x6F22AFC9, table 0x6F3077E4 | V |
| Card ready flag u16 **0x602090CC** (1 mounted). Written by mount (store at 0x6F222BEC), unmount (store at 0x6F222B61) and FAT init (clear at 0x6F2221C5) only; 5 literal references in block 0: 0x6F2221C1, 0x6F222249, 0x6F2222B2, 0x6F222B5C, 0x6F222BEE. Sector ops refuse with 0x0D0E while it is 0. Unformatted, exFAT or failed mount: stays 0 | file-api.md Q3; this session | V |
| Status codes: 0 ok, 0x0E0C file not found, 0x0E00 folder not found, 0x0D0E not mounted, 0x0E02 entry exists, 0x1201 unknown command. Codes for **write-protected** and **card full** are not found | file-api.md; 0x6F224A8D | V (listed), **U** (WP, full) |
| File task: id 0x2064B062, prio 10, stack 1,536 B. Other tasks also call the directory layer directly (0x6F21xxxx media code, 0x6F52F1D8, 0x6F1E27BC) without going through it: no FAT lock found | file-api.md Q2 | V (callers), **U** (race) |
| The file layer and the RPC are in the kernel range, loaded at reset on **both** the normal and the updater path | file-api.md Q1 | V |
| Mov task: stack 2,368 B, runs the hook 0x6F52FB4E every pass; time-out 60 ms in live view (u32 0x6025D328 == 60), -1 after THROUGH_END, so in menus and playback the hook runs only when an event wakes the task | #26 2; #52 2.1 | V |
| Post-shot busy byte 0x60244851 (1 -> 2 after a shot, back to 0 later). Meaning not known | burst-block.md | V (address), **U** (meaning) |

### 2.2 New in this spec: make-directory and the stock writers (read from the bytes this session)

| Fact | Address | Label |
|---|---|---|
| Command table for cmd 0x60-0x6B at **0x6F306FD4** (12 words) -> handler 0x6F228F1D sets the dir-layer op and calls 0x6F224ADF. Entry for cmd 0x61 sets op 0 (mount), cmd 0x66 op 4 (create file), **cmd 0x67 op 5** (`mov 5,d0` at 0x6F228F4F) | 0x6F306FD4, 0x6F228F1D-0x6F228F71 | V |
| Op table 0x6F306CA0 (index = op - 1, ops 1-10, code 0x6F224B5C-0x6F224B71): ops 4 and 5 go to the create handler 0x6F224C83 -> 0x6F224D4F. That function tests `op == 5` and picks callback **0x6F224DB9** (directory: clears a cluster, writes the `.` and `..` entries with attribute 0x10 using the names at 0x6F306C7C / 0x6F306C88) instead of 0x6F224F68 (file) | 0x6F224D71-0x6F224D83, 0x6F224E3B | V |
| mkdir request as stock sends it (DPOF 0x6F662CE4-0x6F662D25 and the logger 0x6F1E49B9-0x6F1E49F4): +6 = 0, +8 = -1, +12 = 0 (parent = root) or a parent path, +16 = pointer to the new 11-byte name, +28 = 0, +32 = 0 (the handler fills "now", 0x6F224C97), **+40 u16 = 1** (fail if it exists: 0x6F224CAC calls the exists check 0x6F224CCD, status **0x0E02**), +42 byte = 0, cmd 0x67. Both callers treat 0 **and 0x0E02** as success | as listed | V |
| DPOF writes `MISC/AUTPRINT.MRK` with mkdir then cmd 0x71 (0x6F662F27). It runs when the user makes a print order, so stock mkdir plus whole-file write is reachable without any firmware change (I that it works on this card; the camera test S0 settles it) | 0x6F662F27 | V (code), I |
| A stock engineering logger writes a text file `BC_DATA/<hh><mm><ss><n>.TXT` (name format `%02d%02d%02d%02dTXT`, string at 0x6F2F50F1; folder string 0x6F2F50E5; counter byte 0x601F351C makes a second file in the same 2 s unique). It builds the text in a heap block, sets +4 0, +6 0, +8 -1, +12 = folder, +16 = name, +20 buffer, +24 0, +28 bytes, +36 = FAT time, +44 byte 0x20, sends cmd 0x71 (0x6F1E493C) and calls mkdir first (0x6F1E48EA). Entry `0x6F1E48C5(d0 = bytes, a0 = buffer)`, `[d2,d3,a2,a3],56`. Callers 0x6F1E468A, 0x6F1E4AB8 (inside a dump routine that also formats `SELECT,%d` and `%04x,%04x` lines). Whether a normal camera ever runs it: **U** | 0x6F1E48C5-0x6F1E4A12, strings 0x6F2F50E5 | V (code), U (reach) |
| FAT type string `FAT32` at 0x6F306C70: the layer handles FAT32; FAT16 is not confirmed | 0x6F306C70 | V / I |

Consequence: the write request of #52 section 2.2 and #36 matches what stock sends (V by comparison), and "the owner creates the folder" (#36 D6, #52 D4) is no longer needed for **writes**.

## 3. What each spec does today, and what #88 replaces

| Spec | Private card code today | Replaced by |
|---|---|---|
| v25 loader / #119 `loader7` | 48-byte request built by hand (about 60 B), the RPC thunk, run-once flag 0xAF1B3920, mount test, old buffer `BUF` 0xAF1B4400 (1 KB), new buffer 0x6F1B7000 (4 KB) | `sd_get` and `SD_BUF` (same 4 KB buffer, now owned by #88). Keeps: the `Lnnnn` name loop, `validate`, `apply`, the cache clear. Job J0 |
| #26 reload | gate in front of `C`: FLAG 0xFE, CNT, mount watch (trigger A), UI-idle, 0x6025D328 test, 0x60244851 test, counter bytes 0xAF1B3921-23 | `sd_tick` epoch (trigger A), `sd_idle(40)`, `sd_request(J0)` (trigger B, the Fn handler). Keeps: name fix P2, result bytes P3 |
| #27 | loader8 reads (same loader as #119) | as #119 |
| #59 aspect | own request on the stack, buffer 0xAF33A600 (512 B), flag 0xAF33A5F0, **4-byte retarget of the loader trampoline `jmp` 0x6F1B3008** | `sd_get` in job J1. The trampoline edit and the 512-B buffer are dropped. The five stubs, `PM` and the cell writer stay |
| #67 lens (and #68-#73) | `fw_read_file` thunk, request block 0xAF339410, boot buffer 0xAF339000 (1 KB) + sentinel 0xAF339400, "second mounted pass" counter 0xAF339440 | `sd_get` with `SD_TEXT` in job J2. Boot buffer, request block, pass counter dropped. The table 0xAF339500 and `lens_find` stay |
| #36 stage 2 controls | request and 512-B buffer 0x6F339C00 (RAM 0xAF339C00), import parser, export through `sd_put` (#52) | `sd_get` (import, job J3) and `sd_put` with `SD_MKDIR` (export). Buffer dropped: 0x6F339C00-0x6F339DFF returns to the pool. Export is posted by a byte store from the Fn handler and run in the mov task (rule R1) |
| #29 buttons | "#67 loader pattern", own sector buffer | job J4 |
| #30 panel stage 2 | "#67 / #59 pattern" | job J5 |
| #81 D1 | `LOOKS/INTERVAL.TXT` "needs the SD read path of #59" | `sd_get` (job, optional) |
| #52 screenshot | owns `sd_put` (0x6F341D40-0x6F341E3F), `sd_last`, `sd_err`, `ctx_ok` (card part) | the module owns `sd_put`; #52 keeps `shot_tick`, BMP builder, name builder. Call sites change to the request block (section 4.1). `sd_last` is `io.status` |
| #95 log | planned on #52's `sd_put`, code in 0x6F341E40-0x6F341FFF | calls `sd_put` with `SD_MKDIR`; code and ring move (section 4.7) |
| #83 plugin loader | own sector-0 and whole-file reads into 0xA0000000 + load | **unchanged, future.** It is out of this contract |

## 4. Design

### 4.1 The API (C ABI of the shared C image, #84; `u16` return)

```c
typedef struct {            /* 20 B, owned by the caller, any RAM */
  const char *dir;          /* +0  NULL = card root; else 11 bytes + NUL, one level, e.g. "LOOKS      " */
  const char *name;         /* +4  11 bytes (8 + 3, no dot), no NUL needed, e.g. "L0001   LUT" */
  void       *buf;          /* +8  get: out, always SD_BUF. put: in, NULL = SD_BUF */
  uint32_t    size;         /* +12 get: out, true file size. put: in, bytes to write, 1..0x100000 */
  uint16_t    status;       /* +16 out: raw file-task status of the last RPC (0 ok), or 0x70xx */
  uint16_t    flags;        /* +18 get in: SD_TEXT (NUL after the data); put in: SD_MKDIR; get out: SD_TRUNC */
} sd_io;
#define SD_BUF    ((uint8_t *)0xAF1B7000)   /* 4,096 B, 512-aligned, uncached alias */
#define SD_TEXT   0x0001  /* get: SD_BUF[min(size, 4095)] = 0 */
#define SD_MKDIR  0x0002  /* put: on 0x0E00 create dir (cmd 0x67) once, then retry once */
#define SD_TRUNC  0x0100  /* get out: size > 4096, data cut at 4,096 B */
uint16_t sd_get(sd_io *io);   /* entry 0x6F341D48 */
uint16_t sd_put(sd_io *io);   /* entry 0x6F341D40 (the address #52 and #36 already name) */
int      sd_idle(uint8_t n);  /* 1 when the card is mounted, live view is running and n quiet passes passed */
void     sd_request(uint8_t job);   /* one byte store, any task: job runs at the next idle pass */
uint8_t  sd_epoch(void);      /* mounts seen since power-on, wraps at 256 */
```
Asm callers: reserve 12 B (`add -12,sp`), pass `&io` in d0, `call sd_get,[],0`, status in d0 (#84 2.2 spill rule). Return codes: **raw stock status** (0, 0x0D0E, 0x0E00, 0x0E0C, other I/O codes) or one of three synthetic codes that no stock code uses: **0x7001** rejected before any RPC, **0x7002** busy (lock set), **0x7003** reserved. A job is `uint16_t fn(void)`.

### 4.2 Rules the module enforces (all before the RPC; a reject changes nothing)

| Rule | Check | Stops |
|---|---|---|
| Mounted | u16 0x602090CC != 0, else 0x0D0E | reads and writes without a card |
| Alphabet | every byte of `dir` and `name` in `A-Z 0-9 _` or space; first byte not space; `dir` NUL at byte 11 | `/`, `.`, `..`, `?`, `#`, `*`, lower case, NUL, control bytes, a second level, path escape, wildcard reads |
| Read size | `+24 = 8`, `+28 = 4096`; result `size` is the true size, `SD_TRUNC` when above 4,096 | overflow of `SD_BUF` |
| Write size | `1 <= size <= 0x100000` (the RAW screenshot of #52 is 921,600 B) | zero and runaway writes |
| Write buffer | address in `0xA0000000-0xAFFFFFFF` (uncached RAM alias, window I), 512-aligned, `buf + roundup(size, 512)` does not wrap | a cached, misaligned or wild buffer. **Not** a proof that the range is RAM that holds data |
| One at a time | byte `lock` set during the RPC; second call returns 0x7002. Single task by rule R1, so no atomic needed (I) | re-entry |
| No arbitrary read or write of memory | the only memory the module reads is the caller's `put` buffer and the only it writes is `SD_BUF` and `io` | PL-06 "do not expose raw memory writes" |

**R1 (one task):** `sd_get`, `sd_put`, `SD_BUF` and the jobs are used **only from the mov-task hook**. Anything in another task (the Fn handler in the UI task, a timer) posts a request with one byte store (`sd_request`, or a feature flag as #52 does) and the mov task does the work. Reads at start-up run without an idle gate (camera-proven). Everything after start-up is gated by `sd_idle(n)`.

### 4.3 The one shared sector buffer

`SD_BUF` = **0x6F1B7000-0x6F1B7FFF**, accessed through 0xAF1B7000 (4,096 B = 8 sectors, 512-aligned, V 0xFF in stock, no 32-bit word and no build op touches it, scanned this session). It is the buffer #119 already claims; #88 takes ownership. Contract: the content is undefined after **any** `sd_get` or `sd_put` by **any** caller; a job parses or copies before it returns and keeps no pointer into it. All jobs run in one task one after another, so one buffer is enough (I). Released to the pool: #36's 0x6F339C00-0x6F339DFF, #59's RAM 0xAF33A600-0xAF33A7FF, #67's 0xAF339000-0xAF3393FF + 0xAF339400-0xAF33944F, #119's old `BUF` 0xAF1B4400 (nothing in this spec builds on them being free).

### 4.4 Mount, card change and the job table (`sd_tick`)

One pre-tick, called once per mov-task pass from the shared hook (#84 `SDK_PRE_TICK`; in a build without the shared C image the loader trampoline calls it, section 5 row 6):

```
sd_tick():
  m = (u16 0x602090CC != 0)
  if !m: mounted = 0; return                        # nothing sent, pending jobs stay pending
  if !mounted: mounted = 1; epoch++; quiet = 0
       todo |= (epoch == 1) ? all SDJ_BOOT jobs : all SDJ_RELOAD jobs
  for job in table order with its todo bit set:
       if job is SDJ_BOOT and epoch == 1:   run it now (same pass, as the v25 loader does)
       else: if !sd_idle(40): return ; run it, clear the bit, return      # one reload job per pass
  # a job clears its todo bit before it runs, so a hang or crash never repeats inside one boot
```
| Event | Module does | Label |
|---|---|---|
| Power on, card in | first poll after mount: epoch 1, boot jobs in table order, one pass | V pattern (v25 loader) |
| Power on, no card | `sd_get` / `sd_put` return 0x0D0E, nothing is sent, boot jobs wait for a card | V |
| Card removed (flag 0) | `mounted = 0`; in-flight call ends with the raw status | V flag |
| Card back (same or another) | epoch + 1, `SDJ_RELOAD` jobs (look files) wait for `sd_idle(40)` | I |
| Swap while the mov task sleeps (menu, playback) | **missed** by polling: the flag may go 0 and back to 1 between two passes | **U** (stage A4 measures it) |
| Explicit reload | `sd_request(J0)` from the Fn handler (#26 option B) | I |
| Hook the mount and unmount stores for an exact epoch (0x6F222BEC, 0x6F222B61) | **rejected by default.** Both are in the file layer that the **updater also runs**: a bad stub there breaks the OK-held recovery path. Only if A4 shows swaps are missed and the owner accepts the risk (D5) | V (location), I (risk) |

`sd_idle(n)`: `mounted`, u32 0x6025D328 == 60 (live view through-run, V), byte 0x60244851 == 0 (**U** meaning, copied from #26 D2), `quiet` counts consecutive passes that satisfied all three and is cleared by any failing pass; true when `quiet >= n`. Callers that act on a user press (Fn) do not need `n > 0` after the Fn gate of #28 has passed.
UI-idle (menu / modal closed, #28 `fn_gate` tests 1-4) is **not** inside `sd_idle` in v1: the mov-task time-out test already excludes menus and playback in live view only passes (I). Decide D6.

Job table (ROM, rows of `{fn, flags, id}`, generated by the build from the features linked; order = boot order):

| id | Job | Spec | Flags |
|---|---|---|---|
| J0 | look loader: `Lnnnn.LUT` scan, legacy `ARTn.LUT` fallback, validate, apply | #119, #27, #26 | BOOT, RELOAD |
| J1 | `LOOKS/ASPECT.TXT` | #59 | BOOT |
| J2 | `LENS/LENSES.TXT` | #67 | BOOT |
| J3 | `CONTROLS/CONTROLS.TXT` import | #36 stage 2 | BOOT |
| J4 | `BUTTONS/BUTTONS.TXT` | #29 | BOOT |
| J5 | `PANEL/PANEL.TXT` | #30 stage 2 | BOOT |
| J6 | `LOOKS/INTERVAL.TXT` (optional) | #81 | BOOT |
| canary | `LOOKS/TEST.TXT` first byte to the FIRMWARE digit 0xAF36DA73 (the v23 canary, V camera) | this spec | BOOT, stage A and B only |

### 4.5 The card layout (the one table for all features)

FAT16/32 only (exFAT is not mounted, V). 8.3 upper-case names; the computer writes them in upper case or the layer would not match (V, file-api). macOS `._X` companions have another short name and do not match.

| Folder | File | Direction | Size limit | Owner | Created by |
|---|---|---|---|---|---|
| `LOOKS/` | `ART1.LUT`-`ART6.LUT` | read | 722 B (legacy), 4,096 B | v25 / #119 | owner |
| `LOOKS/` | `L0001.LUT`-`L0040.LUT` (probe up to `LSCAN`) | read | 4,096 B | #119, #27 | owner |
| `LOOKS/` | `ASPECT.TXT` | read | 64 B | #59 | owner |
| `LOOKS/` | `INTERVAL.TXT` | read | 64 B (proposal) | #81 | owner |
| `LOOKS/` | `TEST.TXT` | read | 1 B used | canary | owner |
| `LENS/` | `LENSES.TXT` | read | 1,024 B (cut at 4,096) | #67, #68-#73 | owner |
| `CONTROLS/` | `CONTROLS.TXT` | read (boot), **write** (export) | 512 B | #36 | owner or `SD_MKDIR` on export |
| `BUTTONS/` | `BUTTONS.TXT` | read | 512 B | #29 | owner |
| `PANEL/` | `PANEL.TXT` | read | 512 B | #30 | owner |
| `SHOTS/` | `DDHHMMSS.BMP` / `.YUV` | **write** | 77,878 B / 921,600 B | #52 | `SD_MKDIR` (replaces #52's root fallback, D4) |
| `LOG/` | `LOGA.TXT`, `LOGB.TXT` | **write** | 2,048 B | #95 | `SD_MKDIR` |

Reads never create a folder. `tools/make_card.py <volume>` (new, 20 lines, host only) creates the input folders and example files, so the owner does not type names. One folder or seven is decision D3; the module takes names from one generated table (`sdk/features/sdio/card_layout.toml`), so changing a name is one edit.

### 4.6 What a feature writes (the template)

```c
static uint16_t job_lens(void) {          /* runs in the mov task, buffer is SD_BUF */
  sd_io io = { "LENS       ", "LENSES  TXT", 0, 0, 0, SD_TEXT };
  if (sd_get(&io)) return io.status;      /* no card, no folder, no file: nothing changes (FR3) */
  parse((const char *)SD_BUF, io.size < 4096 ? io.size : 4096);   /* copy out; keep no pointer */
  return 0;
}
```

### 4.7 #95 (diagnostic log) fits as a client, not a variant

| Item | Design (the #95 spec owns the details) |
|---|---|
| Write | `sd_put` with `SD_MKDIR`, dir `LOG`, names `LOGA    TXT` / `LOGB    TXT` alternating (a power loss during one rewrite, which deletes first, costs at most the older file), 2,048 B (4 sectors) |
| Source | RAM ring of 4-byte records `{code, arg, seconds u16}` in its own 2 KB uncached buffer, **not** `SD_BUF` (it must persist). Text is formatted at flush time into `SD_BUF` (`DDHHMMSS CC AAAA\r\n`, 16 B per line, 128 lines) and written from there |
| When | a pre-tick client: every 30 s, only if the ring is dirty and `sd_idle(40)`; never in a capture, never in a menu. The first flush writes a header line with the build id (stock sha prefix + `sdio` version) |
| Events (verified only) | boot, card mounted / removed (epoch), each job result (`io.status`), each `sd_*` status other than 0, flush ok / failed. No file names, no EXIF, no RAM dump (FR1) |
| Hook into this module | the module calls a weak `log_ev(code, arg)`; empty when #95 is not linked |
| Space (moved from #52's reserve) | code 0x6F336E00-0x6F336FFF (512 B, free, next to #87's 0x6F336C00-0x6F336DFF); ring 0x6F337600-0x6F337DFF (2,048 B, 512-aligned, free, RAM through 0xAF alias); state 6 B at 0xAF339E7A-0xAF339E7F (inside this module's 16 B, section 5 row 3) |

## 5. Patch sites and free space (new spec `builds/e-p1-v26-sdio.json`; `e-p1-v26-sdiow` = the same plus the write canary)

Base: `builds/e-p1-v26-s0.json` through the #84 build layer (`sdk/build.py`, S1). Until #84 S1 exists: a throwaway copy of `research_notes/E-P1 2.6 stage 0/` as #52 plans. Never edit an existing spec. No stock byte changes outside the `s0_lv` pre-tick call (+6 B inside #84's shared `.text`).

| # | Address | Block-0 offset | Stock -> new | Size / budget |
|---|---|---|---|---|
| 1 | `sdio` unit: entry table `sd_put` 0x6F341D40, `sd_get` 0x6F341D48, then code | 0x1B0920 | 0xFF -> code | **<= 704 B** (0x6F341D40-0x6F341FFF, ends 0x6F341FFF; estimate 520 B, I). Takes #52's 256 B **and** the 448 B held for #95 |
| 2 | scheduler `sd_idle`, `sd_tick`, `sd_request`, job table, canary job(s) in `core_cold` | 0x1A4DE0 | 0xFF -> code and rodata | **<= 512 B** (0x6F336200-0x6F3363FF, inside #84's `core_cold` 0x6F336200-0x6F3367FF; estimate 300-400 B, I). Needs #84 D2 |
| 3 | RAM state: `mounted, epoch, todo(2), quiet, lock, last(2), cur` = 9 B (10 with a pad), then 6 B spare for #95 | 0x1A8A50 | 0xFF -> explicit init (`cur = 0xFF`, rest 0) | 16 B at **0xAF339E70-0xAF339E7F**: module 0xAF339E70-0xAF339E79, spare 0xAF339E7A-0xAF339E7F (carved out of #52's 32-B claim 0xAF339E60-0xAF339E7F; #52 keeps 0xAF339E60-0xAF339E6F and drops its `sd_err`, `sd_last`) |
| 4 | `SD_BUF` | 0x25BE0 | 0xFF stays | 0x6F1B7000-0x6F1B7FFF (4,096 B), no image bytes |
| 5 | `s0_lv` calls the pre-tick | in the #84 image | | +6 B (registered with `SDK_PRE_TICK`) |
| 6 | no shared C image (v25-based standalone builds): displacement of the trampoline `call C` at 0x6F1B3001 (the `dd` opcode is at 0x6F1B3000; bytes `dd 0c000000 f014` read from the v25 loader op) | 0x21BE1 | `0c000000` -> rel32 to a 12-byte `sd_tick` wrapper that then calls `C` | 4 B. Replaces #59's retarget of 0x6F1B3008 (that one is dropped). Not needed in the 2.6 release line |
| 7 | write canary job (stage B) | in row 2 | | +90 B |

Free-space check (2026-12-08, after `git pull` at bcb07b6; every file of `docs/specs/` and the README table read): rows 1-4 and 0x6F336E00-0x6F336FFF, 0x6F337600-0x6F337DFF are 0xFF in stock (V, `b0.bin`), no aligned 32-bit word in block 0 points into any of them (V), and no op of the 56 `builds/*.json` writes any of them (V, 7,680 block-0 ops checked). Claims by other specs on the same bytes: **#52 (0x6F341D40-0x6F341FFF, sd_put and the #95 reserve)** and **#119 (0x6F1B7000-0x6F1B7FFF)** are the same claim under a new owner; #84 `core_cold` is shared, sub-range only. No other overlap found.

## 6. Size basis, builder, tests, mutation, CRAP

**Size sketch (scratch, V this session):** a 90-line C sketch (validator, `run`, `sd_get`, `sd_put`, `sd_idle`, `sd_tick`) compiled with the installed `mn10300-elf-gcc` 16.2.0 `-Os -ffreestanding -mno-mult-bug -ffunction-sections`: `okn` 59 B, `run` 194 B, `sd_get` 92 B, `sd_put` 81 B (426 B primitives), `sd_idle` 83 B, `sd_tick` 202 B (285 B scheduler), total 730 B. The mkdir retry adds about 70 B (I). So rows 1 and 2 hold with 100-180 B spare. The sketch is not the implementation and is not in the repo.

1. Builder `research_notes/E-P1 sdio/build_sdio.py` (pattern of `build_s0.py`, later `sdk/build.py`): asserts every `expect`, the claimed ranges 0xFF in stock and in the base build, no overlap with any other op or any range in the README table, entry addresses (`sd_put` = 0x6F341D40, `sd_get` = 0x6F341D48 by `ASSERT`), `.bss` empty, row 1 <= 704 B, row 2 <= 512 B.
2. pytest: op list = base + rows 1-5 exactly; entry table bytes decode to the two jumps; job table has the expected rows and order; refuses a base with a changed `expect`; reference model `sdio_model.py` (validator and request builder in Python) equals the C result on 2,000 random names and sizes.
3. Simulator (`mn10300-elf-run`, the stage-0 rig, fake `0x6F1BC9E7` entered the stock way and logging the 48-byte request): request fields **byte for byte** equal to loader6's for a read (differential test against `release-2.3/loader6.s`), to stock DPOF's mkdir request (section 2.2) and to #52's write request; no RPC when the flag is 0 or a rule rejects; status stored; `lock` 0 on every path; `SD_TEXT` terminator at `min(size, 4095)`; `SD_TRUNC`; `SD_MKDIR` sends exactly one mkdir and one retry, treats 0x0E02 as success, never loops; `sd_tick` order, one pass for boot jobs, one reload job per pass, hang-safe bit clear; `sd_idle` counter reset by each failing term; d2/d3/a2/a3/sp preserved.
4. Mutation: `build_sdio.py` and `sdio_model.py` with the repo's `mutmut` setup; the C and the scheduler with the #84 text mutator (`sdk/tools/cmut.py`, S3) or the stage-0 throwaway one. Target: no surviving mutant in the validator, the request offsets, the size limits, the lock and the status mapping; every survivor named as missing test or equivalent (message strings, padding). **Not run here (nothing built).**
5. CRAP (threshold 30): `okn` 3, `run` about 8, `sd_get` 3, `sd_put` 5, `sd_idle` 4, `sd_tick` about 9 (split the reload branch if over 10). Each branch covered by a simulator case; host build + gcov for coverage as #84 section 3.4. **Not measured here.**
6. `tools/make_card.py` has a pytest (folder list equals section 4.5).

## 7. Camera test checklist (owner; flash from stock or v25 with OK held; one stage at a time; spare card for stage B)

| # | Do | Pass if |
|---|---|---|
| **S0** | **No flash, stock firmware.** Playback one photo, PRINT ORDER on it, then read the card on a computer | `MISC/AUTPRINT.MRK` exists, card passes `fsck.vfat -n` / `diskutil verifyVolume`. This is stock mkdir + whole-file write on this card (V code, never seen): if it fails, stop, the write stages are blocked |
| A1 | Flash `e-p1-v26-sdio` (no card). MENU > Setup > FIRMWARE | BODY 2.6, normal start; hold OK at power-on: updater runs |
| A2 | Card with `LOOKS/TEST.TXT` = `7`. Power on | BODY 2.7 (same result as the v23 canary, now through `sd_get`) |
| A3 | `TEST.TXT` of 0 B; 5,000 B starting `7`; folder missing; card pulled after boot; `LOOKS/test.txt` written lower case by the computer | 0 B and missing: digit unchanged; 5,000 B: digit 7 (and `SD_TRUNC` on the probe); pulled: no hang; lower case: not found (V rule) |
| A4 | **Mount measurement (decides D5).** Probe build shows `epoch` in the digit. (a) swap the card in live view with the door; (b) swap while MENU is open; (c) swap in playback. After each, open FIRMWARE | record which swaps raise `epoch`; if (b) or (c) do not, polling is blind there |
| A5 | Start-up time to live view, phone at 240 fps, against `e-p1-v26-s0` | within noise |
| A6 | Rows 1-13 of `docs/camera-checklist.md`; 10 RAW+JPEG shots, `photo_check.py` | 0 errors |
| B1 | Flash `sdiow`, card with no `LOG/`. Live view, wait 15 s | digit 0; `LOG/LOGA.TXT` exists, 512 B; card clean on the computer; DCIM untouched |
| B2 | Reboot with `LOG/` present | file replaced, digit 0, card clean (delete + rewrite path) |
| B3 | Phone slow motion across the write | freeze time recorded (U: ms or seconds) |
| B4 | Burst RAW+JPEG, then within 1 s wait for the write window | no corrupt photo, `photo_check.py` 0 errors, no hang (U: guard) |
| B5 | Write-protected card; full card; card pulled just before the write | digit = class (1 no card, 4 I/O error); **record the exact status codes** for write-protect and full (fills the U in 2.1) |
| B6 | 20 power cycles | 20 replacements, file count stable, no growth of the stall, card clean |
| B7 | Power off during the write (spare card only) | card clean or file missing; record |
| B8 | Rows 1-13; OK-held updater; `photo_check.py` | all pass |

Regression list: `docs/camera-checklist.md` rows 1-13; SD look loader (ART and, once ported, `Lnnnn`) as before; live-view overlay (s0 "2.6", #49 when merged); photo files; start-up time; updater.

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| First write or mkdir run by our code corrupts the FAT | lost photos | I (stock DPOF uses the same requests); S0, B1-B7 on a spare card, `fsck` every time |
| Write stalls the mov task for the whole file | live view freezes | U (B3); `LOG` is 2 KB, the BMP is 77 KB |
| Another task uses the FAT layer directly while we write | corrupt entry or lost cluster | U (no lock found); guard is `sd_idle` and R1 |
| Swap missed while the mov task sleeps | no auto reload | U (A4); the Fn trigger stays |
| Stub in the mount path breaks the updater | no recovery | rejected by default (4.4) |
| One buffer overwritten by a nested caller | wrong data applied | I; R1, contract "undefined after any call", simulator canary |
| Alphabet too strict for a name someone wants | feature rejected | V by design; add a character to the table, not a bypass |
| `0x70xx` collides with a future stock code | wrong error text | I (none seen) |

Rollback: power off, hold OK at power-on with the previous file (stock or v25) in `DCOLYMP`; the module and the pre-tick sit after the update decision 0x6F1BB018 (V, s0 README) and the changed bytes are 0xFF runs. Delete `LOG/` and `SHOTS/` on the computer. Pinned builds stay untouched.

## 9. Decide before build

| ID | Decision | Options / default |
|---|---|---|
| D1 | One request-block ABI | default **yes**: #52's four arguments `(dir, name, buf, bytes)` "in d0, d1, a0, a1" cannot be what GCC emits (V #84 2.2: only d0, d1 carry arguments, 3 and up go on the stack). Edit #52 and #36 call sites |
| D2 | `SD_BUF` size and ownership | 4,096 B at 0x6F1B7000, owned by #88 (default); #119 keeps its `maxFile` 4,096 |
| D3 | Folder names | keep one folder per feature (default) or one `PEN/` folder; names come from one table, so the choice is cheap now and costly after files exist on cards |
| D4 | #52: root fallback when `SHOTS/` is missing | drop it, use `SD_MKDIR` (default) |
| D5 | Exact card-change epoch by hooking the mount store | no (default); decide after A4 |
| D6 | UI-idle (#28 `fn_gate` 1-4) inside `sd_idle` | no (default) |
| D7 | Run all boot jobs in one pass (default, as the v25 loader) or one per pass | camera A5 decides |
| D8 | Write buffer window check 0xA0000000-0xAFFFFFFF | needs the RAM size (U); keep the window until read from the memory map |
| D9 | `sd_idle` quiet count `n`: 40 (reload, #26 D2), 200 (log, about 12 s), 0 after an Fn press | per client |
| D10 | `#95` ring size and flush period | 2 KB, 30 s (default); the #95 spec owns it |
| D11 | #83 | stays out; owner confirmed no runtime plugins |
| D12 | Home of the scheduler (row 2) | `core_cold` (default) or the 704-B unit if `sd_tick` is split in C |

## 10. For `docs/specs/README.md` (the coordinator adds these)

Clash index:

- **One SD contract (#88):** `sd_get` / `sd_put` / `SD_BUF` / job table are the only code allowed to send file-task cmd 0x72, 0x71 or 0x67. #119, #26, #27, #36 stage 2, #29, #30, #59, #67-#73, #81, #52 and #95 call them; none builds its own 48-byte request, buffer, mount gate or trampoline retarget. **#52's `sd_put` signature changes to the request block** (D1); entry stays 0x6F341D40.
- **`SD_BUF` 0x6F1B7000-0x6F1B7FFF** is shared by every reader and by export writes (content undefined after any call, mov task only). #36's 0x6F339C00-0x6F339DFF, #59's 0xAF33A600-0xAF33A7FF and #67's 0xAF339000-0xAF33944F are released.
- **#59's retarget of the loader trampoline 0x6F1B3008 is dropped**; #26's FLAG / CNT mount watch and #67's "second mounted pass" move into the job table and `sd_idle`.
- **Make-directory exists (cmd 0x67, dir-layer op 5, V):** #52 D4 and #36 D6 ("no mkdir known") are superseded; writes use `SD_MKDIR`. Reads never create folders.
- **#95 moves** to code 0x6F336E00-0x6F336FFF and ring 0x6F337600-0x6F337DFF; the 0x6F341E40-0x6F341FFF reserve is released to this module.

Claimed free space:

| Range | Spec |
|---|---|
| 0x6F341D40-0x6F341FFF (704 B, `sdio` unit: `sd_put` 0x6F341D40, `sd_get` 0x6F341D48; replaces #52's 0x6F341D40-0x6F341E3F and #95's 0x6F341E40-0x6F341FFF reserve), 0x6F336200-0x6F3363FF (512 B inside #84 `core_cold`: scheduler, job table, canary), RAM 0xAF339E70-0xAF339E7F (16 B, carved from #52's 0xAF339E60-0xAF339E7F), `SD_BUF` 0x6F1B7000-0x6F1B7FFF (4,096 B, shared, was #119's) | #88 shared SD contract (`e-p1-v26-sdio`, `e-p1-v26-sdiow`) |
| 0x6F336E00-0x6F336FFF (512 B code), 0x6F337600-0x6F337DFF (2,048 B ring, RAM through 0xAF alias), state 0xAF339E7A-0xAF339E7F | #95 diagnostic log (proposed, no spec yet) |
