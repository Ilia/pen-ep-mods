# E-PL8 2.7 · Peaking, focus meter and zebra

## What does E126 already support?

### Takeaway
The stock test proves controller writes. The colour checks, level diagnostic and highlight thresholds give separate places to start display research. [Emulator](../../emulator/check_pen.mjs#L151) · [Stock MAIN](../../build/OLY_E_126_1100_0000_0000/b0.bin)

### Cited Findings
- [Colour request](https://github.com/Ilia/pen-ep-mods/issues/182): `startMfAssist` checks 0/1/2 at `0x7dfd251b–29`; `getMfAssist` checks again around `0x7dfcd8e2`. White/Black help follows `0x558c32` in [b1](../../build/OLY_E_126_1100_0000_0000/b1.bin). [Colour spec](../../../firmware-182/docs/specs/issue-182-epl8.md)
- [Sensitivity request](https://github.com/Ilia/pen-ep-mods/issues/183): `0x7e9827ea` reads byte +87 for PeakingLevel, between colour and highlight. [Sensitivity spec](../../../firmware-183/docs/specs/issue-183-epl8.md)
- [Meter request](https://github.com/Ilia/pen-ep-mods/issues/187): `0x7e982736–751` logs two display addresses; through-update reports clip XY/WH at `0x7e08f187–1a8`. [Meter spec](../../../firmware-187/docs/specs/issue-187-epl8.md)
- [Zebra request](https://github.com/Ilia/pen-ep-mods/issues/194): `0x7e093ce8–cf6` accepts 192…255 for the threshold store. ThroughImage and the low-API wrapper both call LayerCustom, SetHiSh and ExecHiSh. [Zebra spec](../../../firmware-194/docs/specs/issue-194-epl8.md)

### Inferences
- Trace native colour/level consumers together. Check stock highlight pattern support before committing to a software renderer. [MAIN](../../build/OLY_E_126_1100_0000_0000/b0.bin)

### Gaps
- No verified live level writer, extra hue encoding, stripe generator, clean frame, MF mode predicate or safe E126 overlay owner.

## What should parity mean?

### Takeaway
Use the [tagged beta](https://github.com/Ilia/pen-ep-mods/releases/tag/e-p1-v2.7-beta1) for behaviour. The earlier design notes predate the final meter toggle and crop guard.

### Cited Findings
- E-P1 thresholds are 64/40/24 for edges and 250/235/220 for bright cells. The tagged loop fills cells; the E126 request specifically requires stripes. [Tagged source](https://github.com/Ilia/pen-ep-mods/blob/e-p1-v2.7-beta1/research_notes/E-P1%20screen%20aids/src/sa.S) · [Zebra request](https://github.com/Ilia/pen-ep-mods/issues/194)
- The REL bar uses 64×48 central samples and a recent maximum decaying by integer 1/32 per sample. [Meter implementation](https://github.com/Ilia/pen-ep-mods/blob/e-p1-v2.7-beta1/sdk/features/meter/meter.c)

### Inferences
- Share a read-only preview and a display-only compositor if software sampling is needed. Verify geometry before differentiating across crop boundaries. [Crop evidence](../../docs/specs/issue-163-crop-border-peaking.md)

### Gaps
- E126 range, assist zoom transform, display cadence and saved-setting allocation need measurement.

## What has passed?

### Takeaway
`node emulator/check_pen.mjs 126 < build/OLY_E_126_1100_0000_0000/b0.bin` passed the two stock updates. [Fixture](../../emulator/check_pen.mjs#L151)

### Cited Findings
- Entry `0x7e10afa3` with synthetic controller+388/+392 = 1/2 sets mask `0x12` or independently clears colour. [Assertions](../../emulator/check_pen.mjs#L153-L168)

### Inferences
- Candidate checks must reach the display consumer and independently validate pixels where software renders them. [Routine boundary](../../emulator/check_pen.mjs#L151)

### Gaps
- No candidate builds or E126 camera results. Require LCD captures, persistence, dim/bright chart tests, AF/MF and ART transitions, and clean JPEG/ORF evidence.
