# E-P1 1.4: reading a file from the SD card (2026-12-05)

Static study of `firmware/OLY_E_068_1402_0000_0000.BIN`, block 0 (runtime = 0x6F191420 + offset). Read-only: nothing
built, flashed or committed. Goal: a "file canary" that reads `LOOKS/TEST.TXT` once after the card is mounted and
puts its first character into the FIRMWARE screen's "BODY x.y"; later, film-look tables loaded from the card.
Labels: **V** verified from bytes or disassembly, **I** inferred, **U** unknown.

## Short answer

- **There is no fopen/fread/fclose.** (V) The firmware's FAT layer works on whole files, named by FAT short names
  (11 bytes, `"TEST    TXT"`, upper case, space-padded, no dot), in a directory given as a start cluster plus a
  path of 11-byte components separated by `/` (`"LOOKS      "` NUL, or `"DCIM       /100OLYMP   "`). No drive
  letter, no backslash, no long names.
- **The stock way to read a file is one synchronous message to the file-service task:** (V)
  `0x6F1BC9E7(d0 = 0x22660EA5 file-service queue, d1 = 114 (0x72, "read whole file"), a0 = &request)`, called as
  `call 0x6F1BC9E7,[d2,d3,a2,a3],76`; returns `d0` = u16 status (0 = OK). The DPOF reader (overlay 2, 0x6F662F45)
  does exactly this for `MISC/AUTPRINT.MRK`. Open, read and close are one request; the file size comes back in the
  request.
- **Card ready:** u16 at **0x602090CC** (FAT mount flag of device 0, the only device) is 1 after a successful mount
  and 0 before, after unmount, or after a failed mount (V). Sector reads refuse with 0x0D0E while it is 0 (V).
- **Recommended canary:** chain a run-once stub in front of the existing live-view hook (0x6F52FB4E → v22 peaking
  trampoline 0x6F1B1F20). Each pass: if done, or 0x602090CC == 0, return at once; otherwise mark done, send the read
  request, and if status 0, size ≥ 1 and the first byte is `'0'`–`'9'`, store it at 0xAF36DA73. Bytes below.
- **Found on the way:** the v22 peaking stub's `call S,[d2,d3,a2,a3],12` gives a 16-byte register list a 12-byte
  frame. All 15,260 stock calls with that list use a frame of 16 or more. Probably two saved registers (a2, a3)
  come back wrong; see "Frames" below.

## Q1. The file API

### Layers (all in the kernel range, loaded at reset on both paths; V)

| Layer | Entry | What |
|---|---|---|
| RPC client | **0x6F1BC9E7** `(d0 queue, d1 cmd, a0 request)`, `[d2,d3,a2,a3],76` | Sends the 16-byte message `{reply queue, 0, cmd, request}` to `d0` (kernel send 0x6F1A04C5), waits forever (timeout −1) for the 12-byte reply (receive 0x6F1A04BA), returns `movhu (48,sp)` = reply status. Reply queue taken from a pool of 5 at 0x60191E00 under 0x6F1A11EF/0x6F1A1210, or created and deleted for the call when all 5 are busy. 342 call sites |
| File-service task | entry **0x6F228D74**, task id 0x2064B062, prio 10, stack 1,536 B | Created at 0x6F1BB007, **before** the card-update decision (0x6F1BB018), so it exists on both paths. Queue 0x22660EA5 (16-byte messages) created by 0x6F228CE0 at 0x6F1BAFE8. Loop: receive, dispatch on `cmd & 0xF0` through 0x6F306F24, reply with status via 0x6F228E46 |
| Whole-file read/write | **0x6F2259BD**(a0 = request), `[],4` | `(4,req)` 0 = write (0x6F2259DE: delete old, allocate, write, create entry), 1 = read (0x6F225BA7) |
| Directory layer | 0x6F224ADF(a0 = lookup), `[d2,d3,a2,a3],20` | Walks `(12)` path from `(8)` start cluster (0x6F224BC6), then op `(4)`: 0 = mount (0x6F22525B), 1 = find (0x6F225045) … |
| Sector layer | 0x6F222202(a0), `[d2,d3,a2,a3],20` | op 0 mount (0x6F222B68, sets 0x602090CC), 1 unmount (0x6F222B23, clears it), 3 read sectors, 4 write sectors, 5 format, 6 … |

Commands the file task accepts (V, 0x6F228D74 and the handlers after it):

| cmd | Handler | Meaning |
|---|---|---|
| 0 | reply 0 | no-op "ping"; stock code sends it to wait until the file task is idle (0x6F21E5E7, 0x6F1E2622) |
| 0x10–0x1B | 0x6F228E6B | device-level ops (0x6F22B172) |
| 0x51–0x56 | 0x6F228ECF → 0x6F222202 | sector layer: 0x51 op 0 mount, 0x52 op 2, **0x53 op 3 read sectors**, 0x54 op 4 write, 0x55 op 5, 0x56 op 6 |
| 0x60–0x6B | 0x6F228F1D → 0x6F224ADF | directory layer, op from table 0x6F306FD4: **0x61 = op 0 = mount** (the updater's `file_mount`, 0x6F1EBD32), 0x64 … |
| **0x71 / 0x72** | 0x6F228F86 → 0x6F2259BD | **write whole file / read whole file** (sets `(4,req)` = 0 / 1 itself) |

### The read request (cmd 0x72), 48 bytes (V from 0x6F225BA7, 0x6F225BF0, 0x6F225C54, 0x6F225C9D)

| Offset | Size | In/out | Meaning |
|---|---|---|---|
| +0 | 4 | — | not used by the read path |
| +4 | 2 | in | op; the handler writes 1 for cmd 0x72 |
| +6 | 2 | in | device; **0** = the card (the device loops all stop at 1: 0x6F2221CA, 0x6F22A004) |
| +8 | 4 | in | start directory cluster; **−1 = the device's current directory** `(24, 0x6020906C + 80·dev)`; 0 with a root cwd = fixed root (0x6F222249) |
| +12 | 4 | in | directory path or 0: 11-byte components; byte [11] of each is `/` to go on, anything else ends the walk. Each component must be a directory (attr 0x10), else 0x0E00 |
| +16 | 4 | in | file name, 11 bytes, compared case-sensitively against the on-disk short name (0x6F22AFC9). A NUL in the pattern never matches. `?` matches any character, `#` a digit, `*` a class (table 0x6F3077E4) |
| +20 | 4 | in | buffer. Receives **whole 512-byte sectors** |
| +24 | 4 | in | buffer size in sectors; 0 = compute `ceil((+28)/512)` (DPOF does this) |
| +28 | 4 | in/out | in: buffer bytes (used only if +24 = 0); **out: file size** |
| +36 | 4 | out | date/time word of the entry (dir entry +22) |
| +40 | 4 | out | first cluster (−1 while not found) |
| +44 | 1 | out | attribute byte |

Read = `min(ceil(size/512), +24)` sectors from the first cluster into `+20` (sector op 3). Entries whose attribute has
any of 0x1E (hidden, system, volume, directory) are skipped (0x6F225C54); long-name entries are skipped because they
carry 0x08 (0x6F226091) (V).

**Buffer (I, strong):** the shell's `memload` forces the buffer to the uncached alias (`and 0x1FFFFFFF; or
0xA0000000`, 0x6F22A356); the OSDTEST reader uses 0xADB7A400. Use an uncached (0xA…) address, 512-byte aligned,
whole sectors long. Whether the card driver uses DMA is U; the uncached alias is safe either way.

**Status codes (V unless marked):** 0 OK; 0x0E0C (3596) file not found (0x6F225C4C); 0x0E00 (3584) a directory in
the path not found (0x6F224C46); 0x0D0E (3342) device not mounted (sector ops 2/3/4/6, 0x6F2222BD); 0x0E05 (3589) bad
sector op; 0x1201 (4609) unknown command; 0x0E0F (3599) scan error; 0x0E0A (3594) is the callbacks' internal "found,
stop" code, turned into 0 before returning (0x6F225EEA). The app treats 0x0D07, 0x0D0E and 0x0E00–0x0E17 as one media
error class (table 0x6F469F3E, I).

### Real callers

**Read via RPC** (DPOF, overlay 2, 0x6F662F45 `(d0 dev, a0 path string, a1 buffer, d1 &size)`; V):

```
6f662f5c  movhu d2,(6,a3)            ; +6  device
6f662f5f  mov -1,d0 ; mov d0,(8,a3)  ; +8  start = cwd
6f662f6e  call 0x6f66303e,...         ; split "MISC/AUTPRINT.MRK" -> "MISC       " path
6f662f77  mov a0,(12,a3)             ; +12 path (default (0x6018CF94) = "DCIM       /100OLYMP   ")
6f662f8d  mov a0,(16,a3)             ; +16 "AUTPRINTMRK"
6f662f94  mov d0,(20,a3)             ; +20 buffer
6f662f98  mov d0,(24,a3)  (= 0)      ; +24 0 -> sectors from +28
6f662fa1  mov d0,(28,a3)  (= *size)  ; +28 capacity in bytes
6f662fa2  mov 0x22660EA5,d0
6f662fa8  mov 114,d1
6f662faa  call 0x6f1bc9e7,[d2,d3,a2,a3],76     ; dd 3d9ab5ff f0 4c
6f662fb3  cmp 0,d2 ; bne ...          ; status
6f662fb7  mov (a2),d1 ; mov d1,(a0)   ; *size = +28 (file size)
```

The DPOF path also writes with cmd 0x71 (0x6F662F27). The request and name buffers come from 0x6F1A0644 and go back
to 0x6F1A0653 (heap, I).

**Direct call** (OSDTEST BIN, seg B, 0x6F52F1D8 `(d0 bytes, a0 buffer, a1 11-byte name)`, frame
`[d2,d3,a2,a3],68`; V): builds the request on its stack with +4 = 1, +6 = 0, +8 = cwd cluster, +12 = 0, +16 = name,
+20 = buffer, +24 = ceil(bytes/512) and calls `0x6F2259BD` in the caller's own task. It returns `(32,sp)` = +28 =
file size and does not check the status, so a missing file returns stale stack (I). It is resident but **not
recommended**: it bypasses the file task and hides errors.

**Updater** (0x6F1EB9A7 path, V): mounts with cmd 0x61 (0x6F1EBD32), finds `DCOLYMP    /<name>` by calling
0x6F224ADF directly (0x6F1EBD82), reads with cmd 0x53 (0x6F1EBE25: +4 = 3, +8 = first cluster, +12 = 0, +16 =
sectors, +20 = buffer).

**Seek / partial read:** cmd 0x53 (sector op 3) with +8 = first cluster, +12 = sector offset (I; 0 in all callers
seen), +16 = count, +20 = buffer. **Stat:** the read request already returns size, date, cluster and attribute; a
find-only request exists in the 0x6x group (not traced, U).

### Calling convention (checked against the callers above)

- `call T,[regs],n`: the return address goes to the caller's `(0,sp)`, the listed registers just below it, and the
  callee's sp = caller sp − n. So **n includes the register area** (V: 0x6F19B569 is called `[d2,d3,a2,a3],16`, does
  `add -680,sp`, and reads its 5th argument at `(700,sp)` = 680 + 16 + 4 = the caller's `(4,sp)`). The callee
  returns with the same `ret [regs],n`.
- Arguments: d0, d1, a0, a1, then the caller's `(4,sp)`, `(8,sp)` … (V: task create 0x6F1BBAB0 reads `(56,sp)`,
  `(60,sp)` with frame 52 = the caller's `(4,sp)`, `(8,sp)`; varargs printf 0x6F1EBCC1 takes its format at
  `(4,sp)`). Not `(12,sp)`.
- Result in d0; pointer results in a0 (0x6F2222F9, 0x6F22AB0F). d2, d3, a2, a3 are callee-saved (V pattern).
- A callee that makes calls needs `(0,sp)` free for its own callee's return address: n ≥ register bytes + 4, or an
  `add -N,sp` first. Stock: the smallest frame with `[d2,d3,a2,a3]` is 16 (671 calls), and every 16-frame callee that
  calls anything (111 of 187 targets) starts with `add -N,sp` (V).

## Q2. Task context, blocking, locks

- **0x6F1BC9E7 is safe from any task** (V for "used everywhere": kernel, seg A, seg B, overlays; I for "any"):
  it has its own reply-queue pool and takes no lock across the wait. Not from an interrupt: it blocks.
- **It blocks until the file task answers** (timeout −1, V). The file task serialises everything sent to it. One
  read of a small file costs a root-directory scan, a LOOKS scan and one sector (U: time, likely milliseconds).
- **Locks (U):** no FAT-layer mutex was found. Other tasks also call 0x6F224ADF and 0x6F2259BD directly
  (0x6F21xxxx media code, 0x6F52F1D8, 0x6F1E27BC). The media code first pings the file task (cmd 0) when it is not
  the file task (0x6F21E5D8 compares the current task id with 0x2064B062): stock code avoids overlap by convention.
  Going through the file task, as DPOF does, is the safest choice.
- **Higher-level wrapper:** the only resident ones are 0x6F52F1D8 (above; not recommended) and the RPC itself. The
  DPOF wrapper 0x6F662F45 is in overlay 2 (0x6F650E00–0x6F682E00), loaded only on demand: copy its request layout
  rather than calling it.

## Q3. Card mount, ready flag, no card, write protect

| Item | Fact | Label |
|---|---|---|
| FAT mount | dir-layer op 0 (0x6F22525B) → sector op 0 (0x6F222B68); as a message it is cmd 0x61 (the updater sends it) | V |
| **Ready flag** | u16 **0x602090CC** + 2·dev (dev 0): 1 after a successful mount (0x6F222BD8–0x6F222BF2), 0 on failure, at FAT init (0x6F2221C5) and after unmount (0x6F222B61) | V |
| Current directory | (24, 0x6020906C) for dev 0. Stock code treats it as the card root: DPOF resolves `MISC` and `DCIM/100OLYMP`, the updater `DCOLYMP`, all from it. Only the debug shell's `cd` changes it | I (strong) |
| App-level media state | u16 arrays 0x60240F90/94/98 per slot; 0x60240F94 = 0x1001 after event 0x1301 (tables 0x6F469E70–0x6F469F3E), 0xF000 unknown, 0x2000 FS error class, 0x3000/0x3001 card errors | I |
| Who mounts on a normal start, and when | not found: no stock RPC with a literal 0x51/0x61 on the normal path; likely the media code in 0x6F21xxxx calling the layers directly | U |
| No card | the flag stays 0; the canary never sends anything; the built-in digit stays | V (flag) / I (behaviour) |
| Unformatted, exFAT or failed mount | the flag stays 0 (0x6F222BDD path) | V |
| Write-protected card | reading does not depend on it | I |
| Card swapped later | the flag goes 0 and back to 1; a run-once canary does not read again | V (flag) |

## Q4. Where to run the canary

| Option | Verdict |
|---|---|
| (a) start-up hook 0x6F1BB0EA (task uS2_2) | **Too early.** It runs before the app tasks are created (0x6F1BB109 onward), so the card is most likely not mounted yet (I). Waiting there could deadlock start-up if the mount depends on those tasks. Keep it for the built-in digit only |
| **(b) live-view hook 0x6F52FB4E (mov task), run-once, gated on 0x602090CC** | **Recommended.** Camera-proven hook (peaking v22), normal path only (seg B, so the updater stays reachable), runs repeatedly from soon after power-on, so it picks up the mount whenever it happens. Cost after the first read: one byte load and a compare per pass. Cost of the read: the mov task waits for the file task once (live view may stall for that time, I) |
| (c) the FIRMWARE screen code (~0x6F36DA66, GUI task) | Simplest proof of the file API (the card is surely mounted; the digit could go straight into d0, no code-byte write) but it is not "once after start-up", and the film loader cannot live there. A good fallback if (b) misbehaves |
| (d) own task created from the start-up stub | Best for the film loader (nothing else waits on it). Needs task create 0x6F1BBAB0 `(d0 id, d1 1, a0 entry, a1 prio, (4,sp) stack, (8,sp) 0)`, `[d2,d3,a2,a3],52` (V from 0x6F1BB007), a delay call (U), and task exit (0x6F1A044C, kernel service 25: I). More unknowns than (b) |

## Q5. Canary design (option b)

### Layout (all 0xFF and unreferenced in stock)

Taken already: v22 uses 0x6F1B1A00–0x6F1B20AF, the state bytes 0x6F1B1BF0, 0x6F1B1D40, 0x6F1B1F00, 0x6F1B1F10,
0x6F1B1F11, and 0x6F32E400–0x6F3304B7. The Picture Mode study's new build `e-p1-no-ibis-peaking-films-pasm-a2`
(untracked, 2026-12-05) adds 0x6F1B2200–0x6F1B2265 and 0x6F330600–0x6F330F5F. The canary therefore starts at
0x6F1B3000, leaving room for that stub to grow.

| Address | Size | Content |
|---|---|---|
| 0x6F1B3000 | 150 | trampoline T2 + body C (block offset 0x21BE0) |
| 0x6F1B3180 | 12 | `"LOOKS      "` + NUL = `4c4f4f4b5320202020202000` |
| 0x6F1B3190 | 12 | `"TEST    TXT"` + NUL = `544553542020202054585400` |
| 0x6F1B31F0 | 1 | run-once flag, 0xFF at boot, 0 once tried; used as 0xAF1B31F0 |
| 0x6F1B3200 | 512 | sector buffer, used as 0xAF1B3200 |

### Hook

0x6F52FB4E, block offset 0x39E72E. Stock `3e 52 98 fc cc 61 d8 d7 0a` (`mov sp,a2; inc4 a2; mov a2,a0; mov
0x0AD7D861,d0`). In v22 it is `dc d2 23 c8 ff cb cb cb cb` (jmp 0x6F1B1F20). New: **`dc b2 34 c8 ff cb cb cb cb`**
(jmp 0x6F1B3000). The a2 build keeps the same v22 hook bytes, so this applies to it too. The peaking trampoline stays as it is and still replays the stock 9 bytes.

### Stub (assembled with the stage-2 `Asm` helper and disassembled back with objdump)

```
6f1b3000  call C,[d2,d3,a2,a3],20        dd 0c000000 f0 14
6f1b3007  jmp  0x6f1b1f20                dc 19efffff        ; v22 peaking trampoline
C:
6f1b300c  movbu (0xaf1b31f0),d0          ; run-once flag
6f1b3012  cmp 0,d0 ; beq RET
6f1b3016  movhu (0x602090cc),d0          ; FAT mounted, device 0
6f1b301c  cmp 0,d0 ; beq RET              ; not yet: next pass
6f1b3020  clr d0
6f1b3021  movbu d0,(0xaf1b31f0)          ; mark done BEFORE the call: never twice
6f1b3027  add -52,sp                     ; request R = sp+4 .. sp+51; (0,sp) left free
6f1b302a  mov sp,a0 ; add 4,a0 ; mov 12,d1
6f1b302f  setlb ; mov d0,(a0) ; inc4 a0 ; add -1,d1 ; lne     ; R = 0
6f1b3035  mov 1,d0 ; movhu d0,(8,sp)     ; R+4  op 1 (the server sets it too)
6f1b303a  mov -1,d0 ; mov d0,(12,sp)     ; R+8  cwd (card root)
6f1b303e  mov 0x6f1b3180,d0 ; mov d0,(16,sp)   ; R+12 "LOOKS      "
6f1b3046  mov 0x6f1b3190,d0 ; mov d0,(20,sp)   ; R+16 "TEST    TXT"
6f1b304e  mov 0xaf1b3200,d0 ; mov d0,(24,sp)   ; R+20 buffer (uncached)
6f1b3056  mov 1,d0 ; mov d0,(28,sp)      ; R+24 1 sector
6f1b305a  mov 512,d0 ; mov d0,(32,sp)    ; R+28 512 (out: size)
6f1b305f  mov sp,a0 ; add 4,a0           ; a0 = R
6f1b3062  mov 114,d1
6f1b3064  mov 0x22660ea5,d0
6f1b306a  call 0x6f1bc9e7,[d2,d3,a2,a3],76     dd 7d990000 f0 4c
6f1b3071  exthu d0 ; cmp 0,d0 ; bne OUT  ; any error: keep the built-in digit
6f1b3076  mov (32,sp),d0 ; cmp 0,d0 ; beq OUT ; empty file
6f1b307c  movbu (0xaf1b3200),d0
6f1b3082  add -48,d0 ; cmp 10,d0 ; bcc OUT     ; not '0'..'9'
6f1b3088  add 48,d0
6f1b308a  movbu d0,(0xaf36da73)          ; imm byte of 'mov 0x3X,d0' at 0x6F36DA72
OUT:
6f1b3090  add 52,sp
RET:
6f1b3093  ret [d2,d3,a2,a3],20           df f0 14
```

Bytes (150, at block offset 0x21BE0):
`dd0c000000f014dc19effffffca8f0311bafa000c87ffcaccc902060a000c87500fc82f0311baff8fecc3c2004850cdb605029ffd98001f8930880ff420cfccc80311b6f4210fccc90311b6f4214fccc00321baf42188001421c2c000242203c20048572fccca50e6622dd7d990000f04c1ca000c91c5820a000c816fca800321baf28d0a00ac60a2830fc8273da36aff8fe34dff014`

Scratch generator with self-checks (stock 0xFF at 0x6F1B3000–0x6F1B3400, stock hook bytes):
`/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad/sd/canary.py`
(not a build; a build spec would add four ops: the stub, the two strings, and the changed hook `new`).

### Frames: what must hold

1. The hook is a `jmp` (no frame). 0x6F52FB4E is entered by `call 0x6F52FB4E,[a2],12` (0x6F52F9AE); nothing in it
   has run yet, so d0, d1, a0, a1 are free and the replayed bytes reload a2, a0, d0, d1 (V).
2. `call C,[d2,d3,a2,a3],20` ↔ `ret [d2,d3,a2,a3],20`: same list, same n, and n = 16 bytes of registers + 4 so
   that C's `(0,sp)` is free (stock rule above).
3. Inside C, sp is balanced on every path: the early exits jump to `RET` before `add -52,sp`; the rest pass `OUT`
   (`add 52,sp`). The request starts at `(4,sp)` because the nested `call` writes its return address at `(0,sp)`.
4. The RPC call uses the stock encoding `[d2,d3,a2,a3],76` (0x6F1BC9E7 ends `ret [d2,d3,a2,a3],76`, 0x6F1BCAAC).
5. After `ret`, sp and d2, d3, a2, a3 are as at the hook, so `jmp 0x6F1B1F20` enters the peaking trampoline exactly
   as v22 does today.

### How failures leave the built-in digit

The start-up stub writes the build's own digit at 0xAF36DA73 at boot (`'2'` in v22, `'4'` in pasm-a2). The canary writes only on status 0, size ≥ 1 and a digit;
no card or no mount never sends a request; a missing LOOKS or TEST.TXT returns 0x0E00/0x0E0C. The run-once flag is
cleared before the request, so an error is never retried and a slow card is read once.

**Card layout for the test:** a folder `LOOKS` at the card root and in it `TEST.TXT` containing e.g. `7` → FIRMWARE
shows BODY x.7. Any case works on the computer: FAT short names are stored in upper case. The macOS `._TEST.TXT`
companion has another short name and does not match.

### Risks

| Risk | Label | Mitigation |
|---|---|---|
| The mov task waits for the file task once; a long wait stalls live view once | I | Accept for the canary; option (d) for the loader |
| A deadlock if the file task ever waits on the mov task | U | None seen; a camera test shows it |
| mov task stack: about 150 B more than the peaking stub at the deepest point (20 + 52 + 76 + kernel send/receive) | U (stack size) | Move the request to free space (e.g. 0xAF1B31C0, 48 B) if needed |
| I-cache: 0x6F36DA72 is code, written through the uncached alias seconds after boot. If the FIRMWARE screen was opened before the write and its line is still cached, it shows the old digit until evicted | I | Irrelevant in a normal test (the screen is several menu levels deep); option (c) avoids it |
| cwd not the root after some stock action | I (only the debug shell changes it) | Use +8 = root cluster instead (0 = FAT12/16 root; FAT32 root cluster: U) |

## Existing stubs: frame smaller than the register list (finding, not changed)

The v22 stubs at 0x6F1B1A20, 0x6F1B1AE0, 0x6F1B1C00 and 0x6F1B1F20 are entered by `call S,[d2,d3,a2,a3],12`
(`dd … f0 0c`) and return with `ret [d2,d3,a2,a3],12`. The 16 bytes of saved registers then reach 4 bytes below S's
sp. S's own calls write a return address at `(0,sp)` and their saved registers below sp, so they overwrite two of
the four saved registers (V by the call semantics above; that it is a2 and a3 depends on the save order, I). a2 is
reloaded by the replayed `mov sp,a2`; a3 would come back as some other value. The peaking build works on the camera,
so a3 is probably dead in the mov task's callers. The fix is `f0 14` / `df f0 14` (frame 20) in each stub's call and
ret. That is a separate, low-risk change; it was not made here.

## Long-term loader (notes for later)

- Same request, with +24 = N sectors and a 512·N-byte uncached buffer in free space (0x6F1B3400–0x6F1B6CF0 ≈ 14 KB,
  0x6F330F60–0x6F33C800 ≈ 46 KB; check the latest build first). Check +28 (file size) against what is expected before copying.
- Larger files: the read follows the cluster chain (sector op 3 from the first cluster, I).
- Several files: one request each, or one file with all looks.
- Whether the film tables are read again by the image pipeline after they are replaced in RAM is U: a separate
  question for the Picture Mode study.

## Open unknowns

1. When the card is mounted after power-on, and by which task (U); the canary is built to not care.
2. How long the RPC blocks the mov task, and whether live view shows it (U, camera).
3. The mov task's stack size and free stack (U).
4. Whether the card driver DMAs into the buffer (U; the uncached alias covers both cases).
5. Which registers the frame-12 stubs actually corrupt, and whether it matters (I).
6. The FAT32 root-cluster value, if a cwd-independent start directory is wanted (U).
