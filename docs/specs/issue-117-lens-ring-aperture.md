# Spec: issue #117 (CT-11) lens focus-by-wire ring as aperture control, builds `e-p1-v26-ringprobe` then `e-p1-v26-ringav`

Issue: https://github.com/Ilia/pen-ep-mods/issues/117 (CT-11). Original proposal 2026-12-08; see build table for results.
Labels: **V** read from the bytes (address given) or from a verified repo note (cited), **I** inferred, **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`.
"Decide before build" items (section 9) are open choices, not guesses: the implementer settles each one with the owner first.

## 2026-12-20 — programmable rings across lenses

**Owner goal:** assign the focus ring on any focus-by-wire lens to other
camera functions. The first example is turning one way to open the aperture
and the other to close it. Configure this on the body through FOCUS RING
per P/A/S/M mode, with direction and optional magnification. Preserve AF
and normal MF / S-AF+MF. Focus must stay put throughout an exposure turn.

**The original 17mm 1.1 changed aperture both ways while staying in focus.**
The [single-step trials](../releases/e-p1-v2.7-ringprobe16-test.md#camera-results--2026-12-20)
led to [live turns after a pause](../releases/e-p1-v2.7-ringprobe19-test.md#camera-results--2026-12-20)
and [48 calls across two windows in one boot](../releases/e-p1-v2.7-ringprobe20-test.md#camera-results--2026-12-20).
After sleep, [P → A restored control without a power cycle](../releases/e-p1-v2.7-ringprobe22-test.md#camera-observations--2026-12-20).
[Probe 23 recovered automatically](../releases/e-p1-v2.7-ringprobe23-test.md#camera-observation--2026-12-22)
after a half-press and after each of two photographs in A.
A common solution must work on a lens without
a clutch or the 17mm's private capabilities. Neither lens exposed direction
in ordinary S-AF status. The E-M1 distinguishes a focus-movement notification,
an MF clutch setting and a conditional signed dial sample. Only the last
has direction; it was absent in passive tests but appeared in the
[active 17mm trial](../releases/e-p1-v2.7-ringprobe13-test.md#clockwise-from-p-through-a). See
[research §21](../../research_notes/E-P1%20lens%20ring/README.md#21-programmable-rings-across-lenses-2026-12-20).
Require opposite signed turns with stationary optics, plus rest and AF-only
controls, on both lens types before claiming a common path. A lens-specific
result would establish only that lens's support.

### Offline lens firmware findings

[Original 17mm and 45mm f/1.8 v1.2 images, research §22](../../research_notes/E-P1%20lens%20ring/README.md#22-inside-the-two-lens-images-2026-12-20):
the 17mm has a separate private setting for the same encoder used by
manual focus. MF registers a focus callback on channel 2; the private
counter uses channel 7 without that callback. Probes 8 and 9 only polled.
Even when enabled, a zero count appears to omit the field. Verify the
setting and its removal before a motion trial; absence alone cannot
confirm that reporting was enabled or disabled.

The 45mm uses a signed counter internally but lacks the matching setting
in the normal handler examined. Both images have paired diagnostic
operations that sample the encoder and then stop measurement. These
are not established live-view controls. The non-clutch requirement
remains open.

## 2026-12-27 — ringprobe29: direct A start

[Camera check](../releases/e-p1-v2.7-ringprobe29-test.md). The owner's
25mm photos confirmed `GO A` in P on probe 28, then `RETRY` in A with
all four counts zero. Probe 29 waits for near half-press and release
in A instead. `WHY AT` shows the current readiness check, then the
reason and phase of a stop. First check near-to-far AF without turning.

## 2026-12-27 — ringprobe28: protect the reply dispatcher and verify AF

[Camera checks](../releases/e-p1-v2.7-ringprobe28-test.md). The owner
reported that the 25mm live-view and near-to-far S-AF check worked on
unmodified E-P1 2.7 beta 1. Probe 28 is now on camera. The first 25mm
photo shows focus differences before the AF check. A clean no-turn
control at `DONE` is still needed before comparing turns.
It reserves 12 bytes around each observer call, records the shutter
contacts and waits for a half-press before counting down the AF prompt.
Check AF without touching the ring first. Then compare one brief turn
each way with the no-turn result. No added lens requests or exposure steps.

## 2026-12-26 — ringprobe27: common status on E-P1 2.7 beta 1

[Camera test](../releases/e-p1-v2.7-ringprobe27-test.md) ·
[research §42](../../research_notes/E-P1%20lens%20ring/README.md#42-ringprobe27-on-e-p1-27-beta-1-2026-12-26).
**Withdrawn 2026-12-27.** With the overlay visible, the owner reported
that live view freezes after about 10–15 seconds of turning the Olympus
25mm f/1.8 ring in either direction. The camera then shuts down and
restarts normally. Do not retry on this or another lens. The bench
reproduced corruption of the callback queue pointer. Whether this
caused the shutdown is unconfirmed.

The probe compares separate rest, clockwise, anticlockwise and
AF-only windows in plain S-AF. No new lens requests, MF activation or
aperture stepping. Use the latest published beta for camera trials;
the earlier stage-0 probes are historical builds. Probe 26 remains
paused because it moves focus.

First [25mm camera observation](../releases/e-p1-v2.7-ringprobe27-test.md#camera-observation--25mm-f18-first-run-2026-12-26):
installed firmware 1.0, 140 replies per turn, no changes from rest.
The AF window was also flat. Without a confirmed AF control, this does
not settle whether the standard status path can report rotation.

## 2026-12-26 — compatibility beyond the original 17mm

[Research §40](../../research_notes/E-P1%20lens%20ring/README.md#40-ring-reporting-beyond-the-original-17mm-2026-12-26)
traces the 60mm f/2.8 Macro's separate signed reader to the MF encoder.
It is the strongest new non-clutch candidate. Five more models advertise
the dial bit and conditionally append a signed value. None has passed
the camera checks above. The 25mm f/1.8's only advertised bit selects
optical performance data on the E-M1. The 25mm and 45mm **f/1.2 PRO**
findings do not apply to the f/1.8 pair.

Probe 25 was for the original f/1.8 pair. It rejects two-word replies
from the 20mm f/1.4 and 12–200mm before polling. For those layouts,
account for both status words before reading any signed sample. Keep
identity checks separate: two different lenses can return identical
capability pages.

## 2026-12-22 — ringprobe25: read-only status on the 45mm and 25mm

[Camera test](../releases/e-p1-v2.7-ringprobe25-test.md) ·
[research §39.1](../../research_notes/E-P1%20lens%20ring/README.md#391-what-probe-25-can-measure-2026-12-26).
No lens whitelist or `60 01` enable. The probe asks `C1 02 00 00`.
Only a single nonzero function word qualifies for `C1 00 00 06`.
The 45mm v1.2 code predicts an empty reply list (`ST 6`, `LN 2`).
The 25mm v1.1 code predicts `LN 23` including checksum, too short for
the signed field even if the status word changes. Check those predictions
on the mounted lenses. A negative result covers these requests only.
Probe 25 adds no aperture or focus commands.

## 2026-12-22 — ringprobe24: continuous renewal and wake in A

[Camera test](../releases/e-p1-v2.7-ringprobe24-test.md) ·
[research §37](../../research_notes/E-P1%20lens%20ring/README.md#37-ringprobe24--continuous-renewal-and-wake-2026-12-22).
No cumulative window limit. Keep the per-window read, pass and
cleanup checks. After a clean `FG 2` stop in READY at matching focus,
require a physical half-press in restored live view, full release,
16 stable passes and both capability pages on the original serial.
Verify wake in A, no movement at rest, both directions after `WN 4`
and normal capture recovery. Manual P → A remains available.

## 2026-12-20 — ringprobe23: automatic return after a shot

[Camera test](../releases/e-p1-v2.7-ringprobe23-test.md) ·
[research §36](../../research_notes/E-P1%20lens%20ring/README.md#36-ringprobe23--return-after-release-2026-12-20).
Only an active `RS 2`, `FG 9` stop at matching focus qualifies.
After verified cleanup, require the same lens, both shutter contacts
released, idle A/plain S-AF, shooting UI and 16 consecutive passes
at one focus value. Recheck both pages and discard pre-shot motion.
Check the physical keys again at dispatch and before stepping. Sleep
remains a manual restart. Camera acceptance: two captures in A with
normal AF, no steps at rest and both directions working afterwards.
[Camera results](../releases/e-p1-v2.7-ringprobe23-test.md#camera-observation--2026-12-22):
brief `E`, then ready at `7`, one completed window and no errors.
Four windows completed (`8`, `WN 4`, clear acknowledged). The owner
confirmed automatic `7 → 9 → 7` on half-press and release in A.
The owner then confirmed both aperture directions after each of two
photographs without leaving A. Automatic recovery passed. The separate
20-cycle AF-only check and EXIF comparison remain open.
After extended sleep, `FG 2`, `FS = C0 = 0745`, `WN 3`, acknowledged
clear and no errors. The owner confirmed P → A restored `7`.

## 2026-12-20 — ringprobe22: manual restart after sleep

[Camera test](../releases/e-p1-v2.7-ringprobe22-test.md) ·
[research §35](../../research_notes/E-P1%20lens%20ring/README.md#35-ringprobe22--manual-restart-2026-12-20).
Record the failed shooting check and focus at interruption. After an
acknowledged stop on live-view loss, AF/release or mode change, or
four completed windows, allow a deliberate P → A restart on the same
lens with both capability pages rechecked. [Wake photo](../releases/e-p1-v2.7-ringprobe22-test.md#camera-observations--2026-12-20):
live view stopped, focus matched at stop, clear acknowledged. The
owner confirmed `F` in P, then `7` and renewed aperture control in A
without powering off. Manual restart after sleep passed.
After [one photo in A](../releases/e-p1-v2.7-ringprobe22-test.md#follow-up-normal-shooting),
the LCD stayed at `9`, `RS 2`, `FG 9` (release execution), `FS = C0 = 0287`,
later `C6 04DE`, `CH 0`, `OFF 02`, no errors. Probe 22 needs P → A here.

## 2026-12-20 — ringprobe21: beyond 48 steps

[Camera test](../releases/e-p1-v2.7-ringprobe21-test.md) ·
[research §34](../../research_notes/E-P1%20lens%20ring/README.md#34-ringprobe21--beyond-48-steps-2026-12-20).
Use the cumulative counts for diagnostics only. Check both
directions after 48 successful calls. Four guarded windows per boot.
The [first attempt](../releases/e-p1-v2.7-ringprobe21-test.md#camera-observations--2026-12-20)
showed manual focus in S-AF+MF with the probe still in state `0`.
The retry stopped at `RS 2` after 27 calls, with a possible shutter
touch. The owner then reported normal operation while awake, with
`9` at sleep. The total on the successful run remains unverified.

## 2026-12-20 — ringprobe20: renew after the first window

[Camera test](../releases/e-p1-v2.7-ringprobe20-test.md) ·
[research §33](../../research_notes/E-P1%20lens%20ring/README.md#33-ringprobe20--window-timing-2026-12-20).
Allow 1,536 LV passes per window. Verify that after `WN 1` the
ring responds again without leaving A or changing focus.

[Camera result](../releases/e-p1-v2.7-ringprobe20-test.md#camera-results--2026-12-20):
renewal passed. The last anticlockwise call was in window two,
matching focus and zero changes. The 48-call cap ended the session
before sleep. The owner confirmed normal wake, near/far S-AF and
body aperture dial operation after cleanup.

## 2026-12-20 — ringprobe19: resume after a pause

[Camera test](../releases/e-p1-v2.7-ringprobe19-test.md) ·
[research §32](../../research_notes/E-P1%20lens%20ring/README.md#32-ringprobe19--resume-after-a-pause-2026-12-20).
Discard an expired UI request and require fresh rotation. Test a
second clockwise turn after a pause, then anticlockwise, in A.

[Camera result](../releases/e-p1-v2.7-ringprobe19-test.md#camera-results--2026-12-20):
pause and restart passed. Eight clockwise and four anticlockwise
calls, f/4.5, focus readings matched. Early stop before renewal.

## 2026-12-20 — ringprobe18: live aperture steps

[Camera test](../releases/e-p1-v2.7-ringprobe18-test.md) ·
[research §31](../../research_notes/E-P1%20lens%20ring/README.md#31-ringprobe18--live-steps-2026-12-20).
Request individual item-4 steps **during** signed rotation in A.
Verify clockwise, stop and reverse within one active window. Check
the f-number, optical sharpness, clear and capture metadata.

[Camera reports](../releases/e-p1-v2.7-ringprobe18-test.md#camera-results--2026-12-20):
aperture reached f/4 and stayed there after reflash. The later LCD
shows state `9`, clear acknowledged, 63 reads and no aperture request.
The owner confirmed normal body aperture dial operation and reported
a rise to f/3.5 on the clockwise retry. The aperture stopped with the
ring and focus held, but turning again after a pause had no effect.
Anticlockwise also works; neither direction responds once the
displayed counters settle. At f/2.8 the LCD showed `AV 7` after
four next and six previous calls. Timeout ended the session.

## 2026-12-20 — ringprobe17: repeated clean windows

[Bench test and results](../../research_notes/E-P1%20lens%20ring/README.md#30-ringprobe17--repeated-windows-2026-12-20).
Repeat up to eight freshly gated, cleared windows per boot. Superseded
for camera testing by the requirement to respond during rotation.

## 2026-12-20 — ringprobe16: observed shooting loop

[Camera test](../releases/e-p1-v2.7-ringprobe16-test.md) ·
[research §29](../../research_notes/E-P1%20lens%20ring/README.md#29-ringprobe16--observed-shooting-loop-2026-12-20).
Require probe 15's measured caller `6F3BA231` and default table
`6F4B1988`. Report a different table as `AV C` with its address in
`RC`. Confirm a single A-mode change each way by f-number and EXIF,
with no optical focus movement.

[Hands off](../releases/e-p1-v2.7-ringprobe16-test.md#camera-results--2026-12-20):
f/2.8, isolated +1 ignored, `AV 0`, matching `0513` focus readings.
Clockwise: **f/2.8 → f/3.2** on the native A display, `AV RC 3 0`,
`UI CT 6F3BA231 7D0`, `CH 0`. Counterclockwise: **f/3.2 → f/2.8**,
`AV RC 4 0`, same caller and item, `C6 = C0 = 045C`, `CH 0`.
The owner confirmed both turns stayed in focus. The 17mm JPEG and ORF
both record f/3.2; reverse EXIF and controls remain.

## 2026-12-20 — ringprobe15: shooting UI receive

[Camera test](../releases/e-p1-v2.7-ringprobe15-test.md) ·
[research §28](../../research_notes/E-P1%20lens%20ring/README.md#28-ringprobe15--shooting-ui-receive-2026-12-20).
Observe `04020060` before the event filter. Only a wake returning to
the normal shooting loop can take a pending step. Report the caller,
item, age and separate timeout, focus and eligibility failures. Check
the actual f-number and sharpness before pressing the shutter again.

[Hands off](../releases/e-p1-v2.7-ringprobe15-test.md#camera-results--2026-12-20):
one isolated +1, `AV 0`, both focus readings `04F1`, f/2.8 displayed.
Clockwise: 62 negative, one positive, 65 absent. `AV 9`, `AG 0`,
`UI CT 6F3BA231 7D0`: wake delivered immediately to a different
receiver caller, no step, f/2.8.

## 2026-12-20 — ringprobe14: one aperture step

[Camera test](../releases/e-p1-v2.7-ringprobe14-test.md) ·
[research §27](../../research_notes/E-P1%20lens%20ring/README.md#27-ringprobe14--one-aperture-step-2026-12-20).
After a complete probe-13 window, request one stock UI step for item 4
if at least eight replies have one sign and at most one the other.
Verify zero at rest, opposite changes in A, body dial, AF and MF.
The native f-number and EXIF, not a stepper call, establish success.

[Hands-off result](../releases/e-p1-v2.7-ringprobe14-test.md#camera-results--2026-12-20):
one +1, no aperture request, 32 quiet post-clear reads, f/2.8 displayed.
The clockwise trial qualified with 79 negative and one positive reply,
but the final display still read f/2.8. The close-up confirms `AV RC 7 0`:
timeout or interruption before a reported UI step.

## 2026-12-20 — ringprobe13: payload-only reply checks

[Camera test](../releases/e-p1-v2.7-ringprobe13-test.md) ·
[research §26](../../research_notes/E-P1%20lens%20ring/README.md#26-ringprobe13--payload-only-checksums-2026-12-20).
Same commands and gates as probe 12. E068 resets its accumulator
before sending data, so require `12` for set and `02` for clear.
Check rest first, then opposite turns through the post-clear window.

[First photo](../releases/e-p1-v2.7-ringprobe13-test.md#camera-result--2026-12-20):
both transfers and windows completed. One `+1` with the ring untouched
(owner confirmed), 127 absent, then 32 absent after clear. Repeat the
hands-off baseline before choosing a threshold. The cause and
directional response are still open.

[First turn attempt](../releases/e-p1-v2.7-ringprobe13-test.md#first-turn-attempt):
no apparent refocusing, same totals as rest. Motion during the active
reads is unconfirmed. Begin turning in P and continue through A and
the post-clear window to remove the need to react to the display.

[Clockwise from P through A](../releases/e-p1-v2.7-ringprobe13-test.md#clockwise-from-p-through-a):
80 negative replies vs zero at rest, one positive, no recorded focus
change, 32 quiet replies after clear. Check for a positive majority
on the reverse turn and confirm optical stability in both directions.

[Counterclockwise from P through A](../releases/e-p1-v2.7-ringprobe13-test.md#counterclockwise-from-p-through-a):
62 positive and zero negative replies. **Signed rotation demonstrated
on the original 17mm 1.1 in plain S-AF.** Both turns held their starting
focus reading and had 32 quiet replies after clear. Owner confirmed
both stayed sharp. AF/MF controls remain open. The [stock dial trace](../../research_notes/E-P1%20lens%20ring/README.md#265-stock-dial-count-and-step)
also supersedes the event-only proposal in Stage A.

## 2026-12-20 — ringprobe12: signed rotation and removal on 1.1

**Camera result:** [rest test stopped before sampling](../releases/e-p1-v2.7-ringprobe12-test.md#camera-result--2026-12-20).
State `C`, no transport errors. The probe wrongly included the header
in the data checksum. This also affects the uninstalled probe 10.

[Camera test](../releases/e-p1-v2.7-ringprobe12-test.md) ·
[research §25](../../research_notes/E-P1%20lens%20ring/README.md#25-ringprobe12--original-17mm-v11-rotation-trial-2026-12-20).
One cold-start P → A trial, plain S-AF. Require the original lens
record and both probe-11 pages before the masked request. At most 128
active reads, one masked clear even after uncertain set delivery on the
same lens, then up to 32 post-clear checks on a normal completion.
Start with rest. Require opposite signs on separate turns without
optical movement, silence on continued rotation after clear, and stock
AF/MF controls. The original 1.1 setter is still an inference. Neither
transfer checksums nor a static screen alone prove the feature.

## 2026-12-20 — ringprobe11: original 17mm on firmware 1.1

The owner confirmed **lens 1.1**. Probe 10 requires 1.2 and was not
installed. The [official history](https://dl01.om-digitalsolutions.net/lens/1016/v1200/ENU/index02a.html)
documents clutch disable in 1.1 and a video C-AF change in 1.2. It does
not establish identical encoder control. No verified 1.1 image yet.

[Camera test](../releases/e-p1-v2.7-ringprobe11-test.md) ·
[research §24](../../research_notes/E-P1%20lens%20ring/README.md#24-ringprobe11--17mm-v11-ring-parameters-2026-12-20).
[Camera result](../releases/e-p1-v2.7-ringprobe11-test.md#camera-result--2026-12-20):
`FW 1100`, state `8`, `TX 2 ER 0`. W1 `20000001` and the two ring
parameters `0B0B / 0104` match the decoded 1.2 image. This confirms
the read layout on 1.1. It does not verify the 1.1 set/clear handler,
signed motion or stationary optics. Keep the 1.2 gate on probe 10.

## 2026-12-20 — ringprobe10: masked encoder subscription

[Camera test](../releases/e-p1-v2.7-ringprobe10-test.md) ·
[research §23](../../research_notes/E-P1%20lens%20ring/README.md#23-ringprobe10--masked-encoder-subscription-2026-12-20).
Original 17mm f/1.8 v1.2 only. In A/plain S-AF, require matching
identity, a fresh one-word `20000001` and a successful masked set transfer
before substituting up to 128 status reads. Request masked clear on
completion, failure or interruption, including uncertain set delivery.
Block writes after observed lens loss or replacement. No MF ring-on or
exposure command. The starting assumption is a cold lens on the E-P1;
the protocol has no demonstrated readback of the enable bit.

Deferred on the owner's 1.1 lens. Still need opposite signs, stationary optics, rest,
AF-only behaviour and normal controls after removal. This is not a
45mm protocol.

## 2026-12-20 — ringprobe9: replace timer reads and compare MF

[17mm camera test](../releases/e-p1-v2.7-ringprobe9-test.md): compare
rest and opposite turns in plain S-AF and user-selected MF under the
same bounded polling scheme. Only a fresh `20000001` permits substitution.
The original work item still receives normal status through the stock
parser. No forced ring-on or exposure adjustment. A positive MF control
alone is insufficient; require opposite signed results with stationary
optical focus in S-AF. See research §20.

[Camera results](../releases/e-p1-v2.7-ringprobe9-test.md#camera-results--2026-12-20):
three completed S-AF screens and two completed MF screens each show
128 accepted replies, all missing the dial field. Both MF screens show
focus variation and the owner confirmed normal MF movement. Neither
timer substitution nor ordinary MF was sufficient
for directional reporting. The P/MF screen is not an MF baseline.
The owner confirmed half-presses in P and then A before photo 7:
AF locked normally, but state `7` showed no latched interruption by the
photo. The final window state is unconfirmed.

## 2026-12-20 — ringprobe8: signed dial trial on the 17mm

[Camera test](../releases/e-p1-v2.7-ringprobe8-test.md): one window per
boot, fresh one-word `20000001` required. Up to 64 primary-link
`C1 00 00 06` polls while A/plain S-AF is idle. Compare separate rest,
CW and CCW windows, monitor C6 and optical focus, then check AF interruption.
No ring-on, private lens writes or exposure control. The owner confirmed
all four photos came from one power-on. They show the same completed
window with 64 absent dial values. The separate CW and CCW repeats each
show 64 absent values, C6 `035D`, CH 0. The AF control stopped after
five valid polls (`ST 9 ER 0`). No independent directional signal was
observed. [Post-trial research](../../research_notes/E-P1%20lens%20ring/README.md#19-why-the-lens-matters-after-ringprobe8-2026-12-20)
found no dial-specific enable in the matched E-P5 startup path. The
reference body selects private status instead of ordinary polling;
probe 8 interleaves them. Whether that matters is unknown. A stock MF
control could establish whether the 17mm ever reports turns in this
configuration, but only stationary-focus S-AF results qualify for exposure.

## 2026-12-20 — ringprobe7: one lens advertises the dial

[Camera results](../releases/e-p1-v2.7-ringprobe7-test.md#camera-results--2026-12-20):
both lenses answered `C1 02 00 00` on selector 0. The owner confirmed
photo 1 was the 17mm: ST 7, N 1, W1 `20000001`. Photo 2 (presumed 45mm): ST 6, N 0.
Both show `110A`, so recheck the actual reply on each boot before any
private poll. Only the first qualifies. Exposure control still requires
independent directional motion with stationary focus.

## 2026-12-20 — E-P1 transport analysis before ringprobe7

The E-P1 driver already handles the same command family on selector 0. Its
`6C04` timeout precedes the final command byte, so `ringprobe5b` cannot
establish a lens refusal. Both E-P5 1.8 and E-PM2 1.6 process the private
dial field. The E-P5 sign-extends an individual sample; an event alone does
not establish motion. The tail offset depends on the poll parameter.

Ringprobe7 used a single tagged inquiry with stock retries suppressed for
that request only. Require a complete, checksum-valid reply with a nonzero
count and first function word bit 0 before considering any private poll.
See [research §16](../../research_notes/E-P1%20lens%20ring/README.md#16-private-status-and-e-p1-transport-2026-12-20).

## E-P5 reference body — 2026-12-20

Both owner photos show **Body 1.7**, with **Lens 1.1** then **Lens 1.2**.
The requested order was 17mm f/1.8 then 45mm f/1.8; the screens do not name
the lenses. These are version readings, not a private-status test.

The E108 updater catalog offers 1.8 for a 1.7 body. The
[E-P5 release notes](https://dl01.om-digitalsolutions.net/ww/ud2/ENU/0001/1080/index08a.html)
list only a Panasonic H-ES200/H-ES50200 AF correction for 1.8. This does not
establish binary equivalence. No 1.7 image was available for comparison.
Keep 1.7 as the camera baseline; use the 1.8 analysis for protocol research
only. Verify the capability and extended status paths against a matching image
before relying on any body-specific addresses. Neither
[17mm](https://dl01.om-digitalsolutions.net/lens/1016/v1200/ENU/index02a.html)
nor [45mm](https://dl01.om-digitalsolutions.net/ww/ud2/ENU/0004/1011/index02a.html)
release notes establish independent ring reporting.

## 2026-12-20 research correction: the E-P5 query remains untested

**The `ringprobe5b` timeout does not exclude a private ring counter.** The probe copied the
E-P5's internal mode number, but E-P1 maps that number to a different operation and link
selector. E-P3 and E-P5 build `C1 02` for capability and `C1 00` for extended status on
selector 0. E-P1 builds `C2 E0` and `C1 E2` on selector 1. Only the former E-P1 request
was attempted. This supersedes the no-route conclusion in the historical rows below.

The 17-word copy found after `ringprobe6` is on the fallback path. A separate saved-record
match can skip the full inquiry. Zero `CAP N` is not a capability result. See
[research §15](../../research_notes/E-P1%20lens%20ring/README.md#15-startup-and-packet-identity-2026-12-20)
for evidence and next experiment. No new build or camera result in this research step.

## Reopened 2026-12-20: passive observation on E-P1

`ringprobe6` checks two gaps. Contrary to the earlier notes §14.9, the stock 0x40 parser
at 0x6F1D14F4 writes a full little-endian word to 0x601E77C4, like E-P5 0x7E1E6755
at 0x60526958. The E-P1 0x20 parser writes only a zero-extended halfword there.
Capture the original 0x40 value and count before parsing. Bit 22 selects a conditional
0x4F request on E-P5 (0x7E1E173B); it does not prove ring support.

On 0x45 capture the 30 payload bytes of the ordinary 0x0601 poll before stock parsing.
The stock class-1 event checks A4 bit 16 only after the gate check at 0x6F1CFCA8.
Count both edges with AF/release indicators, even with the gate down. No new transmissions.
The 6-byte and 10-byte jumps at 0x6F1D8AED and 0x6F1D8B66 replay argument setup and
return to the original calls at 0x6F1D8AF3 and 0x6F1D8B7C. No hook on 0x4B.
Minimum lengths 5/31 include checksum. Observer stack usage 4/28 bytes; state 88 bytes
at 0xAF33D900; display shadow 276 bytes at 0xAF33DA00. Only the dispatcher writes
the counters; display reads are live, so use settled photos. See
[camera test](../releases/e-p1-v2.7-ringprobe6-test.md). Exposure mapping still blocked.

## Historical decision 2026-12-10: no way found to read the ring in AF without the lens moving focus

**Superseded for the original 17mm 1.1 by ringprobe13 above.** The
historical passive and MF-drive tests did not request encoder reporting.

**Decision (owner, 2026-12-10): parked.** The feature needs the camera to learn that the lens ring was turned while the camera is in an AF mode, with the focus staying where it is (owner's requirement of 2026-12-09). With the owner's lens, the M.Zuiko 17mm f/1.8 (lens ID 0x110A), the E-P1 has no way to get that. The aperture side (posting dial-detent events, section 0) was never the problem and is untouched.

### What was tried, in order

| # | Question | How | Result |
|---|---|---|---|
| 1 | Does the lens report ring turns in S-AF by itself? | `e-p1-v27-probe1` (readout only), camera 2026-12-09; again in steps 3-4 of `ringprobe5` and `ringprobe5b`, 2026-12-10 | **No.** The lens position word `C6` does not change and no ring event arrives while the ring is turned in S-AF. The ring is silent until it is switched on |
| 2 | If the camera switches the ring on in AF (the stock "ring-on" lens command that MF uses), does the lens report turns? | `e-p1-v27-ringprobe2`, camera 2026-12-09 | **Yes, but the lens moves focus with the ring.** That is manual focus in AF, not a free control |
| 3 | Does another value of the command's one free byte (`mf_flg`: direction, "silent", undefined values 0x80, 0xFF) make the lens report without driving? | `e-p1-v27-ringprobe3`, camera 2026-12-09 | **No.** Focus moved for every value |
| 4 | Is the body or the lens moving the focus? Can the body hold the position, or lock the lens? | static study, lens ring notes sections 8 and 10 | The **lens** moves its own focus (the ring-event handlers in the body are UI only). Holding is blocked by the lens's single focus-action register (ring mode and "go to position" cannot both be active); no lock or drive-inhibit command exists |
| 5 | Does a newer body (E-P2, E-P3, E-P5) use a lens mode or field that reports the ring without focus drive? | static cross-body study, notes section 11 | **No such mode.** The ring-on packet is byte for byte the same in all four bodies and its documented meaning (E-P3 / E-P5 console text) is "MF". One different channel exists, in the E-P5 only: a ring counter the lens returns in its status replies after a "private functions" question |
| 6 | Does any other field of the lens packet do it? | static study, notes section 12 | No stock-sent value is a report-only mode (I, under about 10 % that one exists) |
| 7 | Does this lens answer the E-P5's private-functions question on the E-P1, and does it then return a ring count? | `e-p1-v27-ringprobe5` (camera 2026-12-10: sent nothing, our own extra gate condition was wrong) and `e-p1-v27-ringprobe5b` (camera 2026-12-10) | **The question was sent and the lens did not answer**: `AK 03 ER 6C04`, no reply bytes; the request timed out in the link state entered right after the command is sent (notes 14.11). No ring counter to poll. No lens fault afterwards, MF and AF unaffected |
| 8 | Snap-back: switch the ring on, let the turn move focus, then drive the lens back and use the turn for aperture (notes 10.2, rank 1; never built) | - | **Ruled out by the owner, 2026-12-10** (the focus visibly moves on every turn) |

After row 7 the studies have no report-only mechanism left for this lens on this body (notes 11.7 item 3); after row 8 there is no accepted body-side route either.

### Other bodies

E-P2: same code as the E-P1, same result expected. E-P3: same ring-on packet, no ring counter in its firmware. E-P5: the only body with stock code for the ring counter; whether the 17mm f/1.8 answers the E-P5 (which asks during its own start-up) and advertises a counter is unknown, and E-P5 firmware 1.8 receives the count and does nothing with it.

### What would un-park this

- **Another lens:** `e-p1-v27-ringprobe5b` shows `AK 02` and the answer words for any lens that does reply to the question; `W1` ending in an odd digit and `PL` rising means that lens has a ring counter. A one-minute camera check, no new build.
- **This lens on an E-P5:** a read-only build that shows what the stock E-P5 received from the lens (reply count 0x605289EC, function word 0x605289F4, ring sum 0x605290F8). Not built; no E-P5 build pieces were checked.
- **The clutch check of notes 12.6** (free, not done): photos of the `A4` word with the lens's focus clutch pulled back and forward. It tells whether the lens reports the clutch state; it does not report turns.
- **New protocol knowledge** (for example from lens firmware, notes section 13, stopped before the wire-level work; the lens update commands are out of scope by the owner's rule).
- The owner accepting snap-back after all.

### Where everything is

Builds and how to rebuild them: section "Builds: reproduce and rebuild" below (`probe1`, `ringprobe2`, `ringprobe3`, `ringprobe5`, `ringprobe5b`; each with its camera result). Research and byte-level evidence: `research_notes/E-P1 lens ring/README.md` sections 4-14. Camera results per build: `docs/releases/e-p1-v2.7-ringprobe*-test.md`, each with a "Result" section for the two probes of 2026-12-10.

## 0. Verdict

**Partly feasible, effort L, in three stages.** The aperture side is cheap and uses only stock code: post the dial-detent events the real control dial posts, and the stock handler steps the aperture, clamps at the lens limits, refreshes the UI and writes the EXIF. The ring side is not provable statically: in S-AF the stock firmware never switches ring reporting on, and I cannot tell from the bytes whether the lens then sends ring data at all. So: **stage P** (probe, numbers on screen) decides go / no-go; **stage A** (feature as a build constant, the build is the opt-in); **stage B** (menu setting). If the probe shows no usable ring signal in A + S-AF, the result is the documented no-go the issue asks for (AC1), stock behaviour intact.

### Camera result 2026-12-09 (`e-p1-v27-ringprobe2`) and owner answers

- After ring-on (`0x6F23D886({256, dir})`) in A / S with S-AF, the lens reports the ring (CHG up, NBUSY flat) **and focus moves with the ring** (owner). Real shot, card write, power cycle fine. No magnifier appeared (E72 = 1 on ring turns).
- **Consequence:** ring-on alone gives "focus by ring in AF" (S-AF+MF-like), not aperture / shutter. For the aperture / shutter / shift / comp values the ring must be reported **without** the lens moving focus: open question R1 (below), research queued.
- **Owner decision 2026-12-09:** the MF magnifier on a ring turn in AF is a choice in the FOCUS RING list, not fixed.
- Bug to fix in the feature: re-send ring-on after any change of mode / AF mode (A→S left it off, the probe's done flag stayed set).
- **R1 (U):** does any ring-reporting mode leave focus alone? Candidates: cmd 259 (sub 3), the direction byte value, a lens-side flag in the type 6 packet, or blocking the body's focus-drive response to the ring event.
- **R1 answer (static, 2026-12-09, `research_notes/E-P1 lens ring/README.md` section 8):** the lens moves its own focus, not the body (I, strong). Ring-on is a lens-parameter packet with `fcs_act_mode` = 6 (0x6F1DBA35) and `mf_flg` = the direction byte; the ring-event handlers are UI-only (V, direct calls) and no body code sends a focus move in response (V), so no branch can be skipped. 259 is the same code as 256 (V, 0x6F1DBA20). Open: whether another direction-byte value, a hand-built 0xFE-mode packet, or a lens-class-1 flag (state word bit 0x10000) gives report-only (U): probe P-a (direction byte +2) first, then P-b (section 8.3), after re-reading the ringprobe2 photos for A4.
- **Probe P-a built (2026-12-09): `e-p1-v27-ringprobe3`** (`research_notes/E-P1 lens ring/README.md` section 9, owner test `docs/releases/e-p1-v2.7-ringprobe3-test.md`): ring-on with another `mf_flg` byte by mode (A `get(0x8481)+2`, S `0x80`, M `0xFF`, P off), readout of the byte sent, the lens ID and the lens record words; also fixes the A -> S re-send, sends on the 12th pass and sets TakeFcs +6 after the 256 returns. Simulator-tested, not flashed. Waiting for the camera: does any byte give C6 reports with no focus move?
- **R2 (2026-12-09, owner: ring must not move focus in AF):** static study in `research_notes/E-P1 lens ring/README.md` section 10: hold is blocked by the lens's single focus-action register, no lens lock exists; recommended body-side route = snap-back (257, stock absolute move `0x6F263F06`, 256) as probe `ringprobe4` (to build).

## 1. Goal and acceptance (from the issue)

Use the focus-by-wire ring of a native electronic MFT lens as a virtual aperture control in A mode with S-AF; default = stock focus behaviour; MF and S-AF+MF stay stock; no arbitrary diaphragm commands; no global suppression of focus events.

| Id | Criterion (issue AC) | Pass if |
|---|---|---|
| AC1 | A real ring event, distinct from AF lens movement, or a documented blocker | Probe table (section 7, P5-P9) filled in with photos; verdict written to `research_notes/E-P1 lens ring/README.md` |
| AC2 | A + S-AF: ring changes aperture in the intended direction and step; clamps at the ends, also after zoom or lens change | Section 7, A3-A7 |
| AC3 | AF without ring turn never changes aperture; AF and body dial still work | A8-A10: 20 AF cycles, aperture unchanged; dial still steps aperture |
| AC4 | MF and S-AF+MF keep native focusing; mode switch, lens removal, power cycle, menu, playback, half and full press leave no stale mapping | A11-A16 |
| AC5 | Default, reset, unsupported lens, feature off = stock ring behaviour; tested lens list published | B-stage tests; lens list in README |
| AC6 | Screen aperture, real exposure and EXIF agree; full RAW/JPEG decode; film burst guard kept | A17: `tools/photo_check.py` 0 errors, EXIF FNumber = screen |
| AC7 | Hashes, hooks, event evidence, results recorded; recovery and regression gates pass | `bodies/e-p1/NOTES.md` test log; `docs/camera-checklist.md` rows 1-13 |
| AC8 | Settings regression check for each probe, fix and integrated build before staging or merging | Compare the exact candidate with the accepted baseline as below. Record all differences, including unknown IDs. |

### Settings validation for every E-P1 ring test

Use the latest accepted E-P1 2.7 beta as the control. Record both pins,
mode, starting settings and inputs. Define the expected changes before
running the candidate. Take two idle readings, then compare before, action,
cancel and reload or restart on both images. Match the same checkpoints
across builds. For an active ring, verify the intended aperture step and
reverse, no step at rest, during AF alone or at the limit, and no stale
step after wake. For a passive observer expect no settings changes.

Check current and user values for aperture 4, FOCUS RING 55, Fn 71,
Picture Mode 174 and their neighbours. Include focus mode 36, S-AF+MF
115, ISO 9, Auto ISO 175/271/273, aspect 396 and IS 429. Exercise Fn
with Picture Mode and verify back without moving, back after moving and
confirmation separately. When assignments are configurable, test saving,
cancelling and restarting in each supported mode with the other modes
unchanged. Retain all physical lens, capture, startup and recovery checks.

Use `camera/pen_camera.py snapshot e-p1` and `check` from the main
checkout. Require an exact reviewed transition for every value of every
row. If complete reports are unavailable, assert the actual emulator
getters or bank reads and list the IDs, results and gaps in the test notes.
Never supply missing rows or infer flash persistence from a user value.

**2026-12-30:** `e-p1-v27-beta1` (`077f4fb7…`) vs `e-p1-v27-ringprobe29`
(`8254164f…`): 17/17 matching emulator checkpoints, no passive changes,
only 174 changed on a picker move, and RAM reload matched. Hardware restart
is unverified. [Commands, exact transitions and limits](../releases/e-p1-v2.7-ringprobe29-test.md#offline-settings-comparison--2026-12-30).

Non-goals (issue): physical aperture-ring lenses, lens firmware changes, manual lenses, other bodies, movie, LUT editing. Not in v1: shutter in S, program shift in P, aperture in M, Fn toggle (section 8).

## 2. How stock works (facts to reuse, do not re-derive)

### 2.1 Ring reporting

| Fact | Address | Label |
|---|---|---|
| Lens poll-reply handlers call the compare function 0x6F1CFC38 (callers 0x6F1DC325, 0x6F1DC7EA). It compares byte 0x601E75A8 with its last value 0x601E9B3E and, if different, posts event **0x04060051** (post sink 0x6F1CFEA2, site 0x6F1CFC47) | 0x6F1CFC38 | V |
| Same function: if gate halfword **0x601E9B36 == 1**, and the lens-class predicate 0x6F1D11F8(0) == 0 with halfword **0x601E75C6** differing from the last value (0x601E9B40) by more than 1 (or predicate 1 and bit 0x10000 of word 0x601E75A4), and halfword 0x601E9B38 == 0: posts event **0x04060053** (site 0x6F1CFD04). 0x601E75C6 is then copied to 0x601E9B40 | 0x6F1CFCA8-0x6F1CFD1B | V |
| Gate setter `0x6F1CFB49(d0)`: stores 0x601E9B36; if it was 0 and the new value is 1, sets 0x601E9B38 = 1 (suppresses the first event). Reader 0x6F1CFB6A. Direction byte store 0x6F1CFB73 -> 0x601E9B3A, reader 0x6F1CFB7C | 0x6F1CFB49 | V |
| Lens command opcode **0x60** (halfword 96 at packet +0). Sub 1: packet type 6, byte 22 = direction, `0x6F1CFB49(1)`. Sub 2: type 0xFF, `0x6F1CFB49(0)`. Sub 4: type 0xFF or 6 by `0x6F1CFB6A`. Anything else: error event 0x14000087-class path (0x6F1DBAE7) | lens task 0x6F1DB9C6 (cases 0x6F1DBA30, 0x6F1DBA6B, 0x6F1DBAAB) | V code, I meaning ("ring reporting on / off") |
| The packet is built by `0x6F23D886(a0 = {u16 cmd, u8 dir})`: cmd 256 -> sub 1, 257 -> sub 2, 259 -> 3, else error 10017. It queues a type-17 message and blocks on a reply flag with timeout -1 (0x6F23D8E5) | 0x6F23D886 | V |
| `take_focus_manual` (0x6F20ED53) sends cmd 256 only if TakeFcs +1 == 1 (MF) or +2 == 1 (S-AF+MF) (else jump 0x6F20EEC9). Direction = `get(prm 0x8481)` at 0x6F20EDA8 / 0x6F20EE0A / 0x6F20EE68 / 0x6F20EEFF (each `call 0x6F1C0401,[d2,d3],12` at 0x6F20EDB1 / 0x6F20EE13 / 0x6F20EE71 / 0x6F20EF08, then `movbu d0,(22,sp)`) | 0x6F20ED53 | V |
| **So with A + S-AF the gate 0x601E9B36 is 0 and no ring event is posted.** Whether 0x601E75C6 still follows the ring then | - | **U** |
| What 0x601E75C6 is (ring count, or lens focus position that also moves in AF): copied to the lens state record +34 (0x6F1D2138-0x6F1D214B); the record dump prints FC_ENC at +50 | 0x6F1D2D4D | I / **U** |
| Direction preference: row FOCUS RING = setting 55, prm **0x8481**, values 0/1, Custom Menu A (group A item 6). The byte goes into the lens command, so the lens probably applies it | menu.md; 0x6F1DBA8C | V route, I effect |
| Consumers of the two events: `{0x04060053, 1, 0x6F3C9344, 0}` at 0x6F4B1E28 (enter MF Assist: reads setting 417 at 0x6F3C9366, sets state 40 -> 11); `{0x04060051, 1, 0x6F3C93D8, 0}` at 0x6F4B2868 / 0x6F4B2BB8 (leave). 0x6F4B3538/0x6F4B3540 table has other handlers (0x6F3B9DE6, 0x6F3BDA29) | tables | V |
| No per-turn callback; lens poll dump 0x6F1D2D4D is a debug path | `focus-af.md` Q2 | V |

### 2.2 Dial and aperture

| Fact | Address | Label |
|---|---|---|
| Dial detent events: 0x02030040, 0x02030041, 0x02030042, 0x02030043 (table `{event, aux}`: 0x20000, 0x10001, 0x10102, 0x10103) | 0x6F2DC254 | V |
| Poster: jog table at 0x601E597C (28 B entries, queue id at entry +12 = word 0x601E5988); `0x6F1C112D(count, kind)` builds `0x0200 | kind << 16 | code`; `0x6F1C1170(d0 event, d1 queue id)` queues it (`call 0x6F1A04C5`); called as `call 0x6F1C1170,[d2,a2],44` | 0x6F1C10DE, 0x6F1C1170, 0x6F1C11C4 | V |
| Live-view main state table has records `{0x02030040..43, 1, handler, 0}` -> 0x6F3BE84C / 0x6F3BE85D / 0x6F3BE86E / 0x6F3BE87F, all into 0x6F3BE890 | 0x6F4B3CBC | V |
| 0x6F3BE890 reads mode `get(35)`, maps (mode, event) to a dial-function setting with 0x6F3B9042 (lists `{u16 mode, u16 setting}` at 0x6F4B15C4 for events ..40/..42 and 0x6F4B15E4 for ..41/..43): P 107 / 108, **A 111 / 112**, S 109 / 110, M 113 / 114; movie 76 = P-like, 77 = A-like | 0x6F3B9042 | V |
| Defaults of those settings (decoded info table): 107, 108 = 123; 111, 112 = **4**; 109, 110 = 5; 113 = 5, 114 = 4. Function descriptors (36 B, pointer array at 0x6F465B1C, ids 4 / 5 / 123 at 0x6F464628 / 0x6F46464C / 0x6F464694). Reading: 4 = aperture, 5 = shutter, 123 = program shift (fits M: dial 1 shutter, dial 2 aperture) | `ep1-menu/info.txt` (research scratch), descriptors | V data, I meaning |
| The event selects a dial. Its signed count is read and cleared separately (`+22` minus `+20`); posting a bare event supplies no turn. | 0x6F35446B → 0x6F1C0F2E | V |
| For resolved function 4, the adjusted count's sign selects the next / previous stepper, followed by a common update. | 0x6F37AB46–ABAE → 0x6F394534 / 0x6F39445D then 0x6F395584 | V |
| App event poster used by v25's Fn menu | 0x6F34ABFA | V |
| Mode codes (setting 35 / prm 0xC011): P 3, A 4, S 5, M 6 | `E-P1 art filters in PASM/README.md`, 0x6F4B15C4 | V |
| Focus mode prm **0xC021** (0 S-AF, 1 MF, 2 C-AF), S-AF+MF prm **0x8DE1** == 1; live-view flag **0x601F79AD**; getter `fw_get` = 0x6F1C0401 (d0 prm, a0 0, d1 0); setting-id getter 0x6F34CA1E | `focus-af.md` | V |
| Release / AF state candidates (print order of `app_control_release` dump 0x6F360AA5-0x6F360B2A): halfword 0x6023EC70 (g_take_ready_mode), byte 0x6023EC72 (g_mf_operetion_receptionist_flag, set by the MF Assist handler), halfword 0x6023EC74 (g_af_status), byte 0x6023EC76 (g_take_ready_exec_flag); all cleared by 0x6F35FF30 | - | V addresses, I meaning, idle = 0 is **U** |
| Lens present: u16 table 0x601E9830[lens] != 0 (fovea getter 0x6F1CF5F7) | `E-P1 E-P2 fovea port` | V code, I meaning |

## 3. Design

### Stage P: probe `e-p1-v26-ringprobe` (from `builds/e-p1-v26-s0.json`, camera-passed)
New C `ring_probe()` called from `s0_lv` before `_s0_tick`. It draws on the s0 overlay plane (own 5x7 font: digits and A-Z are enough for hex) a block of hex values, refreshed each pass: 0x601E75C6 (u16), 0x601E75A8 (u8), 0x601E75A4 (u32), 0x601E9B36, 0x601E9B38, 0x601E9B3A, 0x6023EC70, 0x6023EC72, 0x6023EC74, 0x6023EC76, `fw_get(0xC011)`, `fw_get(0xC021)`, `fw_get(0x8DE1)`, plus max |delta| of 0x601E75C6 since power-on and a count of passes where it changed. **Reads only; no write to the camera, no post, no lens command.** Size budget 1,024 B.

**As built (2026-12-08): `e-p1-v27-ringprobe`** (2.7 work, FIRMWARE still BODY 2.6), `research_notes/E-P1 lens ring/` (README = screen, patch table, owner test script, go / no-go). Differences from the text above: two calls, `ring_sample` before `_s0_tick` (every live-view pass: counters) and `ring_draw` in the branch where the tick owns the plane (so peaking never sees a plane it did not draw); 12 lines (also TakeFcs +0..+3 / +9, 0x601E9B40, signed last change and sum, max change idle vs busy, counts of C6 changes / changes > 1 / A8 changes / changes while busy; counters restart when mode, focus mode or S-AF+MF changes); 1,644 B code (1,024 B was too small for a 301-B font plus formats), 28 B state, a 312-B not-loaded shadow of the drawn text at 0xAF33D800 (stage-B menu space, unused by P). Fallback D1 is not in this build: it is the next probe. **As built (2026-12-09): `e-p1-v27-ringprobe2`** = this probe + fallback D1 (the stock `0x6F23D886({256, get(0x8481)})` once per entry in A / S with S-AF, the 257 for P / M; MF, S-AF+MF, C-AF and leaving live view left to stock's `mode_update` / `mode_end`), readout also in MF with PEAKING; camera result of probe1 (2026-12-09: ring reported only after ring-on) is why. Evidence, screen, tests: `research_notes/E-P1 lens ring/README.md` section 7; owner test `docs/releases/e-p1-v2.7-ringprobe2-test.md`.

### Stage A: `e-p1-v26-ringav` (feature as a build constant)
**Historical proposal, not an implementation recipe.** Use the private
signed samples, never C6 deltas or MF drive. Events 40 and 41 are
different dials, not opposite directions. See §2.2 above.

`ring_tick()` in the same hook. State: `last` u16, `valid` u8, `acc` s16, `idle` u8 (64 B reserved). Per pass:
1. Gates, all must hold, else `valid = 0; acc = 0; return` (no post): lens present; `fw_get(0xC011) == 4` (A); `fw_get(0xC021) == 0` and `fw_get(0x8DE1) == 0` (S-AF, not +MF); `*(u8*)0x601F79AD == 1` (live view); display gates of s0 (`0x6025D328 == 60`, `0x60266769 != 0`, LCD, gate 0x6F5220CB == 0 as in `s0_tick`); idle: 0x6023EC70, 0x6023EC74, 0x6023EC76 all 0 (**U**, check with probe).
2. `cur = *(u16*)0x601E75C6`; first pass after a gate fail only sets `last`.
3. `d = (s16)(cur - last)`; `|d| > JUMP_MAX` -> `acc = 0` (treated as AF / lens change, not a turn); `d == 0` -> `idle++`, after `IDLE_MAX` passes `acc = 0`.
4. `acc += SIGN * d`; `n = acc / COUNTS_PER_STEP` (toward zero), `acc -= n * COUNTS_PER_STEP`, `n` capped to +-`MAXPOST` (3) per pass.
5. For `|n|` times: post event `0x02030040 + (n < 0)` through `0x6F1C1170(event, *(u32*)0x601E5988)` (alternative `0x6F34ABFA`, D4). Stock then does the step per the user's DIAL FUNCTION for A (default 4 = aperture), the clamp, the UI and EXIF.
Constants `COUNTS_PER_STEP`, `JUMP_MAX`, `IDLE_MAX`, `SIGN`, event base: **U**, fixed by the probe and the first A test (D2, D3).
Fallback (D1) if the probe shows no ring data in S-AF: send the ring-on command ourselves (`0x6F23D886({256, dir})` on entering the gates, `{257}` on leaving). Blocks on a reply with timeout -1 and the lens may then also drive focus from the ring: only after a separate probe, otherwise no-go.

### Stage B: menu setting (persisted)
No unread setting id is left for a new row (specs #49 / #50, V). Proposal: extend the existing FOCUS RING row (setting 55, prm 0x8481, 1 byte, default 0): values 2 and 3 = ring is aperture (normal / reversed). Stock rows 0 / 1 unchanged. Everything the row needs already exists and is extended the way `research_notes/E-P1 focus peaking/stubs/stageB_menu_row.py` extends setting 264:
- value record (20 B at 0x6F4A4BC0, stock `3700 8000 4cfc496f 00000000 0200 0100 0001 0000`): `n` 2 -> 4, pointer 0x6F49FC4C -> new list `[0,1,2,3]` (4 B);
- op-52 table entry 17 at 0x6F460F70 `{0x37, 0x6F45F8F4, 2, 0x6F36331E}`: list `{1,0,320}{1,1,321}` -> 4 records `{1,2,E2}{1,3,E3}`, count 2 -> 4;
- pop-up element 256 (two value rows at y 86 / 118, images GUI 790 / 791): copy with 4 rows (layout of the 4-entry pop-up in `menu.md`);
- two new value elements E2, E3 (copies of 320 / 321 with other GUI ids). **No element id is verified free** (536, 537, 1239-1244 are taken by v24 / v25 / PEAKING, 3884-3934 by table 0x6F4619BA, per #66): D5.
- the direction byte sent to the lens must stay 0 / 1: retarget the 4 getter calls (0x6F20EDB1, 0x6F20EE13, 0x6F20EE71, 0x6F20EF08, 7-byte `dd rel32 regs frame`, rel32 only) to a thunk in our run: `add -4,sp; call 0x6F1C0401,[d2,d3],12; and 1,d0; add 4,sp; ret [d2,d3],12` (pattern of the stage-0 thunks; needs a simulator test). The two other 0x8481 immediates (0x6F27C3B2, 0x6F27C415) look like change-notification registrations (I, not examined; check before build).
- `ring_tick` reads `fw_get(0x8481) >= 2` as the enable and `== 3` as the reversed sign.

## 4. Patch sites and new code

Stage P (`e-p1-v26-ringprobe`) and stage A (`e-p1-v26-ringav`) start from the ops of `builds/e-p1-v26-s0.json` (195 ops). Replace exactly two s0 ops; everything else verbatim.

| # | Address (block-0 offset) | Stock / base bytes | New | Size |
|---|---|---|---|---|
| 1 | s0 `.text` op, 0x6F334200 (0x1A2DE0), 843 B in s0 | base = s0 build's op (relinked) | relink of `s0.c` + `entry.S` where `s0_lv` gets `call _ring_probe,[],0` (P) or `call _ring_tick,[],0` (A) **before** `call _s0_tick,[],0` (d0 of the tick decides the peaking call, so the new call must not sit between them); about +6 B | 843 -> about 849 B, inside the 0x6F334200-0x6F339E00 budget of s0 |
| 2 | 0x6F33D000-0x6F33D5FF (0x1ABBE0) | 0xFF x N | `.text` + `.rodata` of `ring.c` (P: <= 1,024 B; A: <= 1,536 B) | budget 1,536 B |
| 3 | 0xAF33D7C0-0xAF33D7FF (uncached alias of 0x6F33D7C0, 0x1AC3A0) | 0xFF | `.data` of `ring.c`: `valid`, `last`, `acc`, `idle` initial values as explicit ops (no `.bss`) | 64 B |
| 4 | stage B only: 0x6F33D800-0x6F33DBFF (0x1AC3E0) | 0xFF | value list (4 B), op-52 list (48 B), pop-up (about 360 B), two elements (48 B each), the thunk (12 B), 4 retargeted calls | 1,024 B |
| 5 | stage B only: 0x6F4A4BC0 (0x3137A0) | `37 00 80 00 4c fc 49 6f 00 00 00 00 02 00 01 00 00 01 00 00` | n = 4, new pointer | 20 B |
| 6 | stage B only: 0x6F460F70 (0x2CFB50) entry (op-52) and its list pointer / count | `37 00 00 00 f4 f8 45 6f 02 00 00 00 1e 33 36 6f` | list pointer, count 4 | 16 B |
| 7 | stage B only: the element-table slots of 256 (pop-up), E2, E3 | stock pointers | new element addresses | 4 B each |
| 8 | stage B only: call rel32 at 0x6F20EDB1+1, 0x6F20EE13+1, 0x6F20EE71+1, 0x6F20EF08+1 (offsets 0x7D991, 0x7D9F3, 0x7DA51, 0x7DAE8, +1) | `dd 50 16 fb ff c0 0c` form (rel32 to 0x6F1C0401) | rel32 to the thunk | 4 B each |
| 9 | stage B only: block 1 English texts or icons for the two values | - | none if existing icons are reused (D5) | - |

Note: the builder computes offsets as `addr - 0x6F191420` and asserts every range is 0xFF in stock and in every `builds/e-p1-v26-*.json` op list.

**Free-space claim of this spec: 0x6F33D000-0x6F33DBFF (3,072 B) and RAM 0xAF33D7C0-0xAF33D7FF.** Checked 2026-12-08: 0xFF in stock (free run 0x6F32E3B2-0x6F341FFF); not used by any `builds/e-p1-v26-*.json`; not claimed in `docs/specs/` (claims seen: 0x6F334200-0x6F339E00 shared by #17 / #42 / #49, #48 0x6F336000-0x6F3361FF, FL-08 0x6F33A000-0x6F33A0FF, aspect 0x6F33A100-0x6F33B800, screen aids 0x6F33B800-0x6F33C800 and 0x6F1B5F00-0x6F1B6CF0, #66 0x6F332B00-0x6F3331FF, #119 0x6F1B7000-0x6F1B8FFF, #10 / #41 state 0xAF1B1F1x, #42 state 0xAF339E10+). Please add this range to the clash list in `docs/specs/README.md`.

## 5. Build specs and builder

| Build spec (new files, never edit an existing one) | From | Adds |
|---|---|---|
| `builds/e-p1-v26-ringprobe.json` | ops of `e-p1-v26-s0` | rows 1-3, probe `ring.c` |
| `builds/e-p1-v26-ringav.json` | ops of `e-p1-v26-s0` | rows 1-3 with `ring_tick` (stage A, constant on) |
| `builds/e-p1-v26-ringav-menu.json` | `e-p1-v26-ringav` after its camera pass | rows 4-9 (stage B) |

Builder `research_notes/E-P1 lens ring/build_ring.py`, sources `src/ring.c`, `src/ring.ld`, `src/entry.S` (copy of stage 0's with the one added call), tests `test/`. Pattern: `research_notes/E-P1 screen aids/build_sa.py` (asserts every stock byte, ranges, no overlap) and `research_notes/E-P1 2.6 stage 0/build_s0.py` (link, `tools/elf_ops.py`). Toolchain: `build/toolchain` (GCC 16.2.0, flags of stage 0). No pin until the camera passes; then pin the sha256 as for the other v26 specs.

## 6. Unit tests, mutation, CRAP

- Simulator (`mn10300-elf-run`, harness like `research_notes/E-P1 2.6 stage 0/test/run.sh`): the real `ring.c` with fakes of `fw_get` (0x6F1C0401), the poster (0x6F1C1170) and memory cells for 0x601E75C6 etc., entered the stock way. Cases: every gate false posts nothing and clears `acc`; first pass only sets `last`; positive and negative deltas; u16 wrap (0xFFFE -> 0x0002 = +4); `|d| > JUMP_MAX` ignored; accumulation: the sum of posted steps times COUNTS_PER_STEP plus `acc` equals the sum of deltas; the per-pass cap; `idle` reset; sign constant; stage B: thunk returns `get & 1`, `get == 2 / 3` enable and reverse; registers d2 / d3 / a2 / a3 preserved.
- pytest `test/test_build_ring.py`: op list equals the s0 list in every op but the two replaced; new ranges inside the claim and 0xFF in stock; `jmp` / `call` bytes; no overlap with the reserved ranges above; stage B edits assert their stock bytes (rows 5, 6, 8).
- Mutation (CLAUDE.md rule): `mutmut` on `build_ring.py` (target >= 90 %, every survivor triaged); throwaway text mutator on `ring.c` operators and constants (as for `s0.c`: 93 mutants, 85 killed) with the simulator tests as the oracle; every survivor listed as missing test or equivalent.
- CRAP (threshold 30, `comp^2 * (1 - cov)^3 + comp`): `ring_tick` complexity <= 10 (split gates into `ring_gates()` and the arithmetic into `ring_steps()`); builder functions from coverage.py branch data and radon. Report the numbers.

## 7. Camera test plan (each step has a pass / fail)

Setup: the stock file first (README flashing steps), then each build alone. Native electronic MFT lens (note the model), A mode, face detection off. Photograph or video the screen for every probe reading.

| # | Do this | Pass if |
|---|---|---|
| P1 | Flash `ringprobe`; FIRMWARE | BODY 2.6; start-up as v25 |
| P2 | A mode, S-AF, live view, ring still, 10 s | Values stable; note all |
| P3 | Turn the ring slowly CW 5 detents, then CCW 5 | Record whether 0x601E75C6 changes, per detent, sign; max delta |
| P4 | Fast turn both ways | Record deltas, wrap, jumps |
| P5 | Half-press, let AF run, ring still | Does 0x601E75C6 change in AF? (AC1) |
| P6 | Ring turn during and after AF lock (S-AF) | As P3 |
| P7 | MF, then S-AF+MF | Gate 0x601E9B36 reads 1 in MF (expected); same deltas as P3 |
| P8 | Zoom the lens, change lens, remove lens | Which cells change; no hang |
| P9 | Second lens if available | Same table |
| P10 | Verdict | Go: in S-AF the ring moves 0x601E75C6 with a stable sign and AF does not (or is separable by 0x6023EC7x / jump size). No-go otherwise: write the blocker (AC1) and stop |
| A1 | Flash `ringav` | BODY 2.6, normal start |
| A2 | A mode, S-AF, turn the ring one detent | The aperture changes one step (or `COUNTS_PER_STEP` counts); direction as intended (else D2: flip constant, new build) |
| A3 | Turn through the whole range both ways | Clamps at the lens minimum and maximum; no wrap; no beep or stall |
| A4 | Zoom a zoom lens, repeat A3 | Limits follow the new focal length |
| A5 | Fast turns | Steps follow the turn, at most 3 per pass; no stuck aperture, no queue backlog after stopping |
| A6 | Change lens, power cycle | Works again after the first lens poll; no stale step |
| A7 | Body dial in A | Still steps the aperture |
| A8 | 20 AF cycles (half-press, release) with the ring untouched, then 20 with the camera moved | Aperture never changes |
| A9 | Half-press held, turn the ring | No aperture change during AF / hold (as gated) |
| A10 | Shutter full press, burst off | One photo, aperture as shown |
| A11 | MF (switch AF/MF): turn the ring | Focus changes as stock; aperture unchanged |
| A12 | S-AF+MF: AF lock, then ring | Focus changes as stock; aperture unchanged |
| A13 | Switch A -> P/S/M/ART/iAUTO | Ring does nothing to aperture; stock behaviour |
| A14 | Open MENU, playback, Live Control, then back | No stale step or state |
| A15 | Magnify x7 / x10, movie button, HDMI | No hang, no aperture change |
| A16 | Peaking MF, zebra, overlay text of other builds if merged | Unchanged |
| A17 | Three shots at three apertures, RAW+JPEG; copy the card; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"` | 0 errors; EXIF FNumber equals the screen value |
| A18 | Regression: `docs/camera-checklist.md` rows 1-13; film burst guard (row 6) | All pass |
| B1-B8 | (stage B) Row values 0 / 1 behave as stock (FOCUS RING direction in MF); 2 / 3 enable the ring aperture; pop-up shows 4 entries; power cycle keeps the value; MENU reset gives 0; direction byte seen by the lens stays 0 / 1 (MF direction unchanged with values 2 / 3 in MF: **U**, what MF does with 2 / 3); Custom Menu A rows 1-7 and wrap-around as before | each as written |

## 8. Dependencies and follow-ons

- Same mechanism, later builds: S (shutter, function 5, events ..40/..42 or ..41/..43 per 0x6F4B15C4 / 0x6F4B15E4), P (program shift), M (aperture = second dial: events ..41/..43). Needs one mode check each; not in v1.
- #35 (dial assignments): the ring follows whatever DIAL FUNCTION says for A; if the owner sets another function, the ring does that. #37: this work does not touch the Fn or button assignments. #28 / #50 / #51 / #66 (Fn values): a future "Fn toggles ring function" needs their shared Fn-value builder; not in v1. #11 / #7: regression gates and photo checks.
- `s0_lv` is edited by #17, #42, #49, #51 as well: this spec adds one call; the final order is fixed when #49's compositor tick exists (D6).

## 9. Decide before build

| Id | Decision | Options / what settles it |
|---|---|---|
| D1 | Does the lens report ring turns in S-AF without the ring-on command? | Probe P3-P6. If no: fallback command (blocks; lens may drive focus) or no-go |
| D2 | Which of 0x02030040-43 is CW, and which direction closes the aperture | First A test; constants `EVBASE`, `SIGN`; rebuild if wrong |
| D3 | `COUNTS_PER_STEP`, `JUMP_MAX`, `IDLE_MAX` | From P3 / P4 numbers (counts per detent, AF jump size) |
| D4 | Post path | `0x6F1C1170(event, word 0x601E5988)` (the jog task's own call, preferred) or `0x6F34ABFA` (used by v25 from the app task); posting from the mov task context is **U** (hang risk): test in A2 |
| D5 | Menu: extend FOCUS RING (setting 55, Custom Menu A, no new setting) or a new row in Custom Menu B (no free setting found); two free element ids and icons / texts for values 2 and 3 | Owner choice; candidates for ids: 600 / 601 (dormant row of setting 266, claimed pending in #66), empty-list ids 4003 / 4005 / 4014 (use by the Fn picker not checked), or reuse elements 320 / 321 (two values look alike) |
| D6 | Order inside `s0_lv` with #17 / #42 / #49 / #51 | Merge after those specs build; this spec only inserts one call |
| D7 | Idle gate: are 0x6023EC70 / EC74 / EC76 all 0 in A + S-AF live view and non-zero from half-press to shot | Probe P2, P5 |
| D8 | Whether the lens-present test 0x601E9830[0] is right | Probe P8 |
| D9 | Stage B before or after a camera pass of stage A | Recommended: after |

## 10. Risks and rollback

| Risk | Effect | Mitigation |
|---|---|---|
| No usable ring signal in S-AF | feature not buildable | documented no-go, stock intact (AC1) |
| AF looks like a ring turn | aperture changes in AF | gates (D7), jump limit, probe P5 |
| Post from the mov task | hang or lost event | D4; stage A has no settings written, so a power cycle clears everything |
| Fallback command | lens drives focus in S-AF | not in v1 |
| Stage B value 2 / 3 stored in prm 0x8481, then stock or v25 flashed | stock sends direction byte 2 / 3 to the lens (never seen) | reset FOCUS RING to 0 / 1 in the menu before flashing any other firmware (as the Picture Mode warning in the README); the thunk keeps our own build safe |
| New code in the free run | boot failure | the code sits after the OK-held updater decision (segment-order proof in `code-space-hooks.md`): hold OK at power-on with the stock file alone in `DCOLYMP` |

Rollback: flash the stock file (README "Going back"), stage A / P write nothing to the camera's settings; for stage B set FOCUS RING to 0 / 1 first.

## 11. Evidence to record

sha256 of stock and each build, lens models, probe photos and the filled table, constants chosen, test results, `photo_check` output, in `research_notes/E-P1 lens ring/README.md` and the `bodies/e-p1/NOTES.md` test log. Failed or unrun tests stay open.

## Builds: reproduce and rebuild

Checked 2026-12-09 on the Mac mini: the `make.py` and builder commands below were run and gave the sha256 in the table (the stock
files and the toolchain were already in place). The firmware files stay on that machine in `build/<name>/` (git-ignored, never published); the build spec is all that is needed to make one again.

| Build | Build spec | sha256 of `DCOLYMP/E0689999.BIN` | Pinned | State |
|---|---|---|---|---|
| `e-p1-v27-probe1` | `builds/e-p1-v27-probe1.json` | `5159187d9e8c6fc80e1b7f3b047f392225d2ceda50f65ba78c23a4121712e426` | no | on a camera 2026-12-09 (readout only): ring not reported in S-AF |
| `e-p1-v27-ringprobe2` | `builds/e-p1-v27-ringprobe2.json` | `eb02cf20fdd9dfa6f0c16e9481e70207feec0800e33968d41e1f32a1bcc69fcc` | yes | on a camera 2026-12-09: ring reported in AF, focus moves |
| `e-p1-v27-ringprobe3` | `builds/e-p1-v27-ringprobe3.json` | `4ff3385f009a78586bde3a0b1540e86c2e45885c8a56bda4018ddce764f33132` | yes | on a camera 2026-12-09: focus moved for every mf_flg value |
| `e-p1-v27-ringprobe` | `builds/e-p1-v27-ringprobe.json` | `eeeec7ba0594a50db123ecc16cac39a3327e81c6505eec259fa91265232dcdc4` | no | never flashed alone; it went to the camera as part of `e-p1-v27-probe1` |
| `e-p1-v27-ringprobe5` | `builds/e-p1-v27-ringprobe5.json` | `7e7f7a7669686e73bceb03d4b606608f8bfe7c8c252b118b3e0ff5a7f857807c` | yes | **on a camera 2026-12-10: sent nothing** (`AK 00`: its own third gate condition, 0x601E9B32 == 1, reads 0; result in `docs/releases/e-p1-v2.7-ringprobe5-test.md`). Superseded by `ringprobe5b`; `build_ring.py` no longer builds it (its source is `ring5.c` with `RH(0x601E9B32) == 1` in `capable()` and the row `LI #2 #2 LK #4`). Supersedes the parked draft `3c4b24c5...030ccf` (branch `park/117-ringprobe5`, commit `2b9da58`), which was never flashed |
| `e-p1-v27-ringprobe5b` | `builds/e-p1-v27-ringprobe5b.json` | `a9ca13343033a61ad09d6d357a74c461419cf8c24d6d955e83a0d3b2fac2421b` | yes | on camera 2026-12-10: `LK 01 00`, `AK 03 ER 6C04`, no reply bytes. Superseded by ringprobe7: the E-P1 builder used selector 1 and `C2 E0`, not the private inquiry. |
| `e-p1-v27-ringprobe6` | `builds/e-p1-v27-ringprobe6.json` | `af1002d083b37ab07b61737ad1ae0753a9fa49124c4e8484d62813e8a5ab65d9` | yes | on camera 2026-12-20: MF edges present on both lenses. No changes in 30 sampled bytes in the 45mm C–D window or either isolated 17mm S-AF turn (12–13). 45mm A–B masks already partly set. No counted capability reply after the swap back to 17mm or same-lens restart; cache branch unknown. See [camera results](../releases/e-p1-v2.7-ringprobe6-test.md). |
| `e-p1-v27-ringprobe7` | `builds/e-p1-v27-ringprobe7.json` | `05a135e2d0023d1dc018e49a4869be796dcbe6ffd8236afbaf860b893a78aa42` | yes | on camera 2026-12-20: both replies valid; ST 7, W1 `20000001` then ST 6, N 0. [Camera results](../releases/e-p1-v2.7-ringprobe7-test.md#camera-results--2026-12-20) |
| `e-p1-v27-ringprobe8` | `builds/e-p1-v27-ringprobe8.json` | `4f3f0d39f775f67031f318c1aefa6580cbdfa84986aa77a43cdc5c3a4fc1947c` | yes | on camera 2026-12-20: baseline, CW and CCW all `ST 8 N 40 NA 40`; AF interrupted `ST 9 N 5 ER 0`. [Camera results](../releases/e-p1-v2.7-ringprobe8-test.md#camera-results--2026-12-20) |
| `e-p1-v27-ringprobe9` | `builds/e-p1-v27-ringprobe9.json` | `c93ae56dbfcdf32a81d2e143fa792617c1401d65715dd4c335716acd1c4fdf18` | yes | on camera 2026-12-20: `N 80 NA 80` in S-AF and MF. Normal MF movement and AF lock confirmed; photo 7 still in state `7` after lock. [Camera results](../releases/e-p1-v2.7-ringprobe9-test.md#camera-results--2026-12-20) |
| `e-p1-v27-ringprobe10` | `builds/e-p1-v27-ringprobe10.json` | `8fccb5178bb48b8443819851a24ee141679c6496db702eebe5187e542ac17231` | yes | built, [17mm v1.2 test](../releases/e-p1-v2.7-ringprobe10-test.md) deferred: owner's lens is 1.1 |
| `e-p1-v27-ringprobe11` | `builds/e-p1-v27-ringprobe11.json` | `b651028586fba2f2a9b1eca8f8868bc7b536677f8a5cf6920fa95f2c020e94af` | yes | [17mm v1.1 metadata test passed](../releases/e-p1-v2.7-ringprobe11-test.md#camera-result--2026-12-20) 2026-12-20: both pages match, no motion test |
| `e-p1-v27-ringprobe12` | `builds/e-p1-v27-ringprobe12.json` | `322c1dd40c480dfb0591105bf18c2a662c7fe15da95a1832f77c9e812d80cb7d` | yes | on camera, [rest stopped before sampling](../releases/e-p1-v2.7-ringprobe12-test.md#camera-result--2026-12-20); superseded, spec at `1ca3607` |
| `e-p1-v27-ringprobe13` | `builds/e-p1-v27-ringprobe13.json` | `908178077c063c4b88559832bcaaa3a2a169db5ce7e842eadcbe83df166d5511` | yes | on camera, [opposite signs](../releases/e-p1-v2.7-ringprobe13-test.md#counterclockwise-from-p-through-a) and owner-confirmed sharpness; AF/MF controls pending |
| `e-p1-v27-ringprobe14` | `builds/e-p1-v27-ringprobe14.json` | `275c34fb5a0ee23cffe651c6aa823a9f641f0f4aeb7a4668d09a5cde8966f7f3` | yes | on camera, [rest passed; clockwise expired, AV 7, still f/2.8](../releases/e-p1-v2.7-ringprobe14-test.md#camera-results--2026-12-20) |
| `e-p1-v27-ringprobe15` | `builds/e-p1-v27-ringprobe15.json` | `41568be883f551deaf83bad8fb78103635c4998414f4015958d84d6316b41bac` | yes | on camera, [rest passed; clockwise reached 6F3BA231, AV 9](../releases/e-p1-v2.7-ringprobe15-test.md#camera-results--2026-12-20) |
| `e-p1-v27-ringprobe16` | `builds/e-p1-v27-ringprobe16.json` | `da2e2dd028f5f2bac917e668910fa81c5fbb11785681f3055cacfc3ac33789ff` | yes | on camera, [rest passed; f/2.8 → f/3.2 → f/2.8 with stationary focus](../releases/e-p1-v2.7-ringprobe16-test.md#camera-results--2026-12-20); f/3.2 EXIF verified, reverse EXIF and controls pending |
| `e-p1-v27-ringprobe17` | `builds/e-p1-v27-ringprobe17.json` | `d772e6a9540fad947255a439a319bfad2c116746d3299d2586097a8f4fb50f29` | yes | built, bench only, superseded by 18; spec at `8725359` |
| `e-p1-v27-ringprobe18` | `builds/e-p1-v27-ringprobe18.json` | `d3ea740e949935d0348135f976d58f978d4900919936c40db8999ddb8f8dba83` | yes | on camera, [f/3.5, stop and focus passed, turning after pause failed](../releases/e-p1-v2.7-ringprobe18-test.md#camera-results--2026-12-20) |
| `e-p1-v27-ringprobe19` | `builds/e-p1-v27-ringprobe19.json` | `9870230d879693f446198bc87bd24bfa5c4e77f90ed7072f1cfd8b0af97e64b4` | yes | on camera, [pause and restart passed, stopped before renewal](../releases/e-p1-v2.7-ringprobe19-test.md#camera-results--2026-12-20) |
| `e-p1-v27-ringprobe20` | `builds/e-p1-v27-ringprobe20.json` | `0b18e14846e5c6deabe2df2f24faef6bcd501cad590a7fe3f5c0898d79abb00a` | yes | on camera, [renewal, post-stop wake, AF and dial passed](../releases/e-p1-v2.7-ringprobe20-test.md#camera-results--2026-12-20) |
| `e-p1-v27-ringprobe21` | `builds/e-p1-v27-ringprobe21.json` | `92b1f066d867ad0618c4f0c64343e8f0a56302cb9d5bedf34a58ea70691bf871` | yes | on camera, [working while awake, state 9 at sleep](../releases/e-p1-v2.7-ringprobe21-test.md#camera-observations--2026-12-20) |
| `e-p1-v27-ringprobe22` (bench) | `builds/e-p1-v27-ringprobe22.json` at `928e065` | `da3af484e41c066dc8acbcf8853d7f2d8924ed498d2957b75f8a210b17107542` | yes | superseded before transfer; use that commit for the commands below |
| `e-p1-v27-ringprobe22` | `builds/e-p1-v27-ringprobe22.json` | `664d83a2559674189ec5e449157440b7cf82e22d82cec6ff3fe36824b7def769` | yes | on camera, [manual restart after sleep passed](../releases/e-p1-v2.7-ringprobe22-test.md#camera-observations--2026-12-20) |
| `e-p1-v27-ringprobe23` (bench) | `builds/e-p1-v27-ringprobe23.json` at `73407de` | `775f3dc33106ea21d6cdedcb35958476e37a1290d54fac25411495a16652b56a` | yes | superseded before transfer; use that commit for the commands below |
| `e-p1-v27-ringprobe23` | `builds/e-p1-v27-ringprobe23.json` | `36dc6bd5ef9cfc25af3224de928697961ddccbac57dcc8c028157f0b654d826e` | yes | [passed: automatic recovery after half-press and two shots in A](../releases/e-p1-v2.7-ringprobe23-test.md#camera-observation--2026-12-22) |
| `e-p1-v27-ringprobe24` | `builds/e-p1-v27-ringprobe24.json` | `151f89e5e1e48f6fa9e351383ee8577acde367832b52da80ba8ac48ac0b03414` | yes | built, [camera test pending](../releases/e-p1-v2.7-ringprobe24-test.md) |
| `e-p1-v27-ringprobe25` | `builds/e-p1-v27-ringprobe25.json` | `1180433693e528b8b585c95c861713ec20e9c9856f5d3a5cdb78840e59b3fefb` | yes | built, [read-only 45/25mm camera test pending](../releases/e-p1-v2.7-ringprobe25-test.md) |
| `e-p1-v27-ringprobe27` | `builds/e-p1-v27-ringprobe27.json` | `7a589d64d06eaf7c9e3a73a080ac84077f3c93b436312df080bdab076c89f597` | yes | on camera, [withdrawn after freeze then shutdown](../releases/e-p1-v2.7-ringprobe27-test.md); offline only, spec at `233fb9b` |
| `e-p1-v27-ringprobe28` | `builds/e-p1-v27-ringprobe28.json` | `fe290ed290d0074ead2efb8c2a201f70a39b0a9044e15e92f30fd1b93edaa3ae` | yes | on camera, [25mm RETRY after GO A](../releases/e-p1-v2.7-ringprobe28-test.md), superseded; spec at `d6b86ac` |
| `e-p1-v27-ringprobe29` | `builds/e-p1-v27-ringprobe29.json` | `8254164f73d6794e11e1017b21eae5393becc72d900f391b1630babceb9c9a64` | yes | built, [25mm A-only control](../releases/e-p1-v2.7-ringprobe29-test.md) |

Ringprobe29 (rebuilt and [checked offline on 2026-12-30](../releases/e-p1-v2.7-ringprobe29-test.md#local-rebuild-and-offline-validation--2026-12-30)):
MN10300 in `build/toolchain/bin`,
`builds/e-p1-v27-beta1.json` from `e-p1-v2.7-beta1`, `ring29.c`,
`private.h`, `observe.S` without `LEGACY`, `ring27.ld` and stage-0
declarations and font. Checks stock and beta hashes, call site,
original hook bytes, placement, references and decoded edits.

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe29.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/lens29-rebuild/repro build/lens29-rebuild/rebuilt.json ringprobe29
cmp build/lens29-rebuild/rebuilt.json builds/e-p1-v27-ringprobe29.json
```

Ringprobe28 (checked 2026-12-27): same tools, tagged beta, sources and
checks as 27 below. Compile `ring27.c` with `CONTACT`, assemble `observe.S`
without `LEGACY`. `test_build_ring6.py` also replays the stock dispatcher
through its return to a second queued callback.

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe28.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/lens28-rebuild/repro build/lens28-rebuild/rebuilt.json ringprobe28
cmp build/lens28-rebuild/rebuilt.json builds/e-p1-v27-ringprobe28.json
```

Ringprobe27 (checked 2026-12-26): MN10300 in `build/toolchain/bin`,
`builds/e-p1-v27-beta1.json` from tag `e-p1-v2.7-beta1`, `ring27.c`,
`private.h`, `observe.S`, `ring27.ld` and the stage-0 font and declarations.
The builder verifies the stock and rebuilt beta hashes, call site, hook
bytes, placement, references and decoded edits. From the repository root:

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe27.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/lens27-rebuild/repro build/lens27-rebuild/rebuilt.json ringprobe27
cmp build/lens27-rebuild/rebuilt.json builds/e-p1-v27-ringprobe27.json
```

Ringprobe25: MN10300 in `build/toolchain/bin`, `builds/e-p1-v26-s0.json`,
`ring25.c`, `private.h` (`ANY_LENS`), `capability.S`, `s0mf.c`, `ring7.ld`.
No timer or UI hooks. Checks stock hash, hook bytes, placement, overlap,
startup, references and decoded edits. Verified from the repository root:

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe25.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/lens25-rebuild/repro build/lens25-rebuild/rebuilt.json ringprobe25
cmp build/lens25-rebuild/rebuilt.json builds/e-p1-v27-ringprobe25.json
```

Ringprobe24: MN10300 in `build/toolchain/bin`, `builds/e-p1-v26-s0.json`,
`ring24.c`, shared headers, assembly and linker from 23. Checks stock
hash, original hook bytes, placement, overlap, startup, references and
decoded edits. Verified from the repository root:

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe24.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r24-check/repro build/r24-check/rebuilt.json ringprobe24
cmp build/r24-check/rebuilt.json builds/e-p1-v27-ringprobe24.json
```

Ringprobe23: MN10300 in `build/toolchain/bin`, `builds/e-p1-v26-s0.json`,
`ring23.c`, `postshot.h` and the shared sources and linker from 22.
Checks stock hash, placement, original hook bytes, startup, overlap,
references and decoded edits before pinning.

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe23.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r23-check/repro build/r23-check/rebuilt.json ringprobe23
cmp build/r23-check/rebuilt.json builds/e-p1-v27-ringprobe23.json
```

Ringprobe22: MN10300 in `build/toolchain/bin`, `builds/e-p1-v26-s0.json`,
`ring22.c`, same headers, assembly and linker as 21. Checks stock
hash, hooks, available space, base operations, apply/verify and pin.

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe22.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r22-check/repro build/r22-check/rebuilt.json ringprobe22
cmp build/r22-check/rebuilt.json builds/e-p1-v27-ringprobe22.json
```

Ringprobe21: MN10300 in `build/toolchain/bin`, `builds/e-p1-v26-s0.json`,
`ring21.c`, same headers, assembly and linker as 20. Verifies
stock hash, hooks, space, base operations, apply/verify and pin.

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe21.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r21-check/repro build/r21-check/rebuilt.json ringprobe21
cmp build/r21-check/rebuilt.json builds/e-p1-v27-ringprobe21.json
```

Ringprobe20: MN10300 in `build/toolchain/bin`, `builds/e-p1-v26-s0.json`,
`ring20.c`, same headers, assembly and linker as 19. Verifies
stock hash, hooks, space, base operations, apply/verify and pin.

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe20.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r20-check/repro build/r20-check/rebuilt.json ringprobe20
cmp build/r20-check/rebuilt.json builds/e-p1-v27-ringprobe20.json
```

Ringprobe19: MN10300 in `build/toolchain/bin`, `builds/e-p1-v26-s0.json`,
`ring19.c`, the headers and assembly from 18 plus `repeat.h` from 17.
Verifies stock hash, hook sites, space, base ops, apply/verify and pin.

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe19.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r19-check/repro build/r19-check/rebuilt.json ringprobe19
cmp build/r19-check/rebuilt.json builds/e-p1-v27-ringprobe19.json
```

Ringprobe18: MN10300 in `build/toolchain/bin`, `builds/e-p1-v26-s0.json`,
`ring18.c`, `live.h`, `receive.h`, `aperture.h`, `rotation.h`, `private.h`,
`capability.S`, `timer.S`, `receive.S`, `av.S`, `table.S`, `ring7.ld`.
Verifies stock hash, hook sites, space, base ops, apply/verify and pin.

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe18.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r18-check/repro build/r18-check/rebuilt.json ringprobe18
cmp build/r18-check/rebuilt.json builds/e-p1-v27-ringprobe18.json
```

Ringprobe17: MN10300 in `build/toolchain/bin`, `builds/e-p1-v26-s0.json`,
`ring17.c`, `repeat.h`, same headers, assembly and linker as 16. Verifies the
stock hash, hooks, base operations, space, apply/verify and pin.

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe17.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r17-check/repro build/r17-check/rebuilt.json ringprobe17
cmp build/r17-check/rebuilt.json builds/e-p1-v27-ringprobe17.json
```

Ringprobe16: MN10300 toolchain in `build/toolchain/bin`, base spec
`builds/e-p1-v26-s0.json`, `ring16.c`, `receive.h`, `aperture.h`,
`rotation.h`, `private.h`, `capability.S`, `timer.S`, `receive.S`,
`av.S`, `table.S`, `ring7.ld`. Checks stock digest, transport hooks,
receiver call, placement, preserved base ops, apply/verify and pin.
Run from root:

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe16.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r16-check/repro build/r16-check/rebuilt.json ringprobe16
cmp build/r16-check/rebuilt.json builds/e-p1-v27-ringprobe16.json
```

Ringprobe15: MN10300 toolchain in `build/toolchain/bin`, base spec
`builds/e-p1-v26-s0.json`, `ring15.c`, `receive.h`, `aperture.h`, `rotation.h`,
`private.h`, `capability.S`, `timer.S`, `receive.S`, `av.S`, `ring7.ld`.
Checks stock digest, both transport hooks, receiver call, placement,
preserved base ops, apply/verify and pin. Run from root:

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe15.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r15-check/repro build/r15-check/rebuilt.json ringprobe15
cmp build/r15-check/rebuilt.json builds/e-p1-v27-ringprobe15.json
```

Ringprobe14: MN10300 toolchain in `build/toolchain/bin`, base spec
`builds/e-p1-v26-s0.json`, `ring14.c`, `aperture.h`, `rotation.h`, `private.h`,
`capability.S`, `timer.S`, `avtable.S`, `av.S`, `ring7.ld`. Checks stock digest,
both transport hooks, UI handler slot, placement, preserved base ops,
apply/verify and pin. Run from root:

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe14.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r14-check/repro build/r14-check/rebuilt.json ringprobe14
cmp build/r14-check/rebuilt.json builds/e-p1-v27-ringprobe14.json
```

Ringprobe13: MN10300 toolchain in `build/toolchain/bin`, base spec
`builds/e-p1-v26-s0.json`, `ring13.c`, `rotation.h`, `private.h`,
`capability.S`, `timer.S`, `ring7.ld`. Checks stock digest, both hook
sites, placement, preserved base ops, apply/verify and pin. Run from root:

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe13.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r13-check/repro build/r13-check/rebuilt.json ringprobe13
cmp build/r13-check/rebuilt.json builds/e-p1-v27-ringprobe13.json
```

Ringprobe12: MN10300 toolchain in `build/toolchain/bin`, base spec
`builds/e-p1-v26-s0.json`, `ring12.c`, `rotation.h`, `private.h`, `capability.S`,
`timer.S`, `ring7.ld`. Checks stock digest, both original hook sites,
stage-0 and probe placement, preserved base ops, apply/verify and pin.
Run from the repository root:

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe12.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r12-check/repro build/r12-check/rebuilt.json ringprobe12
cmp build/r12-check/rebuilt.json builds/e-p1-v27-ringprobe12.json
```

Ringprobe11: MN10300 toolchain at `build/toolchain/bin`, base spec
`builds/e-p1-v26-s0.json`, `ring11.c`, `private.h`, `capability.S`,
`ring7.ld`. Checks stock digest, stock mode-50 site, preserved base ops,
placement, apply/verify and pin. Run from the repository root:

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe11.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r11-check/repro build/r11-check/rebuilt.json ringprobe11
cmp build/r11-check/rebuilt.json builds/e-p1-v27-ringprobe11.json
```

Ringprobe10: MN10300 toolchain at `build/toolchain/bin`, `e-p1-v26-s0`
base, `ring10.c`, `private.h`, `capability.S`, `timer.S`, `ring7.ld`.
Checks the two stock sites, stage-0 and probe placement, preserved base
ops, stock digest, apply/verify and pin. The control code follows the
stage-0 text in its reserved range. Run from the repository root:

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe10.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r10-check/repro build/r10-check/rebuilt.json ringprobe10
cmp build/r10-check/rebuilt.json builds/e-p1-v27-ringprobe10.json
```

Ringprobe9: `e-p1-v26-s0` base and MN10300 toolchain as below,
`ring9.c`, `private.h`, `capability.S`, `timer.S`, `ring7.ld`. Checks
both hook sites against stock, the claim and base ops, apply/verify
and reproducibility including the pin.

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe9.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r9-check/repro build/r9-check/rebuilt.json ringprobe9
cmp build/r9-check/rebuilt.json builds/e-p1-v27-ringprobe9.json
```

Ringprobe8 (same `e-p1-v26-s0` base, MN10300 toolchain and checks as
ringprobe7; `ring8.c` with shared `private.h`, `capability.S` and `ring7.ld`):

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe8.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r8-check/repro build/r8-check/rebuilt.json ringprobe8
cmp build/r8-check/rebuilt.json builds/e-p1-v27-ringprobe8.json
```

Ringprobe7 alone (same `e-p1-v26-s0` base and toolchain below; exact
seven-byte mode-50 builder site, claim, base ops and apply/verify checked):

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe7.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r7-check/repro build/r7-check/rebuilt.json ringprobe7
cmp build/r7-check/rebuilt.json builds/e-p1-v27-ringprobe7.json
```

Ringprobe6 alone (same stage 0, toolchain and checks below, plus exact dispatcher site and original-byte assertions):

```sh
python3 -I tools/fetch.py e-p1
python3 -I tools/make.py builds/e-p1-v27-ringprobe6.json
python3 -I "research_notes/E-P1 lens ring/build_ring.py" build/r6-check/repro build/r6-check/rebuilt.json ringprobe6
cmp build/r6-check/rebuilt.json builds/e-p1-v27-ringprobe6.json
```

### 1. Firmware from the build spec

Python 3.9+, macOS or Linux; no compiler.

```sh
python3 -I tools/fetch.py e-p1            # the stock file OLY_E_068_1402_0000_0000.BIN into firmware/, sha256 checked
python3 -I tools/make.py builds/e-p1-v27-probe1.json builds/e-p1-v27-ringprobe2.json builds/e-p1-v27-ringprobe3.json builds/e-p1-v27-ringprobe.json builds/e-p1-v27-ringprobe5.json builds/e-p1-v27-ringprobe5b.json
```

`tools/make.py` checks the stock file's sha256 and every `expect` byte, writes `build/<name>/card/DCOLYMP/E0689999.BIN` and prints its
sha256, which must equal the table. For a pinned spec it refuses to write anything else.

### 2. The build spec from its sources

Needs the C toolchain in `build/toolchain` (git-ignored, not in the repository): binutils 2.43.1 `as` / `objdump` for `mn10300-elf` (configure line in the README, "Layout"), then `tools/toolchain/build-ld.sh <scratch>` and `tools/toolchain/build-gcc.sh <scratch>` (GCC 16.2.0, 15-30 min); `tools/toolchain/build-sim.sh <scratch>` only for the simulator tests. `sdk/VERSIONS` pins the versions and flags.

```sh
python3 -I "research_notes/E-P1 lens ring/build_ring.py" <scratch dir> <out-spec> ringprobe     # 40-70 s each
python3 -I "research_notes/E-P1 lens ring/build_ring.py" <scratch dir> <out-spec> ringprobe2
python3 -I "research_notes/E-P1 lens ring/build_ring.py" <scratch dir> <out-spec> ringprobe3
python3 -I "research_notes/E-P1 lens ring/build_ring.py" <scratch dir> <out-spec> ringprobe5     # writes e-p1-v27-ringprobe5b
python3 -I tools/merge_specs.py --base builds/e-p1-v25.json --name e-p1-v27-probe1 --description "<text>" \
    --take builds/e-p1-v27-ringprobe.json <out-spec> builds/e-p1-v27-ringprobe.json builds/e-p1-v27-memprobe.json   # e-p1-v27-probe1
```

Always name `<out-spec>`: without it `build_ring.py` writes `builds/<name>.json`. Sources: `research_notes/E-P1 lens ring/src/` over the
base `builds/e-p1-v26-s0.json`. Each run prints the sha256; it must equal the table, and the scratch spec must equal the committed one.

`e-p1-v27-ringprobe5` (README section 14 of the lens ring notes): the E-P5's private-status ask (mode 0x50) and ring-count poll (mode 0x51) sent through
the E-P1 lens queue, only to a lens that advertises private functions; no ring-on. Besides the #117 claim it replaces 24 bytes of stock code,
0x6F1D8B91-0x6F1D8BA8 (the reply dispatcher's two dead arms). `build_ring.py` checks that the hook is exactly there and that no other build spec
writes those bytes. Tests: `test_build_ring5.py` (13 tests) and the simulator script `test/scenarios.py build(v5=True)`; C mutation
`python3 -I "research_notes/E-P1 lens ring/mutate_ring.py" <scratch dir> 2 ring5` (two workers, niced).
