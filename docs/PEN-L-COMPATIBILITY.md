# PEN Lite compatibility and roadmap index

Snapshot: 2026-12-06. Includes E-PL1s; no E-PL4 was released. Architecture here means TruePic generation, not a proven shared ABI or firmware image. Stock versions are reference baselines, not verified downloads.

| Camera | Architecture | Stock firmware | Peaking | Level | Interval | Full silent stills | Wireless |
|---|---|---|---|---|---|---|---|
| [E-PL1](../bodies/e-pl1/ROADMAP.md) | [TruePic V](../architectures/truepic-v/ROADMAP.md) | 1.3 | Gap | Gap | Gap | Research | No built-in Wi-Fi |
| [E-PL1S](../bodies/e-pl1s/ROADMAP.md) | [TruePic V](../architectures/truepic-v/ROADMAP.md) | 1.2 | Gap | Audit | Gap | Research | No built-in Wi-Fi |
| [E-PL2](../bodies/e-pl2/ROADMAP.md) | [TruePic V](../architectures/truepic-v/ROADMAP.md) | 1.4 | Gap | Audit | Gap | Research | No built-in Wi-Fi |
| [E-PL3](../bodies/e-pl3/ROADMAP.md) | [TruePic VI](../architectures/truepic-vi/ROADMAP.md) | 1.6 | External | Gap | Audit | Research | No built-in Wi-Fi |
| [E-PL5](../bodies/e-pl5/ROADMAP.md) | [TruePic VI](../architectures/truepic-vi/ROADMAP.md) | 1.6 | Gap | Gap | Gap | Research | No built-in Wi-Fi; FlashAir support is separate |
| [E-PL6](../bodies/e-pl6/ROADMAP.md) | [TruePic VI](../architectures/truepic-vi/ROADMAP.md) | 1.4 | Gap | Native | Native | Research | No built-in Wi-Fi |
| [E-PL7](../bodies/e-pl7/ROADMAP.md) | [TruePic VII](../architectures/truepic-vii/ROADMAP.md) | 1.4 | Native | Native | Native | Research | Wi-Fi |
| [E-PL8](../bodies/e-pl8/ROADMAP.md) | [TruePic VII](../architectures/truepic-vii/ROADMAP.md) | 1.1 | Native | Native | Native | Research | Wi-Fi |
| [E-PL9](../bodies/e-pl9/ROADMAP.md) | [TruePic VIII](../architectures/truepic-viii/ROADMAP.md) | 1.1 | Native | Native | Native | Restricted | Wi-Fi + Bluetooth |
| [E-PL10](../bodies/e-pl10/ROADMAP.md) | [TruePic VIII](../architectures/truepic-viii/ROADMAP.md) | 1.0 (reported; confirm official image and hash) | Native | Native | Native | Native | Wi-Fi + Bluetooth |

Native = stock core capability (enhancement may remain); Restricted = stock feature limited to modes; External = external project claim, not validated in this repo; Gap = reviewed stock capability absent; Audit = exact stock behaviour unconfirmed; Port candidate = functional target only, not a proven patch; Research/Planned = unresolved/proposed. Native does not mean every requested refinement is present.

The full 109 E-P feature IDs and priorities are inherited in every individual E-PL roadmap; native/restricted/external entries are not automatically port tasks. Architecture roadmaps define shared investigation order. See [E-P1](../bodies/e-p1/ROADMAP.md), [E-P2](../bodies/e-p2/ROADMAP.md), [E-P3](../bodies/e-p3/ROADMAP.md), [E-P5](../bodies/e-p5/ROADMAP.md). E-P7 is an external VIII reference, not a current E-P roadmap.

Sources: [OM firmware listing](https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/firm/e1/), [Japan firmware listing](https://support.jp.omsystem.com/jp/support/cs/dslr/fw/index.html), [TruePic reference](https://xulfr.github.io/om-firmware-atlas/truepic-generations/), [OM E-PL6 comparison](https://support.jp.omsystem.com/en/support/imsg/digicamera/qa/products/epl6/), [E-PL7 comparison](https://support.jp.omsystem.com/en/support/imsg/digicamera/qa/products/epl7/), [E-PL9 comparison](https://support.jp.omsystem.com/en/support/imsg/digicamera/qa/products/epl9/), [E-PL10 comparison](https://support.jp.omsystem.com/en/support/imsg/digicamera/qa/products/epl10/), [E-PL9 interval documentation](https://www.manualshelf.com/manual/olympus/e-pl9/operation-manual-english/page-112.html). Individual bodies include further sources and uncertainty.

Every target needs exact stock model/version/hash, container round-trip and expected-byte checks, disassembly and memory/ABI proof, harmless canary, scoped execution tests where possible, physical single-feature and combined regression, valid RAW/JPEG and a tested stock restoration path. Flash only the exact body's file; no cross-flashing or proprietary firmware distribution. All firmware work is proposed until verified. Preserve working IBIS by default; bypass is optional for broken units. No movie features. PENluts owns editing, library, conversion, calibration and export; FL-04 is a shared versioned contract and firmware owns runtime rendering, validation and selection.
