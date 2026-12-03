# E-P2 (E070, fw 1.3, TruePic V)

Stock: `OLY_E_070_1302_0000_0000.BIN`, 24,576,064 bytes, sha256 `c2b0adb1…c51df7`. Model bytes `07 00`.
Closest relative: E-P1 (E068), whose code it largely shares.

## Container (2026-12-02)

| # | Kind | Addr | Length |
|---|---|---|---|
| 0 | 0x100 main code | 0x40060000 | 5,373,888 |
| 1 | 0x101 languages | 0x40760000 | 14,680,000 |
| 2 | 0x106 ARTFIL | 0x41560000 | 2,490,304 |
| 3 | 0x102 (unknown; E-PM2 has no 0x102) | 0x40580000 | 1,966,016 |
| tail | `OM` stabiliser controller | | 65,600 |

Round trip through `tools/oe.py` is byte-identical. Only ~4 % of E-PM2 code appears verbatim: a different code base.

## Disable IBIS: edit 1 found; edit 2 may not be needed (2026-12-04)

| Edit | Block-0 offset | Stock → new | Status |
|---|---|---|---|
| 1, stabiliser type | `0x3BD59` | `01` → `00` | Found: same fingerprint as E-PM2 (setter called once, getter 8 callers) |
| 2, request 30 | — | — | No counterpart found: the E-P2 has no layer where request 30 lives (below) |

Block-0 runtime base 0x6F181420. Labels: V verified (bytes, disassembly, emulator), I inferred, U unknown.

**The E-P2's stabiliser (BC) module is the E-P3's, rearranged in one place.**
- The damage report function: E-P2 0x6F1E300A = E-P3 0x6E735313 instruction for instruction (only addresses differ);
  its three `[damage info]` strings have one reference each on E-P1, E-P2 and E-P3 (V).
- Its callers: the start-up check E-P2 0x6F1E6A2A = E-P3 0x6E738C95 (ask the unit for damage, on failure error
  0x2D000001, the report, damage byte := 1), and five more with the same spacing (0x49, 0x21, 0x0E) on both (V).
- Damage byte: E-P2 **0x603F3D3D** (E-P3 0x6055F505). Every E-P3 access has an E-P2 counterpart in the same order,
  except one: the E-P3's request-30 handler 0x6E738FCE (V).
- Commands sent to the unit (send function E-P2 0x6F1E7A7D, E-P3 0x6E739D92): 39 call sites on each, the same 18
  command codes on each (V).

**Request 30.** On the E-PM2 and E-P3, request 30 belongs to a "sync request" layer: a dispatcher for codes 2..36
(E-PM2 0x7E53DACD) / 2..31 (E-P3 0x6E738DF3) whose entry 30 is the handler edit 2 changes (V). The E-PM2's mechanism
power control sends it (EPM2Mod). The E-P2 (and E-P1) have no such dispatcher (pattern search, V): where the E-P3 has
it, the E-P2 has the BC task's main request switch 0x6F1E6A8B (codes 0..27, table 0x6F302680, out of range → 0x8201),
which the E-P3 has too. Whether the E-P2's shutter mechanism asks the stabiliser for anything at all is U.

**What edit 2 does on the E-P3 (emulator, V):** a throwaway build with edit 1 alone boots with 0 stabiliser
transactions (stock 7) and without the `823c` damage lines, the same as both edits. So edit 1 is what stops the
start-up of the unit; edit 2 only covers request 30 when the mechanism sends it later (while shooting, not modelled).

**So for the E-P2 (I):** edit 1 alone probably does what both edits do on the E-P3 at start-up. What is left to
check before a build: every sender into the BC task's request switch (codes 0..27) outside the BC module, and
whether each is gated by the stabiliser type, i.e. whether anything still reaches the unit while shooting with type 0.

## Next

1. Find the senders into 0x6F1E6A8B's request queue and check each against the type getter.
2. If none reaches the unit with type 0: spec `e-p2-no-ibis` (edit 1 only), checks 1 and 2; check 3 needs an
   emulator for this generation (none yet).
3. Flash the unmodified stock file first to confirm card flashing on this body.

## Test log

| Date | Build | Result |
|---|---|---|
