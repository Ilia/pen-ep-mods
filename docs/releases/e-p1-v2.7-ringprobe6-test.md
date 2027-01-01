# E-P1 ringprobe6 — camera test

`builds/e-p1-v27-ringprobe6.json` · E068 only · `DCOLYMP/E0689999.BIN`
SHA-256 `af1002d083b37ab07b61737ad1ae0753a9fa49124c4e8484d62813e8a5ab65d9`

This is a diagnostic on the 2.6 stage-0 base. It observes normal replies without asking the
lens to do anything extra. It does not change aperture or shutter speed. The readout takes
the peaking plane, including in MF.

Before changing firmware: full battery, 4:3 aspect, Natural, IS off, FACE DETECT off.
Keep the verified stock recovery file `build/stock-recovery/card/DCOLYMP/E0689999.BIN`
available. Follow README flashing steps (OK at power-on, wait for the lamp to blink).
Check BODY **2.6** and the 12 rows in live view. Stop if startup, display, AF, or focus
behaviour is abnormal. Restore stock via the same OK updater with only the stock file in DCOLYMP.

## Photos

Use the 17mm f/1.8, clutch forward, tripod, fixed scene. Record lens firmware and ring direction
preference. Start in A, plain S-AF. Take phone photos of the complete LCD, labelled by trial.
For **each** trial switch A → S, wait until WIN matches MD and N increases, then return to A
and wait again. This starts a fresh window. Photograph before and after each action. If a
mask is already set before the action, repeat the trial; a latched bit cannot count a second pulse.

1. Hands off for ten seconds.
2. Slow quarter turn clockwise as seen from behind the camera. Stop; do not turn back yet.
3. Fresh window, same distance counterclockwise. Repeat both trials faster, separately.
4. Fresh window, ring untouched. Half-press on a near and then distant target, release. Note AF lock.
5. Fresh window, hold AF lock and turn, then release. Note any focus movement.
6. Switch to MF. Repeat both directions; confirm focus actually moves (positive control).
7. Return to A S-AF and confirm normal AF and capture. Power cycle and check CAP N again.

## Readout (hexadecimal)

| Label | Left / right |
|---|---|
| ID MD | lens ID / mode, focus, +MF packed as `00040000` for A S-AF |
| CAP N | last 0x40 capability word / replies seen since boot; zero count means unknown |
| RAM L | current word / two following info bytes |
| WIN N | sampled mode key / complete polls in window; must advance |
| AF SH | busy polls in window / short replies since boot |
| A4 C6 | last raw status / stock focus position |
| RI FA | status bits seen rising / falling since baseline |
| UP DN | wire bytes increasing / decreasing; bit i corresponds to byte i (0–29) |
| ID AF | bit-16 transitions while idle / busy (70, 74 or 76 nonzero) |
| GT DR | stock ring gate / direction byte |
| 70 74, 76 72 | live AF and release cells; 72 is MF operation |

`CAP & 00400000` tests the E-P5 startup branch only. A candidate needs repeatable
direction differences absent at rest and during AF, with focus stationary. Byte changes are
unsigned, so wrap, unrelated telemetry and busy timing can mislead. No direction claim
without a follow-up trace. If N never advances, or MF shows no activity, report that before
drawing a negative conclusion. Keep the same lens mounted throughout.

## Camera result — 2026-12-20, six photos, lens ID 110A

Interpreted in the requested order. Counters are totals within a window, not
increments per turn. The photos do not establish a window reset between turns.

| Photos | Mode | GT | C6 | Bit 16 idle / busy |
|---|---|---|---|---|
| 1–3 (rest, CW, CCW) | A S-AF | 0 | 035D throughout | 0 / 0 |
| 4 (AF) | A S-AF | 0 | 0385 | 0 / 0 |
| 5, 6 (opposite turns) | A MF | 1 | 0496, 0385 | 2 / 0, 4 / 0 |

Poll counts advance. The first three UP/DN masks look identical; already latched
bits cannot exclude repeated changes. AF changes the busy count and position but
does not trigger bit 16. MF shows both rising and falling bit 16. This validates
edge detection, not direction in S-AF. No exposure mapping warranted.

All six CAP N counts are zero. RAM appears to be `00034100` (bit 22 clear).
Stock 0x6F1CC9DE calls 0x6F1D058D, copying 17 words from 0x60189F54 to
0x601E77C4. Thus RAM can be populated without the observed 0x40 dispatcher
path. Trace the source and compare E-P5 startup before interpreting RAM as a
raw advertisement. No power-cycle, capture or AF-lock outcome inferred.

## Camera result — 2026-12-20, M.Zuiko 45mm f/1.8, photos 9–10

The owner did not cycle A → S → A between turns. Changing focus mode starts
a new poll window, but opposite turns within MF share the same window.

* **9, MF after the return turn:** `GT` 1, bit 16 seen rising and falling,
  nonzero idle edges and zero busy edges. This confirms the MF control for
  the window, not which turn caused each transition.
* **10, S-AF after restarting with the same lens:** `GT` 0, idle/busy edges
  0/0, `CAP N` count 0, `RAM L` appears `00034100 / 00000000`. This is
  a baseline, not an S-AF turn. Compare with the first boot after the swap:
  a zero count alone cannot prove the cache path ran.

Photos 1–8 pending review. For isolated S-AF comparisons, use a fresh window
per direction and take a before/after pair. `CAP N` counts since boot and
is unaffected by the mode-dial reset.

### 45mm follow-up — four S-AF screens

Assuming the requested A–D order (before/after clockwise, then before/after
counterclockwise). The poll count advances within each pair and drops between
B and C, consistent with a new window. All four show `MD = WIN = 00040000`,
`A4 = 0000E040`, gate 0, no bit-16 edges and no apparent change in C6.

* **A → B:** `RI/FA` and `UP/DN` already contain set bits at A. No new bits
  are apparent at B. The same changes could have recurred without showing up.
* **C → D:** both masks in both rows stay zero. With complete polls arriving
  and no short replies indicated, none of the first 30 bytes changed between
  sampled replies in this window. This is the stronger negative observation.

No directional signal identified in standard `0x45` replies. This does not test
the newer private status request. `CAP N` count is zero on all four screens;
these are not confirmed first-boot photos after a lens swap.

## Camera result — 2026-12-20, 17mm f/1.8 after the 45mm, photos 11–14

Interpreted in the requested order. All four show `ID 110A`, `MD = WIN =
00040000` (A, S-AF), `RAM L 00034100 / 00000000`, `A4 C6 0000E040 /
0000035D`, gate 0, zero idle and busy bit-16 edges, and zero short polls.

| Photo | Trial | `CAP N` count | `RI FA` and `UP DN` |
|---|---|---|---|
| 11 | First boot after switching back to 17mm | 0 | Nonzero at rest |
| 12 | Fresh window, clockwise | 0 | All four masks zero |
| 13 | Fresh window, counterclockwise | 0 | All four masks zero |
| 14 | Same-lens restart | 0 | Nonzero at rest, as in 11 |

Both turn windows contain over 190 complete polls each. With `UP` and `DN`
both zero, none of the first 30 bytes varied between sampled replies within
either window. The startup changes also occur hands-off. The focus readout
matches across all four photos; it is a snapshot, not a continuous measurement.

The swap did not produce a **counted** `0x40` reply. A saved-record hit
cannot be inferred from this: neither the cache decision nor an entry to the
observer with fewer than five bytes is counted. `AF SH` concerns short
**polls** only. Further repeats cannot distinguish these paths. The ordinary
`0x45` data do not support a directional exposure control on this evidence.
The newer private capability and extended status requests remain untested.
