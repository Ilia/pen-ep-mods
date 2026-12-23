# E-P2 port of e-p1-v26-xpn21 (#136): status (parked 2026-12-11)

`port_v26.py` is the core. Areas are `area_*.py`, checked cumulatively with
`python3 -I "research_notes/E-P2 port/port_v26.py" --areas area_base,area_film --check`. No build spec was written.

## Areas

| Area | State |
|---|---|
| area_base (ops 0-3, 140, 141, 155, 156, 428, 429) | passes, all V |
| area_film (ops 29-139 except 5) | **unfinished**: ops 29-111 passed the check (81 ops with base, sha256 93a9a59b…). The route A menu rebuild (112-133) and the burst rebuild (134-139) are written but have not been run |
| area_fn, area_sa, area_aspect | not started |

## Core additions (port_v26.py)
- `twin()`: E-P1 and E-P2 code match instruction by instruction, with targets and addresses allowed to differ. `find2()`: masked run search with rel8 branches also masked. `located()`: a unique find2 hit plus a twin match counts as V, and every target pair it finds is registered.
- `not_ref()`: stock hits from `stock_refs_into` that were read by hand and are not references (three are recorded in area_film).
- Placement: the route A data and the burst block are no longer region-mapped. They are rebuilt at 0x6F33B100 and 0x6F33E000. ALLOWED2 now runs to 0x6F340400 (#127 s6.3 headroom, below #85).

## Findings with evidence (area_film)
- The curve, wheel, matrix and WB tables (29-43, 47-55, 63) sit in identical runs of 1 KB or more on both bodies, with delta 0xD514 or 0xD554. All V.
- The labels (44-46, 56-58) map through text ids, E-P1 58-63 → E-P2 59-64, with the same strings. V.
- The PRO-MIST weights (59-62) were located: the LV code at 0x6F55F693 and the still code at 0x6F59CB7E. The blend call goes 0x6F5666E1 → 0x6F592B9C. V.
- The ART LV jump table is at E-P2 0x6F5CBDA0, holds codes 69-88, and is referenced from 0x6F55C1AD. The handler classes match for all 16 shared codes. Ops 64/65 → 0x6F5CBDB0 / 0x6F5CBDD4, byte f4 → b7. V.
- SD loader:
  - Card-ready flag 0x602090CC → 0x60415CF8 (twin of the mount code).
  - Cache clear 0x6F1F74F7 → 0x6F1FC964.
  - RPC client 0x6F1BC9E7 → 0x6F1BCBCE.
  - The E-P2 has no queue constant 0x22660EA5. The file-service queue id is the u16 cell 0x6F1AC86C (file-task init 0x6F22FAB6), so the loader now uses `movhu (0x6f1ac86c),d0`.
  - The whole-file read path twins on the E-P2.
- **Picture Mode:** the E-P2 has 7 stock modes (raw 7, code 7, listed first; record 0x6F4D4954, op-52 entry 0x6F48E858 with 11 records, pop-up 363 with 7 rows). The film looks become raw/code 8-13, and the route A stub gets the fixes cmp 7→8 and add -7→-8. The Fn area must use 8-13 too.
- **Drive rules:** the E-P2 has 50 rules (Diorama, code 86), entry 0x6F4BE9F8. The dependency table is 0x6F4A953C with 47 entries (cmp 47 at 0x6F3BE1D5 and 0x6F3BE1D8).
- **Free elements:** E-P1 1239-1244 → E-P2 1236-1241, and 536/537 → 538/539. All point at the empty list 0x6F4878D4.

## Dropped (with reasons, in area_film)
- **Vignette, ops 86-96.** The E-P2 Pin Hole post-pass 0x6F59CF33 has a different frame (52, ctx in d3, struct at (8,sp)), and its dispatcher has the extra codes 86/88. Porting it means rewriting vig.s. Op 85 (records) is kept.
- **Op 103.** The E-P1 code 0x6F1FE500-0x6F1FFC00 does not exist on the E-P2.

## Next
1. Run the check with the route A and burst rebuilds and fix what it refuses.
2. Add tests for area_film.
3. area_sa: op 5 hook at E-P2 0x6F559FF4. Its replay is `clr d0; mov d0,(8,sp); mov (0x60470930),d0; jmp 0x6F559FFD`. Check first that 0x6F559FF4 is the function entry.
4. area_fn (codes 8-13), then area_aspect.
