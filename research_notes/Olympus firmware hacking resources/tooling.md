# Public reverse-engineering tooling for Olympus / OM System firmware (and MN10300/AM33)

Research date: 2026-12-04. "Verified" means I opened the repo (GitHub API: metadata, file tree, README or source) or the file listing myself. What a README says a tool *does* is still the author's claim unless marked otherwise. "Claimed" means I only saw it in search results or in a third party's text. Dates are GitHub `pushed_at` (last push) unless stated.

Big-picture finding: almost all of this tooling is **very recent**. Most repos were created between Oct and Dec 2026, a burst of community work around om-emu, Caduceus and EPM2Mod. Several READMEs say AI tools wrote or helped write them (michaelbrandi, flickering-star, iampaulc). Treat their accuracy claims with that in mind. Before Oct 2026 the public toolset was oly_fw_manip, an IDA 4.9 MN103 module, and forum posts.

## 1. Olympus firmware unpackers / packers / decoders

### Takeaway
The "OE" container is solved and documented in at least four independent public implementations: olyfw.py, oly_container.py, om-emu's olyfw.mjs, and oly_fw_manip. The payload is not encrypted. Each byte is inverted (`~b`) and the bytes are reshuffled inside each 16-byte group, with no key. The checksum makes the 32-bit LE word sum of header + decoded payload + trailer equal 0. The public implementations target E-M5 Mark I (E097) and newer. None claims E-P1/E-P2/E-P3 support, but the transform has not changed across 2012–2025 bodies, so they should work on PEN 2009–2011 files with at most magic/block-table tweaks (inferred).

### Cited Findings
- **nsud-dev/olympus-firmware-notes** (MIT, created 2026-11-11, last push 2026-11-27, verified). Contains `tools/olyfw.py`, a read-only lister/unpacker/checksum checker for E-M5 III `.BIN`. The docs mention `olyfw_any.py` (reads the magic from the file) and `olyfw_multi.py` (per-block magic, needed for the OM-1 II); the README notes that repack tools live in other projects. Its container doc gives the exact format. Block = `0x20 plain header | obfuscated payload | 0x20 plain trailer`. The header is 8 LE u32: magic, 0, address, payload size, version, type, id, checksum (0 in the header). The trailer repeats the header with the checksum filled in. The sum of header + decoded payload + trailer is 0 mod 2^32. Obfuscation is "every byte inverted, then bytes in each 16-byte group shuffled in a fixed pattern… no key": `P = {0:[2,0,3,1], 4:[1,3,0,2], 8:[3,2,1,0], 12:[2,0,1,3]}`, `enc[base+j] = ~plain[base+P[base][j]]`. Nested sub-blocks in block 2 are not obfuscated a second time. Magic table: E-M5 III `OE 13 70`, E-M1 III `OE 13 90`, OM-5 `OE 14 40`, PEN-F `OE 12 20`, E-M5 II `OE 11 80`, **E-M5 Mk I 2.3 `OE 09 70` (block0 at 0x902c0000, analysis base 0x7e421020, plus a 64 KB MN103 block type 0x107)**, OM-1 `OE 14 30`. Newer bodies (E-M1 III, OM-5, OM-5 II) LZ4-compress ("olycompress") two sections of block0, which expand in place. E-M5 III, PEN-F and OM-1 have none — [container-format.md](https://github.com/nsud-dev/olympus-firmware-notes/blob/main/docs/firmware/container-format.md), [repo](https://github.com/nsud-dev/olympus-firmware-notes)
- **fishcu/oly_fw_analysis `tools/oly_container.py`** (Apache-2.0, repo last push 2026-11-29, verified source; the repo is known to the user, but this file is new). A decode/encode implementation of the same transform: `DECODE_ORDER = (1,3,0,2,6,4,7,5,11,10,9,8,13,14,12,15)` plus byte inversion. The header credits the original reverse engineering of the container to **"Altsoph and mx3, CHDK thread 2471"**. The repo also has `om_firmware_catalog.py`, `oly_release_inspect.py`, `build_mn103_emulator.py`, `mn103_runner.c`, `mn103_strict.patch`, `prepare_mn103_sim.py` (a GDB-sim-based MN103 runner), `historical_hack_audit.py` and `tools/ida/` — [oly_container.py](https://github.com/fishcu/oly_fw_analysis/blob/main/tools/oly_container.py)
- **CHDK forum thread 2471, "Olympus EM/Stylus series FW analysis"** (Altsoph, mx3). This is cited as the primary source of the container transform. **Claimed**: I did not open it — [CHDK thread](https://chdk.setepontos.com/d/2471-olympus-emjustylus-series-fw-analysis)
- **flatpanda/om-emu** (known to the user; new facts only). It ships `emu/src/fw/olyfw.mjs` (JS unpacker) and `tools/olyfw.py` (Python unpacker), `tools/mn10300dis.sh` (spot disassembly with a local `mn10300-objdump`), `tools/omfw_download.sh` (fetches firmware via the OM updater API with curl), and `a53-oracle/` (QEMU A53). The README lists body codes E100, E101, E106–E113, E115, E117, E121 and E126 as "14 older bodies… surveyed, not tried". MIT, last push 2026-12-03, 20 stars — [om-emu README](https://github.com/flatpanda/om-emu)
- **thrains0220-byte/ep5-fw-reverse** (PEN **E-P5** 1.8, `OLY_E_108_1800`; no license file; last push 2026-12-02; Chinese-language; verified). It reports "four-block checksum and byte-identical repack verified locally". Its workflow calls `external/oly_fw_analysis/tools/oly_container.py`. Its om-emu port doc lists the E-P5 blocks: MAIN flags 0x0100 load 0x402c0000 (15.7 MB), resources 0x0101 @0x427c0000, 0x0106 @0x43da0000, 0x0104 @0x44000000. The image base is `0x7e101020` (reset head jumps to 0x7e101115; vector page 0x7e110000). It also reports a real-camera flash of an "RC2" colour mod with a recorded stock 1.8 recovery — [repo](https://github.com/thrains0220-byte/ep5-fw-reverse), [OM_EMU_EP5_PORT.md](https://github.com/thrains0220-byte/ep5-fw-reverse/blob/main/docs/OM_EMU_EP5_PORT.md)
- **cmdada/em10-fw** (OM-D E-M10 Mark I 1.4, `OLY_E_113_1400`, GPL-3.0, created and last pushed 2026-10-21, verified). `setup.sh` fetches the firmware from the xdel.ru mirror, unpacks it with a vendored `oly_fw_manip` (run under wine), builds `mn10300-elf` binutils, and writes an annotated listing. `tools/build.sh` patches, packs to `OLY_E_113_1400_NAME.BIN`, then re-unpacks and compares every block. `tools/patch.py load-padding` extends a section descriptor, because `c_start` copies block00 to RAM section by section and skips the 0xFF padding between sections: "bytes written into the 0xFF padding are in the image and are simply not in RAM at run time". `mkdb.py` builds a SQLite database of 67.6k functions, xrefs and strings. `show.py` disassembles with names. `theme.py`, `font.py` and `icons.py` rewrite GUI palettes, fonts and bitmaps. The README says block00 loads at `0x7D991020` and the section table is at `0x7D9988E8` — [em10-fw](https://github.com/cmdada/em10-fw)
- **xdel.ru Olympus firmware mirror** (verified directory listing). It holds `oly_fw_tools.zip` (2022-09-18), `oly_fw_tools_potential_patch.txt` (2024-07-29), `ida49_module_olympus_cpu_mn103.zip`, `idafree49.exe`, `olympus_cpu_isa_13250-040e.pdf` (the MN1030/MN103S instruction manual), `carver_recovery_*.zip`, `Help.pdf` and `howtostart.pdf`. It also has `original/` folders for em1, em10 (mk1–4), em1mk2/3, em1x, em5 (mk1–3), **penepl1, penepl1s, penepl3, penepl5–9**, penf, plus `patched/` community builds for E-M1/E-M1 II/E-M1 III/E-M10 II/III, E-M5 II/III, E-PL9 and PEN-F. The patch note reports a bug in oly_fw_manip packing for E-M1 fw 4.4: the `unknown3` attribute is written to `zeroPadding2` instead of `zeroPadding3` in `OlympusFwManipMain.cxx`. `credits.txt` points to [mu-43 "modified firmware looking for users"](https://www.mu-43.com/threads/modified-firmware-looking-for-users.99804/) and [personal-view comment 102152](https://www.personal-view.com/talks/discussion/comment/102152#Comment_102152) (neither opened, so claimed). `entry-points.txt` gives IDA load bases E-M1 `0x6DAF1020` and E-M5 II/E-M1 II/PEN-F `0x60021020` — [xdel.ru/downloads/olympus-firmware](http://xdel.ru/downloads/olympus-firmware/), [potential patch](http://xdel.ru/downloads/olympus-firmware/oly_fw_tools_potential_patch.txt)
- The mirror's `ida.txt` is the original 10-step workflow for the E-M5 (E097) 1.5. It runs `oly_fw_manip.exe --unpack … --out X.xml`, then `--extract-resources`, then `--pack`. It loads `00.main-code-01.bin` at `0x6F191420` with IDA 4.9 Freeware ("don't use 5.0, it won't work"). It cites the IDA module at `pentax-hack.info/firmware/pan/mn103.zip` and the ISA PDF at `pentax-hack.info/firmware/pan/13250-040e.pdf` (pentax-hack links not opened, so claimed) — [ida.txt](http://xdel.ru/downloads/olympus-firmware/ida.txt)
- The mirror's `install-fw.txt` gives the SD-card update route: create folder `DCOLYMP`, name the file e.g. `E1379999.BIN`, and power on while holding OK (front LED on, then blinking fast when done) — [install-fw.txt](http://xdel.ru/downloads/olympus-firmware/install-fw.txt). The Atlas lists iKenndac/om-1-manual-firmware-install as the reference for the same hold-OK route — [Atlas manual-update](https://github.com/xulfr/om-firmware-atlas/blob/main/views/projects/manual-update.md)
- **E-M1 III Mod Builder** (dfeldt91-blip/E-M1-Miii, mod-builder-1.24, 2026-11-28). A Mac and Windows app that downloads stock E-M1 III 1.6 from OMDS, checks its SHA-256, applies edit lists and writes `E1399999.BIN` — [Atlas page](https://github.com/xulfr/om-firmware-atlas/blob/main/views/projects/em1-iii-mod-builder.md), [repo](https://github.com/dfeldt91-blip/E-M1-Miii) (repo itself not opened)
- **Meghnus/om10mi-mods** (E-M10 Mk I, v94, 2026-11-24). Its builder downloads official 1.4, applies edits and "refuses to write anything unless the result matches the published SHA-1" — [Atlas page](https://github.com/xulfr/om-firmware-atlas/blob/main/views/projects/om10mi-mods.md)
- **azqeurio/om-c-firmware ("db firmware")**. Patches across OM-5, OM-5 II, OM-3, E-P7, PEN-F and E-M1 III; latest dbv0.4.7 on 2026-11-28 — [Atlas page](https://github.com/xulfr/om-firmware-atlas/blob/main/views/projects/db-firmware.md) (repo not opened)
- **necrostaz/omkit** (OM-5 II, v0.2.0, 2026-11-27). The loader is "one 5-byte hook late in startup" that starts a low-priority task. The task reads `OMKIT\CORE.BIN` from SD, checks its header and checksum, and jumps into it. There is a module SDK — [Atlas page](https://github.com/xulfr/om-firmware-atlas/blob/main/views/projects/omkit.md)
- **tadejs/caduceus-om5**. Its port notes cover expanding and re-encoding the OM-5's two LZ4 sections, with an owner-tested 1.2 flash — [Atlas page](https://github.com/xulfr/om-firmware-atlas/blob/main/views/projects/caduceus-om5-tadejs.md)
- **aabramovsky/om5-ii-jp-english-research**. Replaces only language component 0101 of the OM-5 II 1.1 update — [Atlas page](https://github.com/xulfr/om-firmware-atlas/blob/main/views/projects/om5-ii-jp-english.md)
- **xulfr/om-firmware-atlas** (Apache-2.0, created 2026-11-17, last push 2026-12-02, verified). A curated index of Olympus/OM firmware projects, per-camera pages, a technical reference of addresses and an evidence log. It is the best single discovery hub. Its project list also includes Caduceus for E-P7 (cakelesscoder), OM-3 (androidfanman) and OM-5 (xulfr), and fernandezk26/camera-stuff — [Atlas](https://github.com/xulfr/om-firmware-atlas), [projects index](https://github.com/xulfr/om-firmware-atlas/blob/main/views/projects/index.md)
- `lidavidd/oly_fw_penf`: empty repo (created 2026-10-25) — [repo](https://github.com/lidavidd/oly_fw_penf)

### Inferences
- The E-P5 is TruePic VI, the same generation as the user's E-P3. `ep5-fw-reverse` therefore gives the closest public analogue for E-P3 base address, block layout and om-emu porting. Its E-P5 image base `0x7e101020` sits in the same `0x7Exxxxxx` range as the E-M5 Mk I (`0x7e421020`) and E-M10 Mk I (`0x7D991020`). The E-P1/E-P2/E-P3 main block is likely in a similar region. Untested.
- The xdel.ru mirror carries `penepl1`/`penepl1s` stock files, which are TruePic V, 2010, the same as the E-P1/E-P2. These are the closest public stock-firmware corpus to diff against the user's E-P1/E-P2 images. I did not list what is inside those subfolders.
- If the user's E-P1/E-P2 files show the same invert+shuffle transform, any of olyfw.py, oly_container.py or olyfw.mjs will decode them after relaxing the magic check. `oly_container.py` already has `encode()`, so it can serve as a minimal packer alongside oly_fw_manip.

### Gaps
- No public tool or doc explicitly mentions E-P1, E-P2 or E-P3 firmware (model codes, block layout, the "OM" tail or the IS H8 blob). om-emu's oldest surveyed code is E100, and the E-M5 Mk I is E097, so the 2009–2011 PEN codes are lower still and appear in no tool I found.
- I could not open the CHDK 2471 thread, the mu-43 thread, the personal-view comment or the pentax-hack.info files.
- I did not open the original oly_fw_manip source or its license (the user already knows it).

## 2. Disassembler / decompiler support for MN10300 / MN103 / AM33 / AM33-2

### Takeaway
There are now three public Ghidra SLEIGH modules and three IDA modules. The strongest is **nsud-dev/ghidra-mn103**. It covers MN10300, AM33 and AM33-2 with decompiler support and handles the Panasonic `call …,[regs],N` caller-built-frame quirk and `setlb`/`Lcc` hardware loops. It was validated instruction-for-instruction against objdump 2.42 on 14M instructions. Upstream Ghidra has no MN10300 support. IDA ships MN102 but not MN103. I found no radare2/rizin or Binary Ninja MN10300 plugin.

### Cited Findings
- **nsud-dev/ghidra-mn103** (created 2026-11-11, last push 2026-11-27/29; license NOASSERTION with COPYING and LICENSE.md present; Java; verified README). Language ID `MN103:LE:32:AM33-2`, tested on Ghidra 11.4.2 (Java 21) and 12.2 (Java 25). The SLEIGH is generated from the binutils 2.42 opcode table, and semantics follow the GDB 15.1 simulator. The README claims:
  - Decode is identical to objdump 2.42 on all 14,086,364 instructions of the E-M5 III main block and on 3.16M instructions from random bytes.
  - 4,250 of 4,489 single-instruction semantic tests agree with the GDB sim; the differences are mostly simulator bugs.
  - `MN103FixCallFrames` moves the caller-allocated frame (`call label,[d2,d3,a2],24`) into the callee so the decompiler tracks stack args and locals.
  - There is a `ptrregs` cspec, because arguments go d0,d1 for integers and a0,a1 for pointers.
  - `udf00/udf01` are modelled as a 32-bit multiply (a guess).
  - Scripts include `MN103AddRamBlock`, `MN103LoadSymbols`, switch-table recovery, batch decompile, and `import_block0.sh` for a headless E-M5 III import at 0x60021020 (needs olyfw.py) — [ghidra-mn103](https://github.com/nsud-dev/ghidra-mn103)
- **michaelbrandi/ghidra-mn103-extension** (Apache-2.0, created 2026-03-26, last push 2026-08-10, 2 stars, verified README). Generated from binutils opcode metadata for Ghidra 12.0.4, with CI and an objdump-diff release gate. The author says it is AI-assisted and has "no authenticated real MN103 firmware corpus". A fuller `mn103_full_experimental.slaspec` is archived but not active — [repo](https://github.com/michaelbrandi/ghidra-mn103-extension)
- **txt231/GhidraMn10300** (no license; created 2026-03-30, last push 2026-05-02, verified README). Described by its author as "unfinished… works for most stuff. Unsure about accuracy", with FPU likely weak and many instructions stubbed. Based on shizmob/Pokechu22 ghidra-mn102. It cites the MN1030/MN103S instruction manual (bitsavers), the MN103E010H LSI manual, binutils `m10300-opc.c`, sim igen files (`am33.igen`, `am33-2.igen`, `mn10300.igen`) and Linux 4.15 mn10300 — [repo](https://github.com/txt231/GhidraMn10300)
- **Hendi48/MN103_IDA** (C++, created and last pushed 2026-01-15, verified). An IDA processor module "initially written by Groepaz/Hitmen in 2006", ported to IDA 7.0 — [repo](https://github.com/Hendi48/MN103_IDA)
- **AndThePickles/MN10300-IDA-9** (0BSD per README, created 2026-09-13, verified). Written independently for the IDA SDK 9.0 with 359 encoding rules. It covers **base MN10300 only, "no AM33/AM33-2 extension instructions"**, so it is not enough for Olympus code, which uses AM33-2 — [repo](https://github.com/AndThePickles/MN10300-IDA-9)
- An IDA 4.9 "olympus_cpu_mn103" module is mirrored on xdel.ru. `ida.txt` says it needs IDA 4.9 Freeware (not 5.0). Probably the same Groepaz module (inferred) — [xdel.ru](http://xdel.ru/downloads/olympus-firmware/)
- A DVXuser post mentions an MN103 module for IDA 5.0 in GH1 firmware research. **Claimed**, seen only in a search summary — [DVXuser GH1 thread](https://www.dvxuser.com/threads/gh1-firmware-research-volunteers-required.208082/page-151)
- Hex-Rays' processor gallery lists "Panasonic MN102". I found no MN103 entry (checked the page source) — [Hex-Rays supported processors](https://docs.hex-rays.com/user-guide/disassembler/supported-processors)
- I found no NSA/ghidra issue for MN10300, and Ghidra ships no MN10300 module — [Ghidra issues search result](https://github.com/NationalSecurityAgency/ghidra/issues)
- I found no MN10300 plugin for radare2/rizin or Binary Ninja. The search turned up only the generic architecture-plugin docs — [Binary Ninja arch docs](https://docs.binary.ninja/dev/archplatform-disassembly.html), [rizin](https://github.com/rizinorg/rizin/)
- **cmdada/em10-fw `tools/ghidra.sh`** sets up a Ghidra project "on the MN103 with a compiler spec for this firmware's calling convention". The README describes the E-M10 Mk I CPU as "three Panasonic MN103S cores (AM32, disassembled as `am33-2`)" — [em10-fw](https://github.com/cmdada/em10-fw)
- **iampaulc** Lumix repos use Ghidra with language `mn10300:LE:32:default`; which module provides it is not stated in the README I read — [lumix-g1-firmware-tools](https://github.com/iampaulc/lumix-g1-firmware-tools)

### Inferences
- For the E-P1/E-P2/E-P3, nsud-dev/ghidra-mn103 is the obvious first choice. It is objdump-exact, which matches the user's current mn10300-elf objdump workflow, and its frame fix-up targets code from the same Panasonic compiler.
- Hendi48's module is the only IDA option with any AM33 coverage, and that coverage is unconfirmed. The IDA 9 module lacks AM33/AM33-2.

### Gaps
- None of these modules is validated on TruePic V/VI images. Their claims are based on the E-M5 III or synthetic corpora.
- I did not check Hendi48's AM33-2 coverage or the license text of nsud's LICENSE.md.

## 3. Emulators (MN103/AM33, Olympus and Panasonic SoCs)

### Takeaway
Beyond om-emu, there are three full-system or harness emulators for Olympus bodies: em10-fw's `em10emu`, `oly-truepic-harness`, and fishcu's GDB-sim-based runner. There is also a student MN103 interpreter (Suigetsu). An E-P5 (TruePic VI) port of om-emu has been attempted. Upstream QEMU has no MN10300 target. The GDB simulator (`sim/mn10300`, with am33/am33-2 igen) remains the reference CPU model several projects build on.

### Cited Findings
- **cmdada/em10-fw `emu/em10emu`** (GPL-3.0, verified README). "Runs the stock image on all three cores with the kernel, the display controller and an SD host, boots to the GUI". It does not model the image processor or sensor. It logs or stops on misaligned 32-bit loads, because "the MN103 faults on a 32-bit load from an address that is not a multiple of four". The repo also holds `openkernel/`: FreeRTOS V11.3.2 ported to MN103S with a µITRON service layer and thunks at the firmware's call addresses — [em10-fw](https://github.com/cmdada/em10-fw)
- **Meghnus/oly-truepic-harness** (Apache-2.0, created and last pushed 2026-11-24, verified README). Contents:
  - `ofh/emu/pyemu.py`, a mnemonic-level MN10300/AM33 interpreter, with a Rust (PyO3) twin.
  - Per-body JSON profiles that you fill in yourself.
  - A parallel stage driver with a RAM gate.
  - A lock-step dual-stepper difftest and run fuzzing.
  It claims to apply "across TruePic bodies that use the MN10300/AM33 core family"; see `docs/COMPATIBILITY.md` — [oly-truepic-harness](https://github.com/Meghnus/oly-truepic-harness)
- **fishcu/oly_fw_analysis** has `build_mn103_emulator.py`, `mn103_runner.c`, `mn103_strict.patch`, `prepare_mn103_sim.py` and `penf_boot_emulator.py`, which point to a patched GDB-sim-based MN103 runner. File names verified; behaviour not read — [tools/](https://github.com/fishcu/oly_fw_analysis/tree/main/tools)
- **om-emu** (new facts). Reference body OM-1 v1.9 (E143). As of 2026-11-19, ports run start, S1/S2, playback and menus on 18 bodies, including E-P7, E-PL9, TG-5, TG-7, PEN-F, E-M5 II and E-M10 II. The README's "14 older bodies" list is "surveyed, not tried" — [om-emu](https://github.com/flatpanda/om-emu)
- **om-emu → E-P5 (E108) port attempt** in ep5-fw-reverse:
  - Milestone 1 (unpack and hash) passed.
  - Milestone 2 (upstream "facts" rules on the E-P5) partially passed. Addresses convert as CPU = output + 0x2e101020.
  - The author ran it on Node v24, although om-emu asks for v26.
  — [OM_EMU_EP5_PORT.md](https://github.com/thrains0220-byte/ep5-fw-reverse/blob/main/docs/OM_EMU_EP5_PORT.md)
- **nsud-dev om-emu additions**: 11 patches to om-emu covering C3D vector-GPU layers, a code-write monitor, a serial-bus tap, kernel checks and CPU1/CPU2 start for E-M5 III — [patches](https://github.com/nsud-dev/olympus-firmware-notes/tree/main/tools/om-emu-c3d/patches)
- **volticks/Suigetsu** (C, no license, created 2024-11-22, last push 2025-10-19, verified). A Northumbria University undergraduate thesis: "Simple emulator for the MN103 CPU", which loads raw binaries at a given base and entry point. Its roadmap lists full ISA, MMU, debugging and logging; it is incomplete. A "Report draft.pdf" is in the repo — [Suigetsu](https://github.com/volticks/Suigetsu)
- **Lumix S1M2/S1RM2 lab** (`Lumix-S1-2/lumix-firmware-lab`, created 2026-12-03). Uses QEMU and Unicorn, but for **ARM64** Lumix (Linux + RTOS), so it is not relevant to MN103 — [repo](https://github.com/Lumix-S1-2/lumix-firmware-lab)
- **flickering-star/lumix-firmware-research** claims "native-code emulation" for GM1/GM5. I did not confirm which CPU model it uses — [repo](https://github.com/flickering-star/lumix-firmware-research)
- The GDB `mn10300-tdep.c` and binutils/BFD m10300 files still exist (gdb 12.1 source tree) — [mn10300-tdep.c](https://course.khoury.northeastern.edu/cs3650/parent/gdb-12-src/gdb-12.1/gdb/mn10300-tdep.c). nsud-dev's README validates against the gdb 15.1 simulator — [ghidra-mn103](https://github.com/nsud-dev/ghidra-mn103)
- The Linux mn10300 arch tree survives as a mirror (`kernelorg-mirror/linux_kernel_git_dhowells_linux-mn10300`). txt231 says Linux 4.15.18 mn10300 is useful for NAND MMIO definitions — [txt231 README](https://github.com/txt231/GhidraMn10300)

### Inferences
- The quickest emulation path for E-P1/E-P2/E-P3 is probably to follow the E-P5 om-emu port pattern: rebase, then rewrite the "facts" rules per body. em10emu is the other option and is closer in generation (TruePic VII, 2014) than om-emu's OM-1 reference. Both will need new peripheral maps for TruePic V/VI.
- oly-truepic-harness's lock-step difftest suits checking patched against stock E-P1/E-P2 code paths without full-system emulation.

### Gaps
- I found no MAME driver, QEMU fork or Unicorn configuration for MN10300 (no Unicorn support upstream; not checked exhaustively). No emulator claims TruePic V support.

## 4. μITRON / RTOS notes relevant to these cameras

### Takeaway
Two public write-ups document the Olympus μITRON 4.0 layer in depth: nsud-dev's for the E-M5 III, PEN-F and E-M5 II, and em10-fw's for the E-M10 Mk I. The E-M5 Mk I (2012) already has μITRON with an older `ntos.cpp` layer and no Rhapsody OXF. The 2009–2011 PENs are likely closer to that than to the OXF-based bodies (inferred).

### Cited Findings
- **The MN103 runs μITRON.** The firmware uses `cre_tsk`, `acre_tsk` and `twai_sem`, has a "uITRON Error Code" table, and has an `itronos.cpp` layer wrapped by Olympus `Oly*` APIs (`OlyTaSt`, `OlySmWt`, `OlyEvWt`, `OlyQeRd`, …, plus `...Cpu` variants). Task ids are `cpu<<12 | index`. The CPU0 static task table has 28-byte records, 144 entries on the E-M5 III. The kernel objects are the full μITRON 4.0 set (shell `od` takes `tsk stk sem flg dtq mbx mtx cnd mbf mpf mpl cyc alm`). Error codes E_RLWAI −49, E_DLT −51 and others are standard μITRON 4.0 — [os-and-framework.md](https://github.com/nsud-dev/olympus-firmware-notes/blob/main/docs/firmware/os-and-framework.md)
- **IBM Rhapsody OXF sits on top of μITRON** (`rhapsody/oxf/itronos.h`, `omreactive.cpp`), with about 225 classes descending from `OMReactive`. The PEN-F 3.1 and E-M5 II 4.1 share the stack. "The E-M5 (Mark I) 2.3 has μITRON but no OXF… an older `ntos.cpp` layer and only 76 C++ source names", and its `OlyApi*`/`SubApp*`/`Cmp*` naming already exists — [os-and-framework.md](https://github.com/nsud-dev/olympus-firmware-notes/blob/main/docs/firmware/os-and-framework.md)
- **Shells**: the E-M10 Mk I is "a three-core µITRON 4.0 kernel, with a UART shell, a USF shell and a Wi-Fi telnet shell left in the shipping firmware". Its `notes/` covers the RTOS objects, memory map and boot — [em10-fw](https://github.com/cmdada/em10-fw)
- The nsud-dev guides include `operating-system.md`, `mn103-primer.md`, `boot.md`, `rhapsody-and-oxf.md` and `cores.md`, plus `shell-commands*` and `wifi-debug-shell*` feature pages — [docs tree](https://github.com/nsud-dev/olympus-firmware-notes/tree/main/docs)
- **Lineage**: function-level matching across 11 bodies shows that a new TruePic generation starts a new code line from the previous one (E-M1 II keeps 46% of functions identical to E-M5 II/PEN-F). The E-M5 Mk I "uses another base and little carries over" — [lineage-technical.md](https://github.com/nsud-dev/olympus-firmware-notes/blob/main/docs/bodies/lineage-technical.md)
- The Panasonic G1 (2008, MN103S/AM33) is described as running "uITRON RTOS" — [lumix-g1-firmware-tools](https://github.com/iampaulc/lumix-g1-firmware-tools)

### Inferences
- In E-P1/E-P2/E-P3 code, look for `ntos`-style wrappers and standard μITRON 4.0 error constants rather than OXF patterns. The `Oly*` and `Cmp*` naming probably exists already (inferred from the E-M5 Mk I).

### Gaps
- I found no RTOS notes specific to TruePic V/VI bodies (2009–2011).

## 5. Panasonic Lumix tooling (related MN103 SoCs)

### Takeaway
Lumix bodies from about 2008–2012 (G1, GF3, G3 and compacts) also run MN103S/AM33 code. A large new toolkit (iampaulc/open-camera-firmware) decrypts and repacks Panasonic UPD files and ships per-model Ghidra decompilations. Those companion repos redistribute vendor firmware, which is a legal and provenance caveat. PTool (GH1/GH2 era) is closed-source Windows software.

### Cited Findings
- **iampaulc/open-camera-firmware** (MIT, created 2026-11-30, last push 2026-12-03, 34 stars, verified README). A zero-dependency JS toolkit for Lumix/Leica UPD:
  - `encMode=1` is an MT19937 XOR stream.
  - `encMode=2` is AES-128-CBC with a known key.
  - `encMode=3` is 5-round AES with ECDSA P-256 signing, so read-only.
  It also covers Fujifilm `.DAT` and Nikon `.bin`, claims 126 verified cameras, and has Ghidra scripts — [open-camera-firmware](https://github.com/iampaulc/open-camera-firmware)
- **Per-model companion repos** cover DMC-G1, G3, GF3, FX40, FX700, FT1, FS4, FS7, FS42, FP1, FH22 and DLUX4, all created 2026-11-30 to 12-02 with no license. The G1 repo shows a "raw plaintext MN103S firmware image", Ghidra mapped at `0x40000000` (`mn10300:LE:32:default`), and 3,398 decompiled functions. **It includes `G1___150.bin` and the decrypted image in the repo** — [lumix-g1-firmware-tools](https://github.com/iampaulc/lumix-g1-firmware-tools), [lumix-gf3](https://github.com/iampaulc/lumix-gf3-firmware-tools), [lumix-g3](https://github.com/iampaulc/lumix-g3-firmware-tools)
- **flickering-star/lumix-firmware-research** (no license, created 2026-10-26, last push 2026-11-29, verified README). An unmaintained archive covering GM1/GM5 service-USB protocol, update authentication, native emulation, AHX recovery and the GM1 startup-UPD route. It says "All original project code was written by a chatbot." **gavenomix/lumix-gx8-usb-service** extends it to the GX8 by recovering an AES key from RAM over service USB; the GX8 is ARM — [flickering-star](https://github.com/flickering-star/lumix-firmware-research), [gx8](https://github.com/gavenomix/lumix-gx8-usb-service)
- **PTool**: a Windows application by Vitaliy Kiselev that modifies some Lumix firmware images (GH1/GH2 era, 2011–2012) — [PTool FAQ](https://www.personal-view.com/faqs/ptool/ptool-faq), [EOSHD](https://www.eoshd.com/news/panasonic-gh2-hack-ptools-released/). I found no public source; closed-source (claimed).

### Inferences
- The G1, GF3 and G3 decompilations (2008–2011 MN103S) are contemporaries of the E-P1 to E-P3. If Olympus and Panasonic shared SDK or libc code, function-matching against them could name library routines such as memcpy and printf. This is speculative.

### Gaps
- Whether Olympus TruePic V/VI and the Venus Engine HD/FHD share any code is unknown. I found no source comparing them.

## 6. Talks and papers

### Takeaway
I found no CCC, DEF CON or REcon talk on Olympus or Panasonic camera firmware. The only academic item is the Suigetsu undergraduate thesis. The nearest conference talk is about Canon.

### Cited Findings
- Northumbria University undergraduate thesis "Suigetsu", an MN103 emulator, with a draft report PDF in the repo — [Suigetsu](https://github.com/volticks/Suigetsu)
- hack.lu 2025, Laurent Clévy, "Digic8 Oracle": dumping and decrypting Canon firmware via emulation. Canon only — [hack.lu talk](https://pretalx.com/hack-lu-2025/talk/3UEDY8/)
- The DPReview "Olympus custom firmwares" thread contains discussion only — [DPReview](https://www.dpreview.com/forums/posts/71340213/)

### Gaps
- I did not search the CCC media archive (media.ccc.de) directly.

## Practical ranking for E-P1 / E-P2 / E-P3 work (inferred from the above)
1. **nsud-dev/ghidra-mn103**: Ghidra + decompiler for AM33-2, matching objdump exactly.
2. **olyfw.py / oly_container.py**: drop-in decode and encode cross-checks for the user's container code.
3. **thrains0220-byte/ep5-fw-reverse**: E-P5 (TruePic VI) block map, image base, om-emu port notes, an `mn10300-elf-gcc` 14.3 build recipe using `-mno-am33` for injected C, and a real-camera flash and recovery log.
4. **xdel.ru mirror**: E-PL1/E-PL1s stock files for diffing, the MN103 ISA PDF, and the IDA 4.9 module.
5. **cmdada/em10-fw**: emulator, the section-padding trap, misaligned-load faults, and a FreeRTOS/µITRON shim for MN103S.
6. **oly-truepic-harness**: difftesting patched against stock code.
7. **om-firmware-atlas**: an index to keep checking, since new projects appear weekly.
