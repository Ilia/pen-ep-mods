# E-PL8 2.7 — film looks

## Which stock paths can carry the six recipes?

### Takeaway
Prove preview and still selection on Pop Art first. The same stock matrix exists on both bodies, but matching curves and final processing paths remain unverified. [Built-in research](../../../firmware-195/docs/specs/issue-195-epl8.md)

### Cited Findings
- E126 b0 `4741ef–47424f` selects `5c1182` for `01010064/01020064`. Its 18 bytes equal E068 stock `171696`, the matrix replaced by LEICA M. The seven E068 stock 512-byte Y spans did not match E126 MAIN. [Decoded MAIN](../../build/OLY_E_126_1100_0000_0000/b0.bin) · [Tagged operations](https://github.com/Ilia/pen-ep-mods/blob/e-p1-v2.7-beta1/builds/e-p1-v27-beta1.json)
- Slot order is Pop Art, Soft Focus, Pale&Light, Light Tone, Grainy, Pin Hole. The three name-based sequences are 70/69/71/72/74/73, 7/9/10/12/11/8 and 100…105. Guest execution confirmed the request copy at `493660`, including non-target 106. [Built-in research](../../../firmware-195/docs/specs/issue-195-epl8.md) · [Names](../../build/OLY_E_126_1100_0000_0000/b1.bin)

### Inferences
Trace the variant before reducing to a family. Share a guarded per-shot descriptor across ART and PASM; implement the burst guard before testing capture. [Scope](https://github.com/Ilia/pen-ep-mods/issues/195)

### Gaps
Packed-key provenance, final curve, wheel order, preview/still differences, drive scheduler and calibrated chart comparisons need proof. [Probe sequence](../../../firmware-195/docs/specs/issue-195-epl8.md)

## Where should startup LUTs enter?

### Takeaway
Use a filesystem worker once normal shooting media is ready, then publish six complete descriptors with independent fallback. [Startup research](../../../firmware-196/docs/specs/issue-196-epl8.md)

### Cited Findings
- `b4555c` names event `0900001d`; `8d00b4` branches on it. Diagnostic calls `5120d7/512105/512137` identify open/read/apparent close. The guest result handler wrote a terminator at buffer+1024 on a full read. [Decoded MAIN](../../build/OLY_E_126_1100_0000_0000/b0.bin) · [Fixture](../../../firmware-196/docs/specs/issue-196-epl8.md)
- `LUT1` requires a monotonic 256-entry curve and validation of all flagged sections before copying; name ends within 16 bytes. [Loader](../E-P1%20SD%20loader/release-2.3/loader6.s) · [Format](../../docs/look-files.md)

### Inferences
Use binary-safe reads, bounded length checks, and one publication per boot. Keep reload and PENluts out of this change. [Scope](https://github.com/Ilia/pen-ep-mods/issues/196)

### Gaps
Confirm task eligibility, prefix, close/error ABI, cardless boot, RAM lifetime, name resolution and first-frame timing. [Startup checks](../../../firmware-196/docs/specs/issue-196-epl8.md)

## Does PASM need synthetic Picture Modes?

### Takeaway
Check stock reachability before adding values. Existing guest lookups already distinguish all six families. [PASM research](../../../firmware-197/docs/specs/issue-197-epl8.md)

### Cited Findings
- Guest `901473→9015a7` produced 1781…1786 or 568…573 in slot order. Converter `2a4336` aliases inputs 2 and 16 to 7. `21bda3` reads setting `9481`, then `9d11` for Custom. [Decoded MAIN](../../build/OLY_E_126_1100_0000_0000/b0.bin) · [Fixture](../../../firmware-197/docs/specs/issue-197-epl8.md)

### Inferences
Reuse native choices if exposed. Preserve exposure and quality, and re-evaluate drive on entry and exit instead of transplanting the older getter redirects. [E-P1 design](../E-P1%20art%20filters%20in%20PASM/README.md) · [Drive rules](../E-P1%20art%20filters%20in%20PASM/burst-block.md)

### Gaps
Verify all 24 combinations against ART, full decoded ORF dimensions, other variants and restored H/L on hardware. [Scope](https://github.com/Ilia/pen-ep-mods/issues/197)

## Can stock Pin Hole apply the card vignette?

### Takeaway
The enable bit is real; support for arbitrary gains is unknown. Test this last, after slot selection, guarded capture and card loading. [Vignette research](../../../firmware-198/docs/specs/issue-198-epl8.md)

### Cited Findings
- Guest `100b0b2` extracts bit 10. At `3bcfca` simultaneous focus and toy requests produced focus only in a zeroed fixture. [Decoded MAIN](../../build/OLY_E_126_1100_0000_0000/b0.bin) · [Fixture](../../../firmware-198/docs/specs/issue-198-epl8.md)
- The tagged beta gates Soft Focus and Grainy at E068 `3de47a/3de6f5`, superseding the older ignored-vignette note. [Tagged operations](https://github.com/Ilia/pen-ep-mods/blob/e-p1-v2.7-beta1/builds/e-p1-v27-beta1.json) · [Older format](../../docs/look-files.md)

### Inferences
Trace the coefficient writer or prove a writable still surface after glow/grain and before encoding. Test off, unity and strong settings, including alternating slots. [E-P1 acceptance](../../docs/specs/issue-113-art-2-5-vignette.md)

### Gaps
Radius mapping, scratch ownership, encode timing and playback need camera evidence. No E126 feature build or camera result in this research. [Vignette checks](../../../firmware-198/docs/specs/issue-198-epl8.md)
