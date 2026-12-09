# E-P1 lens ring: external research (web, 2026-12-09)

Question: can the focus-by-wire ring of a native MFT lens act as an exposure control in AF
without the lens moving focus ("report without drive")? Body facts (from README.md section 10):
opcode 0x60, `fcs_act_mode` 6 = ring on, lens then drives its own focus motor on ring turns, no
body command found that reports the ring without driving. Lens ID seen by body: 0x110A.

Labels: **VERIFIED** = I read the source page/file. **CLAIMED** = only seen in a search-engine
summary or inferred, not read at the primary source.

## Bottom line

- No public MFT body, third-party firmware or reverse-engineering write-up documents a
  lens command for "ring report without focus drive". Nothing public names MFT lens opcodes
  beyond the 2012-2013 captures below.
- The only shipping feature that does exactly what we want is Panasonic **L-mount** (not MFT):
  "Focus Ring Setting During AF" assigns aperture / shutter / EV / ISO etc. to the focus ring in
  AF. It needed a firmware update **of the lens** (Ver 2.0) as well as the body, which implies the
  lens-side firmware has a mode where the ring is reported without driving focus, selected by the
  body. So the idea is protocol-plausible, but on the lens side it is a firmware feature, and old
  lenses (like a 2011 M.Zuiko) may simply not have it.
- Strongest practical lead: Steven Bell's 2012 capture of an E-P1/E-PL1 talking to a lens contains
  the same 0x60 packet family our firmware analysis found (see section 2), independently
  confirming `fcs_act_mode` 6 / 3 / 0xFE. It does not contain a "ring report only" variant.

## 1. Bodies that put a non-focus function on the lens focus ring in AF

| Body / feature | Lenses | Focus stays put? | Status |
|---|---|---|---|
| Panasonic DC-S9 "Focus Ring Setting During AF" (replaced "Focus Ring Control"): assign Front Dial / Aperture / Shutter Speed / Crop Zoom / Exposure Comp. / Sensitivity / White Balance / Color Temp / AF Mode / Photo Style; options: ring direction, aperture increment, rotation angle; default No Setting; applies "when the camera is in AF mode", "when using supported lenses". https://eww.pavc.panasonic.co.jp/dscoi/DC-S9/html/DC-S9_DVQP3138_eng/0162.html | not named on that page | page does not say, but the ring is a control there so focus is not driven (inference) | VERIFIED (page read) |
| Same feature on S5II / S5IIX / S9 (Oct 2025 firmware: "focus ring can be used as a control ring, enabling for assigning key functions", MF direction selectable; footnote lists compatible lenses S-E2460, S-X50, S-R24105, S-R2060, S-S18, S-S24, S-S35, S-S50, S-S85, S-E100) and on S1II / S1RII / S1IIE. https://www.newsshooter.com/?p=288219 | six S primes (18, 24, 35, 50, 85 f/1.8 and 100 f/2.8 Macro) get lens firmware Ver 2.0 to support it; bodies "as of June 2025": S1II, S1RII, S1IIE, S5II, S5IIX, S9 (NewsShooter); CineD says the same six primes https://www.cined.com/lumix-firmware-updates-for-s5-ii-s5-ii-x-s9-gh7-and-g9-ii-add-dji-rs4-compatibility-faster-startup-and-new-focus-controls/ | yes, ring acts as control ring | NewsShooter page read = VERIFIED; CineD read (first 100k chars) = VERIFIED |
| Lens firmware notes: S-S50 Ver 2.0 (Oct 20 2025): "When set to AF mode, preferred functions can now be assigned to the focus ring." + selectable ring direction. Bodies: S1RII, S1II, S1IIE, S5II, S5IIX, S9. https://help.na.panasonic.com/?p=424242 . S-R70300 Ver 2.0 (Jul 29 2026) same text, same bodies. https://help.na.panasonic.com/?p=425115 | S-S50, S-R70300 (and the other primes) | n/a | VERIFIED (read). Key point: this is delivered as **lens** firmware, so the lens needs a new mode. |
| Panasonic MFT: GH5 / GH5II / GH6 / GH7 / G9II "Focus Ring Control" (LINEAR/NON-LINEAR, 90-1080 degrees) and "Focus Ring Lock" are focus-only settings (manual pages list them under Fn / Custom menu, no function assignment). https://eww.pavc.panasonic.co.jp/dscoi/DC-GH7/html/DC-GH7_DVQP3109_eng/0124.html | n/a | n/a | VERIFIED (page read, names only) |
| Panasonic GH7 Ver 1.5 / G9II Ver 2.5 "focus ring as control ring": a search summary claimed it; NewsShooter says "The GH7 and G9II updates do not include this focus ring feature", and Panasonic GH7 update page for Ver 1.5 (read) lists no focus-ring item. https://av.jpn.support.panasonic.com/support/global/cs/dsc/download/fts/dl/gh7.html | - | - | **Treat as NOT an MFT feature**. (Search summary retracted; two primary reads contradict it.) |
| OM System OM-1 II manual: "you can switch to manual focus by rotating the focus ring while the camera is focusing"; "The lens focus ring can be used to interrupt autofocus only when M.ZUIKO PRO lenses are used." No function assignment of the ring found. https://learning.omsystem.com/OM-1MarkII/zz_html_manual/en/af_mf_47.html | PRO lenses (MF clutch) only | n/a | VERIFIED (read). Shows the OM body does react to ring motion in AF for PRO lenses, but only to switch to MF. |
| Olympus / OM E-M1 III, E-M1X, OM-1 ring remap | none found | - | not found |
| Leica / Sigma MFT | none found (no MFT Leica bodies with such feature) | - | not found |
| Zoom by wire: Olympus 14-42 EZ / 12-50 EZ, Panasonic X Vario PZ: ring is electronic, lens reports ring and body or lens drives zoom | - | - | CLAIMED (common knowledge, not read) |

Take-away: the only "ring as exposure control" implementation I found is L-mount and needs lens
firmware support. No MFT precedent. That argues the E-P1 would have to rely on a lens
(0x110A) that already offers a non-driving report mode; since stock E-P1 / lens 0x110A drives
focus on ring turns for every `mf_flg` tried, that lens's firmware probably has no such mode, or
it is selected by a field we do not set.

## 2. Reverse engineering of the MFT / Four Thirds body-lens protocol

### 2.1 stevenbell/microfourthirds (Arduino Mega; fakebody.cpp + fakelens.cpp) - most useful
https://github.com/stevenbell/microfourthirds (14 commits, last 2012-11-25; I downloaded and read
all files). Logic-analyzer capture of an **E-P1 and E-PL1** with an MFT lens. VERIFIED (source read).

Transport: SPI-like, ~500 kHz, 8 bit, LSB first, plus two handshake lines (body ACK, lens ACK),
FOCUS / SHUTTER / SLEEP lines. 4-byte commands from the body, lens replies with 1 length byte (plus
second length byte on long ones), payload, checksum (sum of bytes). Lens-side `fakelens.cpp` switch
on the 4-byte command (shown little-endian in the code):

| Bytes on wire | Meaning per Bell's comments |
|---|---|
| B0 F2 00 00 | power-up, lens replies 0x00 |
| C0 F6 00 00 | lens replies 5 bytes `00 0A 10 C4 09` (note 0x10 and 0x0A in this reply; lens identity/version?, guess) |
| A0 F5 01 00 | no reply, body then drops clock ~1 ms |
| C1 F9 00 00 | 21-byte reply with ASCII "AB22346 5" style serial text, versions |
| 60 F0 00 00 + 6 bytes (05 00 00 00 00 00) | "Old lens had different commands; not sure what these are." |
| C1 80 01 06 (E-PL1) / C1 80 01 02 (E-P1) | **standby / poll packet**, 31-byte reply (30 + checksum) |
| 60 80 xx xx 00 ... | **extended packet** (aperture, focus, etc.): 4-byte command, 1 byte, then 11 more bytes, then checksum |
| B1 88 03 02 | lens answers with a single 0x00 after an extra handshake |
| C3 F0 00 00 / C2 F3 00 00 | "firmware dump"?? commented-out block emulation expects 0x08BF (2239) bytes of zeros; unfinished |

Standby reply layout as Bell labelled it (CLAIMED by him, from one lens): bytes 4/5 raw zoom +
raw focus, 6/7 focus distance, 8/9 effective aperture, 10/11 scaled zoom, 12/13 "raw focus?",
then 18 bytes unknown. Our firmware's C6 = 0x601E75C6 / record +8 fields are the same data seen from
the body side.

Extended packets from Bell's replay loop (the body sends them right after the standby poll, every
~13 ms frame):

```
60 80 06 FE 00 | 0A 00 | 01 00 00 00 00 | 00 00 00 00 00    sent once (packetNum 1), "unknown but presumably important setup command"
60 80 FE 02 00 | 0A 00 | 01 <ap+1> <ap> 00 00 | 00 ...      aperture step (value built from standby bytes 8/9)
60 80 03 FE 00 | 0A 00 | 01 00 00 00 00 | D7 FF 01 00 00     focus "all the way in"
60 80 03 FE 00 | 0A 00 | 01 00 00 00 00 | 4E 02 00 00 00     focus "a bit out"
```

This matches the body-side analysis exactly: payload byte 0 = `fcs_act_mode` (0x06 ring on, 0x03
absolute move, 0xFE none), byte 1 = `apert_act_mode` (0xFE none, 0x02 aperture move), target u16s at the
`ap_target` / `iaf_target` offsets. So **the first one-off `60 80 06 FE` packet in a real E-P1/E-PL1
capture is the ring-on packet** (fcs mode 6, no aperture action). Bell never varied it, and his
lens (a kit lens, ID not stated) never had its ring turned in the captures I could see, so nothing
about the ring reply.

Also in `fakebody.cpp` power-up: `A0 B0 FE 00 // Ring forward` and a commented `A0 B0 FE 01 //
Ring reverse` under a "Manual focus" comment. Bell's labels, unverified guesses (same bytes are
"stop of exposure" in the FT list below). Worth a look against the body's ring-off packet
(`fcs_act_mode` 0xFF, `mf_flg` = direction), which also carries a 0/1 direction byte.

### 2.2 Marcus Wolschon blog, Dec 2013
https://marcuswolschon.blogspot.com/2013/12/reverse-engineering-micro-four-thirds.html
(read). Project page: https://events.ccc.de/congress/2013/wiki/Projects:ReverseEngineeringLensProtocols
(read, only points back to the blog). Findings:
- 10 lines (clock, data, lens-to-body, body-to-lens, 2 ACKs, 2 unknown, VDD, VCC, GND). SPI 500 kHz,
  8 bit, LSB first. 4-byte commands from the camera.
- MFT start: `B0 F0 00 00` (FT and MFT both), then MFT `80 ED 01 00` (request lens data, reply not
  decoded), poll `81 E3 04 03` (reply changes without camera interaction). Aperture 4-byte
  commands `B0 D7 00 00` open etc. Focus `B0 A1 xx xx`, single AF `B0 AD 00 00` (FT, to be verified).
  BMPCC does not send a proper shutdown, VDD noisy.
- Different opcode set from Bell's E-P1 trace (80 ED / 81 E3 vs 60 80 / C1 80), consistent with
  different bodies (Panasonic BMPCC) or protocol generations.

### 2.3 Four Thirds (DSLR) protocol, Lasse Bayer (preamp.org)
http://preamp.org/revenge/four-thirds-communication-protocol (read, saved capture files linked
there: ft_logic01.7z, ft_logic02.7z, Saleae Logic format; not downloaded).
- 4-byte commands, FT poll `C0 F1 00 00` every 104 ms with 14 byte reply.
- Poll byte 8 reports focus mode: `0000 0000` single AF, `1010 0000` MF at infinity, `1001 0000` MF at
  close-up, `1000 0000` MF between. Bytes 11/12 focus distance, 15/16 focus mechanism position.
  I.e. in FT the lens reports **its own MF state and position** in the poll, the body does not
  command it. Consistent with our "ring is reported as focus position".
- Commands: `B0 A1 xx xx` change focus to/by value, `B0 AD 00 00` start single AF, `B0 D2 xx xx`
  close aperture, `B0 D7 00 00` open aperture, `B0 A0 00 00` prepare shutdown, `C0 F0 20 00` full
  lens data (26 blocks), `A0 B0 FE 00` / `A0 B1 00 00` exposure stop/start, `C0 F6/FA/FB` unknown.
- Reset line "goes high while flashing a new lens firmware" (author's guess, CLAIMED).
- Lens text at power-on: "OLYMPUS DIGITAL 14-45mm LENS".

### 2.4 Other
- DVXuser thread on MFT pinout (read): names LSB2A, LSCK, LSDIO, LSL2B, LSB2L, LSRST, LSDET; "data is
  8-bit serial SPI-style"; no commands. https://www.dvxuser.com/threads/micro-4-3-lens-electronic-pinout-for-the-focus-control.249986/
- Wikipedia: MFT mount electrical interface is 11 contacts, protocol undocumented/reverse-engineered
  (CLAIMED from search summary only).
- Searches for GitHub MFT lens emulators / ESP32 / STM32 / Commlite / Metabones MFT / DJI /
  Z CAM / Kinefinity / Blackmagic MFT focus readout: **nothing found**. Cooke /i exposes ring
  positions but is a PL-mount protocol and unrelated.
- No document names a "focus ring position" readout separate from focus drive for MFT.

## 3. Lens ID 0x110A

ExifTool Olympus.pm `%olympusLensTypes`, read from
https://raw.githubusercontent.com/exiftool/exiftool/master/lib/Image/ExifTool/Olympus.pm (VERIFIED).
Tag 0x201 LensType is 6 bytes; key is `"%x %.2x %.2x"` of (Make, Model, Sub-model) = bytes 0, 2, 3.
MFT lenses have sub-model byte `10`. Model numbers go 01-09 then 10, 11, 12... (BCD-like, no 0x0A-0x0F).

Candidates if the body's 0x110A means model byte 0x11 (high byte):
- **`0 11 10` = Olympus M.Zuiko Digital 45mm F1.8** (native Olympus prime, fits "native prime")
- `2 11 10` = Lumix G 12.5mm F12 3D (H-FT012, Panasonic; a fixed lens, unlikely)
- (`2 10 10` = Lumix G 14mm F2.5, `2 12 10` = Leica DG Summilux 25mm F1.4, `0 12 10` = 60mm F2.8
  Macro, `0 10 10` = 12-50mm EZ for neighbours.)

Caveats (do not rely without a check): the low byte 0x0A does not match the sub-model 0x10; ExifTool
has no entry with model 0x0A, and the body's class predicate treats ID 0x0B0A specially. The body's
16-bit ID may be a different encoding (e.g. type/capability bits, `& 0x0A` is tested). **Cheapest
verification**: shoot a JPEG/ORF with that lens on the E-P1 and run
`exiftool -a -G1 -LensType -LensID -LensModel file` (LensType prints the three bytes). Not verified;
the identification is a hypothesis.

Interesting: Bell's C0 F6 reply from his lens is `00 0A 10 C4 09`, i.e. contains `0A 10`: the 0x0A
and the 0x10 (MFT sub-model) bytes appear together in a lens reply, so 0x0A may be a byte the lens
itself reports (e.g. model BCD of the kit lens) rather than the exiftool model number. That reply
came from an E-PL1/E-P1 era kit lens. Mark: **unverified, suggestive only**.

## 4. Lens firmware

- Updates are done through the camera body (Olympus/Panasonic/Tamron pages): Panasonic delivers
  `.bin` or `.lin` on the card root (CLAIMED from search summaries; Panasonic procedure page
  https://av.jpn.support.panasonic.com/support/global/cs/dsc/download/fts/step1.html not read).
- Panasonic `.lin` lens firmware: forum question about decrypting/repacking, suspected encrypted,
  no answer found (CLAIMED, https://personal-view.com/talks/discussion/comment/291744 returned 404 when
  I tried to read it, so unverified). PTool (Personal-View) handles camera `.bin`, not lens.
- Olympus lens firmware: no public disassembly or format description found.
- Bell's commented-out `C3 F0 00 00` "appears to be some kind of firmware dump" is only a commented-out emulation
  of a 0x08BF-byte reply; a real lens might expose a block read here. That is a lead for dumping a
  lens's code over the protocol (CLAIMED, nobody tried), not a firmware format.
- Olympus Four Thirds update/flash goes through the lens connector (the preamp.org reset-line guess).

## 5. Leads, ranked

1. Panasonic L-mount lens firmware 2.0 shows "report without drive" is a lens firmware mode. For our
   E-P1 + 0x110A lens, assume the lens only implements the drive-on-ring behaviour. Test: capture
   (logic analyser) what other body commands, or other `fcs_act_mode` values (not 6), make the ring
   report without drive. We tried `mf_flg` 0/1/2/0x80/0xFF only; Bell's capture is compatible with a
   few more unexplored fields (+16 `iaf_target`, +18 `iaf_flg`, +19 `iaf_speed`, +20 `iaf_dist`).
2. Use `A0 B0 FE xx` and the `C0 F6`/`C1 F9` replies in Bell's source against the body's own power-up
   sequence to compare which capability bytes the lens advertises (lens ID, `& 0x0A` test).
3. Try `C3 F0` lens-code dump (Bell, unfinished) to get the lens firmware for disassembly.
4. Focus-lens alternative: OM manual says only PRO (clutch) lenses can interrupt AF with the ring;
   for a by-wire non-PRO prime the AF-interrupt hint suggests the ring report is not delivered to the
   body in AF on such lenses, unlike what the E-P1 trace shows. Different bodies/firmware, so open.

## 6. Panasonic aperture rings on Olympus bodies (web, 2026-12-09)

Labels as above: **VERIFIED** = page read in this pass; **CLAIMED** = only a search-engine summary, or a page that returned 403/404.

Lens identity note: the coordinator says the test lens is the **M.Zuiko 17mm f/1.8 (snap-focus MF clutch)** and that the body-side ID 0x110A is that lens, not the 45mm guessed in section 3. ExifTool (section 3 source, read) lists `'0 16 10'` = 17mm F1.8 and `'0 11 10'` = 45mm F1.8, so 0x110A does not map onto ExifTool's key directly either way. 0x11 = 17 decimal is suggestive (focal length?), unverified. Treat the 0x110A -> 17mm mapping as owner-supplied.

### 6.1 Do Olympus / OM bodies honour a Panasonic aperture ring?

Short answer: **no body found that does.** The body takes over aperture entirely; the ring is ignored.

- Panasonic's own compatibility page: "The aperture can be adjusted with the aperture ring only when a Panasonic digital camera is attached to the lens." The page lists OM bodies (E-M1/E-M1 II/III/X, E-M5/II/III, OM-1/OM-1 II, OM-3, OM-5/OM-5 II, PEN-F, E-M10, E-PL, E-PM, E-P) with only splash-proofing / AF / MF-clutch footnotes, no ring support. https://av.jpn.support.panasonic.com/support/global/cs/dsc/connect/MicroFourThirds_lens.html **VERIFIED**
- Cameralabs review of Leica DG Summilux 12mm f/1.4: "Aperture ring only works on Lumix bodies. Not supported on Olympus bodies." https://www.cameralabs.com/panasonic-leica-dg-summilux-12mm-f1-4-h-x012-review/4/ **VERIFIED** (one line returned by fetch tool)
- Trusted Reviews: Olympus cameras "ignore the aperture ring entirely, in effect treating it as if it's stuck at the A setting" https://www.trustedreviews.com/reviews/panasonic-leica-dg-summilux-12mm-f1-4-asph-review **CLAIMED** (search summary). A review also says the ring position is "completely ignored and the aperture control becomes fully operated by the body" (source not identified). **CLAIMED**
- B&H Q&A on Leica 10-25 f/1.7 (dated 2024-05-03): aperture cannot be controlled with the ring on an OM-1. https://www.bhphotovideo.com/c/product/1480838-REG/panasonic_h_x1025_leica_dg_vario_summilux_10_25mm.html **CLAIMED** (403 on fetch). Same lens footnotes on the Panasonic page: OM bodies get (*8) "The MF clutch function for [Disable] is not available" (verified), nothing about the ring.
- Reported failure modes when ignored: no warning, no error, ring simply does nothing, body dials set aperture (all CLAIMED from the above). Nobody reports an Olympus body that reads or honours the ring, and no firmware release note (E-M1 II 1.2 / 2.2, E-M5 II, PEN-F, OM-1) I found mentions an aperture ring. Olympus firmware notes that do exist for Panasonic lenses are AF fixes (25mm f/1.4 C-AF, H-ES200 AF) and Panasonic compat footnotes. https://www.dailycameranews.com/2018/08/olympus-e-m1-mark-ii-firmware-update-v2-2-released/ **CLAIMED** (search summary). The firmware-fix hope in one mu-43/forum review is unconfirmed.
- Lenses with a physical aperture ring (CLAIMED, from a left404 list and Panasonic pages): Leica DG Summilux 12mm f/1.4, 15mm f/1.7, Vario-Summilux 10-25 f/1.7, 25-50 f/1.7; Nocticron 42.5 f/1.2, Lumix 12-35/35-100 II, 9mm f/1.7, 25mm f/1.7: **no ring found** in search (left404 list marks rings only on 12mm, 15mm, 10-25). https://left404.com/mft-lenses.html
- Panasonic bodies: ring in 1/3-stop clicks f/1.4-16 or "A"; ring value used only in A/M modes; ring on [A] -> body aperture. https://www.manualslib.de/manual/162416/Panasonic-Hx012E.html?page=5 and dpreview thread https://www.dpreview.com/forums/thread/4127907 **CLAIMED** (summaries). So a Panasonic body does read an A/non-A state from the lens.

### 6.2 How the protocol carries the ring

**Nothing public.** No source (Bell, Wolschon, preamp.org, any forum) captures a Panasonic aperture-ring lens or names a ring/'A' field. The Panasonic-body behaviour (ring value honoured, 'A' hands control back) means the lens does report ring state in some poll/status field, and the Olympus bodies either do not read that field or lack the code to act on it. Whether it is distinct from the focus fields is **unknown**; it is almost certainly a separate field because aperture ring and focus ring are unrelated mechanisms, but this is inference, not evidence. Fotodiox/Commlite/Metabones MFT adapters and gimbal lens controllers: nothing found. Bell and Wolschon only captured Olympus/Panasonic *kit* lenses without rings (section 2).

### 6.3 Hacks / firmware mods that read rings

None found. The Olympus custom-firmware threads are OM-1 era community firmware and an unconfirmed E-M5 firmware-decryption claim (43rumors); the "Dandelion" chip for E-M5 is hardware. No EPM2Mod, om-emu or Magic-Lantern-style project for Olympus reading a lens ring. Search summaries only. **CLAIMED** (negative result).

### 6.4 Rings / buttons reported to the body independently of focus

- **Olympus MF clutch (12mm f/2, 17mm f/1.8, 12-40 PRO; OM manual calls them "MF clutch lenses"):** the body reacts to the clutch position. OM-3 manual: ring in the MF position selects manual focus "regardless of the focus mode chosen with the camera"; custom setting [MF Clutch] Operative/Inoperative ("The camera responds to the position of the lens focus ring" vs. "focuses according to the option selected for AF mode, regardless of the position of the lens focus ring"). https://learning.omsystem.com/OM-3/zz_html_manual/en/mf_clutch_76.html and .../mf_clutch_lenses_302.html **VERIFIED**. The OM-1 II manual also lists "MF Clutch Lenses" and "Disabling the MF Clutch". https://learning.omsystem.com/OM-1MarkII/zz_html_manual/en/af_mf_47.html **VERIFIED** (titles only). So the clutch position **is** a lens-to-body status bit, separate from focus position, honoured at least by newer bodies; the "Inoperative" setting shows the body can ignore it.
- **Pulling the clutch makes the lens jump to its last MF position**, so the engraved distance scale stays consistent (a user answer, with an AI answer repeating it). https://www.uniquephoto.com/community/qa/olympus-e-m10-ii-why-does-pulling-the-focus-clutch-reset-focus-and-can-i-stop-it **VERIFIED** (read, forum-grade). Implication: in the MF position the lens positions focus from the **ring**, i.e. the ring's rotation is both read and used to drive focus in the clutch's MF mode (the 17mm is not a pure mechanical link: reviewed.com notes "a little lag" with the snap ring engaged; diglloyd says pulled-back mode is a coarse "stepped" mode, stepless when ring is forward).  https://diglloyd.com/prem/s/ML/FourThirdsLenses_OlympusMicro/lenses-Olympus-17f1_8-stepped-focusing.html **VERIFIED** (excerpt read). Whether the ring angle is ever reported without moving focus: **no evidence**.
- **Panasonic bodies read the clutch/"snapshot"/L-Fn state too.** GH5 compatibility page footnotes: (*14) "MF operation is not available via Image App when 'MF mode with distance scale' or 'Snapshot focus' or 'Manual Focus Clutch'"; (*23) "Focus Ring Lock is not available when 'Snapshot focus' or 'Manual Focus Clutch'"; (*13) 12-40 PRO / PRO II L-Fn button needs Panasonic **body** firmware update. 12mm f/2 and 17mm f/1.8 carry (*14)(*23). https://av.jpn.support.panasonic.com/support/global/cs/dsc/connect/gh5.html **VERIFIED**. This shows (a) clutch/snapshot is a lens-to-body state, (b) L-Fn button is a lens-to-body event that needs body-side code.
- **Panasonic 10-25 / 25-50 also have an MF clutch plus an aperture ring** (OM bodies: footnote (*8), [Disable] unavailable). **VERIFIED** (Panasonic compat page).
- A dpreview thread (403 on fetch, summary only) says pulling the clutch alone does not enable magnify/peaking on Olympus E-PL1-era bodies (a function button was needed), whereas Panasonic bodies do auto-enable MF aids. https://www.dpreview.com/forums/thread/4421844 **CLAIMED**.
- **E-P1 / pre-2012 bodies and clutch:** no source found stating whether an E-P1 sees the clutch. Olympus support Q&A (epm1) just names the three lenses: 12-40 PRO, 12mm f/1.8 [sic], 17mm f/1.8, "Manual Focus Clutch Focusing". https://support.jp.omsystem.com/en/support/imsg/digicamera/qa/products/epm1/ **VERIFIED**. Your own analysis (ring-on `fcs_act_mode` 6, lens drives focus) is the only data point for the E-P1; MF-clutch state likely rides in the standby poll reply, but no capture identifies the field.
- Panasonic Lumix S "focus ring as control ring" is lens firmware Ver 2.0 (section 1), the only "ring reported as a control" feature found.

### 6.5 What this means for the E-P1

- A Panasonic aperture-ring lens would **not** give a readable ring on the E-P1 with stock firmware: the E-P1 (like all Olympus bodies) ignores that state. The lens-side protocol field is undocumented, and no body-side E-P1 code for it is known.
- It could still help *if* we find the field: it is a genuine ring state (aperture ring position plus A flag), sent to bodies by the lens without driving focus. That is the one candidate in the MFT world that reports a ring **without** focus motion. Cost: need a Panasonic lens, a logic-analyser capture on a Panasonic body (turn the ring, watch the poll bytes), then add the read to E-P1 firmware. 12mm f/1.4 / 15mm f/1.7 are the cheapest lenses with ring + A.
- The 17mm MF-clutch position is the better lead for the current lens: it is already a separate lens-to-body flag, E-P1 era firmware may or may not read it. Use the MF-clutch flag as a 2-state switch (cheap) and the aperture-ring candidate as a multi-position control (needs capture).
