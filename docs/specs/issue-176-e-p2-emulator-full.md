# #176 [E-P2][2.7][P0] Emulator: start-up to live polling and full live-view replay for E070

Body: E-P2, stock 1.3 (`firmware/OLY_E_070_1302_0000_0000.BIN`, E070, block 0 at 0x6F181420). Host tooling only: no camera firmware here.
Labels: **V** verified (disassembly or an emulator run), **I** inferred, **U** unknown.

## State / next step (pick up from here)

- **Step 1 done (V):** the unmodified stock image runs from its reset vector to live polling, both cores, 1.5 s of lab time in about 3.3 s of wall time.
- **Step 2 done (V):** the live-view hook site 0x6F559FF4 is passed once per frame, through a replay trampoline; the inferred cells are read live (section 4).
- **Step 3 in progress:** feature checks against stock, one commit each (section 5 has a line per check with its state).
- Run: `heavy.sh node emulator/check_e070_live.mjs CANDIDATE.BIN`. Look at the screen: `research_notes/E-P2 emulator/keys.mjs`.
