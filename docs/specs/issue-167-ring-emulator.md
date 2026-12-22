# E-P1 lens-ring replay · host only

The [E068 runner](../../emulator/check_e068.mjs) exercises the control code
from the **verified candidate**, using the same scripts as the lens-ring
bench. The two interpreters share their model of the camera and lens.
Agreement is useful for detecting regressions and interpreter differences;
it cannot establish how the real lens, shutter or display will respond.

## Reproduce

Use the [pinned E068 lab and core](../../emulator/ep1-nostalgia-om.md)
and the [MN10300 toolchain](issue-84-c-build-layer.md) including `mn10300-elf-run`.
Run from the checkout containing this runner. The script generator, linker
inputs, toolchain, stock, candidate and build spec come from `--root`.
Use a trusted source tree. The 2.6 reference may be supplied separately.

```sh
node --test --test-concurrency=1 emulator/ep1/*.test.mjs
python3 -I emulator/ep1/test_ring_fixture.py
python3 -I tools/make.py builds/e-p1-v27-ringprobe5b.json

# Existing active probes on board/117 at 9e43d11ed2ff3be2cf22d88950f9f4c6d36a84cf
for probe in 22 23; do
  nice -n 15 node emulator/check_e068.mjs --root ../firmware-ring6 \
    --base build/e-p1-v26/OLY_E_068_1402_0000_0000.BIN \
    --build "e-p1-v27-ringprobe$probe" --menu-only || exit 1
done
```

`--menu-only` skips candidate EXIF and virtual card tests, **not** ring
tests. Where runner and probe sources are together, `tools/make.py`
runs these checks before writing `card/DCOLYMP/E0689999.BIN`. The older
`board/117` checkout alone does not contain that gate. The standalone
commands above check existing files without staging them. No new firmware
or camera result is part of this host change.

## What runs

1. The runner reproduces the image from stock and the build spec and checks
   the complete image digest against the pin or the builder's `--expect`.
   Nostalgia-OM independently applies the 2.6-relative edits and verifies
   all five decoded blocks.
2. For each case, [ring_fixture.py](../../emulator/ep1/ring_fixture.py)
   generates `script.h` and supplies that image's block 0 for the stock
   fragments in `fake7.S`. The existing `test/run.sh` links the bench and
   runs GNU's simulator in a private temporary directory. Only a passing
   reference produces a fixture. No pre-existing decoded file is reused.
3. [ring.mjs](../../emulator/ep1/ring.mjs) compares `.lvhook`, `.text`,
   `.data`, `.ring`, `.ringdata` and the relevant poll or capability,
   timer and receive hooks with the image. It restores the expected
   production call targets in the comparison copy, including the display
   prefix, then loads the candidate bytes unchanged. Short jumps at the
   modeled service addresses forward to bench doubles. The harness calls
   the candidate live-view hook rather than skipping directly to `s0_lv`.
4. Each case starts with fresh CPU and RAM state. The pinned interpreter
   must reach the return breakpoint with status zero within 400 million
   instructions. Hook entries must match live-view passes. The runner
   checks script length, applicable service calls and observed states.
   `ring-<case>.json` in the local report directory records the digest,
   operations, instructions, call counts and distinct states. The guest
   script checks ordering and expected memory values.

## Supported inputs

Profiles are selected by exact build name. A different build needs a
reviewed profile before its menu result can be used as ring evidence.
All three include the stock serializer, known strict startup stop and
assisted Fn selection. Operation counts include setup and assertions.

| Spec under `builds/` | SHA-256 | Ring cases |
|---|---|---|
| `e-p1-v27-ringprobe5b.json` | `a9ca13343033a61ad09d6d357a74c461419cf8c24d6d955e83a0d3b2fac2421b` | Passive poll 877; no aperture movement expected |
| `e-p1-v27-ringprobe22.json` | `664d83a2559674189ec5e449157440b7cf82e22d82cec6ff3fe36824b7def769` | Live 14,108; restart 13,494; faults 17,741; timing 8,514 |
| `e-p1-v27-ringprobe23.json` | `36dc6bd5ef9cfc25af3224de928697961ddccbac57dcc8c028157f0b654d826e` | Capture 11,725; live 14,284; restart 13,646; faults 18,025; timing 8,518 |

On 2026-12-22 the three inputs passed 4/4, 7/7 and 8/8 respectively.
Probe 23 ran 66,198 scripted operations with 6,828 hook entries and
6,828 matching live-view passes. Its capture script reached the next
and previous aperture services once each. Rebuilding 5b here and 23
in a temporary checkout combining the gate and the `board/117` inputs
produced the pinned card digests. Probe 22 used the standalone runner.

Live and timing cover turns in both directions and quiet periods. Restart
includes AF interruptions and sleep: wake alone must not re-arm the ring.
Faults exercise rejected transfers and uncertain cleanup. Probe 23 adds
post-shot recovery, a second press during re-arming, stale pending motion,
changed lens identity and the 15/16 stable-focus boundary.

The scripts supply scanner bits, lens traffic, scheduling and aperture
services. They do not boot an entire camera, drive optics, write photos or
measure real-time latency. For the physical test follow
`docs/releases/e-p1-v2.7-ringprobe23-test.md` on `board/117`: two shots
without leaving A, normal S-AF, no movement at rest and both directions
after recovery. Sleep still requires the manual P → A gesture.
