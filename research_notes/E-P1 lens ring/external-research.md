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
