# TruePic VI — PEN Lite architecture roadmap

Snapshot: 2026-12-06. Proposed research and delivery order; no hardware validation performed for this expansion. Same processor generation does not establish ABI, addresses, memory layout or image compatibility.

## Models and E-P alignment

- [E-PL3](../../bodies/e-pl3/ROADMAP.md) — stock 1.6; Lead E-PL TruePic VI reference; evaluate fovea adapter alongside E-P3.
- [E-PL5](../../bodies/e-pl5/ROADMAP.md) — stock 1.6; Second VI track; compare E-PM2 and E-PL3 before selecting hooks.
- [E-PL6](../../bodies/e-pl6/ROADMAP.md) — stock 1.4; Follow E-PL5; use native level and interval features rather than porting replacements.

E-P roadmap links: [E-P3](../../bodies/e-p3/ROADMAP.md) · [E-P5](../../bodies/e-p5/ROADMAP.md).

References: [fovea](https://github.com/leanderkuehnel0/fovea) · [EPM2Mod](https://github.com/cfu288/EPM2Mod) · [E-P5 research](https://github.com/thrains0220-byte/ep5-fw-reverse) · [E-PL3 research](https://github.com/sympho-ru/olympus-e-pl3-research) · [TruePic generations](https://xulfr.github.io/om-firmware-atlas/truepic-generations/) · [OM firmware versions](https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/firm/e1/).

## Architecture-specific strategy

Separate E-PL3's 12 MP E-P3 sibling from E-PL5/6's 16 MP E-PM2-era pipeline. Evaluate fovea loader/SDK and EPM2Mod film and shooting aids. Verify E-PL6 native level and interval paths; do not assume E-PL5 has matching sensor or code. E-P3 boot lab is not proof for any E-PL.

Suggested order: E-PL3 → E-PL5 → E-PL6. Test body availability can reorder the tracks.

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
