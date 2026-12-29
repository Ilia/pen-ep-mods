# E-PL8 2.7 · E126 1.1 still crops

## What can we reuse?

### Takeaway
Start with 5:4. Preserve 3:4 and trial XPN on 7 instead of E-P1's 9. The three wide ratios need a geometry code change as well as data. [E-P1 allocation](../E-P1%20aspect%20ratios/build_ar7.py#L29) · [Olympus p. 56](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=56)

### Cited Findings
- [2:1](https://github.com/Ilia/pen-ep-mods/issues/190) · [spec](../../../firmware-190/docs/specs/issue-190-epl8.md): 6 is 7:6, 4032×3456; proposed 4608×2304.
- [5:4](https://github.com/Ilia/pen-ep-mods/issues/191) · [spec](../../../firmware-191/docs/specs/issue-191-epl8.md): 5 already returns 4320×3456 and seven smaller sizes; synthetic geometry 420×288 at x=14.
- [21:9](https://github.com/Ilia/pen-ep-mods/issues/192) · [spec](../../../firmware-192/docs/specs/issue-192-epl8.md): 8 is 7:5, 4608×3288; proposed 4608×1976. Include [border checks](../../docs/specs/issue-163-crop-border-peaking.md).
- [XPN](https://github.com/Ilia/pen-ep-mods/issues/193) · [spec](../../../firmware-193/docs/specs/issue-193-epl8.md): 7 is 6:5, 4144×3456; proposed 4608×1704. Stock 9 is 2592×3456.
- [Decoded b0](../../build/OLY_E_126_1100_0000_0000/b0.bin), SHA-256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`: add `0x7d971020` for guest PCs. For ID i=1…9: ratio bytes `0x19fa10+2(i−1)`, LE halfword pairs `0x5ec39c+4i`, `<HHBB` at `0x5a9250+6i`, `<IHH` at `0xab95c8+8(i−1)`, `<III` at `0xb1cbcc+12(i−1)`. Size rows start at `0x5e1650/0x5e17dc + 44(i−1)`. [Decoded b1](../../build/OLY_E_126_1100_0000_0000/b1.bin), SHA-256 `a15bd6e4284dc90f8157c42237792f9eb533322f45fe8428c20bf18977044566`: UTF-16LE Image Aspect `0x54113e`, native strings `0x5425e0`.

### Inferences
- Share one selector change. [b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) IDs 270, 511 and 512 point to two copies of `01 03 02 04 09` at `0x339f32/0x33a344`. Trace them before relocating any lists. Preserve native order then add 5,6,8,7 if all are available.

### Gaps
- Shooting versus editing ownership, hidden uses, auxiliary column 21 (zero for all four), five-pair table `0xcf9d2e`, actual display, AF, scaler and RAW writer remain open. Trial heights use nearest eight lines, pending encoder tests.

## What did emulation establish?

### Takeaway
Guest execution confirmed the stock size readers and reproduced three out-of-range windows. These are bounded routine checks, not camera results. [Harness](../../emulator/check_pen.mjs)

### Cited Findings
- Using [profile 126](../../emulator/check_pen.mjs), enter base + `0x4b1ef4/0x4b1f08` separately, frame 0, D0=ID, D1=column, stop at `done`, read D0. Ran IDs 1–9 at columns 0,13,11,3,8,7,6,5,19,21. First eight correspond by stock dimensions to [manual p. 125](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=125).
- [b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) `0x4e107c→0x4e1186`, frame 32, cleared registers, A2=ctx, A3=out, byte ctx+605=ID, out six LE halfwords w,h,n,d,x,y. Ran stock IDs 1–9. RAM-only ratio changes for 6,8,7 gave widths 672,784,910 on a 448-unit canvas and x=65424,65368,65305. Literal comparisons at `0x4e10c4–0x4e10f2` send only 3:2, 16:9 and 7:5 to height logic.

### Inferences
- Prove the corrected height branch, then compare all 22 columns and native choices, verify actual selection and test [stock RAW framing behaviour](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=56) against a fixed grid and original file pairs. Check look combinations at 2:1/XPN and peaking at 21:9/XPN.

### Gaps
- No firmware builds or camera results. The stock CLI checks peaking controller writes; the crop checks used its helpers interactively.
