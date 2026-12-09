# TODO

The plan moved to GitHub on 2026-12-09. This file no longer lists items or their state, so it cannot go out of date.

| What | Where |
|---|---|
| Every planned item, one issue each | [issues](https://github.com/Ilia/pen-ep-mods/issues) |
| What ships in which release | [milestones](https://github.com/Ilia/pen-ep-mods/milestones); the themes are in the [README roadmap](README.md#roadmap) |
| State of each item: Backlog, Ready, In progress, In review, Done | [project board](https://github.com/users/Ilia/projects/5) (the owner's view) |
| Builds waiting for a camera test | the board's **In review** column; each has a test plan in [`docs/releases/`](docs/releases/) |
| How an item will be built, and how to rebuild what exists | [`docs/specs/issue-N-*.md`](docs/specs/); cross-spec clashes in [`docs/specs/README.md`](docs/specs/README.md) |
| What was found and tested on each body | `bodies/<body>/NOTES.md` |

The item tables this file held until 2026-12-07 are in git history: `git show c201291:TODO.md`.

## Rules that still hold

- **Stills first.** Movie-only features are not planned: log movie profile, raised recording limit, 4K / bit rate,
  vertical-video flag, USB webcam.
- **One build per feature**, camera-tested alone before it is combined (README, "Rules").

## Where the ideas come from

The projects in EPM2Mod's [landscape list](https://github.com/cfu288/EPM2Mod/blob/main/docs/reference/landscape.md),
mainly the PEN line and the E-P3's own generation:
[EPM2Mod](https://github.com/cfu288/EPM2Mod) (E-PM2, TruePic VI),
[fovea](https://github.com/leanderkuehnel0/fovea) (E-PL3, the E-P3's sibling),
[Caduceus](https://github.com/cakelesscoder/caduceus-ep7) (E-P7) and its [OM-3 port](https://androidfanman.github.io/caduceus-om3/),
[firmware-ep7](https://github.com/phocean/omsystem-ep7) (E-P7),
[E-P5 film simulation](https://github.com/thrains0220-byte/ep5-fw-reverse),
[PEN-F HSL](https://github.com/fishcu/oly_fw_analysis),
[fenykl](https://github.com/atx/fenykl) (E-M10 Mark II),
[Mark One](https://github.com/superhighfives/mark-one) (E-M5, TruePic VI),
[ep1-film-mod](https://github.com/MrJoshMurray/ep1-film-mod) (E-P1).
