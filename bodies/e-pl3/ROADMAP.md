# Olympus PEN E-PL3 roadmap

Snapshot: 2026-12-06. 2011 · TruePic VI · stock firmware reference 1.6. No E-PL3 mod or physical test is established by this PR. Exact model ID/hash and availability must be verified before building.

[Architecture roadmap](../../architectures/truepic-vi/ROADMAP.md) · [Primary E-P functional reference: E-P3](../e-p3/ROADMAP.md) · [E-P5](../e-p5/ROADMAP.md) · [All PEN Lite bodies](../../docs/PEN-L-COMPATIBILITY.md)

## Native capability review

| Feature | Stock / evidence status |
|---|---|
| Focus peaking | Not native; external implementation reported |
| Level gauge | Gap |
| Interval shooting | Audit |
| Fully electronic silent stills | Research |
| Connectivity | No built-in Wi-Fi |
| Film simulations | Stock art filters/picture modes are not proof of custom PENluts file support |
| Custom crops / external film loading / Fn extensions | Target-specific audit and research required |

12.3 MP, tilting screen without touch. E086 stock 1.6 is already a reference in pen-ep-mods. Fovea reports an E-PL3 plugin implementation; verify hardware evidence independently. Level gauge absent in OM comparison. Check tilt sensor.

Sources: [model comparison or specifications](https://support.jp.omsystem.com/en/support/imsg/digicamera/qa/products/epl3/) · [OM firmware list](https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/firm/e1/) · [Japan list](https://support.jp.omsystem.com/jp/support/cs/dslr/fw/index.html) · [architecture reference](https://xulfr.github.io/om-firmware-atlas/truepic-generations/) · [fovea](https://github.com/leanderkuehnel0/fovea) · [EPM2Mod](https://github.com/cfu288/EPM2Mod) · [E-P5 research](https://github.com/thrains0220-byte/ep5-fw-reverse) · [E-PL3 research](https://github.com/sympho-ru/olympus-e-pl3-research).

## Delivery sequence

1. Lead E-PL TruePic VI reference; evaluate fovea adapter alongside E-P3. Establish exact stock image, hash, model ID, file container and updater; no flash until safe evidence and recovery plan exist.
2. Match the relevant E-P and architecture-specific reference routines; validate harmless build, optional IBIS bypass and native feature preservation.
3. Prioritise FL-04 shared recipe contract, SD load and rendering, active film name/EXIF and Fn selection; no on-camera recipe management.
4. Extend native Fn assignments and overlays; prioritise missing shooting aids and creative aspect ratios. Reuse native peaking/level/interval where present.
5. Add manual lens metadata and exposure improvements; investigate loader/SDK and advanced effects subject to hardware evidence.

## Complete feature parity mapping (109 shared IDs)

Native = stock core capability (enhancement may remain); Restricted = stock feature limited to modes; External = external project claim, not validated in this repo; Gap = reviewed stock capability absent; Audit = exact stock behaviour unconfirmed; Port candidate = functional target only, not a proven patch; Research/Planned = unresolved/proposed. Native does not mean every requested refinement is present.

| ID | Priority | Feature | Status | Target note |
|---|---|---|---|---|
| ST-01 | P0 | Broken IBIS bypass | Research | Establish independent model identity and validation before any new build |
| ST-02 | P0 | Optional IBIS bypass; retain working stabilisation | Planned | Shared release gate or requirement; not yet validated |
| ST-03 | P0 | Grey out unavailable IBIS controls | Planned | Shared release gate or requirement; not yet validated |
| ST-04 | P0 | Correct Picture Mode visibility in Live Control | Planned | Shared release gate or requirement; not yet validated |
| ST-05 | P0 | Stock firmware restoration | Research | Establish independent model identity and validation before any new build |
| ST-06 | P0 | RAW/JPEG integrity validation | Planned | Shared release gate or requirement; not yet validated |
| ST-07 | P0 | Prevent incompatible burst modes | Planned | Shared release gate or requirement; not yet validated |
| ST-08 | P0 | Film preview performance | Planned | Shared release gate or requirement; not yet validated |
| ST-09 | P1 | Low-light focus peaking tuning | Planned | Shared release gate or requirement; not yet validated |
| ST-10 | P0 | Firmware compatibility and regression tests | Research | Establish independent model identity and validation before any new build |
| FL-01 | P1 | Built-in film simulations | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| FL-02 | P1 | Film simulations in P/A/S/M | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| FL-03 | P1 | Load custom film looks from SD | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| FL-04 | P1 | Universal film recipe format | Planned | Joint PENluts semantic contract; per-body compiler/file format |
| FL-08 | P1 | Film simulation name in EXIF | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| FL-09 | P1 | Active film name on screen | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| FL-10 | P1 | Fn film selection panel | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| FL-13 | P1 | Apply exported tone curves | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| FL-14 | P1 | Apply exported colour saturation and hue | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| FL-15 | P1 | Apply exported colour matrix | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| FL-16 | P1 | Apply exported white-balance tint | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| FL-17 | P1 | Apply exported per-film sharpness and noise reduction | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| FL-18 | P1 | Apply exported vignette parameters | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| FL-19 | P2 | Remove ART slot-specific limitations | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| FL-20 | P2 | Reload film looks without restarting | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| FL-21 | P2 | More than six selectable film looks | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| CT-01 | P1 | Expand native Fn function assignment menu | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| CT-02 | P1 | Additional assignable buttons | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| CT-03 | P1 | Customisable quick-access panel | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| CT-04 | P1 | Configurable single-press actions | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| CT-05 | P1 | Configurable long-press actions | Research | Target feasibility not established |
| CT-06 | P2 | Configurable double-press actions | Research | Target feasibility not established |
| CT-07 | P2 | Button and dial combinations | Research | Target feasibility not established |
| CT-08 | P2 | Additional dial assignments | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| CT-09 | P2 | Save and restore control configurations | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| CT-10 | P0 | Preserve original button assignments | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| SA-01 | P1 | Focus peaking | External | Fovea implementation reported; independent proof pending |
| SA-02 | P1 | Selectable peaking colour | Audit | Check exact stock feature/menu; expand only missing capabilities |
| SA-03 | P1 | Adjustable peaking sensitivity | Audit | Check exact stock feature/menu; expand only missing capabilities |
| SA-04 | P1 | Focus contrast meter | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| SA-05 | P1 | Battery percentage | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| SA-06 | P1 | Exposure zebras | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| SA-07 | P2 | Configurable zebra threshold | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| SA-08 | P2 | Highlight and shadow warnings | Audit | Check exact stock feature/menu; expand only missing capabilities |
| SA-09 | P2 | Focus distance indicator | Research | Target feasibility not established |
| SA-10 | P2 | Depth of field indicator | Research | Target feasibility not established |
| SA-11 | P1 | Picture-in-picture magnifier | Research | Target feasibility not established |
| SA-12 | P1 | Configurable live-view overlays | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| SA-13 | P1 | Toggle individual overlays | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| SA-14 | P1 | Clean live-view display | Audit | Check exact stock feature/menu; expand only missing capabilities |
| SA-15 | P2 | Live-view screenshot to SD | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| SA-16 | P2 | Enhanced electronic level gauge | Gap | Check sensor and code; no assumption of a usable tilt sensor |
| AR-01 | P1 | XPan 65:24 | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| AR-02 | P1 | Cinematic 21:9 | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| AR-03 | P1 | Medium-format 5:4 | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| AR-04 | P2 | Panoramic 2:1 | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| AR-05 | P2 | Vertical portrait 4:5 | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| AR-06 | P3 | Custom aspect ratio definition | Research | Target feasibility not established |
| AR-07 | P1 | Native Image Aspect menu integration | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| AR-08 | P1 | Masked live-view preview | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| AR-09 | P1 | Correct JPEG cropping | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| AR-10 | P1 | Correct playback framing | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| AR-11 | P0 | Preserve full-frame RAW | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| AR-12 | P1 | Aspect ratio and film combination | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| AR-13 | P1 | Aspect ratio assigned to Fn | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| ML-01 | P1 | Manual lens profile management | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| ML-02 | P1 | Manual lens name in EXIF | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| ML-03 | P1 | Manual focal length in EXIF | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| ML-04 | P1 | Manual aperture in EXIF | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| ML-05 | P1 | Quick lens selection through Fn | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| ML-06 | P2 | Manual focus distance entry | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| ML-07 | P2 | Depth of field calculation | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| ML-08 | P2 | Hyperfocal distance indicator | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| ML-09 | P3 | Snap focus for compatible electronic lenses | Research | Target feasibility not established |
| EX-01 | P1 | Minimum shutter speed for Auto ISO | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| EX-02 | P2 | Additional Auto ISO configuration | Audit | Check exact stock feature/menu; expand only missing capabilities |
| EX-03 | P2 | Spot metering at active AF point | Audit | Check exact stock feature/menu; expand only missing capabilities |
| EX-04 | P2 | ISO control through free dial in M | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| EX-05 | P2 | Exposure compensation in supported Auto ISO modes | Audit | Check exact stock feature/menu; expand only missing capabilities |
| EX-06 | P2 | Interval shooting | Audit | Search stock timer/capture paths before implementing |
| EX-07 | P3 | Focus bracketing | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| PL-01 | P1 | SD-card executable plugin loader | External | Fovea loader/SDK reported; verify independently |
| PL-02 | P1 | Shared C plugin SDK | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| PL-03 | P1 | Camera-specific firmware adapters | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| PL-04 | P1 | Shared display and overlay API | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| PL-05 | P1 | Shared button event API | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| PL-06 | P1 | Shared SD-card access API | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| PL-07 | P1 | Shared menu registration API | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| PL-08 | P1 | Shared image pipeline API | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| PL-09 | P1 | Shared EXIF API | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| PL-10 | P1 | Plugin configuration persistence | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| PL-11 | P0 | Plugin disable and safe boot | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| PL-12 | P0 | Plugin compatibility validation | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| PL-13 | P1 | Diagnostic logging to SD | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| PL-14 | P1 | Firmware build configurator | Port candidate | Shared E-P requirement; target implementation and stock gaps unverified |
| PL-15 | P2 | Emulator or partial target execution harness | Research | Target feasibility not established |
| AP-01 | P2 | Apply exported film grain parameters | Research | Target feasibility not established |
| AP-02 | P2 | Render exported grain size and intensity | Research | Target feasibility not established |
| AP-03 | P2 | Apply exported halation parameters | Research | Target feasibility not established |
| AP-04 | P2 | Apply exported Colour Chrome-style effect | Research | Target feasibility not established |
| AP-05 | P2 | Apply exported per-channel tone curves | Research | Target feasibility not established |
| AP-06 | P2 | Apply exported extended colour-wheel parameters | Research | Target feasibility not established |
| AP-07 | P3 | On-camera 3D LUT processing feasibility | Research | Target feasibility not established |
| AP-08 | P2 | In-camera RAW redevelopment with film looks | Audit | Check exact stock feature/menu; expand only missing capabilities |
| AP-09 | P3 | Multiple JPEG looks from one RAW capture | Research | Target feasibility not established |
| AP-10 | P2 | Film simulation bracketing | Audit | Check exact stock feature/menu; expand only missing capabilities |
| AP-11 | P3 | Electronic shutter feasibility | Research | No full silent still capability established; EFCS is not silent; verify sensor support |
| AP-12 | P3 | Pre-capture feasibility | Research | Target feasibility not established |
| AP-13 | P3 | Burst shooting with film simulations | Research | Target feasibility not established |

## Acceptance and project boundary

Every target needs exact stock model/version/hash, container round-trip and expected-byte checks, disassembly and memory/ABI proof, harmless canary, scoped execution tests where possible, physical single-feature and combined regression, valid RAW/JPEG and a tested stock restoration path. Flash only the exact body's file; no cross-flashing or proprietary firmware distribution. All firmware work is proposed until verified. Preserve working IBIS by default; bypass is optional for broken units. No movie features. PENluts owns editing, library, conversion, calibration and export; FL-04 is a shared versioned contract and firmware owns runtime rendering, validation and selection.

Maintain feature IDs and priorities in sync with the E-P roadmaps; statuses and evidence are body-specific. Document confirmed native capabilities or hardware constraints rather than forcing a port. Additional externally researched features beyond the current shared backlog remain proposals, not silently added commitments.
