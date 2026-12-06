# TruePic VII — PEN Lite architecture roadmap

Snapshot: 2026-12-06. Proposed research and delivery order; no hardware validation performed for this expansion. Same processor generation does not establish ABI, addresses, memory layout or image compatibility.

## Models and E-P alignment

- [E-PL7](../../bodies/e-pl7/ROADMAP.md) — stock 1.4; Follow E-PL8 adapter or use as lead if test body available.
- [E-PL8](../../bodies/e-pl8/ROADMAP.md) — stock 1.1; Lead VII track if a test body is available; E-PL7 sibling comparison.

E-P roadmap links: [E-P5](../../bodies/e-p5/ROADMAP.md) · [E-P3](../../bodies/e-p3/ROADMAP.md).

References: [fenykl](https://github.com/atx/fenykl) · [fovea](https://github.com/leanderkuehnel0/fovea) · [om10mi-mods](https://github.com/Meghnus/om10mi-mods) · [OM-C](https://github.com/azqeurio/om-c-firmware) · [TruePic generations](https://xulfr.github.io/om-firmware-atlas/truepic-generations/) · [OM firmware versions](https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/firm/e1/).

## Architecture-specific strategy

No E-P model in the current four-roadmap scope uses VII. E-P5 and E-P3 are functional parity references, not binary ports. Start with E-M10 family code comparison, per-body container, ABI and hooks. Retain native peaking, level, interval and EFCS; investigate full silent stills separately without promising sensor support.

Suggested order: E-PL8 ↔ E-PL7. Test body availability can reorder the tracks.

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
