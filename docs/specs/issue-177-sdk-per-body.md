# #177 SDK per-body address tables (E068, E070, E085)

## State / next step

- **Done:** per-body tables in `sdk/bodies/{e068,e070,e085}/`; `body.py`, `gen_fw.py`, `gen_ld.py`, `build.py` take the body from the
  recipe; every pinned E-P1 build and overlays15 byte identical (`research_notes/SDK per body/identity.py`).
- **Next:** shared C and assembly take their numbers from `body_gen.h` / `body_gen.inc` / `ctx.h`; then the E070 and E085 stub recipes
  and their emulator checks; suites for E070; `sdk/README.md`; this spec.
- **After each step:** `heavy.sh python3 -I "research_notes/SDK per body/identity.py" "$PWD/build/identity"` must print `same` five times.
