# E-P1 strict application startup in the host model

Issue: strict-start investigation, E-P1 2.7. **Host-only change: no
firmware image or camera-firmware patch is produced.**

## Finding

The stop at `0x6f207817` is a real guest `div d1,d0` with dividend and
divisor both zero. At the stop, the four halfwords in record 22 at
`0x601F7118 + 8*22` are zero. The caller is `0x6f207514`. The MN10300
manual defines overflow for zero division but leaves quotient, remainder
and some flags undefined. The pinned core conservatively raises Fault 6.

This is not evidence of a missing peripheral or an uninitialized table
that must be patched. The firmware's own builder at `0x6f20809c` is later
than the divide. An attached-power trace reached the divide at
instruction 4,714,996 and did not call the builder by instruction
12,219,650. The detached-power runs call it normally at about 7.2 million,
after the divide, with sample `[177,195,128,128]`. Upstream experiments
with assumed quotients -1, 0 and 128 reach the same display.

`resumeDiv` already implements a narrow deterministic experiment for this
exact instruction and state. It sets V, makes quotient and remainder zero,
clears the fault and executes the successor. It does not write guest RAM,
change a setting or press a key. The result remains an explicitly
reported assumption, not a hardware reading.

## Observed detached-power result

With that deterministic result, USB detached, battery ADC 900 and no early
calibration or Fn assignment, both stock 1.4 and 2.6 execute:

- the divide and GUI queue;
- the firmware's ordinary calibration return;
- camera-startup wait and resume;
- ramp, command, sequencer, frame, exposure and image callbacks;
- OSD submission with a bitmap and live GUI polling.

Stock reaches live polling at 27,379,993 instructions; 2.6 at 27,912,275.
Both continue to the explicit 38,000,000-instruction budget. Their final
PCs and display/glyph counts are not required to match. There is no real
sensor input, physical LCD or camera validation in this result.

The regression also omits the optional language fixture. The firmware's
own default-language path runs. Other scenarios, including assisted Fn,
keep their existing fixtures.

## Implementation

`startup-fixture.mjs` patches only the pinned lab's `start` scenario in a
child worker: `divResult:0` and `limit:38_000_000`. It refuses drift in
that scenario or the existing DIV experiment. `startup-run.mjs` scopes the
loader to that child and restores the parent's environment. The pinned
lab and core checkouts stay clean.

`check_e068.mjs` runs stock and the candidate independently. `cases.json`
checks the common reason, division record, normal calibration sample,
display state and startup tokens. `checkStrictStart` requires every
meaningful milestone and live polling but permits stock's extra SCPU
checkpoint. It does not require a common final PC or glyph count.

## Verification contract

- Unit-test the exact source transformation, unrelated-module routing,
  real scenario table and environment restoration.
- Run stock and candidate from reset to the 38-million budget, serially
  and niced. No fallback to the old early-DIV expectation.
- Keep the existing candidate-bound proof and all other gates.
- Mutate the scenario patch, milestone assertions and runner wiring;
  classify every survivor and report CRAP. No firmware mutation applies.
- Preserve the report's `division.assumedQuotient` and
  `assumedRemainder`, and all hardware stand-ins. A host pass is not a
  camera pass.

## Builds: reproduce and rebuild

There is **no firmware build spec** for this issue. Run the host checks
from the repository root with the pinned lab/core and verified images:

```sh
node --test --test-concurrency=1 emulator/ep1/startup-fixture.test.mjs
nice -n 15 node emulator/check_e068.mjs --menu-only
python3 -I tools/make.py builds/e-p1-v26.json
```

The first two commands perform no staging. The last checks the ordinary
release build, including strict startup, before staging its card file.

## Result: 23 December 2026

- 18/18 Node unit tests, including the four new strict-start tests.
- 27/27 targeted mutations caught: 19 fixture/assertion and 8 runner.
- Maximum JavaScript CRAP 12; no function over 30.
- 3/3 menu-only integration tests passed on the final no-language run.
- 6/6 ordinary `e-p1-v26` staging checks passed; the image kept SHA-256
  `772f95cddabbc1875fbc87313cdcab21aec2bb925c0035cdca3d0bbe8a7e1f1d`.
- Both pinned dependency checkouts remained clean. No firmware bytes,
  build specs or camera settings were changed by this issue.
