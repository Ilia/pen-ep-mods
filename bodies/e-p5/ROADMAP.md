# Olympus PEN E-P5 roadmap

Snapshot: 2026-12-06. Proposed roadmap; only evidenced statuses represent current implementation.

## Baseline and strategy

E108 · stock 1.8 · TruePic VI. No integrated body build or physical validation in pen-ep-mods at reviewed baseline. External ep5-fw-reverse reports camera-tested fixed Soft Chrome RC2 and stock restoration on one body; general SD LUT firmware remains unfinished.

Establish independent model-specific tooling and evidence first. Reuse native focus peaking, interval shooting and existing controls. Audit native menus before promising extensions. Study external findings and licences; do not assume E-P3 offsets or E-P1 LUT slots transfer.

[External E-P5 research](https://github.com/thrains0220-byte/ep5-fw-reverse) · [Repository TODO](../../TODO.md)

Related roadmaps: [E-P1](../e-p1/ROADMAP.md) · [E-P2](../e-p2/ROADMAP.md) · [E-P3](../e-p3/ROADMAP.md)

PEN Lite alignment: [TruePic VI architecture roadmap](../../architectures/truepic-vi/ROADMAP.md) · [Full E-PL compatibility matrix](../../docs/PEN-L-COMPATIBILITY.md).

## Project boundary

Create, edit, organise, rename, share, convert, calibrate and assign film recipes to SD export slots outside the camera in PENluts. Do not implement a parallel LUT editor, library, catalogue, compiler or in-camera recipe authoring UI. Firmware must read the exported files, select and render installed looks, expose active-look names and metadata, and document actual per-body capabilities. Increasing the number of selectable installed looks and reloading files without restarting remain firmware work. IDs FL-05–07, FL-11–12, FL-22–23 are retired from this roadmap (owned externally); do not reuse them.

### Shared recipe compatibility contract (FL-04, P1)

Define and version a common recipe schema and parameter semantics jointly with PENluts so a look authored once can target E-P1, E-P2, E-P3 and E-P5. PENluts remains the owner of editable recipes, file-format documentation, camera profiles, compilers, conversion and authoring UI. Firmware owns the corresponding runtime capabilities, supported ranges, slot restrictions, binary input validation and rendering evidence. Share stable property IDs, units, defaults, supported ranges, format versions and per-build capability information; coordinate changes and maintain golden-file compatibility tests. PENluts compiles the common recipe into the appropriate camera/firmware file; do not require a JSON parser, identical binary format, identical colour response or unsupported processing on every body. Preserve compatibility with existing LUT1 files, and explicitly report unsupported features or approximations in PENluts. No on-camera LUT management is introduced.

## Delivery milestones

1. A: add stock identity, pinned hash, model/container round-trip and patch verification; document updater/recovery; establish harmless test build.
2. B: reproduce or integrate demonstrated native film path subject to licence and independent hardware tests; research optional IBIS separately.
3. C: compatible exported-look loader and safe SD loading, P/A/S/M integration, P1 extended Fn assignments and quick panel.
4. D: close shooting aid, crop and manual lens/exposure gaps; reuse native features.
5. E: evaluate executable loader and external 17³ LUT work; require physical buffer, scheduling, capture and recovery evidence.

## Feature backlog (109 shared IDs)

P0 = safety/stability; P1 = core; P2 = enhancement; P3 = experimental. Tested = physical evidence in this project; Candidate = untested build; Partial = incomplete implementation/evidence; Prototype = experimental build; Native = reuse stock functionality; External = reported outside repository; Port = candidate adaptation; Planned = proposed; Research = unresolved feasibility. None implies release readiness.

### 2.4 — Stability and foundation

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| ST-01 | P0 | Broken IBIS bypass | Research | No integrated IBIS bypass; different stabiliser hardware |
| ST-02 | P0 | Optional IBIS bypass; retain working stabilisation | Research | Retain stock IBIS by default |
| ST-03 | P0 | Grey out unavailable IBIS controls | Research | Only for a validated bypass variant |
| ST-04 | P0 | Correct Picture Mode visibility in Live Control | Planned | Proposed; target implementation not verified |
| ST-05 | P0 | Stock firmware restoration | External | External physical recovery reported; unverified here |
| ST-06 | P0 | RAW/JPEG integrity validation | External | External RC2 full-resolution RAW+JPEG reported |
| ST-07 | P0 | Prevent incompatible burst modes | Planned | Proposed; target implementation not verified |
| ST-08 | P0 | Film preview performance | Planned | Proposed; target implementation not verified |
| ST-09 | P1 | Low-light focus peaking tuning | Planned | Proposed; target implementation not verified |
| ST-10 | P0 | Firmware compatibility and regression tests | Research | Integrate stock hash/container/disassembly checks |

### 2.5 — On-camera film simulation

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| FL-01 | P1 | Built-in film simulations | External | Fixed Soft Chrome RC2 reported tested externally |
| FL-02 | P1 | Film simulations in P/A/S/M | Planned | Proposed; target implementation not verified |
| FL-03 | P1 | Load custom film looks from SD | Research | External 32-look SD data pack is not flashable firmware |
| FL-04 | P1 | Universal film recipe format | Planned | Map shared recipe semantics to validated native processing; 3D LUT execution remains separate research |
| FL-08 | P1 | Film simulation name in EXIF | Planned | Proposed; target implementation not verified |
| FL-09 | P1 | Active film name on screen | Planned | Proposed; target implementation not verified |
| FL-10 | P1 | Fn film selection panel | Planned | Proposed; target implementation not verified |
| FL-13 | P1 | Apply exported tone curves | External | Native chroma curve experiment; independent validation needed |
| FL-14 | P1 | Apply exported colour saturation and hue | Planned | Proposed; target implementation not verified |
| FL-15 | P1 | Apply exported colour matrix | Research | Evaluate native/3D LUT adapter |
| FL-16 | P1 | Apply exported white-balance tint | Planned | Proposed; target implementation not verified |
| FL-17 | P1 | Apply exported per-film sharpness and noise reduction | Planned | Proposed; target implementation not verified |
| FL-18 | P1 | Apply exported vignette parameters | Planned | Proposed; target implementation not verified |
| FL-19 | P2 | Remove ART slot-specific limitations | Research | Target feasibility unresolved |
| FL-20 | P2 | Reload film looks without restarting | Research | Target feasibility unresolved |
| FL-21 | P2 | More than six selectable film looks | Research | Target feasibility unresolved |

### 2.6 — Extended button and control customisation

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| CT-01 | P1 | Expand native Fn function assignment menu | Planned | Proposed; target implementation not verified |
| CT-02 | P1 | Additional assignable buttons | Planned | Proposed; target implementation not verified |
| CT-03 | P1 | Customisable quick-access panel | Planned | Proposed; target implementation not verified |
| CT-04 | P1 | Configurable single-press actions | Planned | Proposed; target implementation not verified |
| CT-05 | P1 | Configurable long-press actions | Research | Target feasibility unresolved |
| CT-06 | P2 | Configurable double-press actions | Research | Target feasibility unresolved |
| CT-07 | P2 | Button and dial combinations | Research | Target feasibility unresolved |
| CT-08 | P2 | Additional dial assignments | Research | Target feasibility unresolved |
| CT-09 | P2 | Save and restore control configurations | Planned | Proposed; target implementation not verified |
| CT-10 | P0 | Preserve original button assignments | Planned | Proposed; target implementation not verified |

### 2.6 — Shooting aids and live view

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| SA-01 | P1 | Focus peaking | Native | Reuse stock peaking; test integration |
| SA-02 | P1 | Selectable peaking colour | Planned | Proposed; target implementation not verified |
| SA-03 | P1 | Adjustable peaking sensitivity | Planned | Proposed; target implementation not verified |
| SA-04 | P1 | Focus contrast meter | Planned | Proposed; target implementation not verified |
| SA-05 | P1 | Battery percentage | Planned | Proposed; target implementation not verified |
| SA-06 | P1 | Exposure zebras | Planned | Proposed; target implementation not verified |
| SA-07 | P2 | Configurable zebra threshold | Planned | Proposed; target implementation not verified |
| SA-08 | P2 | Highlight and shadow warnings | Planned | Proposed; target implementation not verified |
| SA-09 | P2 | Focus distance indicator | Research | Target feasibility unresolved |
| SA-10 | P2 | Depth of field indicator | Research | Target feasibility unresolved |
| SA-11 | P1 | Picture-in-picture magnifier | Research | Target feasibility unresolved |
| SA-12 | P1 | Configurable live-view overlays | Planned | Proposed; target implementation not verified |
| SA-13 | P1 | Toggle individual overlays | Planned | Proposed; target implementation not verified |
| SA-14 | P1 | Clean live-view display | Planned | Proposed; target implementation not verified |
| SA-15 | P2 | Live-view screenshot to SD | Planned | Proposed; target implementation not verified |
| SA-16 | P2 | Enhanced electronic level gauge | Planned | Proposed; target implementation not verified |

### 2.7 — Creative aspect ratios

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| AR-01 | P1 | XPan 65:24 | Planned | Proposed; target implementation not verified |
| AR-02 | P1 | Cinematic 21:9 | Planned | Proposed; target implementation not verified |
| AR-03 | P1 | Medium-format 5:4 | Planned | Proposed; target implementation not verified |
| AR-04 | P2 | Panoramic 2:1 | Planned | Proposed; target implementation not verified |
| AR-05 | P2 | Vertical portrait 4:5 | Planned | Proposed; target implementation not verified |
| AR-06 | P3 | Custom aspect ratio definition | Research | Target feasibility unresolved |
| AR-07 | P1 | Native Image Aspect menu integration | Planned | Proposed; target implementation not verified |
| AR-08 | P1 | Masked live-view preview | Planned | Proposed; target implementation not verified |
| AR-09 | P1 | Correct JPEG cropping | Planned | Proposed; target implementation not verified |
| AR-10 | P1 | Correct playback framing | Planned | Proposed; target implementation not verified |
| AR-11 | P0 | Preserve full-frame RAW | Planned | Proposed; target implementation not verified |
| AR-12 | P1 | Aspect ratio and film combination | Planned | Proposed; target implementation not verified |
| AR-13 | P1 | Aspect ratio assigned to Fn | Planned | Proposed; target implementation not verified |

### 2.8 — Manual lenses

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| ML-01 | P1 | Manual lens profile management | Planned | Proposed; target implementation not verified |
| ML-02 | P1 | Manual lens name in EXIF | Planned | Proposed; target implementation not verified |
| ML-03 | P1 | Manual focal length in EXIF | Planned | Proposed; target implementation not verified |
| ML-04 | P1 | Manual aperture in EXIF | Planned | Proposed; target implementation not verified |
| ML-05 | P1 | Quick lens selection through Fn | Planned | Proposed; target implementation not verified |
| ML-06 | P2 | Manual focus distance entry | Planned | Proposed; target implementation not verified |
| ML-07 | P2 | Depth of field calculation | Planned | Proposed; target implementation not verified |
| ML-08 | P2 | Hyperfocal distance indicator | Planned | Proposed; target implementation not verified |
| ML-09 | P3 | Snap focus for compatible electronic lenses | Research | Target feasibility unresolved |

### 2.8 — Exposure

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| EX-01 | P1 | Minimum shutter speed for Auto ISO | Research | Target feasibility unresolved |
| EX-02 | P2 | Additional Auto ISO configuration | Research | Target feasibility unresolved |
| EX-03 | P2 | Spot metering at active AF point | Research | Target feasibility unresolved |
| EX-04 | P2 | ISO control through free dial in M | Research | Target feasibility unresolved |
| EX-05 | P2 | Exposure compensation in supported Auto ISO modes | Research | Target feasibility unresolved |
| EX-06 | P2 | Interval shooting | Native | Reuse stock interval shooting |
| EX-07 | P3 | Focus bracketing | Research | Target feasibility unresolved |

### 3.0 — Extensible firmware platform

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| PL-01 | P1 | SD-card executable plugin loader | Research | Target feasibility unresolved |
| PL-02 | P1 | Shared C plugin SDK | Planned | Proposed; target implementation not verified |
| PL-03 | P1 | Camera-specific firmware adapters | Planned | Proposed; target implementation not verified |
| PL-04 | P1 | Shared display and overlay API | Planned | Proposed; target implementation not verified |
| PL-05 | P1 | Shared button event API | Planned | Proposed; target implementation not verified |
| PL-06 | P1 | Shared SD-card access API | Planned | Proposed; target implementation not verified |
| PL-07 | P1 | Shared menu registration API | Planned | Proposed; target implementation not verified |
| PL-08 | P1 | Shared image pipeline API | Planned | Proposed; target implementation not verified |
| PL-09 | P1 | Shared EXIF API | Planned | Proposed; target implementation not verified |
| PL-10 | P1 | Plugin configuration persistence | Planned | Proposed; target implementation not verified |
| PL-11 | P0 | Plugin disable and safe boot | Planned | Proposed; target implementation not verified |
| PL-12 | P0 | Plugin compatibility validation | Planned | Proposed; target implementation not verified |
| PL-13 | P1 | Diagnostic logging to SD | Planned | Proposed; target implementation not verified |
| PL-14 | P1 | Firmware build configurator | Planned | Proposed; target implementation not verified |
| PL-15 | P2 | Emulator or partial target execution harness | Research | External instruction-model tests are not full camera emulation |

### 3.x — Advanced photography

| ID | Priority | Feature | Status | Body-specific evidence / note |
|---|---|---|---|---|
| AP-01 | P2 | Apply exported film grain parameters | Research | Target feasibility unresolved |
| AP-02 | P2 | Render exported grain size and intensity | Research | Target feasibility unresolved |
| AP-03 | P2 | Apply exported halation parameters | Research | Target feasibility unresolved |
| AP-04 | P2 | Apply exported Colour Chrome-style effect | Research | Target feasibility unresolved |
| AP-05 | P2 | Apply exported per-channel tone curves | Research | Target feasibility unresolved |
| AP-06 | P2 | Apply exported extended colour-wheel parameters | Research | Target feasibility unresolved |
| AP-07 | P3 | On-camera 3D LUT processing feasibility | External | 17³ RGB LUT host/model tests; physical runtime unfinished |
| AP-08 | P2 | In-camera RAW redevelopment with film looks | Research | Target feasibility unresolved |
| AP-09 | P3 | Multiple JPEG looks from one RAW capture | Research | Target feasibility unresolved |
| AP-10 | P2 | Film simulation bracketing | Research | Target feasibility unresolved |
| AP-11 | P3 | Electronic shutter feasibility | Research | Target feasibility unresolved |
| AP-12 | P3 | Pre-capture feasibility | Research | Target feasibility unresolved |
| AP-13 | P3 | Burst shooting with film simulations | Research | Target feasibility unresolved |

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
