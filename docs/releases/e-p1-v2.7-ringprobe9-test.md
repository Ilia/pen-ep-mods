# E-P1 ringprobe9 — does the 17mm report turns during regular polling?

`builds/e-p1-v27-ringprobe9.json` · E068 only · `DCOLYMP/E0689999.BIN`
SHA-256 `c93ae56dbfcdf32a81d2e143fa792617c1401d65715dd4c335716acd1c4fdf18`

This diagnostic replaces up to 128 regular status requests with private
reads. It sends no focus, ring-enable or exposure commands. **In S-AF
focus must stay put. In MF the lens should focus normally.** The readout
uses the peaking plane. Use the 17mm f/1.8, clutch forward throughout.

## Flash once

Fully charged battery, mode dial **P**, plain **S-AF**, +MF off, 4:3,
Natural, IS and face detection off. Keep the stock recovery file
`build/stock-recovery/card/DCOLYMP/E0689999.BIN` available. With the
camera off, insert the prepared card. Hold **OK**, power on and release
OK. The screen stays black and the lamp lights. Leave power and covers
alone until the lamp blinks. Switch off and start normally. Check BODY
2.6, `P9 MF` on screen and normal autofocus in P. Stop if startup, AF,
the display or lens behaves abnormally. Stock recovery uses the same
procedure with only the stock updater in DCOLYMP.

## First three photos: S-AF

Use a fixed camera and a detailed target with nearer and farther objects.
Note the FOCUS RING direction setting. For **each row** start normally
in **P**, focus on the same target, release the shutter fully, wait two
seconds, then turn the mode dial to **A**. Leave the shutter alone.
Watch the **right number on TX N**. Begin as soon as it starts counting.

| Boot | Trial |
|---|---|
| 1 | S-AF rest. Don't touch the ring. |
| 2 | S-AF CW. Turn slowly clockwise as seen from behind the camera for a few seconds. Don't turn back. |
| 3 | S-AF CCW. Repeat counterclockwise. |

Watch sharpness throughout. **If focus moves in S-AF, stop** and report
it. At `P9 MF 00000008 00000000`, `TX N 00000080 00000080` photograph
the whole LCD with a phone. Return to P and power off between rows.
No reflash. If N stalls, ER is nonzero, or the window stops early, send
that screen and the trial label before continuing.

## MF control

On a fresh boot in **P**, focus on the same mid-distance subject with
S-AF first. Switch to **MF** in P, keep the clutch forward, wait two
seconds, then switch to **A**. The right numbers on `P9 MF` and `ER GT`
should now both be `1`. Repeat the same three rows, one boot each:
**MF rest, MF CW, MF CCW**. Start each from the same focus distance.
Use a short turn away from the end stops. Note whether focus actually
moves on each turn. Photograph the final screen (`8 1`, `80 80`).

Finally, in P restore plain S-AF. Check AF lock at two distances.
On a fresh boot switch P → A in S-AF and half-press once while N is
advancing. Expect state `9` if AF activity was observed. Send this screen
and whether focus locked. Label photos by mode and trial.

## LCD key

All numbers are hex. The first number after `P9 MF` is the state:
`0` waiting for 12 eligible passes, `1/2` inquiry queued/sent, `3`
error, `4/5` missing/invalid inquiry, `6` unsupported reply, `7` waiting
for a matching timer request, `A` private request in flight, `8` complete,
`9` interrupted. The second is the latched MF flag. `TX N` is substituted
requests / accepted replies, excluding the inquiry; `80` means 128.

`ER GT` is error / current gate. `7001` = cancelled before inquiry,
`7002` = no buffer, `6C18` may include a rejected status frame.
`W1 SW` = capability / latest status word. `AK LN` = ACK / length
including checksum. `+ -` counts positive / negative samples; `UP DN`
sums their magnitudes. `ZE NA` counts reported zeros / absent samples.
`C6 CH` = current stock focus value / accepted replies whose raw focus
halfword differed from its starting value. `CH` is not a count of turns
or proof of optical stability. A signed MF result alone cannot qualify
the lens for exposure control.

## Camera results — 2026-12-20

Second seven-photo set only. The first set still had probe 8's `NZ GT`
row. These screens have the nine-row probe 9 layout. Photo numbers
follow upload order; the intended turns and separate boots are inferred
from the protocol, not encoded in the display.

| Photo | Observed mode | State | TX / N | ZE / NA | CH |
|---|---|---|---|---|---|
| 1–3 | A, S-AF, gate 0 | 8 | `80 / 80` each | `0 / 80` each | 0 each |
| 4 | P, MF, gate 1 | 0 | `0 / 0` | `0 / 0` | 0 |
| 5 | A, MF, gate 1 | 8 | `80 / 80` | `0 / 80` | nonzero (appears `1D`) |
| 6 | A, MF, gate 1 | 8 | `80 / 80` | `0 / 80` | `50` |
| 7 | A, S-AF, gate 0 | 7 | partial | NA tracks N | 0 |

Each completed screen shows `ER 0`, `W1 20000001`, `SW 0`, `AK C7`,
`LN 23`, no positive or negative samples and no reported zeros. **Every
accepted sample in each completed window lacked the field**, even while
the MF focus value differed from its starting value. Replacing the
regular timer poll did not recover direction. Photo 4 is a waiting
screen, not an MF baseline. The owner confirmed that turning the ring
in MF moved focus normally. This establishes actual focus movement
independently of `CH`.

For photo 7 the owner confirmed P → select S-AF → half-press → A →
half-press for focus → photograph. The LCD was still in state `7`
**after** that second half-press. No interruption was latched by the
photo. The probe samples AF/release cells, not a history of shutter
events; it could miss a brief operation. The owner confirmed AF locked
normally. State `7` therefore cannot exclude a successful AF lock.
The amount of AF travel and the final window state are unknown.
