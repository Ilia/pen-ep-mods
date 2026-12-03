# Olympus PEN service / test modes and broken-IBIS repair (E-P1 / E-P2 / E-P3 and siblings)

Scope: hidden menus and service modes on Olympus PEN and related bodies, especially anything touching the image stabilizer, plus how repairers diagnose and fix or disable a failed IBIS in these bodies. EPM2Mod (cfu288/EPM2Mod) is excluded by request.
Status labels: **verified** means I opened the page myself and read the claim there. **claimed** means I saw it only in a search snippet or second-hand, because the page blocked automated fetch (DPReview returns HTTP 403) or I did not open it.
Research date: 2026-12-04.

## Q1. Hidden menu / service mode key sequences on PEN bodies, what they show, and whether they can change anything

### Takeaway
All TruePic V/VI PEN bodies (E-P1, E-P2, E-P3, E-PL1/2/3, E-PM1/2) have the same user-reachable Olympus "hidden" diagnostic menu as the OM-D bodies. You reach it from Setup > LCD brightness. It has four pages: firmware/board versions, counters (one counts shots taken with IBIS on), serials and model code, and an error log ("D" codes, up to five 4-digit hex codes). It is read-only. No public source describes an IS calibration, IS lock, IS disable or IS self-test function in it, and the error log cannot be cleared on PEN bodies.

### Cited Findings
- **Entry sequence (PEN):** hold MENU while switching on, release, then press MENU again. Go to the Spanner/Setup menu (line 5) and press RIGHT. Go DOWN to LCD brightness (line 3) and press RIGHT. Press INFO, then OK, and the screen shows "OLYMPUS" and the model name (e.g. E-P1). Then press UP, DOWN, LEFT, RIGHT, SHUTTER, UP to open screen 1. RIGHT = screen 2, DOWN = screen 3, LEFT = screen 4. Power off to exit. **Verified** — [biofos "Hidden" page, John Foster, updated 15/12/2017](https://biofos.powweb.com/cornucop/hidden.html)
- **Models covered** by that page: E-P1, E-P2, E-PL1, E-PL2, E-P3, E-PL3, E-PM1, E-PM2, XZ-1, E-M5, E-M1, E-M1 II, E-5 (the E-5 uses the PEN sequence), and partly TG-5. **The E-P5 is not listed.** **Verified** — [biofos](https://biofos.powweb.com/cornucop/hidden.html)
- **Page 1:** letters B, U, C, A, L, F, M. These are firmware versions of the controller boards (B = boot, U = main CPU area, L/F = firmware numbers per sansmirror). **Verified** — [biofos](https://biofos.powweb.com/cornucop/hidden.html); [sansmirror diagnostic FAQ](https://sansmirror.com/cameras/frequentely-asked-mirrorles/is-there-camera-service-and.html)
- **Page 2 counters:** R = shutter releases, S = flash fires, U = ultrasonic dust-filter (SSWF) operations, **B = shots taken with IBIS on** (confirmed by Guy Parsons, per biofos). C, V and L are unknown or unused. Sansmirror glosses C as cleaning-mode count and V as Live View count. **Verified** — [biofos](https://biofos.powweb.com/cornucop/hidden.html); [sansmirror](https://sansmirror.com/cameras/frequentely-asked-mirrorles/is-there-camera-service-and.html)
- **Page 3:** CS = body serial. MCS = main CPU serial, where the first 4 digits are the model code and the next 3 are year digit + month (e.g. "905" = May 2009). CSD from the E-PL1 onwards is of unknown meaning. Sansmirror gives **4138 = PEN E-P3** as an example of the model-code encoding. **Verified** — [biofos](https://biofos.powweb.com/cornucop/hidden.html); [sansmirror](https://sansmirror.com/cameras/frequentely-asked-mirrorles/is-there-camera-service-and.html)
- **Page 4 ("D", damage/error codes):** stored as 4-digit hex values, up to 5 occurrences with the newest at the top. Some codes are temporary. Olympus technicians use this page for diagnosis. On these bodies the codes **can no longer be cleared** with OK or Delete. On the older E-System, clearing them with OK was possible but "not advised". **Verified** — [biofos](https://biofos.powweb.com/cornucop/hidden.html)
- **No public decode table** for the page-4 hex codes turned up. Official manuals list only user-facing messages (card errors and similar). **Verified absence in search** — [sansmirror](https://sansmirror.com/cameras/frequentely-asked-mirrorles/is-there-camera-service-and.html) (says page 4 "lists error codes the camera has encountered", with no meanings)
- Sansmirror says the camera must be in single-shot drive mode for the sequence. **Claimed** (search snippet of [sansmirror](https://sansmirror.com/cameras/frequentely-asked-mirrorles/is-there-camera-service-and.html); the page body I fetched did not repeat it)
- Apotelyt hosts per-model shutter-count pages for the [E-P1](https://apotelyt.com/camera-find/olympus-e-p1-actuation-count), [E-P3](https://apotelyt.com/camera-find/olympus-e-p3-actuation-count), [E-PL1](https://apotelyt.com/camera-find/olympus-e-pl1-actuation-count), [E-PL2](https://www.apotelyt.com/camera-find/olympus-e-pl2-actuation-count), [E-PL3](https://apotelyt.com/camera-find/olympus-e-pl3-actuation-count), [E-PM1](https://apotelyt.com/camera-find/olympus-e-pm1-actuation-count) and [E-PM2](https://apotelyt.com/camera-find/olympus-e-pm2-actuation-count). **Claimed** (not opened. The snippet says Olympus does not put the count in EXIF and that the hidden menu is the only route.)

### Inferences
- **Diagnosis use for the user's bodies:** open page 4 on each body. A body with a failed IS should have logged one or more hex codes, very likely the same code repeated. Compare against a healthy body. The page-2 **B** counter also shows how much IS use the unit has had.
- **Firmware-patch use:** the hidden menu is implemented in the main firmware. The strings "OLYMPUS", the page letters (R/S/U/B/C/V/L, CS/MCS/CSD, D) and the key-sequence state machine should be findable in the E-P1/E-P2/E-P3 firmware. The code that formats page 4 leads to the error-log store, and from there to the IS-error producer, which is where the "IS failed, blink the icon" path starts. The B counter increment marks the "IS active" capture path.
- The menu is read-only. There is no evidence of IS calibration, IS lock or IS disable functions in it. Any factory IS adjustment would live in Olympus's service software, not in this menu (see Q2).

### Gaps
- No public table maps page-4 hex codes to faults (IS, shutter, etc.). Not found in any searched source.
- Whether the E-P5 uses the same sequence (it is not listed on biofos) is unconfirmed.
- No public evidence of a deeper factory or test mode on PEN bodies (e.g. a USB/PTP service mode, IS self-test or calibration). Nothing found.

## Q2. Service manuals, parts lists and adjustment software for E-P1 / E-P2 / E-P3 / E-PL1 / E-PL2

### Takeaway
I found no publicly available Olympus service manual, parts list or named adjustment software for these bodies. Searches return only user instruction manuals. The user manual's official line on a red blinking IS icon is "failure of the image stabilizer, consult service centre".

### Cited Findings
- E-P1 instruction manual: "If the image stabilizer icon blinks in red on the monitor, it indicates a failure of the image stabilizer function. If you take a picture as is, the composition may be off. Consult your Olympus Authorized Service Center." Separately, when the camera overheats, "the image stabilizer is deactivated and the image stabilizer icon lights red." **Verified** — [ManualsLib E-P1 manual p.63](https://www.manualslib.com/manual/114293/Olympus-E-P1.html?page=63)
- The E-P3 manual's diagnostic section reportedly says the E-P3 shows a **blinking amber "IS:1"** when the IS unit has reached end of life or failed. This comes from a forum quote of the manual. **Claimed** — [DPReview: "Olympus EP3 - IS:1 Blinking Amber on LCD, thoughts please"](https://www.dpreview.com/forums/post/66391611) (403 to fetch; seen in a search snippet)
- Searches for "service manual" for E-P1/E-P2/E-PL1 returned only user manuals (ManualsLib, ManualOwl, apotelyt) and Olympus support pages. **Verified absence in search** — e.g. [Olympus E-PL1 support](https://learnandsupport.getolympus.com/support/e-pl1), [ManualsLib E-PL1](https://www.manualslib.com/manual/114051/Olympus-E-Pl1.html)
- Olympus/OM Digital's support pages still offer a "Send in for Service" path for the E-P3 and E-PL1. A UK forum reports OM System refusing a PEN-F repair as discontinued. **Verified (support page exists)** — [Olympus E-P3 support](https://learnandsupport.getolympus.com/support/e-p3). **Claimed (refusal)** — [TalkPhotography PEN-F repair thread](https://www.talkphotography.co.uk/threads/olympus-pen-f-repair-job-query.774290/)

### Inferences
- In these bodies a factory IS adjustment (Hall/position zero, gain) almost certainly exists, but it is done with Olympus internal tools over USB. Nothing public names those tools. Do not expect to recalibrate after a DIY repair. A mechanical re-seat keeps the original calibration if the sensor/IS assembly is not swapped.
- The E-P1 "red blink" and the E-P3 "amber IS:1 blink" are two separate UI states. The firmware's IS-icon drawing code for each body should have distinct branches for "IS failure" (blink) and "overheat/deactivated" (steady red). Both are good anchors for locating the IS status flags in firmware.

### Gaps
- No public service manual, exploded view or parts list for E-P1/E-P2/E-P3/E-PL1/E-PL2. Leaks may exist on paid "service manual" sites, but none surfaced and none was opened.
- The name of Olympus's service and adjustment software for this generation was not found.

## Q3. How IBIS fails in these PEN bodies and how repairers fix or disable it

### Takeaway
The most concrete repair evidence for the early 2-axis Olympus m4/3 IBIS (E-PL1 through E-PL6/E-PM2 era) describes a **motor-and-gear sensor-shift mechanism**. Its common failure is a cracked or slipped tiny plastic gear on a motor shaft, either the horizontal or the vertical axis. The iFixit E-PL1 teardown also shows a stabilizer return/preload spring. Repairers fix it by opening the body and re-seating or replacing the gear (AliExpress gears are claimed to fit). Official repair is about ¥28,000 (E-PL5, 2016). The pragmatic workaround is IS Off, but a stuck off-centre sensor can still give one-sided softness.

### Cited Findings
- **Failure mechanism:** "The IBIS fails because one of two, or both, tiny plastic gears on metal motor shafts has either slid off or cracked." The same post says the horizontal-shift gear is "very quick and easy" to fix and the vertical one "more of a pain, but doable". It says replacement gears are on AliExpress and that "all the 2-axis IBIS bodies are prone to this problem". The context is an 8-year-old E-PL6, and the thread also mentions E-PM1/E-P3 and DIY fixes going back to the E-PL1. **Claimed** (DPReview returns 403. Text from search snippets.) — [DPReview "IS problem" thread](https://www.dpreview.com/forums/threads/is-problem.4780777/)
- A reply in another thread says a grinding noise is "the already broken or slipped IBIS gear, and it can't get any worse". **Claimed** — [DPReview "IS problem"](https://www.dpreview.com/forums/threads/is-problem.4780777/) / [E-P3 IS:1 thread](https://www.dpreview.com/forums/post/66391611)
- The E-P3 owner with a blinking IS reported better photos with IBIS disabled and left it off. Another poster suggested cleaning the unit first, since dust can block or slow it, and linked a YouTube repair video (the link was not recovered). **Claimed** — [DPReview E-P3 IS:1 thread](https://www.dpreview.com/forums/post/66391611)
- A suggested first test is to tap the camera gently to see whether the IS is stuck or failed. One poster attributes age-related failure to dried lubricants and plastics turning brittle as plasticiser is lost. **Claimed** — [DPReview "IS problem"](https://www.dpreview.com/forums/threads/is-problem.4780777/)
- **The E-PL1 teardown has a stabilizer spring.** The iFixit "Stabilizer Spring Replacement" guide removes the back panel (6 case screws), then 2 ribbon cables, a grounding strip and a bracket, then lifts out the sensor assembly (3 washers under 6.0 mm screws must go back). It then unhooks a tensioned "stabilizer spring" with tweezers. Tools: #000 Phillips, tweezers, nylon spudger. The guide does not name the model, but it is the same E-PL1 sequence as guide 39734. Last updated 2024-05-07. A commenter asks whether it applies to the E-P1 (no answer seen). **Verified** — [iFixit guide 39738](https://www.ifixit.com/Guide/Stabilizer+Spring+Replacement/39738); sensor removal sequence — [iFixit "Olympus E-Pl1 Sensor Assembly Removal" 39734 (updated 2024-08-27)](https://www.ifixit.com/Guide/Olympus+E-Pl1+Sensor+Assembly+Removal/39734)
- iFixit has an "Olympus Pen E-PL3 IS Error Repair" entry, but it is an empty placeholder with no steps. **Verified** — [iFixit E-PL3 device page](https://www.ifixit.com/Device/Olympus_Pen_E-PL3)
- E-PL1 case on iFixit: after a drop broke the lens at the mount, the IS icon blinks continuously, AF does not work with a replacement lens, and images are blurry. No answers (2018-06-30). **Verified** — [iFixit Answers 497078](https://www.ifixit.com/Answers/View/497078/Image+Stabilization+icon+blinks+continuously)
- **E-P2 sensor moves at power-off:** a high-speed video shows the sensor making a large "sensor dance" with a brief buzz when the camera is switched off with IS enabled. During a 2 s exposure on a nudged tripod, it shifts about 0.5 mm. The post does not cover IS-off behaviour. **Verified** — [imrezbalint blog, 2010-02-07](https://imrezbalint.blogspot.com/2010/02/olympus-e-p2-pen-high-speed-video-of.html), video [youtube 0OTFny_8_og](https://www.youtube.com/watch?v=0OTFny_8_og)
- **Repair cost / using it broken:** on an E-PL5 with a blinking IS, Olympus quoted about ¥28,000 to replace the "手振れ補正ユニット機構部品" (IS unit mechanism parts), and the owner bought a used E-P5 instead. Replies (2016-11-03) say the body works without IS, but **if the sensor is not held at its neutral position, images can show one-sided blur**. One user reported that toggling IS off/on brought it back temporarily. **Verified** — [kakaku.com thread 20357293](https://bbs.kakaku.com/bbs/J0000002791/SortID=20357293/)
- **IS technology naming:** the E-PL1 spec lists "Supersonic Wave Drive" sensor-shift IS. The E-510 used an SWD motor for x/y. No source explicitly ties the E-P1 to SWD. **Claimed** (search snippets) — [DPReview E-PL1 review](https://www.dpreview.com/reviews/olympusepl1/3); [Cameralabs E-510](https://www.cameralabs.com/olympuse510/7/). This conflicts with the "plastic gears on metal motor shafts" description above. Either the PEN 2-axis unit is a small motor + gear + spring design (consistent with the iFixit spring), or the forum poster is describing a different generation. Unresolved.
- Voice-coil IBIS (E-M5 onwards) uses coils on a floating carrier, Hall sensors for position, and ceramic ball bearings. This is a different design from the 2-axis PEN unit. **Verified** — [Imaging Resource, 2020-07-29](https://www.imaging-resource.com/news/2020/07/29/inside-image-stabilization-a-geeks-tour-of-how-it-works-with-olympus)
- On an unrelated GX80 (Panasonic), an IBIS was fixed by resoldering a broken coil wire found by a continuity test. This shows the "check coil/motor continuity" diagnostic generalises. **Claimed** — [EOSHD thread](https://www.eoshd.com/comments/topic/61300-the-ibis-in-my-beloved-gx80-just-broke/)

### Inferences
- **The symptom matches the gear failure.** Abnormal noise at power-on plus a blinking IS icon even with IS set to Off fits the stripped-gear story. Even with IS Off, the body drives the sensor to centre/home at power-on and power-off (the E-P2 video shows the motion at shutdown). That homing finds no position feedback or end stop because the gear slips, so the controller logs an IS error and blinks the icon regardless of the user setting. This suggests the homing/self-check runs unconditionally. A firmware patch that marks "no IS" must therefore also **skip the power-on/off centring and self-test**, not just hide the icon.
- **Cheapest real fix:** open the body (iFixit E-PL1 sequence; E-P1/E-P2 share the same generation, but the screw maps will differ). Remove the sensor/IS assembly and look at the two motor-shaft gears. Re-press a slipped gear, or replace a cracked one. This keeps factory calibration because the IS frame and sensor are not swapped.
- **Mechanical immobilisation:** no source documents locking the sensor mechanically. With a gear+spring design, an unpowered axis whose gear is gone is held only by the spring and can rest off-centre (kakaku: "one-sided blur"). Centring and fixing that axis, with a shim or adhesive against the frame, is a plausible but **unverified** DIY. The controller will still see no motion on that axis and log errors unless the firmware also skips IS init.
- **Donor route:** E-P1/E-P2/E-PL1 bodies with dead screens or shutters are cheap. Swapping the whole sensor/IS assembly avoids gear work but may need the factory IS calibration (Q2) and also swaps the sensor.

### Gaps
- No public photo or part number for the PEN IS gears or motors. No verified AliExpress listing.
- The YouTube DIY repair video mentioned in the DPReview E-P3 thread could not be recovered (DPReview blocks fetch).
- No E-P1/E-P2/E-P3-specific teardown of the IS unit, only E-PL1 (iFixit) and E-PL7 (general disassembly, [iFixit 55425](https://www.ifixit.com/Guide/Disassembling+Olympus+Pen+E-PL7/55425)).
- No reddit, mu-43.com or Japanese repair-shop blog posts with PEN IBIS gear repair details surfaced in searches.
- It is unconfirmed whether the PEN 2-axis IS is SWD (piezo) or a DC/stepper-motor + gear design. The evidence conflicts.

## Q4. Error codes and messages shown with IS failure

### Takeaway
The user-visible signal is the IS icon blinking: red on the E-P1 per its manual, amber "IS:1" on the E-P3 per a forum quote of its manual. No numeric on-screen error is documented. The numeric record is the hidden menu's page-4 hex "D" log, whose codes are undocumented in public sources.

### Cited Findings
- E-P1: red blinking IS icon = IS failure. Steady red = IS deactivated due to overheating. **Verified** — [ManualsLib E-P1 p.63](https://www.manualslib.com/manual/114293/Olympus-E-P1.html?page=63)
- E-P3: amber blinking "IS:1". **Claimed** — [DPReview E-P3 thread](https://www.dpreview.com/forums/post/66391611)
- E-PL5 (kakaku): IS indicator blinks. **Verified** — [kakaku.com](https://bbs.kakaku.com/bbs/J0000002791/SortID=20357293/)
- E-PL1 (iFixit): IS icon blinks continuously after a drop. **Verified** — [iFixit 497078](https://www.ifixit.com/Answers/View/497078/Image+Stabilization+icon+blinks+continuously)
- Hidden menu page 4: up to 5 hex error codes, not clearable. **Verified** — [biofos](https://biofos.powweb.com/cornucop/hidden.html)

### Inferences
- Read page 4 on the broken body and note the code. In firmware, find the constant table or the call that writes that value into the error log. That locates the IS-fault detection routine, which is the exact branch the custom firmware should neutralise or short-circuit (report "no IS present" before it runs).

### Gaps
- No public mapping from page-4 codes to IS faults.
