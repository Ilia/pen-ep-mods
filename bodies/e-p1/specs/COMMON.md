# E-P1 feature specifications — common contract

Target: E068 stock 1.4, TruePic V. Source of scope: [E-P1 roadmap](../ROADMAP.md), 109 current feature IDs. Baseline: camera-tested pinned 2.3; 2.4 RC1 candidate. All new requirements in these files are proposed; no hardware testing has been performed by writing these specifications.

## Engineering workflow and release gates

1. Confirm exact stock image source and hash, model ID, container layout and expected bytes. Never use another body's firmware. Keep stock file and pinned tested builds untouched.
2. Read [body notes](../NOTES.md), relevant research and existing build specs. Establish target addresses, ABI, instructions, data sizes, ownership and lifecycle with evidence. If a prerequisite is unresolved, investigate first; document no-go rather than invent addresses or hardware support.
3. Implement isolated patch or host-only tooling, with its own candidate JSON when firmware changes. Validate model/hash, expected-byte assertions, diff allowlist, overlap, disassembly, container checksums and reproducibility. Host tests cover arithmetic, file parsing and state transitions; a semantic host model is not full emulation.
4. Before any physical test, obtain owner approval, ensure exact body, charged battery, documented recovery path and known-good stock artifact. Do not assert a brick-proof procedure. Test single feature before combinations. Record what was not tested. Restore stock physically and confirm capture before declaring release-ready; an untested restoration remains a release blocker.
5. Verify normal startup/power cycle, menu navigation, native button actions, P/A/S/M and applicable ART/SCN, AF/MF, INFO and playback. Verify default and enabled variants, camera with working IBIS and failed-IBIS bypass separately as applicable. Keep native warnings, shutter, card writes and safety behaviour intact.
6. For capture/image changes, use RAW+JPEG and independent full-file decoding; record RAW dimensions/CFA, JPEG dimensions, EXIF, thumbnails and exact byte size, not only thumbnail success. Test repeated single capture, allowed stock burst, invalid/absent card files, slow buffered vignette and relevant combinations. Earlier RC2 truncated later RAWs to 1,449,472 bytes; keep 2.3 film burst guard unless AP-13 independently proves it safe. Do not intentionally reproduce unsafe bursts before a reviewed evidence gate.
7. Record before/after preview cadence, shot-to-ready latency and battery/performance where affected. Establish numerical thresholds from measured baseline and owner agreement; do not invent achieved performance.
8. Update body notes and roadmap evidence status with results, candidate hashes, actual supported limitations and test conditions. Pin only verified releases. Do not distribute proprietary firmware binaries.

## Shared product boundary

PENluts owns film recipe authoring, library, imports, external compilation, calibration, sharing and SD package preparation. Firmware reads, validates, selects and renders installed looks and records metadata. FL-04 defines joint versioned semantics, capability information and golden files; E-P1 continues to accept LUT1, not necessarily a universal camera binary. No in-camera LUT editor, library or recipe management. No aperture-ring feature was requested; manual lens aperture is optional metadata only.

## Specification interpretation

Each file has stable feature ID, existing roadmap priority/status, target-specific requirements, dependencies, investigation approach, acceptance scenarios and definition of done. Dependencies name prerequisite capabilities, not a mandated linear release order; already implemented prerequisites may be reused after validation. Shared gates are applied where relevant; host-only/documentation tasks do not require a camera flash. All proposed thresholds, layouts and research paths need validation before implementation. A research no-go is an acceptable documented outcome, not a completed feature implementation. Additional external-project ideas outside the 109 agreed entries are not included.

## Key repository references

- [Pinned 2.3](../../../builds/e-p1-v23.json), [2.4 RC1](../../../builds/e-p1-v24-rc1.json), [build tools](../../../tools/make.py), [tests](../../../tools/test_tools.py).
- [LUT1 format](../../../docs/look-files.md), [TODO](../../../TODO.md), [TruePic V architecture](../../../architectures/truepic-v/ROADMAP.md).
