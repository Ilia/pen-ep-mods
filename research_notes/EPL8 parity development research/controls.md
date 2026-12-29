# E-PL8 2.7 controls

## Can Fn step Image Aspect?

### Takeaway
Use the normal shooting release path only after identifying the physical Fn and active aspect setting. [Research and guest vectors](../../../firmware-184/docs/specs/issue-184-epl8.md)

### Cited Findings
- Normal and magnified release converge at b0 `0x8c35f9` for classifier values 1/18/24. Three records (270/511/512) carry `1,3,2,4,9`. [E126 evidence](../../../firmware-184/docs/specs/issue-184-epl8.md) · [Scope](https://github.com/Ilia/pen-ep-mods/issues/184)

### Inferences
- Share the picker with Picture Mode and use one native step, checking wrap before adding any fallback. [E-P1 trial](../E-P1%20Fn%20aspect/README.md)

### Gaps
- Which of 47–49 is Fn, which setting drives captures, and whether the mask, JPEG and menus stay synchronised need traces and camera tests. [Acceptance](https://github.com/Ilia/pen-ep-mods/issues/184)

## Can Slow Limit serve Auto ISO?

### Takeaway
Require a no-flash stock exposure series before adding an alias. [Scope](https://github.com/Ilia/pen-ep-mods/issues/185)

### Cited Findings
- Likely X-Sync/Slow Limit 114/174 and ISO limits 112/172. Guest diagnostic loads distinguish sync +16, ISO +20/+22, shutter_stb_limit +24 and a separate tv_th +50. [E126 evidence](../../../firmware-185/docs/specs/issue-185-epl8.md) · [Flash table](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=106)

### Inferences
- A shared stored value is plausible from the [E-P1 measurement](../../docs/specs/issue-76-min-shutter-auto-iso.md), conditional on E126 results.

### Gaps
- Ambient threshold, exposed range, focal and sync constraints, duplicate menu binding and actual fired-flash results remain open. [Test design](../../../firmware-185/docs/specs/issue-185-epl8.md)

## Can Fn open Picture Mode?

### Takeaway
Use a native selector with independent cancellation and cursor handling. [Scope](https://github.com/Ilia/pen-ep-mods/issues/200) · [E-P1 cursor failure](../E-P1%20Fn%20film%20looks/option-c.md)

### Cited Findings
- The b0 `0x90145c` colour-tone mapping has two output families (52 guest cases). E126 ID 174 instead points to shutter values. [E126 evidence](../../../firmware-200/docs/specs/issue-200-epl8.md)

### Inferences
- Follow the SCP colour-tone cursor and native preview path rather than the similarly named RAW quality constants. [Trace points](../../../firmware-200/docs/specs/issue-200-epl8.md)

### Gaps
- Confirm selector entry, saved setting, installed profiles, name refresh and actual output in each PASM mode. [Acceptance](https://github.com/Ilia/pen-ep-mods/issues/200)
