# What the licence covers

The [MIT licence](LICENSE) covers what was written for this repository: the tools, scripts, build specs, notes and
reports. Some material here comes from, or is derived from, other people's work and keeps its own terms.

## No firmware in this repository

No Olympus firmware image, decoded block or built firmware file is in this repository or its history. `tools/fetch.py`
downloads the official files from OM Digital Solutions' own update server to `firmware/` (git-ignored), and the
builds are made on your computer into `build/` (git-ignored).

## Not covered by the MIT licence

| Material | Where | Terms |
|---|---|---|
| **Olympus firmware facts.** Addresses, a few quoted original bytes (the `expect` fields, at most 16 bytes each; longer runs are checked by sha256 and not quoted), and names and strings quoted from the firmware | `builds/`, `bodies/`, `tools/`, `emulator/` | Copyright Olympus / OM Digital Solutions. Included only as far as needed to identify and modify a firmware file that you download yourself. This project is not affiliated with Olympus or OM Digital Solutions. |
| **Film look data.** The 24 tone tables, look curve and saturation value written by `e-p3-no-ibis-portra-v18` and its successors, and the Tri-X and Velvia tone tables and gains of `e-p3-no-ibis-films-v110` (the `new` fields of their film ops), made from EPM2Mod's fits `trix.npz` (spektrafilm profile `kodak_trix`, `dev` branch) and `velvia100-n2.npz` | `builds/e-p3-no-ibis-portra-v18.json`, `-v19.json`, `builds/e-p3-no-ibis-films-v110.json` | Derived from [EPM2Mod](https://github.com/cfu288/EPM2Mod)'s `film-portra-xp`, which was fitted to [spektrafilm](https://github.com/andreavolpato/spektrafilm) by Andrea Volpato (Kodak Portra 400 → Portra Endura). Licensed **CC BY-SA 4.0** ([licence](https://github.com/andreavolpato/spektrafilm/blob/main/SPEKTRAFILM_LICENSE.txt)). Modified here: EPM2Mod's per-channel curve applied to the E-P3's own default tables (`tools/port_film_xp.py`). This file is shared under the same licence. |
| **E-P1 film look data.** The tone curves, 6-axis values, white-balance pairs, monochrome matrix, diffusion weights, vignette parameters and menu names of `e-p1-no-ibis-peaking-films-v21` (the ops whose note starts with `ep1-film-mod`) | `builds/e-p1-no-ibis-peaking-films-v21.json` | From [ep1-film-mod](https://github.com/MrJoshMurray/ep1-film-mod) by MrJoshMurray, MIT (Copyright (c) 2026 Christopher Fu, per its LICENSE), converted unchanged by `tools/port_ep1_film_mod.py`. Its sample photographs are all rights reserved and are not used here. |
| **om-emu derived code.** `emulator/e085/e085.mjs` and `e085dev.mjs` are generated from om-emu's E-PM2 boot lab with every address translated to the E-P3 | `emulator/e085/` | [om-emu](https://github.com/flatpanda/om-emu), MIT, Copyright (c) 2026 om-emu contributors; EPM2Mod's fork [cfu288/om-emu](https://github.com/cfu288/om-emu), branch `e101`, commit `291b4ab`. Notice: `emulator/e085/LICENSE-om-emu`. |
| **Camera photos** `e-p1.jpg`, `e-p2.jpg`, `e-p3.jpg`, `e-p5.jpg`, `e-pl8.jpg` | `docs/images/` | Wikimedia Commons, resized: E-P1 © Julien Min GONG, CC BY 2.0; E-P2 © Martin Taylor, CC BY 2.0; E-P3 © Frode Inge Helland, CC BY-SA 3.0; E-P5 by Sacher Khoudari, public domain; E-PL8 © 之乎, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Sources linked in the [README](README.md#acknowledgements). |
| **Submodules** | `third_party/EPM2Mod`, `third_party/om-emu` | Links only, each under its own licence (MIT). |

## Credits

- **EPM2Mod** by Christopher Fu, https://github.com/cfu288/EPM2Mod (MIT): the Disable IBIS edits on the E-PM2, the
  film-look method and data, and the reference this port follows.
- **ep1-no-ibis-mod** by MrJoshMurray, https://github.com/MrJoshMurray/ep1-no-ibis-mod (MIT): the E-P1 build with the
  BODY 1.5 marker, flashed and booted on a camera. `builds/e-p1-no-ibis-v15.json` reproduces that file byte for byte.
- **ep1-film-mod** by MrJoshMurray, https://github.com/MrJoshMurray/ep1-film-mod (MIT): the six E-P1 film looks and
  the E-P1 colour-pipeline map. `tools/port_ep1_film_mod.py` rebuilds its BODY 1.9 file byte for byte before reusing it.
- The research report in `reports/` cites many other projects; each keeps its own terms.

## Tools you install yourself

GNU binutils for `mn10300-elf` (GPL-3.0-or-later), Node.js (for om-emu), Python 3. None of their code is in this
repository.
