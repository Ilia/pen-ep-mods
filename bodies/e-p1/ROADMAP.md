# Olympus PEN E-P1 roadmap

Snapshot: 2026-12-06. Proposed roadmap; only evidenced statuses represent current implementation.

## Baseline and strategy

E068 · stock 1.4 · TruePic V. Camera-tested 2.3 (`e-p1-v23`); 2.4 RC1 exists but has not been camera-tested at the reviewed baseline. Released custom builds currently disable IBIS.

Lead feature development. Preserve pinned 2.3. Use existing CPU overlay and tested SD data loader; executable loading is separate research.

[Body notes](NOTES.md) · [2.3 spec](../../builds/e-p1-v23.json) · [2.4 RC1](../../builds/e-p1-v24-rc1.json) · [Look-file format](../../docs/look-files.md)

Related roadmaps: [E-P2](../e-p2/ROADMAP.md) · [E-P3](../e-p3/ROADMAP.md) · [E-P5](../e-p5/ROADMAP.md)

PEN Lite alignment: [TruePic V architecture roadmap](../../architectures/truepic-v/ROADMAP.md) · [Full E-PL compatibility matrix](../../docs/PEN-L-COMPATIBILITY.md).

## Project boundary

Create, edit, organise, rename, share, convert, calibrate and assign film recipes to SD export slots outside the camera in PENluts. Do not implement a parallel LUT editor, library, catalogue, compiler or in-camera recipe authoring UI. Firmware must read the exported files, select and render installed looks, expose active-look names and metadata, and document actual per-body capabilities. Increasing the number of selectable installed looks and reloading files without restarting remain firmware work. IDs FL-05–07, FL-11–12, FL-22–23 are retired from this roadmap (owned externally); do not reuse them.

### Shared recipe compatibility contract (FL-04, P1)

Define and version a common recipe schema and parameter semantics jointly with PENluts so a look authored once can target E-P1, E-P2, E-P3 and E-P5. PENluts remains the owner of editable recipes, file-format documentation, camera profiles, compilers, conversion and authoring UI. Firmware owns the corresponding runtime capabilities, supported ranges, slot restrictions, binary input validation and rendering evidence. Share stable property IDs, units, defaults, supported ranges, format versions and per-build capability information; coordinate changes and maintain golden-file compatibility tests. PENluts compiles the common recipe into the appropriate camera/firmware file; do not require a JSON parser, identical binary format, identical colour response or unsupported processing on every body. Preserve compatibility with existing LUT1 files, and explicitly report unsupported features or approximations in PENluts. No on-camera LUT management is introduced.

## Delivery milestones

1. 2.4: finish RC1, optional IBIS, greyed IS controls, RAW/JPEG integrity and stock recovery.
2. 2.5: agree shared recipe contract with PENluts; load and apply externally authored looks, film EXIF and Fn film selection.
3. 2.6: extended Fn assignments (P1), quick panel, long press research, focus meter, battery and overlays.
4. 2.7: XPan first, then 21:9 and 5:4; preserve full-frame RAW.
5. 2.8: manual lens profiles, EXIF and exposure controls.
6. 3.0: safe SD executable loader and SDK; research early, do not block simple patches.
7. 3.x: advanced image-processing experiments only after evidence gates.

## Feature specifications

[Individual E-P1 feature specifications](specs/README.md) · [Common implementation and acceptance contract](specs/COMMON.md). Each feature ID links to its own requirements, dependencies, investigation and acceptance tests.

## Feature backlog (109 shared IDs)

P0 = safety/stability; P1 = core; P2 = enhancement; P3 = experimental. Tested = physical evidence in this project; Candidate = untested build; Partial = incomplete implementation/evidence; Prototype = experimental build; Native = reuse stock functionality; External = reported outside repository; Port = candidate adaptation; Planned = proposed; Research = unresolved feasibility. None implies release readiness.

### 2.4 — Stability and foundation

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| [ST-01](specs/ST-01.md) | P0 | Broken IBIS bypass | Tested | 2.3 includes bypass |
| [ST-02](specs/ST-02.md) | P0 | Optional IBIS bypass; retain working stabilisation | Planned | Proposed; target implementation not verified |
| [ST-03](specs/ST-03.md) | P0 | Grey out unavailable IBIS controls | Planned | Adapt E-P3 menu method |
| [ST-04](specs/ST-04.md) | P0 | Correct Picture Mode visibility in Live Control | Candidate | 2.4 RC1 hides row outside P/A/S/M |
| [ST-05](specs/ST-05.md) | P0 | Stock firmware restoration | Research | Stock restoration untested |
| [ST-06](specs/ST-06.md) | P0 | RAW/JPEG integrity validation | Partial | Earlier RC2 truncated burst RAW; verify all paths |
| [ST-07](specs/ST-07.md) | P0 | Prevent incompatible burst modes | Tested | 2.3 blocks bursts with film looks |
| [ST-08](specs/ST-08.md) | P0 | Film preview performance | Partial | 2.2 fixed ART6 preview stutter; vignette can slow saves |
| [ST-09](specs/ST-09.md) | P1 | Low-light focus peaking tuning | Partial | Dim-light tuning open |
| [ST-10](specs/ST-10.md) | P0 | Firmware compatibility and regression tests | Partial | Pinned hashes and expected-byte checks; no TruePic V emulator |

### 2.5 — On-camera film simulation

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| [FL-01](specs/FL-01.md) | P1 | Built-in film simulations | Tested | Six built-in ART looks |
| [FL-02](specs/FL-02.md) | P1 | Film simulations in P/A/S/M | Tested | P/A/S/M Picture Mode and Live Control |
| [FL-03](specs/FL-03.md) | P1 | Load custom film looks from SD | Tested | LOOKS/ART1.LUT through ART6.LUT at startup |
| [FL-04](specs/FL-04.md) | P1 | Universal film recipe format | Planned | Preserve existing LUT1 compatibility; document slot-specific ranges and fixed effects |
| [FL-08](specs/FL-08.md) | P1 | Film simulation name in EXIF | Planned | Proposed; target implementation not verified |
| [FL-09](specs/FL-09.md) | P1 | Active film name on screen | Planned | Proposed; target implementation not verified |
| [FL-10](specs/FL-10.md) | P1 | Fn film selection panel | Planned | Proposed; target implementation not verified |
| [FL-13](specs/FL-13.md) | P1 | Apply exported tone curves | Tested | LUT1 256-point luma curve |
| [FL-14](specs/FL-14.md) | P1 | Apply exported colour saturation and hue | Partial | Slot-specific wheel; verify hue independently |
| [FL-15](specs/FL-15.md) | P1 | Apply exported colour matrix | Partial | ART1 matrix only |
| [FL-16](specs/FL-16.md) | P1 | Apply exported white-balance tint | Partial | ART3 and ART6 tint |
| [FL-17](specs/FL-17.md) | P1 | Apply exported per-film sharpness and noise reduction | Partial | Sharpness and saturation tested; NR needs verification |
| [FL-18](specs/FL-18.md) | P1 | Apply exported vignette parameters | Partial | Photos only; ART2/5 ignore vignette |
| [FL-19](specs/FL-19.md) | P2 | Remove ART slot-specific limitations | Research | Target feasibility unresolved |
| [FL-20](specs/FL-20.md) | P2 | Reload film looks without restarting | Research | Target feasibility unresolved |
| [FL-21](specs/FL-21.md) | P2 | More than six selectable film looks | Research | Target feasibility unresolved |

### 2.6 — Extended button and control customisation

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| [CT-01](specs/CT-01.md) | P1 | Expand native Fn function assignment menu | Planned | Proposed; target implementation not verified |
| [CT-02](specs/CT-02.md) | P1 | Additional assignable buttons | Planned | Proposed; target implementation not verified |
| [CT-03](specs/CT-03.md) | P1 | Customisable quick-access panel | Planned | Proposed; target implementation not verified |
| [CT-04](specs/CT-04.md) | P1 | Configurable single-press actions | Planned | Proposed; target implementation not verified |
| [CT-05](specs/CT-05.md) | P1 | Configurable long-press actions | Research | Target feasibility unresolved |
| [CT-06](specs/CT-06.md) | P2 | Configurable double-press actions | Research | Target feasibility unresolved |
| [CT-07](specs/CT-07.md) | P2 | Button and dial combinations | Research | Target feasibility unresolved |
| [CT-08](specs/CT-08.md) | P2 | Additional dial assignments | Research | Target feasibility unresolved |
| [CT-09](specs/CT-09.md) | P2 | Save and restore control configurations | Planned | Proposed; target implementation not verified |
| [CT-10](specs/CT-10.md) | P0 | Preserve original button assignments | Planned | Proposed; target implementation not verified |

### 2.6 — Shooting aids and live view

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| [SA-01](specs/SA-01.md) | P1 | Focus peaking | Tested | MF CPU overlay |
| [SA-02](specs/SA-02.md) | P1 | Selectable peaking colour | Tested | Off/red/yellow/white menu |
| [SA-03](specs/SA-03.md) | P1 | Adjustable peaking sensitivity | Planned | Proposed; target implementation not verified |
| [SA-04](specs/SA-04.md) | P1 | Focus contrast meter | Planned | Proposed; target implementation not verified |
| [SA-05](specs/SA-05.md) | P1 | Battery percentage | Planned | Proposed; target implementation not verified |
| [SA-06](specs/SA-06.md) | P1 | Exposure zebras | Prototype | Earlier zebra build, not released feature |
| [SA-07](specs/SA-07.md) | P2 | Configurable zebra threshold | Planned | Proposed; target implementation not verified |
| [SA-08](specs/SA-08.md) | P2 | Highlight and shadow warnings | Planned | Proposed; target implementation not verified |
| [SA-09](specs/SA-09.md) | P2 | Focus distance indicator | Research | Target feasibility unresolved |
| [SA-10](specs/SA-10.md) | P2 | Depth of field indicator | Research | Target feasibility unresolved |
| [SA-11](specs/SA-11.md) | P1 | Picture-in-picture magnifier | Research | Second 320x240 LV output candidate; limited overlay palette |
| [SA-12](specs/SA-12.md) | P1 | Configurable live-view overlays | Planned | Proposed; target implementation not verified |
| [SA-13](specs/SA-13.md) | P1 | Toggle individual overlays | Planned | Proposed; target implementation not verified |
| [SA-14](specs/SA-14.md) | P1 | Clean live-view display | Planned | Proposed; target implementation not verified |
| [SA-15](specs/SA-15.md) | P2 | Live-view screenshot to SD | Planned | Proposed; target implementation not verified |
| [SA-16](specs/SA-16.md) | P2 | Enhanced electronic level gauge | Planned | Proposed; target implementation not verified |

### 2.7 — Creative aspect ratios

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| [AR-01](specs/AR-01.md) | P1 | XPan 65:24 | Planned | Proposed; target implementation not verified |
| [AR-02](specs/AR-02.md) | P1 | Cinematic 21:9 | Planned | Proposed; target implementation not verified |
| [AR-03](specs/AR-03.md) | P1 | Medium-format 5:4 | Planned | Proposed; target implementation not verified |
| [AR-04](specs/AR-04.md) | P2 | Panoramic 2:1 | Planned | Proposed; target implementation not verified |
| [AR-05](specs/AR-05.md) | P2 | Vertical portrait 4:5 | Planned | Proposed; target implementation not verified |
| [AR-06](specs/AR-06.md) | P3 | Custom aspect ratio definition | Research | Target feasibility unresolved |
| [AR-07](specs/AR-07.md) | P1 | Native Image Aspect menu integration | Planned | Proposed; target implementation not verified |
| [AR-08](specs/AR-08.md) | P1 | Masked live-view preview | Planned | Proposed; target implementation not verified |
| [AR-09](specs/AR-09.md) | P1 | Correct JPEG cropping | Planned | Proposed; target implementation not verified |
| [AR-10](specs/AR-10.md) | P1 | Correct playback framing | Planned | Proposed; target implementation not verified |
| [AR-11](specs/AR-11.md) | P0 | Preserve full-frame RAW | Planned | Proposed; target implementation not verified |
| [AR-12](specs/AR-12.md) | P1 | Aspect ratio and film combination | Planned | Proposed; target implementation not verified |
| [AR-13](specs/AR-13.md) | P1 | Aspect ratio assigned to Fn | Planned | Proposed; target implementation not verified |

### 2.8 — Manual lenses

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| [ML-01](specs/ML-01.md) | P1 | Manual lens profile management | Planned | Proposed; target implementation not verified |
| [ML-02](specs/ML-02.md) | P1 | Manual lens name in EXIF | Planned | Proposed; target implementation not verified |
| [ML-03](specs/ML-03.md) | P1 | Manual focal length in EXIF | Planned | Proposed; target implementation not verified |
| [ML-04](specs/ML-04.md) | P1 | Manual aperture in EXIF | Planned | Proposed; target implementation not verified |
| [ML-05](specs/ML-05.md) | P1 | Quick lens selection through Fn | Planned | Proposed; target implementation not verified |
| [ML-06](specs/ML-06.md) | P2 | Manual focus distance entry | Planned | Proposed; target implementation not verified |
| [ML-07](specs/ML-07.md) | P2 | Depth of field calculation | Planned | Proposed; target implementation not verified |
| [ML-08](specs/ML-08.md) | P2 | Hyperfocal distance indicator | Planned | Proposed; target implementation not verified |
| [ML-09](specs/ML-09.md) | P3 | Snap focus for compatible electronic lenses | Research | Target feasibility unresolved |

### 2.8 — Exposure

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| [EX-01](specs/EX-01.md) | P1 | Minimum shutter speed for Auto ISO | Research | Target feasibility unresolved |
| [EX-02](specs/EX-02.md) | P2 | Additional Auto ISO configuration | Research | Target feasibility unresolved |
| [EX-03](specs/EX-03.md) | P2 | Spot metering at active AF point | Research | Target feasibility unresolved |
| [EX-04](specs/EX-04.md) | P2 | ISO control through free dial in M | Research | Target feasibility unresolved |
| [EX-05](specs/EX-05.md) | P2 | Exposure compensation in supported Auto ISO modes | Research | Target feasibility unresolved |
| [EX-06](specs/EX-06.md) | P2 | Interval shooting | Research | Target feasibility unresolved |
| [EX-07](specs/EX-07.md) | P3 | Focus bracketing | Research | Target feasibility unresolved |

### 3.0 — Extensible firmware platform

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| [PL-01](specs/PL-01.md) | P1 | SD-card executable plugin loader | Research | Target feasibility unresolved |
| [PL-02](specs/PL-02.md) | P1 | Shared C plugin SDK | Planned | Proposed; target implementation not verified |
| [PL-03](specs/PL-03.md) | P1 | Camera-specific firmware adapters | Planned | Proposed; target implementation not verified |
| [PL-04](specs/PL-04.md) | P1 | Shared display and overlay API | Planned | Proposed; target implementation not verified |
| [PL-05](specs/PL-05.md) | P1 | Shared button event API | Planned | Proposed; target implementation not verified |
| [PL-06](specs/PL-06.md) | P1 | Shared SD-card access API | Partial | SD read path proven; shared API not built |
| [PL-07](specs/PL-07.md) | P1 | Shared menu registration API | Planned | Proposed; target implementation not verified |
| [PL-08](specs/PL-08.md) | P1 | Shared image pipeline API | Planned | Proposed; target implementation not verified |
| [PL-09](specs/PL-09.md) | P1 | Shared EXIF API | Planned | Proposed; target implementation not verified |
| [PL-10](specs/PL-10.md) | P1 | Plugin configuration persistence | Planned | Proposed; target implementation not verified |
| [PL-11](specs/PL-11.md) | P0 | Plugin disable and safe boot | Planned | Proposed; target implementation not verified |
| [PL-12](specs/PL-12.md) | P0 | Plugin compatibility validation | Planned | Proposed; target implementation not verified |
| [PL-13](specs/PL-13.md) | P1 | Diagnostic logging to SD | Planned | Proposed; target implementation not verified |
| [PL-14](specs/PL-14.md) | P1 | Firmware build configurator | Planned | Proposed; target implementation not verified |
| [PL-15](specs/PL-15.md) | P2 | Emulator or partial target execution harness | Research | No suitable TruePic V emulator identified |

### 3.x — Advanced photography

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| [AP-01](specs/AP-01.md) | P2 | Apply exported film grain parameters | Research | Target feasibility unresolved |
| [AP-02](specs/AP-02.md) | P2 | Render exported grain size and intensity | Research | Target feasibility unresolved |
| [AP-03](specs/AP-03.md) | P2 | Apply exported halation parameters | Research | Target feasibility unresolved |
| [AP-04](specs/AP-04.md) | P2 | Apply exported Colour Chrome-style effect | Research | Target feasibility unresolved |
| [AP-05](specs/AP-05.md) | P2 | Apply exported per-channel tone curves | Research | Target feasibility unresolved |
| [AP-06](specs/AP-06.md) | P2 | Apply exported extended colour-wheel parameters | Research | Target feasibility unresolved |
| [AP-07](specs/AP-07.md) | P3 | On-camera 3D LUT processing feasibility | Research | Target feasibility unresolved |
| [AP-08](specs/AP-08.md) | P2 | In-camera RAW redevelopment with film looks | Research | Target feasibility unresolved |
| [AP-09](specs/AP-09.md) | P3 | Multiple JPEG looks from one RAW capture | Research | Target feasibility unresolved |
| [AP-10](specs/AP-10.md) | P2 | Film simulation bracketing | Research | Target feasibility unresolved |
| [AP-11](specs/AP-11.md) | P3 | Electronic shutter feasibility | Research | Target feasibility unresolved |
| [AP-12](specs/AP-12.md) | P3 | Pre-capture feasibility | Research | Target feasibility unresolved |
| [AP-13](specs/AP-13.md) | P3 | Burst shooting with film simulations | Research | Retain burst guard until buffer isolation is proven |

## Acceptance criteria and dependencies

- **Stability:** preserve pinned tested builds; validate expected bytes, model ID, stock hash, block layout and checksums. Prove restoration on each body before declaring release-ready; no recovery procedure guarantees against bricking. Test functional IBIS and bypass variants independently. Maintain burst protection whenever the image path is unsafe for sequential capture.
- **Film:** FL-04 is a P1 cross-project compatibility contract; PENluts (external companion application) owns recipe authoring, editing, catalogue/library, import/export, conversion, camera profiles, preview/calibration, and SD package preparation. Firmware owns bounded file loading and validation, selecting installed looks, native image-processing integration, live-view and JPEG rendering, EXIF, and safe fallback. Document the supported file contract, parameter ranges, slot limitations and physical-camera rendering evidence so the external editor can maintain accurate profiles. Test switching, missing/invalid files, neutral defaults, restart and RAW/JPEG integrity. E-P1 LUT1 is not a general 3D LUT and has slot-specific constraints. New imaging effects are rendering capabilities driven by exported parameters, not camera-side editing tools.
- **Controls (P1):** expand native assignment lists first, preserve every original assignment, then quick panel, then long/double press and button/dial combinations. Map only physically present controls. Preserve native navigation, half-press exit, shutter responsiveness, playback and defaults. Save/restore mappings safely. Expose actions only when the underlying feature works.
- **Assignable actions:** film selection panel, next/previous/toggle installed film, peaking toggle/colour, native/PiP magnifier, select/cycle aspect, zebras, focus meter, histogram, level gauge, clean view/all overlays, lens selection, ISO, exposure compensation, IBIS (functional units only), screenshots, interval shooting. Single/long press P1; double press and button+dial P2. FL-10 depends on CT-01/03/04; AR-13 depends on AR-07; ML-05 depends on ML-01.
- **Shooting aids:** verify luma format, overlay memory/palette, AF/MF, face detection, INFO, playback and capture; overlays must not contaminate photos. Compare preview performance and power use. Focus distance requires reliable lens telemetry or manual input; battery percentage requires calibration. Audit native features before replacing them.
- **Aspects:** native Image Aspect entries, not only framing lines. Start with XPan then 21:9 and 5:4. Validate live-view mask, JPEG dimensions, playback, metadata, orientation, film combinations and full-frame RAW preservation. Check target buffer alignment.
- **Lens/exposure:** preserve native metering and metadata; user-entered lens name, focal length and aperture for lenses without contacts. DOF/hyperfocal estimates depend on lens and distance. Verify actual hardware support for snap focus, interval and bracketing.
- **Platform:** immutable JSON specs and simple data edits where sufficient. Investigate fovea-style executable loading early without blocking simple features. Shared display, buttons, SD, menus, image and EXIF APIs; target-specific ABI/hooks. Require bounded reads, model/firmware/payload validation, memory ownership, no-plugin boot, disable/fallback, safe config persistence and logs. Never flash another body's payload.
- **Advanced:** isolate experiments; grain, halation, 3D LUT, electronic shutter and pre-capture require actual hardware/processing evidence. Preserve RAW and native capture behaviour. Stills only; movie features remain out of scope.

## Evidence gates

1. Proposed: feature definition and dependencies agreed.
2. Reverse-engineered: target functions, ABI, memory bounds, expected bytes documented.
3. Build verified: model/hash, container round-trip, patch diff and disassembly checks pass.
4. Simulation verified where available, with unsupported hardware explicitly documented.
5. Camera verified: test feature alone, then combined build, including error cases.
6. Release-ready: pinned output, regression suite, decoded RAW/JPEG integrity, restoration test and limitations documented.

Do not mark a feature tested merely because a build exists, a sibling supports it or an external project reports it. Record evidence in body notes (create E-P5 notes when integration starts). No proprietary firmware binaries are committed. New features use new build specs; never edit a pinned tested spec.

## Maintaining parity

All four roadmaps share the same 109 feature IDs and priorities. Change shared scope or priorities in all four files in the same PR; update body status/evidence independently. Reuse native capability or document hardware limitations instead of forcing ports. E-P1 phase numbers are reference milestones, not required version numbers for other bodies or calendar commitments.
