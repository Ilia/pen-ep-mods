"""Check 3 for an E-P3 build: the emulator runs a camera can't be bricked by. Exit 0 when every check passes.

    python3 -I emulator/check_e085.py [PATCHED_BIN]      (default build/e-p3-no-ibis-v17/card/DCOLYMP/E0859999.BIN)

1 boot      stock and patched both finish start-up (Usr1_3, ':-)', no fault, no updater detour, no refused access)
2 differs   compare the report with stock, including ordered events and destinations. With the stabiliser off,
            allow only the two known fault lines to disappear and the reviewed schedule for that mode
3 way back  patched installed + OK held + the stock file on the card. no-ibis: the update completes, and the flash
            then holds every block of the stock file, byte for byte. A build that keeps the stabiliser: the update stops
            where stock's own does (the stabiliser controller step, not modelled), before any firmware block is written
4 control   no-ibis: the same flash compared with the patched file: the build's changed main-block bytes differ, no
            other block does (the check can fail). Otherwise: stock installed stops at the same step, flash unchanged
5 accepted  stock installed + the patched file: found, checked and unpacked as the stock file is, up to the stabiliser step
6 refused   patched installed + the patched file with one byte flipped: checksum error, no firmware block written
"""
import os, re, subprocess, sys, tempfile
from difflib import unified_diff
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from oe import unpack
NODE, DRIVER = ROOT / "build/node/bin/node", ROOT / "emulator/boot-e085.mjs"
STOCK = ROOT / "firmware/OLY_E_085_1600_0000_0000.BIN"
SIX_SLOT_IMAGE = "15818364612284a2136d85222a24190acfde8838e0779fabbe89f1c5042c2790"


def packed_env() -> dict[str, str]:
    # Research probes can replace flash bytes or turn unmodelled device
    # accesses into successful reads and writes (E085_EXTRA).
    return {k: v for k, v in os.environ.items() if not k.startswith("E085_")}


def run(*args: str) -> str:
    return subprocess.run([NODE, DRIVER, *map(str, args)], env=packed_env(), stdout=subprocess.PIPE,
                          text=True, timeout=1800, check=True).stdout


def card(d: Path, data: bytes) -> Path:
    (d / "DCOLYMP").mkdir(parents=True, exist_ok=True)
    (d / "DCOLYMP/E0859999.BIN").write_bytes(data)
    return d


def body(report: str) -> list[str]:
    """The report lines that must be equal between two boots: no timings, no image line, no hook counts."""
    keep = []
    for l in report.splitlines():
        if l.startswith(("stop:", "stand-ins", "I2C", "GIO pins", "console (")):
            continue
        keep.append(l)
    return keep


# Cold no-card controls, documented in the E085 emulator spec.
EVENTS = "application events taken: "
DEFAULT = EVENTS + "393 across 78 destinations: d80390d949d654abd2eb624e48781c73659f83eb77f0d32f32286f9ff8c7e959"
ALTERNATE = {
    "fixed": EVENTS + "394 across 78 destinations: f644e6f3f2d3c4ba1b3861d680a46c5f96619be7b7dc764e9ce1689855aa3fae",
    "setting": EVENTS + "394 across 78 destinations: 1952afc4f69c2484e92be82d9fef0d43ab126ab8eb6be2fe39c2b27a6a771c15",
}


# The two 1.V images use selectable IS but deliver the same boot events
# as 1.P with empty settings. Require that exact order for these files.
VIGNETTE_IMAGES = {
    "56f4469a0234eeba4a80836ffc49fd7c3278687787569c40f8e4a16ae9c3e2af",
    "7673c1b96e14b9e9e4fb39cf9d1bd28a66470aa6a6efa0ae4dc777cc875090f0",
}


def boot_checks(rs: str, rp: str, mode: str, image_sha256: str = "") -> list[tuple[str, bool]]:
    results = [("boot: stock", "STAGE 2: PASS" in rs), ("boot: patched", "STAGE 2: PASS" in rp)]
    bc_s = re.search(r"BC transactions (\d+)", rs).group(1)
    bc_p = re.search(r"BC transactions (\d+)", rp).group(1)
    stock, patched = body(rs), body(rp)
    if [line for line in stock if line.startswith(EVENTS)] != [DEFAULT]:
        raise SystemExit("unexpected stock E085 event schedule")
    vignette = image_sha256 in VIGNETTE_IMAGES
    if vignette and mode != "setting":
        raise SystemExit("BODY 1.V requires selectable IS")
    if mode != "stock":
        stab = re.compile(r"\s*(?:BS\.)?\[damage info\]:(Not SUCCESS|Damage OFF) : 823c")
        stock = [line for line in stock if not stab.fullmatch(line)]
        if vignette:
            stock[stock.index(DEFAULT)] = ALTERNATE["fixed"]
        elif ALTERNATE[mode] in patched:
            stock[stock.index(DEFAULT)] = ALTERNATE[mode]
        results.append(("stock report and verified IS-off event schedule", stock == patched))
        results.append((f"stabiliser controller transactions {bc_s} -> {bc_p}", bc_p == "0" and bc_s != "0"))
    else:
        results.append(("boot report equals stock", stock == patched))
        results.append((f"stabiliser controller transactions {bc_s} -> {bc_p}", bc_p == bc_s))
    if stock != patched:
        print("\n".join(unified_diff(stock, patched, "expected boot", "candidate boot", lineterm="")), file=sys.stderr)
    return results


def same_but(out: str, diffs: dict[int, int]) -> bool:
    """Each changed block differs by its changed bytes, every other block IDENTICAL."""
    return out.count("IDENTICAL") == sum(d == 0 for d in diffs.values()) and all(
        re.search(rf"OE {k:#06x} at 0x[0-9a-f]+: {d} bytes differ", out) for k, d in diffs.items() if d)


def stabiliser_mode(stock: bytes, main: bytes) -> str:
    # A partial port must not silently fall back to the stock checks.
    hooks = [(0x108085, bytes.fromhex("dddb1117000004")),
             (0x266163, bytes.fromhex("dc1d310100cbcb")), (0x137BAE, bytes.fromhex("dc02171400cb"))]
    original = (main[0x10ADEE] == stock[0x10ADEE] and main[0x137BB9:0x137BBB] == stock[0x137BB9:0x137BBB])
    if any(main[o:o+len(data)] != stock[o:o+len(data)] for o, data in hooks):
        if not (original and all(main[o:o+len(data)] == data for o, data in hooks)
                and main[0x2790F8:0x2790FD] == b"\xcb" * 5):
            raise SystemExit("incomplete or conflicting E085 stabiliser edits")
        return "setting"
    if original:
        return "stock"
    if main[0x10ADEE] == 0 and main[0x137BB9:0x137BBB] == b"\xcb\xcb":
        return "fixed"
    raise SystemExit("unknown E085 stabiliser bypass")


def run_replays(image: Path, variable: str, tests: dict[str, str]) -> None:
    """Node counts a file with no matching tests as a pass. Require the named TAP results."""
    env = packed_env()
    env[variable] = str(image.resolve())
    pattern = "|".join(re.escape(name) for name in tests.values())
    result = subprocess.run(
        [NODE, "--test", "--test-concurrency=1", "--test-reporter=tap", f"--test-name-pattern=^({pattern})$",
         *(ROOT / "emulator/e085" / file for file in tests)],
        env=env, stdout=subprocess.PIPE, text=True)
    print(result.stdout, end="")
    result.check_returncode()
    passed = re.findall(r"^ok [0-9]+ - (.+)$", result.stdout, re.MULTILINE)
    # Require one complete Node TAP summary. A matching pass line alone
    # can hide a skipped file, a truncated report or two concatenated runs.
    n = len(tests)
    summary = re.findall(r"^(?:1\.\.|# (?:tests|pass|fail|cancelled|skipped|todo) |not ok ).*$",
                         result.stdout, re.MULTILINE)
    expected = [f"1..{n}", f"# tests {n}", f"# pass {n}", "# fail 0", "# cancelled 0", "# skipped 0", "# todo 0"]
    if sorted(passed) != sorted(tests.values()) or summary != expected:
        raise SystemExit(f"missing or skipped E085 replay: {variable}")


def combined_body(main: bytes) -> bool:
    return main[0x47DBE0:0x47DBEA] == "2.7\0\0".encode("utf-16le")


def check_camera_faults(main: bytes, image: Path) -> None:
    # Only the exact six-slot, first ten-slot and on-camera images predate
    # these checks. A broken hook must not select the archived test set.
    if not combined_body(main):
        return
    digest = sha256(image.read_bytes()).hexdigest()
    if digest in {
        SIX_SLOT_IMAGE,
        "60adc1fca9e1afd7a30f9878a135e52b275365c2108cdb55d73353b547790ad0",
        "7d67e18a563ea34c76b31ba8ac91b9e1862cf8886ff085699b1bc4a8b1dbdec8",
    }:
        return
    native = digest != "42ff492d3be0972fc2f0197577e4c8514d05f18df945f0d035b89ce0e8cd3683"
    # The first native text build predates the 21:9 and idle reports.
    follow_icons = native and digest != "e8cd7464036b393ec98955e6a94c0114cb7cd8ad5f21881c66827fecaa7827d3"
    ram_palette = follow_icons and digest != "9f615516c8f720e74eac2f66eb1eafc786cbac49ef155b4230b3763bcf289f0f"
    with tempfile.NamedTemporaryFile(dir=ROOT / "build") as data:
        data.write(main)
        data.flush()
        for name in ("peaking follows the positioned TFT image through all nine aspects",
                     "portrait padding cannot close the focus frame",
                     "discard stale marks on a flip and restore full-buffer sampling"):
            run_replays(Path(data.name), "E085_POSITION_MAIN", {"overlay-abi.test.mjs": "E085: " + name})
        run_replays(Path(data.name), "E085_POSITION_MAIN", {
            "overlay-abi.test.mjs": "E085 focus: a null native frame during HALF must not hide the MF meter",
        })
        run_replays(Path(data.name), "E085_POSITION_MAIN", {
            "preview-timer.test.mjs": "E085: ART cannot lose expiry when MOV restores interrupts",
        })
        if native:
            for name in ("counter values, independent switches and stock priority on both buffers",
                         "all ten built-ins and SD names match the LCD beside the histogram"):
                run_replays(Path(data.name), "E085_POSITION_MAIN", {
                    "overlay-abi.test.mjs": "E085 native OSD: " + name,
                })
        if follow_icons:
            run_replays(Path(data.name), "E085_POSITION_MAIN", {
                "overlay-abi.test.mjs": "E085: 21:9 ORANGE & TEAL ignores redraws outside its single line",
            })
            run_replays(Path(data.name), "E085_POSITION_MAIN", {
                "overlay-abi.test.mjs": "E085: blank shooting OSD withdraws both labels without a new INFO state",
            })
        if ram_palette:
            run_replays(Path(data.name), "E085_POSITION_MAIN", {
                "overlay-abi.test.mjs": "E085 native OSD: both labels use the current upload even with stale palette registers",
            })
    run_replays(image, "E085_ART_TRIAL_IMAGE", {
        "actions.test.mjs": "E085: ART, Image Aspect and shutter review with all five aids",
    })
    if native:
        run_replays(image, "E085_NATIVE_LABELS", {
            "native-labels.test.mjs": "E085: Battery % and Film name have native resolution and shaded edges",
        })
    if follow_icons:
        run_replays(image, "E085_LABEL_TRIAL", {
            "actions.test.mjs": "E085: ORANGE & TEAL at 21:9 follows the shooting icons through review",
        })
    if not ram_palette:
        return
    run_replays(image, "E085_WRITE_ONLY_PALETTE", {
        "native-labels.test.mjs": "E085: both enabled labels remain visible without LCD palette readback",
    })
    if digest == "10f901fb9b2edca8d1f2b6241813828c6c08a90494fab751891d4c088692972b":
        return
    run_replays(image, "E085_MOUNT_IMAGE", {
        "late-look.test.mjs": "E085: CUSTOM 10 loads after a late mount before live view",
    })
    run_replays(image, "E085_SDXC_IMAGE", {
        "late-look.test.mjs": "E085: CUSTOM 10 on a populated late-mount exFAT card",
    })
    if digest == "a3c038a5423c2d66fe930fdfc62c2c9ee58030c90ba149bef1c7b0b1aed59c64":
        return
    run_replays(image, "E085_MOVIE_IMAGE", {
        "movie-timer.test.mjs": "E085: only Movie standby changes the effect 83 delay",
        "movie-standby.test.mjs": "E085: Movie standby keeps ART5 processing at Natural preview cadence",
    })
    if digest == "f0931799c6a8b9988e679347a96f236d61711cff0f58a2b169882759594724aa":
        return
    run_replays(image, "E085_SCAN_IMAGE", {
        "late-look.test.mjs": "E085: CUSTOM 10 after a long native directory scan",
    })
    if digest == "a9c09a3355ba18ce641e05c7f85cbdb6ac2cb988972f60557dd2f1a760c972ea":
        return
    run_replays(image, "E085_RETEST_IMAGE", {
        "late-look.test.mjs": "E085: returned SDXC layout loads ART10 before first live view",
        "movie-timer.test.mjs": "E085: both Movie callers preserve recording and unrelated timers",
        "movie-standby.test.mjs": "E085: Movie inherits ART10 and previews all ten programmes at full cadence",
    })


def controls_trial(main: bytes) -> str:
    for version in ("G", "H", "J", "K", "N", "R", "U", "X", "D", "Q"):
        if main[0x47DBE0:0x47DBEA] == f"%X.{version}\0".encode("utf-16le"):
            return version
    return ""


def check_live_controls(image: Path) -> None:
    # Only these two archived files predate the 1.G camera regressions.
    # A new image with the same display version must exercise every case.
    digest = sha256(image.read_bytes()).hexdigest()
    if digest in {
        "1d44fe69b74ecc91862f2f5ab81752907c7184f7f0549c130cc91fcd1bf37e57",
        SIX_SLOT_IMAGE,
    }:
        return
    run_replays(image, "E085_COLD_IMAGE", {
        "actions.test.mjs": "E085: both Fn shortcuts before the first dial change",
    })
    run_replays(image, "E085_LIVE_CONTROLS", {
        "actions.test.mjs": "E085: both Fn actions with the native live mechanism state",
        "aids.test.mjs": "E085: menu-enabled MF meter, peaking and zebra with the native live mechanism state",
    })
    # Keep the exact 1.H and ten-slot reference images reproducible.
    if digest not in {
        "f519d5ec977fe12cc74347b56c9fcfd9bdec19a3bf9e10def6b83ffd74079aa4",
        "60adc1fca9e1afd7a30f9878a135e52b275365c2108cdb55d73353b547790ad0",
    }:
        run_replays(image, "E085_SELECTOR_IMAGE", {
            "actions.test.mjs": "E085: Picture Mode leaves the flash selector background clear at 65:24",
        })
        run_replays(image, "E085_WIDGETS_IMAGE", {
            "aids.test.mjs": "E085: five shooting aids with display bus address readback",
        })
        if digest != "464bbe790afae09b84916eeb2963107163f8d9a4413c6d44fbf4de3f1b080ac0":
            run_replays(image, "E085_ZEBRA_IMAGE", {
                "actions.test.mjs": "E085: Zebra ignores bright row padding and keeps both real highlights at 3:2",
            })
            run_replays(image, "E085_ZEBRA_COVERAGE_IMAGE", {
                "actions.test.mjs": "E085: clipped 3:2 video covers the entire LCD with Zebra regardless of row padding",
            })
            if digest != "af0923bc6cba8d647deb0b954477a9f3d091ea4b1b9eef1e3fb09d27bd6514a8":
                run_replays(image, "E085_REFRESH_IMAGE", {
                    "aids.test.mjs": "E085: Zebra stays visible when DISPLAY interrupts a MOV redraw",
                })
                if digest != "3bf5adf8480a843255f80d025d1306f60bac9cb3f6c0be559340150c91044e9a":
                    check_art_previews(image, digest)


def check_art_previews(image: Path, digest: str) -> None:
    # Only the exact 1.R trial has fast PRO-MIST but stock timers for 5–10.
    archived = digest == "98798ac5781609182c1a940e6e132ec313787f0a2b7031082cc772c2189c95af"
    run_replays(image, "E085_MIST_IMAGE" if archived else "E085_PREVIEW_IMAGE", {
        "drive.test.mjs": "E085: PRO-MIST updates as often as ART 1 in A mode",
    })
    if not archived:
        run_replays(image, "E085_PREVIEW_IMAGE", {
            "drive.test.mjs": "E085: all ten ART previews refresh on every display tick in A mode",
        })


def check_loadprobe(stock: bytes, main: bytes, mode: str, image: Path) -> None:
    # A missing string or a short copy must not turn P1 into an ordinary
    # fixed-IS build. The selectable-IS builds have their own reset replay.
    marker = main[0x47DBE0:0x47DBEA] == "%X.P\0".encode("utf-16le")
    extended = main[0x4EA:0x4F0] != stock[0x4EA:0x4F0]
    pointer = main[0xA56F06:0xA56F0A] == bytes.fromhex("00f0a76e")
    if marker or ((extended or pointer) and mode != "setting"):
        if mode != "fixed":
            raise SystemExit("load probe requires the fixed 1.7 stabiliser edits")
        run_replays(image, "E085_LOAD_IMAGE", {
            "loadprobe.test.mjs": "E085: extended reset copy reaches the native BODY 1.P draw",
        })


def development_body(main: bytes, versions: str) -> bool:
    # A build can lose a whole group of edits, including every hook we
    # normally detect. The version string independently promises features.
    for v in versions:
        at = 0x8FEDA0 if v in "IE" else 0x47DBE0
        if main[at:at+10] == f"%X.{v}\0".encode("utf-16le"):
            return True
    # Both later builds inherit 1.Z's shooting aids. Only 2.7 has a reader.
    return "Z" in versions and (combined_body(main) or bool(controls_trial(main)))


def check_aspects(stock: bytes, main: bytes, image: Path) -> None:
    # Check the mode-controller record, both menu limits, Live Control and
    # the shooting layouts independently. Even a lone jump needs a replay.
    sites = [(0x415C80, 16), (0xAF0692, 1), (0xAF06AA, 1),
             (0xAB5F37, 5), (0xAB21AF, 6), (0xABFA9A, 6), (0x9FA7C9, 6), (0xA45480, 6), (0x47CFC2, 5)]
    if not development_body(main, "AFWLCVSTOMBZ") and all(main[a:a+n] == stock[a:a+n] for a, n in sites):
        return
    run_replays(image, "E085_ASPECT_IMAGE", {
        "aspect.test.mjs": "E085: full-frame MakerNotes for all nine aspect choices",
        "session.test.mjs": "nine E085 aspects: reset copy, JPEG classes, LCD, AF and both menu wraps",
    })


def check_buttons(stock: bytes, main: bytes, image: Path) -> None:
    # Either picker, its mode-controller record or the constructor is
    # enough to require a replay, even if another part has gone missing.
    sites = [(0xBE7E64, 4), (0x414DE4, 16), (0x414E0C, 16), (0x46B5E0, 510),
             (0xA6E00B, 6), (0xBB89CC, 4), (0xA6EFCF, 6), (0x46B8E0, 51),
             (0x6F0CCEC8 - 0x6E601420, 4), (0x6F0CD3DA - 0x6E601420, 4)]
    if development_body(main, "FWLCVSTOMBZ") or any(main[a:a+n] != stock[a:a+n] for a, n in sites):
        run_replays(image, "E085_ACTIONS_IMAGE", {
            "actions.test.mjs": "E085: Fn1 and Fn2 picker wraps, shooting actions and committed assignments",
        })


def reader_tests(ten: bool, combined: bool) -> dict[str, str]:
    if ten:
        return {
            "looks.test.mjs": "E085: ten LUT1 slots, named captures and ART10 fallback on restart",
            "lut-reads.test.mjs": "E085: buffered ART1–10 reads, ART10 alone and per-slot fallback",
            "bank-abi.test.mjs": "E085: 55 look routes, ten ART slots and 63 interrupted reads",
            "raw-capture.test.mjs": "E085: Natural RAW and all ten ART pairs preserve names, effects and colour data",
            "late-look.test.mjs": "E085: late ART1 and ART10 reads close without replacing built-ins",
        }
    tests = {
        "looks.test.mjs": "E085: six LUT1 slots, named captures and fallback on restart",
        "lut-reads.test.mjs": "E085: buffered LUT reads preserve both aliases and reject oversized files",
    }
    if combined:
        tests.update({
            "bank-abi.test.mjs": "E085: 50 look routes, still and edit records and 27 interrupted reads",
            "raw-capture.test.mjs": "E085: RAW Natural and paired ART files preserve the recorded effects and colour data",
            "late-look.test.mjs": "E085: late ART data closes after through-start without changing the selected bank",
        })
    return tests


def check_descriptions(stock: bytes, main: bytes, image: Path) -> None:
    # Refuse partial installations, including a build with the table but
    # no jump, or a BODY 1.E marker with the entire name hook removed.
    sites = [(0x2D673D, 5), (0x2D6BE7, 6), (0x2792E0, 122), (0x279360, 160), (0x279400, 32),
             (0x279420, 94), (0x6EA71900 - 0x6E601420, 0x2E00), (0x6E794786 - 0x6E601420, 7),
             (0x6E70A0B3 - 0x6E601420, 7), (0x6E89B153 - 0x6E601420, 6)]
    if development_body(main, "ELCVSTOMBZ") or any(
            main[a:a+n] != stock[a:a+n] for a, n in sites):
        tests = {
            "description.test.mjs": "E085: seven film names and two stock descriptions on the virtual card",
        }
        if development_body(main, "LCVSTOMBZ"):
            tests["drive.test.mjs"] = "E085: sequential and single drive in all ten ART slots"
            tests["session.test.mjs"] = "E085: sequential capture saves each exposure in the six film slots"
        trial = controls_trial(main)
        combined = combined_body(main)
        ten = combined and sha256(image.read_bytes()).hexdigest() != SIX_SLOT_IMAGE
        if not trial and not ten and development_body(main, "STOMBZ"):
            tests.update(reader_tests(False, combined))
        if development_body(main, "OMBZ"):
            tests["overlay.test.mjs"] = "E085: film label yields to native AF, clean INFO, MENU and Live Control"
        if development_body(main, "MBZ"):
            tests["meter.test.mjs"] = "E085: Live Control MF drives the relative meter on the shooting LCD"
        if development_body(main, "BZ"):
            tests["custom-menu.test.mjs"] = "E085: six Custom Menu rows, stock MF Assist, wrap, cancel and flash-only restart"
        if development_body(main, "Z"):
            tests["aids.test.mjs"] = "E085: shooting LCD zebra and MF peaking through Live Control and clean INFO"
        if combined:
            tests["version.test.mjs"] = "E085: Setup shows BODY 2.7 and preserves the other component formats"
        if combined or trial:
            tests["face.test.mjs"] = "E085: MF suppresses both face predicates and greys Face Priority without changing AF"
            tests["face-display.test.mjs"] = "E085: MF displays OFF and restores all five Face Priority choices in AF"
            tests["min-shutter.test.mjs"] = "E085: MIN SHUTTER preserves the stock popup, neighbours and saved speed"
            tests["stock-buttons.test.mjs"] = "E085: default Fn assignments preserve the M-mode meter and full LCD"
        run_replays(image, "E085_EXIF_IMAGE", tests)
        if ten:
            run_replays(image, "E085_TEN_IMAGE", reader_tests(True, combined))
        if combined or trial:
            check_live_controls(image)
            run_replays(image, "E085_METERING_IMAGE", {
                "min-shutter.test.mjs": "E085: Auto ISO responds to the menu speed before reaching its ceiling",
            })
        if trial:
            variable = {"G": "E085_CONTROLS_IMAGE", "H": "E085_REVISED_IMAGE",
                        "J": "E085_DISPLAY_IMAGE", "K": "E085_ZEBRA_TRIAL", "N": "E085_STEADY_TRIAL",
                        "R": "E085_MIST_TRIAL", "U": "E085_PREVIEW_TRIAL", "X": "E085_FRAME_TRIAL",
                        "D": "E085_SMOOTH_TRIAL", "Q": "E085_COUNT_TRIAL"}[trial]
            run_replays(image, variable, {
                "raw-capture.test.mjs": f"E085: BODY 1.{trial} ignores LUT files and saves built-in names in RAW and JPEG",
                "version.test.mjs": f"E085: Setup shows BODY 1.{trial} and preserves the other component formats",
            })


def main() -> int:
    patched = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build/e-p3-no-ibis-v17/card/DCOLYMP/E0859999.BIN"
    image = patched.read_bytes()
    sbl, pbl = unpack(STOCK.read_bytes())[0], unpack(image)[0]
    mode = stabiliser_mode(sbl[0].code, pbl[0].code)
    if development_body(pbl[0].code, "IEAFWLCVSTOMBZ") and mode != "setting":
        raise SystemExit("development build missing setting-controlled stabiliser")
    check_loadprobe(sbl[0].code, pbl[0].code, mode, patched)
    check_camera_faults(pbl[0].code, patched)
    check_buttons(sbl[0].code, pbl[0].code, patched)
    check_descriptions(sbl[0].code, pbl[0].code, patched)
    check_aspects(sbl[0].code, pbl[0].code, patched)
    # Empty banks read OFF at controller init. Also exercise committed
    # settings: an unconditional bypass would pass the empty-bank boot.
    no_stab = mode != "stock"
    if mode == "setting":
        run_replays(patched, "E085_IS_IMAGE", {
            "ibis.test.mjs": "E085: committed IS controls startup, current IS controls the icon, boot type controls request 30",
        })
    diffs = {s.kind: sum(x != y for x, y in zip(s.code, p.code)) for s, p in zip(sbl, pbl)}
    where = ", ".join(f"{d} in block {k:#06x}" for k, d in diffs.items() if d)
    results = boot_checks(run("report", STOCK), run("report", patched), mode, sha256(image).hexdigest())
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as directory:
        tmp = Path(directory)

        back = run("update", patched, "--card", card(tmp / "stock", STOCK.read_bytes()), "--ms", 6000, "--expect", STOCK)
        if no_stab:
            results.append(("way back: BURE_FUZAI, WRITE_OK", "BURE_FUZAI" in back and "TYPE_FIRMUP_WRITE_OK" in back))
            results.append(("way back: flash == stock file", "FLASH: every block of the expected file is in flash" in back))
            ctl = run("update", patched, "--card", tmp / "stock", "--ms", 6000, "--expect", patched)
            results.append((f"control: the changed bytes differ ({where}), no other block does",
                            same_but(ctl, diffs) and "FLASH: MISMATCH" in ctl))
        else:
            # the build keeps the stabiliser, so its updater first reprograms the stabiliser controller, which the
            # emulator does not model: it must stop there exactly as stock's own updater does, before any block is written
            same = run("update", STOCK, "--card", tmp / "stock", "--ms", 6000, "--expect", STOCK)
            step = lambda o: [l.strip() for l in o.splitlines() if "[firmup]" in l or "USBFUP" in l or "Shippai" in l]
            results.append(("way back: stops at WRITE_BURE as stock does", "TYPE_FIRMUP_WRITE_BURE" in back and step(back) == step(same)))
            results.append((f"way back: no block written (still {where} from stock)", same_but(back, diffs)))
            results.append(("control: stock stops there with its flash unchanged", "FLASH: every block of the expected file is in flash" in same))

        acc = run("update", STOCK, "--card", card(tmp / "patched", patched.read_bytes()), "--ms", 3000)
        results.append(("accepted by the stock updater", all(s in acc for s in ("Binary file Hakken", "USR Gets", "BURE Gets", "TYPE_FIRMUP_WRITE_BURE"))
                        and "checksum_error" not in acc))

        bad = bytearray(patched.read_bytes()); bad[0x100000] ^= 0x01
        ref = run("update", patched, "--card", card(tmp / "corrupt", bytes(bad)), "--ms", 6000, "--expect", patched)
        results.append(("damaged file refused", "checksum_error" in ref and "Shippai" in ref and "TYPE_FIRMUP_WRITE_USR" not in ref))
        results.append(("damaged file: firmware untouched", "FLASH: every block of the expected file is in flash" in ref))
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    print(f"{sum(ok for _, ok in results)}/{len(results)} passed")
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    sys.exit(main())
