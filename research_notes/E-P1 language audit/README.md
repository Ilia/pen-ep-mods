# E-P1: what a non-English camera language meets (#178, found by #164), 2026-12-24

`audit.mjs` reads a build's bytes (no camera, no emulator). `results.md` and `results.json` hold its output for `e-p1-v27-overlays16`
(the 2.7 beta, sha256 077f4fb7...d157) and `e-p1-v26` (2.6, 772f95cd...1f1d). Tests: `audit.test.mjs`. **V** verified, **I** inferred,
**U** unknown.

```sh
node "research_notes/E-P1 language audit/audit.mjs" e-p1-v27-overlays16 e-p1-v26 --json results.json > results.md
node --test "research_notes/E-P1 language audit/audit.test.mjs"
```

## What the camera does with languages (V)

- Block 1 starts with a directory of **34 language packs** (row r at 16 * (r + 2): flash address, length). Codes: JPN ENU DEU FRA
  ESP CHS CHT KOR ITA RUS PTG CSY NLD DAN NOR SVE ELL ETI FIN HRV HUN LTH LVI PLK SKY SLV SRB TRK UKR THA BGR IND MSL ROM.
- The camera copies the chosen pack to **0xAFE5F100**, a fresh camera's Japanese first. The lab's start-up shows the length of
  each flash read equals the pack length, for ja, en, zh-CN and zh-TW (V, emulator). A pack is pre-relocated for that base.
  Its word at +16 (**0xAFE5F110** in RAM) is its own text table: 16-byte entries, word 0 = record {u16 n, u16 1, n UTF-16}.
- **Only ENU's header word is 0xAFE8F234** (V, all 34 packs). That address is the English table, which 2.6's film-name EXIF stub,
  2.7's film name on screen (#17) and the SD look loader all use at a fixed address.
- The scan of the build's new bytes for absolute addresses into the language RAM finds exactly those three users (V, both
  builds). The other hits are 4 entries of the English table that #57 / #89 repointed, and 5 unaligned 4-byte runs inside code
  and copied tables, which are not addresses (I).

## Per reader

| Reader | Builds | In a non-English language |
|---|---|---|
| Film-name EXIF stub 0x6F33A000 (any shot in ART 1-6, or P/A/S/M with Picture Mode 7-12) | 2.6, 2.7 | reads pack data as the record pointer. Static prediction for the 33 packs (`results.md`): **faults on at least one look in 25** (JPN FRA CHS CHT ITA RUS PTG CSY NLD DAN ELL ETI FIN HRV HUN LTH LVI PLK SKY SLV SRB TRK UKR BGR ROM). Reads RAM outside its pack in 6 (ESP KOR NOR THA IND MSL, content U), so it may fault or write garbage. DEU is shorter than the address, so it reads whatever an earlier pack left (U). SVE writes wrong Swedish words ("STILLBILD", "VIDEOSEKVENS", single characters). Emulator, real start-up (V): ja 10 of 12 look codes fault, zh-CN 12, zh-TW 12; English 0 (`../E-P1 film name EXIF/textlang/`). |
| #17 film name on screen (FILM NAME ON, a look active, live view) | 2.7 only | byte reads, so only addresses outside RAM fault: 23 packs predicted to fault on at least one look; SVE draws wrong words. Emulator (V): ja 10 of 12 cases fault, zh-CN 12, zh-TW 10. |
| SD look loader (start-up, LOOKS/ARTn.LUT with a name) | 2.6, 2.7 | compares the entry word with the stock English pointer and writes only on a match. No non-English pack holds that value there, so it writes nothing (V, all 33). |

The emulator maps 256 MiB at 0x60000000 and 0xA0000000. A misaligned halfword load faults there (fault 3), and so does a read
outside the map (fault 2). Whether the real E-P1 faults on each address, and what a fault does there (crash, freeze, reset), is
U: none of this has been tried on a camera in another language.

## Menu texts (no fault, wrong words)

The build changes 22 English texts (block 1, English pack only): the look names 58-63, the Fn help 350, 418-422, 451, 477,
534/535/537, 547/548 and 549-551 (the #89 labels in block 0). Every menu draws them through the loaded pack's own table, the
stock path. So another language shows that pack's stock text for the same id: no fixed address is read and nothing faults (I,
from the data; the lab cannot open MENU or the Custom Menus).

What another language shows (`results.md`, every pack):
- **Custom A:** PEAKING as "EYEPIECE SHUTTER" (translated), ZEBRA and PEAKING LVL as "DIAL P" and "DIAL M" (translated),
  FOCUS METER as "B1".
- **Custom D:** FILM NAME as "B2", BATTERY % as "B3".
- **Custom E:** MIN SHUTTER as "ѷ" (a blank placeholder) in most packs, or the pack's slow-flash-limit text (FRA, CHS, CHT, PLK).
- **The peaking colour W:** "DIAL S" / "DIAL MENU".
- **IMAGE ASPECT values from 2.6/2.7:** XPN, 21:9 and 5:4 show the print sizes "100mm×150mm", "11"×17"" and "8"×10""; 2:1 shows "A9".
  The icons are images, so they are right.
- **Fn FUNCTION:** the PICTURE MODE help shows that pack's white-balance help text.
- **PICTURE MODE strip and menus:** the stock ART names in that language. Card names (LOOKS/ARTn.LUT) show only in English
  (the loader repoints English entries only).

2.6 has the same, minus the #89 rows (no 477, 547-551).

## Fix design for 2.8 (owner/agent decision, #164; moved to 2.8 as #178)

- Both readers act only while the header word at 0xAFE5F110 is 0xAFE8F234. In any other language: EXIF keeps "OLYMPUS DIGITAL
  CAMERA" and the top row shows no name. No translated names: the SD names exist only in the English entries.
- Menu labels: point the 33 other packs' table entries of the 14 rewritten texts (350, 418, 419, 421, 422, 451, 477, 534, 535,
  537, 547, 549, 550, 551) to English records kept in block 0. A pack's own records cannot be used: another pack is loaded
  over them. The look names 58-63 stay each language's stock names.
- State and next steps: `../E-P1 film name EXIF/README.md`, section "State for 2.8".
