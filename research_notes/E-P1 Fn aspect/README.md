# E-P1 Fn aspect step trial · evidence

2026-12-22 · **host model only; no camera result yet**

## Candidate and scope

`builds/e-p1-v27-fnar.json`, SHA-256
`f059e2c7ea0a10d623f4189636a654e9a2d00a32369dbb47e1530c542741b475`,
BODY 2.6. It starts from the pinned
[crop trial](../../docs/specs/issue-163-crop-border-peaking.md),
SHA-256 `5237d2bd…475e`, rather than the obsolete ar5p research base.
There are 500 stock-relative operations. The build replaces nine and adds
sixteen; no speculative list-strip UI is included.

The Fn release and OK hooks, R/H stubs, request flag and the Picture Mode
BODY are unchanged. The gate still performs the existing depth, context,
top-table, busy-setting, grey-item and shooting-table checks. Assignment
174 keeps its original OK post. Assignment 396 instead calls the stock
Live Control stepper once and returns through the normal release tail.

`fnar.S` keeps the old gate/BODY splice points. Its appended choice code
ends at `0x6F332C99`; the 42-byte op-52 key function is at `0x6F333000`.
The two 48-byte picker elements and the two copied lists occupy
`0x6F333040–0x6F333114`. The retired key function at `0x6F3341D0` returns
to erased space. No runtime RAM or firmware resource image is allocated.

The aspect list actually used by the native stepper is the eight-byte
list at `0x6F33B000`: `1,3,2,4,5,6,8,9`. The 12-entry Fn assignment list
has 396 immediately before OFF. The current-value row uses the existing
blank element 712 with stock 4:3 icon 1389. Picker elements 600/601 are
clones of the new Picture Mode elements with GUI 1389/452. The help list
is intentionally unchanged.

## Research corrections

* The 2026-12-08 no-wrap reading of `0x6F39C113` was wrong. At the last
  entry, forward motion selects index zero when record byte 16 is zero.
  The actual `0x6F394534` stepper therefore wraps XPN to 4:3 with one
  native setter call; the proposed explicit fallback would have been a
  second, unnecessary write.
* Code 6 (2:1) is present. XPN and 21:9 now have distinct LCD windows,
  unlike the ar5p base assumed by the old research.
* D6 was completed against the current candidate, not just a local byte
  search. All 4,800 element pointers were checked; the records reachable
  from valid block-0 pointers were walked to their terminators. IDs 600
  and 601 occur only as the value elements of dormant setting 266 rows.
  Their slots point to the expected stock records. The old key function
  has one pointer, at `0x6F460FCC`, which this build replaces.
* No branch or write was added to camera start-up. The image includes
  the independently camera-pending crop change and keeps its regression
  gate.

## Executed checks

The builder regenerates byte-identical JSON. `tools/make.py` verified
stock bytes, container layout, edit uniqueness and the complete image,
then passed **8/8** serial E068 host gates. The trial fixture is applied
only to child emulator workers through `fnar-run.mjs`; it admits the new
12-entry table in the pinned helper without editing the pinned checkout.
The existing assisted Fn → Right → OK Picture Mode scenario still writes
Flat once and closes. Serializer, film-name, virtual-card and crop checks
also pass.

`fnar.mjs` executes the candidate release hook, op-52 key function and
stock stepper. It models only setting reads, eligibility and setter
calls. Results:

* 12 assignment values select keys 35/150/default as appropriate.
* All eight ratios advance in menu order and XPN wraps to 4:3; each step
  has exactly one `(396,next)` setter call and no OK post.
* A disabled next ratio is skipped (5:4 → 21:9 in the model).
* 15 blocked cases make no write: other assignments, nonzero release
  code, wrong depth/context/table/level, busy settings, grey item and
  blocked stepper. Picture Mode still posts OK.
* Three deliberately stale images (old list size, old element pointer,
  wrong value-record kind) are rejected.

The Python source tests pass **4/4** and the Node unit tests **14/14**.
The tests also check all replaced operation sites, erased-space
expectations, picker elements and the unchanged BODY bytes.

Targeted serial mutation checks caught **78/78** variants: 23 builder,
17 assembled-handler, 16 replay, 13 fixture/helper and 9 staging-gate
changes. The first runs exposed four test gaps: a changed build name,
an unmasked upper-half getter, unrouted loader branches and a removed
result assertion. Metadata, high-bit, routing and negative-result checks
were added; each survivor was rerun and killed. No survivor remains.

Maximum function CRAP is **13**: the assembled Fn gate has 24/24 branch
outcomes (CC 13); the op-52 key has 4/4 (CC 3). The largest JavaScript
function has CRAP 11. Python builder functions have 100% coverage and
maximum CRAP 5. No function exceeds the threshold of 30.

Host emulation does not validate the physical picker layout, long-press
key scanning, real aspect masks, optics, saved files or frame timing.
Those are in `docs/releases/e-p1-v2.7-fnar-test.md`.
