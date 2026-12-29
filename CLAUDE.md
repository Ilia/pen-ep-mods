# pen-ep-mods

## Settings regression check in every firmware test phase

For new features, fixes and combined builds on E-P1, E-P2, E-P3, E-P5 and E-PL8, run this
before staging and before merging. See [Compare PEN settings reports](docs/specs/issue-212-pen-camera.md).

1. Define the expected changes first. Replay the same inputs from the same initial state on
   stock or the last accepted build and on the exact candidate. Check the intended setting
   and unrelated settings, including cancel and restart when relevant.
2. Where the emulator can export a full report, run `camera/pen_camera.py snapshot` at each
   checkpoint, then `check` against the reviewed transition. Fail on missing changes, extra
   changes, wrong values or invalid reports. Never generate the expectation from the candidate.
3. Where export is unavailable, assert actual current and stored values through the body's
   emulator getters or bank reads. Record the exact coverage gap. Never fill missing rows,
   count synthetic data as a device result or mark an unobserved behaviour passed.
4. Record the baseline, candidate, commands, expected and observed differences and remaining
   hardware checks in the feature spec and test results. Keep the image, startup and recovery
   checks. Resolve unexpected changes before staging or merging.

## Keep the board in sync

Board: https://github.com/users/Ilia/projects/5 ("Pen EP Mods"). Every issue you work on has a card there.
**Move the card in the same step as the work changes state**, not at the end of the session, and check the
card's status before you report an item done.

| Status | Means |
|---|---|
| Backlog | No research yet, parked, or blocked by another issue |
| Ready | Research spec written (`docs/specs/issue-N-*.md`), nothing built |
| In progress | A build is being written now (code, spec in `builds/`, tests) |
| In review | Build pinned, test plan written, waiting for the owner's camera test |
| Done | Camera-passed and closed, or closed as not planned |

- When a card moves, comment on the issue with what changed (build name, sha256, test plan path, camera result).
- The milestone is the release (`E-P1 2.7`, `E-P2 2.8`, ...). Set it when an item is planned into a release.
- A camera pass closes the issue; the board moves a closed issue to Done by itself.
- **Never write `fix #N`, `fixes #N`, `close(s) #N` or `resolve(s) #N` in a commit message unless the issue is
  meant to close.** GitHub closes it and the board files it under Done (#44, #112 and #119 were closed this way
  by docs commits on 2026-12-08). Write `#N: ...` or `for #N` instead.

```sh
gh project item-list 5 --owner Ilia --limit 300 --format json      # cards: id, status, milestone
gh project item-edit --project-id PVT_kwHOAAEoc84Bu3PX --id <item id> \
  --field-id PVTSSF_lAHOAAEoc84Bu3PXzhs5sF0 --single-select-option-id <option>
# options: Backlog f75ad846, Ready 61e4505c, In progress 47fc9ee4, In review df73e18b, Done 98236657
```

## Every build is recorded with its issue, and can be rebuilt from the spec

A build is three things: the build spec `builds/<name>.json` (in git), the issue's spec
`docs/specs/issue-N-<slug>.md` (in git), and the firmware file in `build/<name>/` (stays on the Mac mini,
git-ignored, never published or attached to an issue).

- **The build spec is in the repo and named on its issue.** No build exists only as a folder in `build/` or only
  on a side branch without the issue saying where. The spec's `description` names the issue (`#N`).
- **The issue's spec has a section "Builds: reproduce and rebuild"**: one row per build (spec file, pinned sha256 or
  "not pinned", state: built / on camera / passed), and the exact commands, run and checked, for both steps:
  1. firmware from the build spec: `python3 -I tools/fetch.py <body>` then `python3 -I tools/make.py builds/<name>.json`;
  2. the build spec from its sources: the builder command, what it needs (toolchain, base spec), what it checks.
- **When a build is made, changed, pinned or camera-tested, update that section and comment on the issue** with the
  same facts (spec path, sha256, commands) in the same step as the board move.
- A build that is dropped keeps its row, marked superseded, with the commit that still holds its spec.

## Mutation runs: two workers, always

`mutmut run --max-children 2`, niced, as each `pyproject.toml` header gives it. mutmut 3.10 reads no worker setting from
`pyproject.toml` and defaults to one worker per core, which crashed the Mac mini (10 cores, 16 GB) on 2026-12-09. The C
mutation scripts (`sdk/tools/cmut.py`, `research_notes/E-P1 lens ring/mutate_ring.py`) cap themselves at 2.

## README.md and TODO.md hold no item state

The board and the milestones are the plan. `README.md` "Roadmap" names the releases and `TODO.md` points at the board; when
a release ships, update the README version tables and the roadmap row, nothing else.

## Camera findings go into the emulator

The owner wants as few camera flashes as possible. Every build passes the emulator checks (`tools/make.py` gate) before it goes to
the camera, and the test sheet lists only what the emulator cannot check.

- **When the camera shows a fault the emulator checks missed, add it to the emulator before fixing it:** a check in `emulator/ep1/`
  (or the build's unit tests) that fails on the build the camera ran. Then fix it and show the same check passing on the new build.
- Name the finding and the new check in the issue comment, the test sheet and the spec's "Builds" section.
- If it cannot be modelled (how the LCD looks, timing, sensor, lens, power-off persistence), say why in the test sheet's
  "Checked on the computer, not on a camera" section, so that camera step stays.
