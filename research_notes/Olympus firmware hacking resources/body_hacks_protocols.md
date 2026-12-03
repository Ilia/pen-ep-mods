# Olympus / OM System body hacks, custom firmware, communication protocols, bricking and recovery

Research date: 2026-12-04. Scope: every public hack or modding project for any Olympus/OM System body, USB/Wi-Fi protocol tools, and bricking/recovery knowledge, judged by how each helps E-P1/E-P2 (TruePic V) and E-P3 (TruePic VI) work (boot-time IBIS disable, film simulations).

Verification labels: **[opened]** = I read the primary source (repo README/doc or page) myself. **[claimed]** = seen only in a search snippet, a secondary summary, or another project's description of it. Dates are GitHub `created`/`pushed` from the GitHub API on 2026-12-04, unless noted.

Note on timing: almost the whole modding scene is from Oct–Dec 2026. It started from fishcu's PEN-F HSL mod (Oct 2026) and Caduceus (E-P7, created 2026-10-31). Most repos below are weeks old and change daily. Most READMEs say an AI assistant (Claude) helped write them. Treat "camera-tested" claims as owner reports.

---

## 1. Which bodies have public hacks or custom firmware, and what do they do?

### Takeaway
Since Oct 2026 there are public firmware mods or research for nearly every MN103-based Olympus body from the 2012 TruePic VI generation onward. The most important find for this project is **MrJoshMurray/ep1-no-ibis-mod** (created 2026-12-02, MIT). It is an E-P1 1.4 builder that turns the stabilizer off at boot with a one-instruction edit and reuses EPM2Mod's container code. That makes it a direct template for the E-P2 and a proof that the TruePic V card-update path accepts a modified file. The DPReview "E-P7 project" is **Caduceus** (cakelesscoder/caduceus-ep7, Apache-2.0). Its OM-3 port is androidfanman/caduceus-om3.

### Cited Findings

**TruePic V (E-P1, E-P2, E-PL1, E-PL2): directly relevant**
- **ep1-no-ibis-mod** (MrJoshMurray), https://github.com/MrJoshMurray/ep1-no-ibis-mod. MIT, created and last pushed 2026-12-02, 0 stars. **[opened]** — [README](https://github.com/MrJoshMurray/ep1-no-ibis-mod)
  - Makes two edits to stock E-P1 body firmware 1.4 (build 1.4.02), file `OLY_E_068_1402_0000_0000.BIN` (SHA-256 `5d132d84…be654`). "The stabilizer type setter writes 0 instead of 1. The camera starts with the stabilizer off". The FIRMWARE screen shows "BODY 1.5" as a marker. Offsets and bytes are in `build.json`.
  - The builder (Python 3.9, no packages) checks stock SHA-256, blocks, checksums and the instructions at both edit sites. It writes `build/DCOLYMP/E0689999.BIN` only if the result matches the tested hash `285a4984…4a26`. Tests are in `test_build.py`.
  - Tested on one camera, at start-up only. "IS OFF showed for a short time, then cleared. The red icon did not blink again."
  - Not tested: shooting modes, the IMAGE STABILIZER menu setting, interrupted update, return to stock. "There is no tested way back to stock firmware 1.4." Re-flashing the stock file under the same name "may work. This has not been tried."
  - Install: `DCOLYMP/E0689999.BIN`, hold OK while switching on. The screen stays black and the red lamp lights steadily "for a few minutes", then blinks about twice a second when done.
  - "The container code comes from EPM2Mod."
- Model codes from the file names: E-P1 = E068 ([ep1-no-ibis-mod](https://github.com/MrJoshMurray/ep1-no-ibis-mod)). E-P3 card file is `E0851500.BIN` (so E-P3 = E085), E-PL3 = E086, E-PM2 = E101, E-P5 = E108, E-M5 = E097, E-M1 = E109, E-M10 = E113 ([lightsnowdev 2014 post, archived](https://web.archive.org/web/2016/http://lightsnowdev.blogspot.com/2014/)). **[opened via Wayback raw fetch]**
- I found no public project for the E-P2, E-PL1 or E-PL2 on GitHub (searched 2026-12-04). The OM Firmware Atlas lists no camera page for any TruePic V body ([Atlas camera index](https://github.com/xulfr/om-firmware-atlas/blob/main/views/cameras/index.md)). **[opened]**
- Lightsnowdev's "Firmware Control" changelog says: "Version 0.5 //02.10.14 rewrote the program support for E-P2 and E-P3 supports SD-Card method". 0.4d (20.08.14) added E-P5, E-PL3, E-PL5, E-PM2 and STYLUS 1. This is a 2014 tool that handled the E-P2 and E-P3 (flashing official files, see §2). **[opened via Wayback]** — [lightsnowdev 2014 archive](https://web.archive.org/web/2016/http://lightsnowdev.blogspot.com/2014/)
- The original lightsnowdev.blogspot.com domain now serves an unrelated recipe blog (April 2026 posts). The 2014 content survives only on the Wayback Machine. **[opened]** — [lightsnowdev.blogspot.com/2014](https://lightsnowdev.blogspot.com/2014)

**TruePic VI (E-P3, E-PL3, E-PM1, E-M5, E-PL5, E-PM2, E-P5, E-PL6): same generation as E-P3**
- **sympho-ru/olympus-e-pl3-research**, https://github.com/sympho-ru/olympus-e-pl3-research. Apache-2.0 for code, CC BY 4.0 for docs. Created 2026-08-10, pushed 2026-09-21. **[opened]**
  - Goal: "give the Olympus E-PL3 a second life with custom firmware". Works on Body 1.6 (`OLY_E_086_1600_0000_0000.BIN`, 46,596,160 bytes, parent SHA-256 `89b70dd6…b4b1`) and publishes only coordinates, hashes and decoded MN103 instructions.
  - Camera-verified: a data-only modified image was accepted and active after boot. It changed the PTP DeviceInfo version string from 1.00 to 1.01, at block 0 offset `0x00d59706`.
  - Code-redirect patches to PTP `GetStorageIDs` did not take effect.
  - An "executable-table change prevented normal boot" (2026-07-18). The user then reported a successful SD recovery with the official 1.6 image. — [DEPLOYMENT.md](https://github.com/sympho-ru/olympus-e-pl3-research/blob/main/docs/observations/DEPLOYMENT.md)
  - USB personalities: Storage `07b4:012c` and MTP/Print `07b4:0113`. MTP retrieval of existing JPEGs works. A host-triggered capture is not proven. — [USB_AND_MEDIA.md](https://github.com/sympho-ru/olympus-e-pl3-research/blob/main/docs/observations/USB_AND_MEDIA.md)
- **thrains0220-byte/ep5-fw-reverse** (E-P5 1.8, Chinese-language), https://github.com/thrains0220-byte/ep5-fw-reverse. No license file; created 2026-10-22, pushed 2026-12-02; marked "closed" 2026-10-23. **[opened]** — [README](https://github.com/thrains0220-byte/ep5-fw-reverse)
  - Container: "OE" block container, 4 blocks × (32-byte header + payload + 32-byte trailer). Obfuscation is a 16-column byte permutation within each 16 bytes plus XOR 0xFF.
  - The trailer "CRC32" is actually an additive sum32 (`-Σ(u32 LE)`).
  - ISA is MN1030/MN103S. Block 0 (main code) loads at `0x402C0000`, block 1 (strings/fonts) at `0x427C0000`.
  - It produced one user-verified patch: AF step limit removal, 6 bytes.
  - Finding: the PC updater does not parse the OE container ("magic `OE\x10\x80` zero hits"), so the body's bootloader decodes it.
  - Finding: block 2's 6-bit region is byte-identical to the E-PL3 (2011) one, a shared asset across generations.
  - Its art-filter subsystem map has functions `art_init`, `art_IsSupportType`, `art_chk_type_rec/mov`, a 312-byte parameter area per effect, and a "COLORTONE_<name>" 12-entry table. That matters for adding film looks on a TruePic VI body.
  - It redistributes 1,250 MB of firmware, including community-patched archives. That is a licensing red flag.
- **db firmware / om-c-firmware** (azqeurio), https://github.com/azqeurio/om-c-firmware. No license; created 2026-10-02, pushed 2026-11-28, 131 stars; v0.4.5/0.4.7. **[opened]**
  - A Windows/macOS patch tool covering "24 bodies / 26 profiles".
  - TruePic VI profiles: E-M5 2.3 (IR R↔B swap, Auto ISO minimum shutter), E-P5 1.8, E-PL5 1.6 and E-PL6 1.4 (Panasonic aperture ring, IR R↔B swap).
  - The author owns only an OM-1, OM-5 II and E-M10. "Everything for other models is checked through offline simulation."
  - No E-P1, E-P2 or E-P3 profile. — [README](https://github.com/azqeurio/om-c-firmware)
- **EPM2Mod** (E-PM2, TruePic VI) is already known. New facts: the Atlas records "Five builds failed on the camera, and a normal card update recovered each; a recovery from a boot loop has not been recorded on this body". Latest pre-release is v2026.12.02-rc.1. — [Atlas EPM2Mod page](https://github.com/xulfr/om-firmware-atlas/blob/main/views/projects/epm2mod.md) **[opened]**
- The Atlas classes E-P3, E-PL3, E-PM1, E-M5, E-PL5, E-PM2, E-P5 and E-PL6 as TruePic VI, and E-P1, E-P2, E-PL1, E-PL1s and E-PL2 as TruePic V. — [truepic-generations.md](https://github.com/xulfr/om-firmware-atlas/blob/main/docs/truepic-generations.md) **[opened]**

**TruePic VII (E-M1, E-M10, E-M5 II, E-M10 II, PEN-F, E-PL7, E-PL8)**
- **cmdada/em10-fw** (E-M10 Mark I 1.4), https://github.com/cmdada/em10-fw. GPL-3.0; created and pushed 2026-10-21. **[opened]** — [README](https://github.com/cmdada/em10-fw)
  - Hardware: "three Panasonic MN103S cores… three-core µITRON 4.0 kernel, with a UART shell, a USF shell and a Wi-Fi telnet shell left in the shipping firmware."
  - Includes a full system emulator (`em10emu`), an SD-card plugin loader patched into block 00 once (plugins in `C:\PLUGINS\`), a FreeRTOS port to MN103S, and patches such as `video-29min` (`mov 1740,d0` → `mov 32767,d0`) and `picture-modes`.
  - Trap 1: "c_start… copies it into RAM section by section… and skips the padding between sections". That cost three non-booting builds.
  - Trap 2: "the MN103 faults on a 32-bit load from an address that is not a multiple of four".
  - Uses lightsnowdev's `oly_fw_manip` (Windows binary, run under wine) and the xdel.ru mirror.
- **meukmachine/em10_mk1** (formerly matozoid/em10_1), https://github.com/meukmachine/em10_mk1. No license; created 2026-11-01, pushed 2026-11-18. E-M10 I docs covering the Wi-Fi CGI handlers, USB PTP opcode tables, debug shell, in-camera update and update server, plus a planned OM Workspace replacement app. **[opened]**
- **om10mi-mods** (Meghnus, E-M10 I fw 1.4), https://github.com/Meghnus/om10mi-mods. Apache-2.0; pushed 2026-11-25, version 94. Film looks built into firmware, a 12-sector colour editor, 60-minute video. **[claimed via Caduceus BODIES.md]** — [BODIES.md](https://github.com/cakelesscoder/caduceus-ep7/blob/main/docs/BODIES.md)
- **oly-truepic-harness** (Meghnus), https://github.com/Meghnus/oly-truepic-harness. Apache-2.0; created 2026-11-24. **[opened]** — [README](https://github.com/Meghnus/oly-truepic-harness)
  - A Python and Rust MN10300/AM33 interpreter with per-body JSON profiles, negative-control "lane" testing and `leakcheck.py`.
  - Its compatibility table labels E-M5 (I), E-P3, E-PL3 and E-PM1 as "likely" MN103. "Older DSLRs / compacts, anything else" are "unknown".
- **fenykl** (atx): the Atlas now lists it as an E-M10 Mark II (fw 1.4) mod loader, not E-PL3. "A one-time loader patch runs FENYKL.BIN from the card… OK held at power-on runs no payload." MIT; pushed 2026-12-01. — [Atlas fenykl](https://github.com/xulfr/om-firmware-atlas/blob/main/views/projects/index.md) **[opened]**
- **E-M5 Mark II**:
  - harshmandan/em5ii-fw (research toward PEN-F-style COLOR profiles on fw 4.1; "Nothing here has been flashed"; no license, 2026-11-18). **[opened]** — [README](https://github.com/harshmandan/em5ii-fw)
  - yogihybo/Olympus-EM5ii-Firmware ("Caduceus implimentation for EM5 ii", Apache-2.0, created 2026-12-03). **[claimed, README not read]**
- **omcap** (HolmHaensel), https://github.com/HolmHaensel/omcap. GPL-3.0; created 2026-11-08, pushed 2026-12-03. **[opened]** — [README](https://github.com/HolmHaensel/omcap)
  - Host-side only ("Never touches the firmware").
  - Wi-Fi and USB tethering for the E-M1 Mark I (users report PEN-F): USB live view at 30 fps up to 1280×960, tap-to-focus on a 9×9 grid, a focus-stacking driver and a webcam mode.
- **PEN-F**: fishcu/oly_fw_analysis is already known. New facts: Apache-2.0, 109 stars, pushed 2026-11-14, latest release alpha-20261017. — [Atlas](https://github.com/xulfr/om-firmware-atlas/blob/main/views/projects/index.md) **[opened]**

**TruePic VIII–X (E-M1 II/III, E-M5 III, E-M10 III/IV, E-PL9, E-P7, OM-5, OM-1, OM-3)**
- **Caduceus** (cakelesscoder/caduceus-ep7), https://github.com/cakelesscoder/caduceus-ep7. Apache-2.0; created 2026-10-31, pushed 2026-11-29, 106 stars; v0.36.1. **[opened]** — [README](https://github.com/cakelesscoder/caduceus-ep7)
  - This is the E-P7 project from the DPReview thread.
  - Features: 29 film looks in `EP7MOD/LOOKS.BIN` loaded at the first half-press, on-camera HSL/FX editor, grain, halation, a 3×3 colour matrix "in the camera's own image hardware", base curve, hidden log curve, XPan/21:9, recording limit raised to 9 h, and a browser Control Panel.
  - Its builder downloads `OLY_E_142_1100_0000_0000.BIN` "from OM Digital Solutions' update server, the same request OM Workspace makes", verifies the SHA-256 and applies `edits.json`, where "Every byte it replaces must match stock". — [INSTALL.md](https://github.com/cakelesscoder/caduceus-ep7/blob/main/docs/INSTALL.md)
  - "Runtime state lives only in heap memory the loader allocates; patches never write into the firmware image in RAM".
  - Every patch gets an emulator test "that runs the real camera code, patched against stock, and checks that only the intended values change".
- **Caduceus ports and family**, per [BODIES.md](https://github.com/cakelesscoder/caduceus-ep7/blob/main/docs/BODIES.md) (last checked 2026-11-29). **[opened]** Repo dates below are from the GitHub API.
  - OM-3: androidfanman/caduceus-om3 (Apache-2.0, 97 stars, v0.40.3 2026-11-23, camera-tested). SengokuCola/Nostalgia-OM (fork, pre-release).
  - E-M1 Mark II: emudojo/caduceus (branch `omdem12-implement-colors-more`, "first camera runs", last change 2026-11-14).
  - OM-5 II: xulfr/caduceus-om5 (alpha).
  - OM-5: tadejs/caduceus-om5 (paused 2026-11-08), plus przestaw/OM-5-firmware-patches (research).
  - E-PL9: RemeraLl1/epl9-lab (research build, not camera-tested; replaces Watercolor ART filters with Gold 200/Portra looks) and JuiceLee999/caduceus-epl9 (stalled: "the camera's updater refuses the file").
  - E-P7: phocean/omsystem-ep7 (personal derivative).
  - Port-similarity check with `tools/port_sigmatch.py`: E-M10 IV shares 47% of E-P7 edits by signature, E-M5 III 36%, OM-3 26%, OM-1/OM-5 22–28%.
- **OMKit** (necrostaz, OM-5 II fw 1.1), https://github.com/necrostaz/omkit. Apache-2.0. A one-time loader patch "starts OMKIT\CORE.BIN from the card on every power-on… no card, or OK held at power-on, gives a stock camera." — [Atlas](https://github.com/xulfr/om-firmware-atlas/blob/main/views/projects/index.md) **[opened via Atlas]**
- **E-M1 Mark III Mod Builder** (dfeldt91-blip/E-M1-Miii): v1.6 base, 65:24 panorama, focus stacking with any lens; mod-builder-1.24 (2026-11-28); no license. — [Atlas](https://github.com/xulfr/om-firmware-atlas/blob/main/views/projects/index.md) **[opened via Atlas]**
- Research-only repos:
  - nsud-dev/olympus-firmware-notes (E-M5 III 1.7; docs CC BY 4.0, tools MIT). **[opened]**
  - nivag8899/olympus-em1m3-research (E-M1 III, 2026-10-09). **[claimed]**
  - iKenndac/om-1-manual-firmware-install (manual SD update for OM-1/OM-1 II/OM-5, no license, pushed 2025-12-26). **[claimed via Atlas]**
- **2018 "ABel" hacks** (Russia), the first public modified firmware for these bodies. The mu-43 thread "Modified firmware, looking for users" was started 2018-08-14 and is now 38 pages. It is the hub where the 2026 work (cmdada, kred, enduity) is also posted. **[opened]** — [mu-43 thread p.1](https://www.mu-43.com/threads/modified-firmware-looking-for-users.99804/)
  - ABel patched E-M5 II v4.0 for "arbitrary autofocus lenses for in-camera focus stacking" and "removing the 29-minute video limit".
  - He posted files for E-M5 II, E-M1, E-M1 II, PEN-F, E-M10 II, E-M10 III and E-PL9, using IDA. Installation was DCOLYMP plus OK.
- **xdel.ru collection** ([xdel.ru/downloads/olympus-firmware](http://xdel.ru/downloads/olympus-firmware/), not opened). It holds "twelve complete stock/hack pairs, covering E-M1, E-M1 II, E-M1 III, E-M5 II/III, E-M10 II/III, E-PL9 and PEN-F". All edits are in block 0 only. — [fishcu HISTORICAL_HACKS.md](https://github.com/fishcu/oly_fw_analysis/blob/HEAD/docs/features/HISTORICAL_HACKS.md) **[opened]**
  - Pattern A: a 12-byte gate rewrite across 9 bodies.
  - Pattern B: `c8 07` → `cb cb`, a 2-byte branch skip for the stacking allowlist.
  - Pattern C: duration operands set to 32,400 for the video limit.
  - Byte tables: [ep5-fw-reverse community_patch_table.md](https://github.com/thrains0220-byte/ep5-fw-reverse/blob/main/evidence/patched_community/community_patch_table.md) **[opened]**
  - None of these patches cover TruePic V or VI bodies.
- **kred's OM-3 "V22" tethering patch**: "3,555 decoded main bytes in 35 guarded edits", porting USB live view and image transfer from OM-1 II 1.3 (PTP `9481` capture, `9484` preview, `D052` PC-control property). — [fishcu TETHERING.md](https://github.com/fishcu/oly_fw_analysis/blob/HEAD/docs/protocols/om-3/TETHERING.md) **[opened]**

**Emulators and RE tooling, cross-body**
- **om-emu** (flatpanda), https://github.com/flatpanda/om-emu. MIT; created 2026-10-22, pushed 2026-12-03. **[opened]** — [README](https://github.com/flatpanda/om-emu)
  - Reference body is OM-1 v1.9 (E143). 18 bodies pass `modelcheck`.
  - "14 older bodies (E-PL5, E-M1, E-M10, TG-4, E-PL8 and others)… surveyed, not tried". The survey reaches back to the 2012 E-PL5 and does not include E-P1, E-P2 or E-P3.
- **ghidra-mn103** (nsud-dev), https://github.com/nsud-dev/ghidra-mn103. A Ghidra processor module with decompiler for MN103/AM33/AM33-2, GPL-3.0-or-later, pushed 2026-11-27. — [nsud-dev README](https://github.com/nsud-dev/olympus-firmware-notes) **[opened]**
- **OM Firmware Atlas** (xulfr), https://github.com/xulfr/om-firmware-atlas, site https://xulfr.github.io/om-firmware-atlas/. Apache-2.0; created 2026-11-17, pushed 2026-12-02. The index of all of the above, with evidence grading. It also lists aceeedev/om-viewer (JPEG "recipe" viewer) and a Caduceus Discord. **[opened]**

**Hidden menus and "Easter eggs" (stock firmware, no flashing)**
- **PEN/E-5/XZ-1/OM-D service screens.** "Works on the E-5, E-P1, E-P2, E-PL1, E-PL2, and XZ-1, and probably other compacts". **[opened, enthusiast page; not tested by me]** — [biofos hidden menus](https://biofos.powweb.com/cornucop/hidden.html)
  - Entry: hold MENU at power-on, then MENU again, then spanner, then LCD brightness. Press RIGHT, then INFO + OK, then UP, DOWN, LEFT, RIGHT, SHUTTER, UP.
  - Page 2 counters include "B (shots taken with IBIS on)". Page 4 shows damage codes.
  - Model codes: E-P1 = 4087, E-P2 = 4096, E-PL1 = 4102, E-P3 = 4124, E-M5 = 4138.
- **Four Thirds DSLRs** (E-1 … E-620): service pages via card door open, then MENU+OK, then UP/DOWN/LEFT/RIGHT/SHUTTER/UP.
  - E-500/E-400 also have a **test mode with PRG (0–255) / ITEM (0–500) adjustments**. Example: PRG 10 ITEM 18 enables ISO 3200, and the change is persistent.
  - Damage codes can be cleared ("not advised"). — [biofos](https://biofos.powweb.com/cornucop/hidden.html) **[opened]**
- Lightsnowdev 2014, "New Color and Setup Debug Menu": "tested with an Olympus OM-D E-M5. It may also work on PEN devices. If you follow this tutorial to get to the 'Test Debug Menu' you can set various different modes… 1. Color Settings Prg: 26 Item: variable". There was also a post titled "Hidden Test Mode - Olympus OMD". — [lightsnowdev archive](https://web.archive.org/web/2016/http://lightsnowdev.blogspot.com/2014/) **[opened]**
- PetaPixel 2015, "Use This Secret Code to View Hidden Info on Olympus Cameras". **[claimed, not opened]** — [PetaPixel](https://petapixel.com/2015/08/20/use-this-secret-code-to-view-hidden-info-on-olympus-cameras)

### Inferences
- The E-P1 project proves that a TruePic V body accepts a checksum-repaired, modified OE container via the card updater and boots it. The EPM2Mod-derived container code handles E068. The E-P2 (TruePic V, same 2009 platform) very likely uses the same container. An E-P2 port of the "stabilizer type setter writes 0" edit means finding the same setter in the E-P2 image by signature, Caduceus `port_sigmatch` style.
- For the E-P3, the closest prior art is the TruePic VI group: E-PL3 research (same 2011 platform, E086 against E-P3's E085), EPM2Mod (E-PM2) and ep5-fw-reverse (E-P5 art-filter map). The E-PL3 research shows data-only edits are accepted on that generation and that a bad executable edit was recovered by the SD card.
- Film simulations on E-P1/E-P2/E-P3 cannot reuse Caduceus' COLOR-profile hooks, which exist only on PEN-F and later. EPM2Mod's route is the right model: repurpose ART filter entries plus the tone curve and colour stages. ep5-fw-reverse's "parameter-override" template (a new filter as a 312-byte parameter block) and RemeraLl1/epl9-lab's "replace Watercolor ART" route follow the same idea.
- The service-screen "B" counter (IBIS-on shots) and the PRG/ITEM test mode hint that a stock test-mode item might toggle IS without flashing. This is unverified. See the sibling notes file `service_modes_ibis.md`.

### Gaps
- No public project or report covers the E-P2, E-PL1, E-PL2 or E-P3 specifically. Lightsnowdev's 2014 Firmware Control supported E-P2/E-P3 only for flashing official firmware.
- I could not read the DPReview "Olympus custom firmwares" thread (HTTP 403). Its identification as Caduceus is from Caduceus' own docs and the user's description.
- I did not open xdel.ru, the personal-view "Olympus hacks" thread #2789 ([link](http://www.personal-view.com/talks/discussion/2789/olympus-hacks/p2)), the om10mi-mods, OMKit or E-M1-Miii repos directly, or Japanese and Chinese forums. A Japanese search (オリンパス ファームウェア 改造) returned only official update news.
- I found nothing on TG/XZ compact firmware mods beyond the XZ-1 service screen.

---

## 2. USB and Wi-Fi protocol tools: what exists, and can any read/write memory, run code or flash?

### Takeaway
Olympus PTP in "Storage" mode is tunnelled through vendor SCSI CDBs `0xC0–0xC4` (libgphoto2 `olympus-wrap.c`). This is the same family as the C0/C1/C3 updater commands fishcu documented. The official USB updater path can be redirected to flash arbitrary files: lightsnowdev's 2014 Firmware Control did it with a hosts-file man-in-the-middle and listed E-P2/E-P3 support. Wi-Fi (OI.Share HTTP CGI on 192.168.0.10) is well documented but exists only on 2013+ bodies. It cannot touch memory, except that a **stock SD parameter file can open a telnet RTOS shell** with flash-read commands (E-M5 III, PEN-F). None of this applies to E-P1/E-P2/E-P3 Wi-Fi, because those bodies have none.

### Cited Findings

**USB**
- libgphoto2 `camlibs/ptp2/olympus-wrap.c` (Marcus Meissner, © 2012–2013) wraps PTP inside USB mass-storage bulk-only transport. **[opened]** — [olympus-wrap.c](https://github.com/gphoto/libgphoto2/blob/master/camlibs/ptp2/olympus-wrap.c)
  - `cmdbyte(nr) = nr | 0xC0`.
  - Commands: `ums_wrap_sendreq` = 0xC0, `ums_wrap_senddata` = 0xC1, `ums_wrap_getresp` = 0xC3, `ums_wrap_getdata` = 0xC4 (preceded by 0xC2 to fetch length).
  - Olympus "outer" opcodes such as `0x9301` GetDeviceInfo and `0x9302` OpenSession carry XML payloads ("Olympus E XML Capture", needs libxml2).
  - The model table: `"Olympus:E series (Control)" 0x07b4:0x0110 PTP_OLYMPUS_XML`. E-PL5 and E-M5 appear at `0x012f` with no capture flags. E-M1, E-M5 II and E-M1 II appear at `0x0130` with `PTP_CAP|PTP_CAP_PREVIEW`. OM-1 is `0x0136`. — [library.c](https://github.com/gphoto/libgphoto2/blob/master/camlibs/ptp2/library.c)
  - libgphoto2 news: "Experimental Olympus E-series (not Pen) remote control support. Try in 'Control' mode." **[claimed via search snippet]** — [gphoto news](https://gphoto.github.io/news)
- **Lightsnowdev Firmware Control (2014)**, original Windows tool, links dead. **[opened via Wayback]** — [lightsnowdev 2014](https://web.archive.org/web/2016/http://lightsnowdev.blogspot.com/2014/)
  - Old method: "Edit the 'hosts' file inside the software. Start the server and select the firmware you just downloaded. Use the official Olympus Update Tool just like normal." This is a local HTTP server impersonating Olympus' update server, so the official "Olympus Digital Camera Updater" flashes any file over USB.
  - v0.5 (02.10.14) "support for E-P2 and E-P3 supports SD-Card method".
  - The companion "Olympus_fw_tools.zip" (`oly_fw_manip.exe --unpack/--pack/--analyze`, with VisualStudio source) unpacks "up to 5 files with the E-M5 and 3 files with other cameras".
  - The firmware documentation URL scheme `dl01.olympus-imaging.com/ww/ud2/[lang]/0001/[camera id]/index[n]a.html` uses camera IDs: E-M10 1130, E-M1 1090, E-M5 0970.
- ep5-fw-reverse reports that the Olympus CDN pulled "Olympus Digital Camera Updater 2.0" (2025-12 policy change, "8 paths all 404"). Its official server returns only the latest firmware: requesting `firmware_version=00001600` still returned 1.8. **[opened]** — [HARDWARE_RUNBOOK.md](https://github.com/thrains0220-byte/ep5-fw-reverse/blob/main/docs/HARDWARE_RUNBOOK.md)
- In 2010, E-P1/E-P2 updates could use either "OLYMPUS Master 2" or the new "Digital Camera Updater". **[claimed via search summary]** — [dc.watch.impress 2010](https://dc.watch.impress.co.jp/docs/review/special/363065.html)
- **nsud-dev, E-M5 III USB.** **[opened]** — [usb.md](https://github.com/nsud-dev/olympus-firmware-notes/blob/HEAD/docs/hardware/usb.md)
  - "A firmware update over USB is started by the main program itself, so it is not an independent rescue path."
  - "camera control" mode "answers no commands", and there is "no hidden tethered live view to unlock".
- **fishcu PEN-F shared updater modes.** USB check/decode does not write. — [fishcu PEN-F RECOVERY](https://github.com/fishcu/oly_fw_analysis/blob/HEAD/docs/boot/pen-f/RECOVERY.md) **[opened]**
  - Mode 0: SD validate and write.
  - Mode 2: USB check/decode without writing.
  - Mode 1: USB commit of the decoded buffer.
- **E-PL3 (TruePic VI) USB IDs**: Storage `07b4:012c`, MTP/Print `07b4:0113`. Standard PTP works for metadata and object retrieval. — [E-PL3 USB_AND_MEDIA.md](https://github.com/sympho-ru/olympus-e-pl3-research/blob/main/docs/observations/USB_AND_MEDIA.md) **[opened]**
- **Host-side tethering projects**:
  - omcap (E-M1 I/PEN-F, GPL-3.0). **[opened]**
  - kred's OM-3 V22 firmware patch restoring PTP capture/preview. **[opened via fishcu]**
  - Lightsnowdev also listed a 2014 "Olympus Commander Windows" post, and 0l.de links an "enabling tethering… in Olympus Viewer 2" article. **[claimed]** — [0l.de](https://0l.de/projects/omd/)

**Debug shells (memory read, code paths)**
- **Stock SD-card parameter file enables a Wi-Fi telnet shell.** — [fishcu WIFI_DEBUG.md](https://github.com/fishcu/oly_fw_analysis/blob/HEAD/docs/protocols/pen-f/WIFI_DEBUG.md) **[opened; physical result is enduity's report]**
  - File: `PARAMDT/CP000001.CSV` containing `Wifi shell,0xF971,1,1`.
  - "Enduity reports physical success on E-M5 III 1.7". The PEN-F has the same mechanism, verified offline.
  - It opens an "open Wi-Fi network" and a TCP port 23 listener feeding the Olympus RTOS U_SHELL: 59 commands including `prm`, `flash`, `file`, `mcon`, `buff`, `isp`. "No credential challenge was found".
  - The stock dump command is "not qualified as read-only".
- cmdada (E-M10 I) found the F971 gate and the UART/USF/Wi-Fi telnet shells. — [em10-fw](https://github.com/cmdada/em10-fw) **[opened]**
- ep5-fw-reverse notes the E-P5 firmware has built-in `memdump` and `memload` commands, entry point not yet located. **[opened, their claim]** — [HARDWARE_RUNBOOK](https://github.com/thrains0220-byte/ep5-fw-reverse/blob/main/docs/HARDWARE_RUNBOOK.md)

**Wi-Fi (OI.Share / OM Image Share HTTP API, 2013+ bodies only)**
- **0l.de (Steffen Vogel)**, "Olympus OM-D Firmware & WLAN Hacks". **[opened]** — [0l.de/projects/omd](https://0l.de/projects/omd/)
  - Documents E-M10 fw 1.2: AP at 192.168.0.10, ports TCP 80 and UDP 9/53/67/68.
  - CGIs: `get_caminfo`, `get/set_camprop`, `switch_cammode`, `exec_takemotion`, `exec_takemisc`, `exec_pwoff`, `get_imglist`, `get_thumbnail`.
  - Live view is UDP JPEG frames with a 12-byte header. The file list format matches Toshiba FlashAir.
  - It links **libqt-omd**, https://codeberg.org/stv0g/libqt-omd. A GitHub mirror, selste/libqt-omd, was last pushed 2015-02-10 with a NOASSERTION license.
  - The page covers no firmware or memory access, despite its title.
- **joergmlpts/olympus-wifi** (`pip install olympuswifi`), MIT, 45 stars, pushed 2026-11-11: live view, clock set, capture, download, settings, power-off. **[opened metadata, claimed features]** — [repo](https://github.com/joergmlpts/olympus-wifi)
- Other clients:
  - gvalkov/olympus-photosync-server (BSD-3, 2019).
  - malisetti/olyshare (MIT, 2022).
  - Mukunya/Olympus.WiFi.CSharp and VulkanVulkan/olympus-wifi-manager (2026).
  - dpolarov/olympus-view-and-delete (2026).
  - philogicae/olympus-connect (MIT, 2026-06; Pi relay of live view over Bluetooth).
  - ccrome/olympus-omd-remote-control (curl examples, "OI.Share v2" user agent).
  - dferreiramarques/filmpen (MIT, 2026-11): applies film looks host-side to JPEGs pulled from an E-PL9 over Wi-Fi. No firmware involvement. **[opened]** — [filmpen](https://github.com/dferreiramarques/filmpen)
- **Official Olympus OPC "Camera Kit" SDK (2015)**, for the Air A01 and OPC Hack & Make: OLYCameraKit.framework under an "OLYMPUS license", protocol PDF mirrored on rigacci.org. Other repos: FromF/OlympusCameraKit (MIT, 2015), ura14h/PlayOPC, MRSa/AirA01d. **[claimed via search]** — [rigacci OPC protocol PDF](https://rigacci.org/wiki/lib/exe/fetch.php/doc/appunti/hardware/olympus/opc_communication_protocol_en_1.0a.pdf), [Imaging Resource 2015](https://imaging-resource.com/news/2015/01/10/a-hackers-dream-olympus-open-platform-micro-four-thirds-camera-debut-japan)

### Inferences
- E-P1, E-P2 and E-P3 have no Wi-Fi (the FlashAir-era PENs relied on Eye-Fi or FlashAir cards). For these bodies the only host channels are USB Storage (vendor SCSI 0xC0–0xC4 wrapped PTP, also used by the updater), USB PTP/MTP/Print, and the SD-card updater.
- A host tool for E-P1/E-P2/E-P3 could start from libgphoto2's `olympus-wrap.c` to speak the wrapped-PTP channel. That is the channel fishcu's C0/C1/C3 updater notes use, so the USB update protocol on these old bodies is probably the same wrapped-PTP updater family. This is unverified for TruePic V.
- Lightsnowdev's hosts-file man-in-the-middle shows the official Digital Camera Updater will flash whatever file the "server" returns. If the updater still runs on a current OS, that gives a USB flash route for the E-P2/E-P3 in addition to DCOLYMP + OK. Per nsud-dev it is not a rescue path, because the main program must run to enter USB update.
- No public tool reads or writes RAM, or runs code, over USB on any Olympus body. The only memory-reaching channel found is the RTOS shell (UART, or Wi-Fi telnet via F971). On E-P1/E-P2/E-P3 that would mean UART, but no TruePic V/VI UART pinout or shell evidence turned up.

### Gaps
- I found no capture of the E-P1/E-P2/E-P3 USB updater exchange, and no confirmation that TruePic V uses the same 0xC0–0xC4 commands.
- I did not open the Firmware Control 1.0 binary or source (dead links).
- I did not check whether the "Olympus Digital Camera Updater" still downloads TruePic V firmware.
- I did not verify whether F971 or a `PARAMDT` loader exists on TruePic V/VI firmware.

---

## 3. Bricking and recovery

### Takeaway
On every body analysed so far, holding OK at power-on runs a card updater that lives in a **separate loader at the start of flash**, independent of the main program. A bad main image, including a bootloop, has been recovered from SD on these bodies:
- E-P7 (once, from a bootloop)
- E-PL3 (once, after an executable-table brick)
- E-PM2 (5 failed builds)
- E-M10 I
- OM-5 II
- PEN-F (UI restart)

The unrecoverable cases are power loss during the main-block write, a damaged boot loader, and a main program that sets the always-on "skip OK check" flag. Official-firmware bricks did happen: Olympus pulled E-M5 fw 1.2 in 2012.

### Cited Findings
- **Boot architecture (E-M5 III, read from a flash backup).** — [nsud-dev recovery.md](https://github.com/nsud-dev/olympus-firmware-notes/blob/HEAD/docs/firmware/recovery.md) **[opened]**
  - "The first 384 KB of flash memory hold the loader." It runs in two stages. The second stage "has its own flash driver, its own SD card code and its own card updater… It needs nothing from the main program."
  - The main program's section loading has no checksum or signature check: "A damaged main program runs as it is."
  - A watchdog turns repeated faults into a bootloop.
  - "The loader also reads a flag in the always-on power block… When the flag is set, the loader skips the key check", so a main program that sets it at every power-off "would lock the rescue out until the battery is pulled."
  - The updater writes 5 parts with main last: "erased, written and read back. There is no rollback". "Cutting the power while the main program is being written is the one moment that can leave a camera that no card can rescue."
  - Before writing, it validates the model number, the file type and a whole-file checksum. A one-byte change, a wrong-model file and a truncated file were all refused in emulation. It "does not check the checksums of smaller pieces nested inside each part".
  - Lamp codes: steady = writing, slow blink = done, fast blink = refused.
- **E-M10 I boot chain** (cmdada's reports, attributed): mask ROM at `40000000`, then first stage at `40000000` (length `7800`), then second stage at `40020000` (length `31800`) with the `[firmup]` card updater, then main at `40300000`. — [fishcu E-M10 RECOVERY.md](https://github.com/fishcu/oly_fw_analysis/blob/HEAD/docs/boot/e-m10/RECOVERY.md) **[opened]**
  - "cmdada reports… recovering a nonbooting modified main using OK+power and a good SD update."
  - Warning: in a simulated SD update, a component targeting `40000000` "reaches destination `80000000`, selects write mode `0109`, passes the software guard and reports success". A crafted container could therefore overwrite the first-stage loader. Main-only packages are safe only because they leave that area out.
- **PEN-F** (fishcu). — [PEN-F RECOVERY.md](https://github.com/fishcu/oly_fw_analysis/blob/HEAD/docs/boot/pen-f/RECOVERY.md) **[opened]**
  - The SD client searches `DCOLYMP` for `E122????BIN`.
  - The OK+power selection is "not connected end to end". "No independent USB rescue loader or immutable OK-button boot ROM has been established for PEN-F".
  - A separate `S122????BIN` BOOT update path exists.
  - "Some upper wrappers discard lower error returns", so a success status does not prove the write.
  - Physical results: HSL installs, restore to stock, and recovery from a UI-related restart.
- **E-P7 (Caduceus)**: "the camera's SD updater recovered the E-P7 from a boot loop once (battery out, then OK + power, then a stock restore). That is proven only on the E-P7, and only once. A fault early enough in boot might stop the updater from starting on any body". — [BODIES.md](https://github.com/cakelesscoder/caduceus-ep7/blob/main/docs/BODIES.md) **[opened]**
  - "If the LED blinks fast right away… the camera rejected the file and nothing was written."
  - Recommended five-step bring-up for a new body: official file, stock round trip, harmless text change, data edit, no-op hook. — [INSTALL.md](https://github.com/cakelesscoder/caduceus-ep7/blob/main/docs/INSTALL.md)
- **E-PL3 (TruePic VI)**: an executable-table change "failed to boot normally… no USB enumeration". "The user subsequently reported a successful SD recovery using the official Body 1.6 image". This is "one recovery on this body, not evidence of a guaranteed rollback or dual-bank mechanism." — [E-PL3 DEPLOYMENT.md](https://github.com/sympho-ru/olympus-e-pl3-research/blob/main/docs/observations/DEPLOYMENT.md) **[opened]**
- **E-P5 (TruePic VI)**: DCOLYMP\E1089999.BIN + OK confirmed working on 2026-10-24. **[opened]** — [ep5 HARDWARE_RUNBOOK](https://github.com/thrains0220-byte/ep5-fw-reverse/blob/main/docs/HARDWARE_RUNBOOK.md)
  - It calls this card method a community method from mu-43, not an official Olympus procedure.
  - It names error strings `FIRMUP_CHECKSUM_ERROR`, `write_flash_error` and `FIRMUP_SYS_REFORMAT_ERROR`.
  - Its last-resort plan is to "dump the whole SPI NOR flash with a CH341A + SOP8 clip". That is a plan, not a done recovery.
  - Its card-flash fallback ladder: format in camera, try the file in the card root, use a 2–8 GB FAT32 card, insert the card after holding OK.
- **E-PM2 (EPM2Mod)**: five failed builds recovered by a normal card update; no bootloop recovery recorded. **OM-5 II**: five failed builds restored from card. — [Atlas before-you-install.md](https://github.com/xulfr/om-firmware-atlas/blob/main/docs/before-you-install.md) **[opened]**
- **E-P1**: ep1-no-ibis-mod: "There is no tested way back to stock firmware 1.4." The E-P1 lamp was steady "for a few minutes" and then blinked about twice a second. — [ep1-no-ibis-mod](https://github.com/MrJoshMurray/ep1-no-ibis-mod) **[opened]**
- **E-M10 I (cmdada)**: three non-booting builds came from section-padding bytes not being loaded, and unaligned 32-bit loads fault on MN103. — [em10-fw](https://github.com/cmdada/em10-fw) **[opened]**
- **E-PL9 (JuiceLee999)**: "the camera's updater refuses the file". That is a refusal, not a brick. — [BODIES.md](https://github.com/cakelesscoder/caduceus-ep7/blob/main/docs/BODIES.md) **[opened]**
- **Container integrity**: blocks use an additive sum32, not CRC. Packing and unpacking reproduces stock byte for byte. One mirrored E-M1 III 1.2 hack has a malformed header (kind `0107` → `ccd8`) from a known packer bug, yet it "still passes its additive checksums". — [fishcu HISTORICAL_HACKS.md](https://github.com/fishcu/oly_fw_analysis/blob/HEAD/docs/features/HISTORICAL_HACKS.md), [ep5-fw-reverse README](https://github.com/thrains0220-byte/ep5-fw-reverse) **[opened]**
- **Official-firmware brick**: E-M5 fw 1.2 (2012). "The 1.2 version was rescinded by Olympus when it turned out to brick some cameras", and it was replaced by 1.5. — [sansmirror](https://sansmirror.com/newsviews/2012-newsviews/october-2012/from-11-to-12-to-11-to-15.html) **[opened]**
- E-PM1 and E-PL2 owners reported a USB updater "connection error" leaving bodies not recognising a Panasonic lens. Anecdotal. **[claimed]** — [DPReview](https://www.dpreview.com/forums/post/39352212)
- No reports of E-P1/E-P2/E-PL1 bricks from official updates were found. **[search result]**
- **2014 lightsnowdev attitude** (historical): "Even if you brick/break your camera with a firmware update, they [Olympus] will handle it as a normal defect". His E-M5 experiment was "highly likely to brick your camera" and its links were removed. — [lightsnowdev archive](https://web.archive.org/web/2016/http://lightsnowdev.blogspot.com/2014/) **[opened]**
- **2018 mu-43 thread**: ABel was "used to the bricking risk" and said to charge batteries fully. Original firmware was restorable via lightsnowdev files. No bricks were reported on page 1. — [mu-43](https://www.mu-43.com/threads/modified-firmware-looking-for-users.99804/) **[opened]**
- **Card updater file names by body**: E-M5 III `E137????.BIN`, E-M1 III `E139`, OM-5 `E144`, OM-1 `E143`, PEN-F `E122`. "Every Olympus and OM System body we have looked at has the same card updater". — [nsud-dev recovery.md](https://github.com/nsud-dev/olympus-firmware-notes/blob/HEAD/docs/firmware/recovery.md) **[opened]**
  - Older bodies: E-P1 `E068`, E-P3 `E085`, E-PL3 `E086`, E-PM2 `E101`, E-P5 `E108`. Both the `9999` and `<version>` suffixes have been used. — [ep1-no-ibis-mod](https://github.com/MrJoshMurray/ep1-no-ibis-mod), [lightsnowdev archive](https://web.archive.org/web/2016/http://lightsnowdev.blogspot.com/2014/)

### Inferences
- The separate-loader card updater has been shown on TruePic VI (E-PL3, E-PM2, E-P5 card flashing), VII (E-M10 I, PEN-F partially) and VIII+. The E-P1 accepting an OK-held DCOLYMP update suggests TruePic V has the same OK-at-power-on loader path. However, **no TruePic V recovery from a non-booting main has been recorded**, and the E-P1 project has not even tested restoring stock. The first E-P2 step should be Caduceus' ladder: official file, stock round trip, then a text-only edit.
- The IBIS-off edit changes a value written by a setter at start-up. That is boot-path code: if it faults, it faults on every boot. Recovery would then depend on the loader-resident updater, so keep the stock `.BIN` on a spare card.
- Never emit containers with components aimed at the loader region (cmdada's `0109`/`80000000` finding). Keep main-only packages, preserve all other components byte for byte, and repair only the sum32 trailers, as ep1-no-ibis-mod and Caduceus do.
- Battery-only, uninterrupted writes are the dominant risk control. The E-P1 write took "a few minutes", much longer than the E-P7's ~10 s, which makes the power-loss window wider.

### Gaps
- There is no dump or disassembly of a TruePic V or VI boot loader. Whether E-P1/E-P2/E-P3 loaders can re-flash with a broken main is inferred, not shown.
- There is no evidence of USB-based or UART-based rescue on any body. nsud-dev lists this as an open question.
- I found no official Olympus statement on service-centre recovery for software bricks of PEN bodies, beyond the E-M5 1.2 episode.
