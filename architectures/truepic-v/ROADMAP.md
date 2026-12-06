# TruePic V — PEN Lite architecture roadmap

Snapshot: 2026-12-06. Proposed research and delivery order; no hardware validation performed for this expansion. Same processor generation does not establish ABI, addresses, memory layout or image compatibility.

## Models and E-P alignment

- [E-PL1](../../bodies/e-pl1/ROADMAP.md) — stock 1.3; Second TruePic V target after E-PL2; use E-P1 code as reference.
- [E-PL1S](../../bodies/e-pl1s/ROADMAP.md) — stock 1.2; Follow E-PL1; do not cross-flash.
- [E-PL2](../../bodies/e-pl2/ROADMAP.md) — stock 1.4; Recommended lead E-PL TruePic V port after E-P2 parity.

E-P roadmap links: [E-P1](../../bodies/e-p1/ROADMAP.md) · [E-P2](../../bodies/e-p2/ROADMAP.md).

References: [E-P1 focus peaking research](../../research_notes/E-P1%20focus%20peaking/README.md) · [TruePic generations](https://xulfr.github.io/om-firmware-atlas/truepic-generations/) · [OM firmware versions](https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/firm/e1/).

## Architecture-specific strategy

Start with stock hashes, container round-trip and model-specific updater evidence. Match E-P1/E-P2 IBIS, CPU overlay, file loader, ART parameter and menu routines. E-PL bodies have different buttons, screens and art filters: use per-body capability maps. No full TruePic V emulator proven; static checks plus physical canaries mandatory.

Suggested order: E-PL2 → E-PL1 → E-PL1s. Test body availability can reorder the tracks.

## Shared delivery waves

| Wave | Feature groups / IDs | Exit gate |
|---|---|---|
| A | ST-01–10, PL-03/14/15 | Establish each exact firmware baseline; optional IBIS, recovery, regression and harmless canary |
| B | FL-01–04, FL-08–10, FL-13–21 | Compatible SD look application, shared PENluts contract, native capture and safe fallback |
| C | CT-01–10, SA-01–16 | Native Fn and control extensions, peaking only where missing, overlays and aids |
| D | AR-01–13, ML-01–09, EX-01–07 | Native crops and full-frame RAW, manual lens and exposure parity; reuse existing interval and bracketing |
| E | PL-01–15, AP-01–13 | Safe SDK/loader investigation early; advanced effects and capture only after evidence gates |

All 109 IDs are mapped in each body file, with per-body status. Not all features are achievable or worth implementing. Reuse stock features; report hardware limits and external evidence separately. See [compatibility matrix](../../docs/PEN-L-COMPATIBILITY.md).

Every target needs exact stock model/version/hash, container round-trip and expected-byte checks, disassembly and memory/ABI proof, harmless canary, scoped execution tests where possible, physical single-feature and combined regression, valid RAW/JPEG and a tested stock restoration path. Flash only the exact body's file; no cross-flashing or proprietary firmware distribution. All firmware work is proposed until verified. Preserve working IBIS by default; bypass is optional for broken units. No movie features. PENluts owns editing, library, conversion, calibration and export; FL-04 is a shared versioned contract and firmware owns runtime rendering, validation and selection.
