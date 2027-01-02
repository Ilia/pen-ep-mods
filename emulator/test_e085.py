"""Fast host tests for the E085 gate. No camera files or emulator required."""
import contextlib, io, subprocess, sys, tempfile, unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_e085 as gate


def tap_summary(n):
    return (f"1..{n}\n# tests {n}\n# suites 0\n# pass {n}\n# fail 0\n"
            "# cancelled 0\n# skipped 0\n# todo 0\n# duration_ms 1234.5\n")


class Reports(unittest.TestCase):
    stock = f"STAGE 2: PASS\nI2C | BC transactions 11\n[damage info]:Damage OFF : 823c\n{gate.DEFAULT}\nready"
    patched = f"STAGE 2: PASS\nI2C | BC transactions 0\n{gate.DEFAULT}\nready"

    def test_camera_faults_use_decoded_candidate_then_the_whole_image(self):
        main = bytearray(0x47DBEA)
        main[-10:] = "2.7\0\0".encode("utf-16le")
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "candidate.BIN"
            image.write_bytes(b"packed")
            calls = []

            def record(path, variable, tests):
                calls.extend((variable, sha256(path.read_bytes()).hexdigest(), name) for name in tests.values())

            with patch.object(gate, "run_replays", side_effect=record), patch.object(gate, "sha256") as digest:
                for pin in (gate.SIX_SLOT_IMAGE,
                            "60adc1fca9e1afd7a30f9878a135e52b275365c2108cdb55d73353b547790ad0",
                            "7d67e18a563ea34c76b31ba8ac91b9e1862cf8886ff085699b1bc4a8b1dbdec8"):
                    digest.return_value.hexdigest.return_value = pin
                    gate.check_camera_faults(main, image)
                digest.return_value.hexdigest.return_value = "unknown"
                gate.check_camera_faults(bytes(len(main)), image)
                self.assertEqual(calls, [])
                digest.return_value.hexdigest.return_value = "42ff492d3be0972fc2f0197577e4c8514d05f18df945f0d035b89ce0e8cd3683"
                gate.check_camera_faults(main, image)
                previous = calls.copy()
                calls.clear()
                digest.return_value.hexdigest.return_value = "e8cd7464036b393ec98955e6a94c0114cb7cd8ad5f21881c66827fecaa7827d3"
                gate.check_camera_faults(main, image)
                native = calls.copy()
                calls.clear()
                digest.return_value.hexdigest.return_value = "9f615516c8f720e74eac2f66eb1eafc786cbac49ef155b4230b3763bcf289f0f"
                gate.check_camera_faults(main, image)
                on_camera = calls.copy()
                calls.clear()
                digest.return_value.hexdigest.return_value = "10f901fb9b2edca8d1f2b6241813828c6c08a90494fab751891d4c088692972b"
                gate.check_camera_faults(main, image)
                first_sd_trial = calls.copy()
                calls.clear()
                digest.return_value.hexdigest.return_value = "a3c038a5423c2d66fe930fdfc62c2c9ee58030c90ba149bef1c7b0b1aed59c64"
                gate.check_camera_faults(main, image)
                mount_trial = calls.copy()
                calls.clear()
                digest.return_value.hexdigest.return_value = "f0931799c6a8b9988e679347a96f236d61711cff0f58a2b169882759594724aa"
                gate.check_camera_faults(main, image)
                movie_trial = calls.copy()
                calls.clear()
                digest.return_value.hexdigest.return_value = "a9c09a3355ba18ce641e05c7f85cbdb6ac2cb988972f60557dd2f1a760c972ea"
                gate.check_camera_faults(main, image)
                scan_trial = calls.copy()
                calls.clear()
                digest.return_value.hexdigest.return_value = "unknown"
                gate.check_camera_faults(main, image)
            self.assertEqual((len(previous), len(native), len(calls)), (6, 9, 22))
            self.assertEqual(first_sd_trial, calls[:14])
            self.assertEqual(mount_trial, calls[:16])
            self.assertEqual(movie_trial, calls[:18])
            self.assertEqual(scan_trial, calls[:19])
            self.assertEqual(on_camera, calls[:9] + calls[10:13])
            self.assertEqual(previous, calls[:5] + [calls[10]])
            self.assertEqual(native, calls[:7] + calls[10:12])
            self.assertEqual([name for _, _, name in calls], [
                "E085: peaking follows the positioned TFT image through all nine aspects",
                "E085: portrait padding cannot close the focus frame",
                "E085: discard stale marks on a flip and restore full-buffer sampling",
                "E085 focus: a null native frame during HALF must not hide the MF meter",
                "E085: ART cannot lose expiry when MOV restores interrupts",
                "E085 native OSD: counter values, independent switches and stock priority on both buffers",
                "E085 native OSD: all ten built-ins and SD names match the LCD beside the histogram",
                "E085: 21:9 ORANGE & TEAL ignores redraws outside its single line",
                "E085: blank shooting OSD withdraws both labels without a new INFO state",
                "E085 native OSD: both labels use the current upload even with stale palette registers",
                "E085: ART, Image Aspect and shutter review with all five aids",
                "E085: Battery % and Film name have native resolution and shaded edges",
                "E085: ORANGE & TEAL at 21:9 follows the shooting icons through review",
                "E085: both enabled labels remain visible without LCD palette readback",
                "E085: CUSTOM 10 loads after a late mount before live view",
                "E085: CUSTOM 10 on a populated late-mount exFAT card",
                "E085: only Movie standby changes the effect 83 delay",
                "E085: Movie standby keeps ART5 processing at Natural preview cadence",
                "E085: CUSTOM 10 after a long native directory scan",
                "E085: returned SDXC layout loads ART10 before first live view",
                "E085: both Movie callers preserve recording and unrelated timers",
                "E085: Movie inherits ART10 and previews all ten programmes at full cadence",
            ])
            packed = sha256(b"packed").hexdigest()
            self.assertEqual([(var, data) for var, data, _ in calls],
                             [("E085_POSITION_MAIN", sha256(main).hexdigest())] * 10
                             + [("E085_ART_TRIAL_IMAGE", packed), ("E085_NATIVE_LABELS", packed),
                                 ("E085_LABEL_TRIAL", packed), ("E085_WRITE_ONLY_PALETTE", packed),
                                 ("E085_MOUNT_IMAGE", packed), ("E085_SDXC_IMAGE", packed)]
                             + [("E085_MOVIE_IMAGE", packed)] * 2 + [("E085_SCAN_IMAGE", packed)]
                             + [("E085_RETEST_IMAGE", packed)] * 3)

    def test_stabiliser_hooks_cannot_be_mixed_with_a_fixed_bypass(self):
        stock = bytearray(0x280000)
        stock[0x10ADEE] = 1
        main = stock.copy()
        self.assertEqual(gate.stabiliser_mode(stock, main), "stock")
        main[0x10ADEE] = 0
        with self.assertRaisesRegex(SystemExit, "unknown"):
            gate.stabiliser_mode(stock, main)
        main[0x137BB9:0x137BBB] = b"\xcb\xcb"
        self.assertEqual(gate.stabiliser_mode(stock, main), "fixed")
        main[0x10ADEE] = 2
        with self.assertRaisesRegex(SystemExit, "unknown"):
            gate.stabiliser_mode(stock, main)
        main[0x10ADEE] = 1
        with self.assertRaisesRegex(SystemExit, "unknown"):
            gate.stabiliser_mode(stock, main)
        main = stock.copy()
        main[0x108085:0x10808C] = bytes.fromhex("dddb1117000004")
        with self.assertRaisesRegex(SystemExit, "incomplete"):
            gate.stabiliser_mode(stock, main)
        main[0x266163:0x26616A] = bytes.fromhex("dc1d310100cbcb")
        main[0x137BAE:0x137BB4] = bytes.fromhex("dc02171400cb")
        main[0x2790F8:0x2790FD] = b"\xcb" * 5
        self.assertEqual(gate.stabiliser_mode(stock, main), "setting")
        for offset in (0x108085, 0x266169, 0x137BAE, 0x2790FC, 0x10ADEE, 0x137BB9):
            bad = main.copy()
            bad[offset] ^= 1
            with self.assertRaisesRegex(SystemExit, "incomplete"):
                gate.stabiliser_mode(stock, bad)

    def test_boot(self):
        for no_stab, report in ((True, self.patched), (False, self.stock)):
            def ok(text):
                with contextlib.redirect_stderr(io.StringIO()) as diff:
                    checks = gate.boot_checks(self.stock, text, "fixed" if no_stab else "stock")
                return [passed for _, passed in checks], diff.getvalue()

            self.assertEqual(ok(report), ([True] * 4, ""))
            checks, diff = ok(report.replace("ready", "unexpected"))
            self.assertFalse(checks[2])
            self.assertTrue(diff.startswith("--- expected boot\n+++ candidate boot\n"))
            self.assertIn("-ready\n+unexpected\n", diff)
            self.assertEqual("Damage OFF" in diff, not no_stab)
            self.assertFalse(ok(report + "\nready")[0][2])
            self.assertFalse(ok(report.replace("PASS", "FAIL"))[0][1])
            self.assertFalse(ok(report.replace("transactions ", "transactions 2"))[0][3])
        self.assertFalse(gate.boot_checks(self.patched, self.patched, "fixed")[3][1])

    def test_boot_schedules(self):
        for mode, other in [("setting", "fixed"), ("fixed", "setting")]:
            report = self.patched.replace(gate.DEFAULT, gate.ALTERNATE[mode])
            self.assertTrue(all(ok for _, ok in gate.boot_checks(self.stock, report, mode)))
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertFalse(gate.boot_checks(self.stock, report, other)[2][1])
                for wrong in [report.replace("394", "393"), report.replace("78 destinations", "77 destinations"),
                              report.replace(gate.ALTERNATE[mode], gate.ALTERNATE[mode][:-1] + "0"),
                              report + "\n" + gate.DEFAULT, report.replace("ready", "lost reply")]:
                    self.assertFalse(gate.boot_checks(self.stock, wrong, mode)[2][1])
                for wrong in [self.stock.replace(gate.DEFAULT, gate.ALTERNATE[mode]),
                              self.stock.replace(gate.DEFAULT, ""), self.stock + "\n" + gate.DEFAULT]:
                    with self.assertRaisesRegex(SystemExit, "stock E085 event schedule"):
                        gate.boot_checks(wrong, report, mode)
                self.assertFalse(gate.boot_checks(self.stock, report, "stock")[2][1])
                extra = self.stock.replace("[damage", "new fault [damage")
                self.assertFalse(gate.boot_checks(extra, report, mode)[2][1])

    def test_1v_requires_the_exact_cold_trace_for_both_packed_images(self):
        trace = self.patched.replace(gate.DEFAULT, gate.ALTERNATE["fixed"])
        combined = self.patched.replace(gate.DEFAULT, gate.ALTERNATE["setting"])
        with contextlib.redirect_stderr(io.StringIO()):
            for digest in ("56f4469a0234eeba4a80836ffc49fd7c3278687787569c40f8e4a16ae9c3e2af",
                           "7673c1b96e14b9e9e4fb39cf9d1bd28a66470aa6a6efa0ae4dc777cc875090f0"):
                self.assertTrue(all(ok for _, ok in gate.boot_checks(self.stock, trace, "setting", digest)))
                for wrong in (self.patched, combined, trace + "\n" + gate.DEFAULT, trace.replace("394", "395")):
                    self.assertFalse(gate.boot_checks(self.stock, wrong, "setting", digest)[2][1])
                self.assertFalse(gate.boot_checks(self.stock, trace, "setting", digest[:-1] + "1")[2][1])
                self.assertFalse(gate.boot_checks(self.stock, trace.replace("transactions 0", "transactions 1"),
                                                  "setting", digest)[3][1])
                for mode in ("stock", "fixed"):
                    with self.assertRaisesRegex(SystemExit, "selectable IS"):
                        gate.boot_checks(self.stock, trace, mode, digest)

    def test_flash_count_and_kind(self):
        diffs = {0x100: 2, 0x200: 0}
        line = "OE 0x0100 at 0x402c0000: 2 bytes differ\nIDENTICAL"
        self.assertTrue(gate.same_but(line, diffs))
        for wrong in (line + " IDENTICAL", line.replace("2 bytes", "3 bytes"),
                      line.replace("0100", "0200"), line.replace("IDENTICAL", "")):
            self.assertFalse(gate.same_but(wrong, diffs))

    def test_driver_failure_is_fatal_even_with_output(self):
        env = {"E085_EXTRA": "99000000", "E085_FACE_OPS": "trial.json", "NODE_OPTIONS": "--trace-warnings"}
        with patch.dict(gate.os.environ, env, clear=True), \
                patch.object(subprocess, "run", side_effect=subprocess.CalledProcessError(1, "node")) as run:
            for command in ("report", "update"):
                with self.assertRaises(subprocess.CalledProcessError):
                    gate.run(command, gate.STOCK)
                run.assert_called_once_with([gate.NODE, gate.DRIVER, command, str(gate.STOCK)],
                                            env={"NODE_OPTIONS": "--trace-warnings"}, stdout=subprocess.PIPE,
                                            text=True, timeout=1800, check=True)
                run.reset_mock()

    def test_setting_replay_failure_stops_the_candidate(self):
        with tempfile.TemporaryDirectory() as d:
            candidate = Path(d) / "snapshot.BIN"
            candidate.write_bytes(b"")
            failed = subprocess.CalledProcessError(1, "node")
            with patch.object(gate, "STOCK", candidate), patch.object(sys, "argv", ["check", str(candidate)]), \
                    patch.object(gate, "unpack", return_value=([unittest.mock.Mock(code=b"")], b"")), \
                    patch.object(gate, "stabiliser_mode", return_value="setting"), \
                    patch.object(subprocess, "run", side_effect=failed) as run:
                with self.assertRaises(subprocess.CalledProcessError):
                    gate.main()
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][-1], gate.ROOT / "emulator/e085/ibis.test.mjs")
            self.assertEqual(run.call_args.kwargs["env"]["E085_IS_IMAGE"], str(candidate.resolve()))

    def test_empty_test_files_are_not_passing_replays(self):
        # Node 26 emits these successful file results if no test matches.
        tests = {"ibis.test.mjs": "expected test"}
        with patch.object(subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()):
            for name in ("emulator/e085/ibis.test.mjs", "expected test # SKIP", "expected test # TODO", "other"):
                run.return_value = subprocess.CompletedProcess([], 0, f"ok 1 - {name}\n" + tap_summary(1))
                with self.assertRaisesRegex(SystemExit, "E085_IS_IMAGE"):
                    gate.run_replays(Path("candidate.BIN"), "E085_IS_IMAGE", tests)
            run.return_value = subprocess.CompletedProcess([], 0, "ok 1 - expected test\n" + tap_summary(1))
            gate.run_replays(Path("candidate.BIN"), "E085_IS_IMAGE", tests)

    def test_named_pass_requires_one_complete_tap_summary(self):
        summary = tap_summary(1)
        bad = ["# pass 1\n", summary + summary, "not ok 2 - extra\n" + summary]
        for line in ("1..1", "# tests 1", "# pass 1", "# fail 0", "# cancelled 0", "# skipped 0", "# todo 0"):
            bad.extend([summary.replace(line, ""), summary.replace(line, line[:-1] + "2"), line + "\n" + summary])
        with patch.object(subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()):
            for report in bad:
                run.return_value = subprocess.CompletedProcess([], 0, "ok 1 - expected\n" + report)
                with self.assertRaisesRegex(SystemExit, "E085_IS_IMAGE", msg=report):
                    gate.run_replays(Path("candidate.BIN"), "E085_IS_IMAGE", {"file": "expected"})

    def test_aspect_replay_uses_the_candidate_and_requires_both_tests(self):
        stock = bytes(0xAF0700)
        image = Path("candidate.BIN")
        writer = "E085: full-frame MakerNotes for all nine aspect choices"
        session = "nine E085 aspects: reset copy, JPEG classes, LCD, AF and both menu wraps"
        passed = f"TAP version 13\nok 1 - {session}\nok 2 - {writer}\n" + tap_summary(2)
        probes = dict(E085_ASPECT_OPS="fixture.json", E085_SWITCHED="trial.bin", E085_MENU_OPS="trial.json",
                      E085_SCREEN_AIDS="overlay.bin", E085_AIDS_IMAGE="wrong.BIN",
                      E085_MENU_IMAGE="wrong.BIN", E085_EXIF_IMAGE="wrong.BIN", E085_BURST_IMAGE="wrong.BIN")
        with patch.dict(gate.os.environ, **probes, NODE_OPTIONS="--trace-warnings"), patch.object(subprocess, "run") as run, \
                contextlib.redirect_stdout(io.StringIO()):
            gate.check_aspects(stock, stock, image)
            run.assert_not_called()
            for at in (0x415C84, 0x415C8C, 0xAF0692, 0xAF06AA, 0xAB5F37, 0xAB5F3B,
                       0xAB21AF, 0xAB21B4, 0xABFA9A, 0xABFA9F, 0x9FA7C9, 0x9FA7CE, 0xA45480, 0xA45485,
                       0x47CFC2, 0x47CFC6):
                main = bytearray(stock)
                main[at] = 1
                run.reset_mock()
                run.return_value = subprocess.CompletedProcess([], 0, passed)
                gate.check_aspects(stock, main, image)
                run.assert_called_once()
                env = run.call_args.kwargs["env"]
                self.assertFalse(probes.keys() & env.keys())
                self.assertEqual(env["NODE_OPTIONS"], "--trace-warnings")
                self.assertEqual(env["E085_ASPECT_IMAGE"], str(image.resolve()))
                self.assertEqual(run.call_args.args[0][-2:], [gate.ROOT / "emulator/e085/aspect.test.mjs",
                                                          gate.ROOT / "emulator/e085/session.test.mjs"])
            for output in (passed.replace("# pass 2", "# pass 20"), passed.replace(writer, session),
                           "1..0\nok 1 - emulator/e085/aspect.test.mjs\n1..0\nok 2 - emulator/e085/session.test.mjs\n# pass 2\n"):
                run.return_value = subprocess.CompletedProcess([], 0, output)
                with self.assertRaisesRegex(SystemExit, "E085_ASPECT_IMAGE"):
                    gate.check_aspects(stock, main, image)
            run.return_value = subprocess.CompletedProcess([], 1, passed)
            with self.assertRaises(subprocess.CalledProcessError):
                gate.check_aspects(stock, main, image)

    def test_development_marker_requires_replays_even_if_all_hooks_are_missing(self):
        stock = bytes(0xBE7E68)
        main = bytearray(stock)
        image = Path("candidate.BIN")
        both = ["E085_ACTIONS_IMAGE", "E085_ASPECT_IMAGE"]
        for version, expected in [("I", []), ("A", ["E085_ASPECT_IMAGE"]), ("F", both), ("W", both),
                                  *((v, [*both, "E085_EXIF_IMAGE"]) for v in "LCVSTOMBZ")]:
            main[0x47DBE0:0x47DBEA] = f"%X.{version}\0".encode("utf-16le")
            with patch.object(gate, "run_replays") as run:
                gate.check_buttons(stock, main, image)
                gate.check_aspects(stock, main, image)
                gate.check_descriptions(stock, main, image)
                self.assertEqual([call.args[1] for call in run.call_args_list], expected, version)
                if version in "LCVSTOMBZ":
                    tests = {
                        "description.test.mjs": "E085: seven film names and two stock descriptions on the virtual card",
                        "drive.test.mjs": "E085: sequential and single drive in all ten ART slots",
                        "session.test.mjs": "E085: sequential capture saves each exposure in the six film slots",
                    }
                    if version in "STOMBZ":
                        tests["looks.test.mjs"] = "E085: six LUT1 slots, named captures and fallback on restart"
                        tests["lut-reads.test.mjs"] = "E085: buffered LUT reads preserve both aliases and reject oversized files"
                    if version in "OMBZ":
                        tests["overlay.test.mjs"] = "E085: film label yields to native AF, clean INFO, MENU and Live Control"
                    if version in "MBZ":
                        tests["meter.test.mjs"] = "E085: Live Control MF drives the relative meter on the shooting LCD"
                    if version in "BZ":
                        tests["custom-menu.test.mjs"] = "E085: six Custom Menu rows, stock MF Assist, wrap, cancel and flash-only restart"
                    if version == "Z":
                        tests["aids.test.mjs"] = "E085: shooting LCD zebra and MF peaking through Live Control and clean INFO"
                    self.assertEqual(run.call_args.args[2], tests)

    def test_combined_build_requires_stabiliser_even_if_the_entire_patch_was_removed(self):
        for version in [*"IEAFWLCVSTOMBZGHJKNRUX", "2.7"]:
            stock = bytes(0x8FEDAA if version in "IE" else 0x47DBEA)
            marker = "2.7\0\0" if version == "2.7" else f"%X.{version}\0"
            candidate = stock[:-10] + marker.encode("utf-16le")
            with patch.object(sys, "argv", ["check", __file__]), patch.object(gate, "STOCK", Path(__file__)), \
                    patch.object(gate, "unpack", side_effect=[([unittest.mock.Mock(code=b)], b"")
                                                              for b in (stock, candidate)]), \
                    patch.object(gate, "run_replays", side_effect=AssertionError("replay started")):
                with self.assertRaisesRegex(SystemExit, "setting-controlled stabiliser"):
                    gate.main()

    def test_body_27_requires_all_shooting_aids_and_both_native_menu_changes(self):
        image = Path("candidate.BIN")
        stock = bytes(0xBE7E68)

        def requested(marker):
            main = bytearray(stock)
            main[0x47DBE0:0x47DBEA] = marker.encode("utf-16le")
            with patch.object(gate, "run_replays") as run, patch.object(Path, "read_bytes", return_value=b"revised"):
                gate.check_buttons(stock, main, image)
                gate.check_aspects(stock, main, image)
                gate.check_descriptions(stock, main, image)
                return [c.args for c in run.call_args_list]

        expected = requested("%X.Z\0")
        expected[-1][2].update({
            "bank-abi.test.mjs": "E085: 50 look routes, still and edit records and 27 interrupted reads",
            "raw-capture.test.mjs": "E085: RAW Natural and paired ART files preserve the recorded effects and colour data",
            "late-look.test.mjs": "E085: late ART data closes after through-start without changing the selected bank",
            "face.test.mjs": "E085: MF suppresses both face predicates and greys Face Priority without changing AF",
            "face-display.test.mjs": "E085: MF displays OFF and restores all five Face Priority choices in AF",
            "min-shutter.test.mjs": "E085: MIN SHUTTER preserves the stock popup, neighbours and saved speed",
            "version.test.mjs": "E085: Setup shows BODY 2.7 and preserves the other component formats",
            "stock-buttons.test.mjs": "E085: default Fn assignments preserve the M-mode meter and full LCD",
        })
        tests = expected[-1][2]
        expected.append((image, "E085_COLD_IMAGE", {
            "actions.test.mjs": "E085: both Fn shortcuts before the first dial change",
        }))
        expected.append((image, "E085_LIVE_CONTROLS", {
            "actions.test.mjs": "E085: both Fn actions with the native live mechanism state",
            "aids.test.mjs": "E085: menu-enabled MF meter, peaking and zebra with the native live mechanism state",
        }))
        expected.append((image, "E085_SELECTOR_IMAGE", {
            "actions.test.mjs": "E085: Picture Mode leaves the flash selector background clear at 65:24",
        }))
        expected.append((image, "E085_WIDGETS_IMAGE", {
            "aids.test.mjs": "E085: five shooting aids with display bus address readback",
        }))
        expected.append((image, "E085_ZEBRA_IMAGE", {
            "actions.test.mjs": "E085: Zebra ignores bright row padding and keeps both real highlights at 3:2",
        }))
        expected.append((image, "E085_ZEBRA_COVERAGE_IMAGE", {
            "actions.test.mjs": "E085: clipped 3:2 video covers the entire LCD with Zebra regardless of row padding",
        }))
        expected.append((image, "E085_REFRESH_IMAGE", {
            "aids.test.mjs": "E085: Zebra stays visible when DISPLAY interrupts a MOV redraw",
        }))
        expected.append((image, "E085_PREVIEW_IMAGE", {
            "drive.test.mjs": "E085: PRO-MIST updates as often as ART 1 in A mode",
        }))
        expected.append((image, "E085_PREVIEW_IMAGE", {
            "drive.test.mjs": "E085: all ten ART previews refresh on every display tick in A mode",
        }))
        expected.append((image, "E085_METERING_IMAGE", {
            "min-shutter.test.mjs": "E085: Auto ISO responds to the menu speed before reaching its ceiling",
        }))
        with patch.object(gate, "sha256") as digest:
            digest.return_value.hexdigest.return_value = "15818364612284a2136d85222a24190acfde8838e0779fabbe89f1c5042c2790"
            self.assertEqual(requested("2.7\0\0"), [*expected[:3], expected[-1]])
        self.assertEqual(requested("2.7\0X"), [])
        for key in ("bank-abi", "late-look", "looks", "lut-reads", "raw-capture"):
            del tests[f"{key}.test.mjs"]
        ten = (image, "E085_TEN_IMAGE", {
            "looks.test.mjs": "E085: ten LUT1 slots, named captures and ART10 fallback on restart",
            "lut-reads.test.mjs": "E085: buffered ART1–10 reads, ART10 alone and per-slot fallback",
            "bank-abi.test.mjs": "E085: 55 look routes, ten ART slots and 63 interrupted reads",
            "raw-capture.test.mjs": "E085: Natural RAW and all ten ART pairs preserve names, effects and colour data",
            "late-look.test.mjs": "E085: late ART1 and ART10 reads close without replacing built-ins",
        })
        self.assertEqual(requested("2.7\0\0"), [*expected[:3], ten, *expected[3:]])
        del tests["version.test.mjs"]
        expected.append((image, "E085_CONTROLS_IMAGE", {
            "version.test.mjs": "E085: Setup shows BODY 1.G and preserves the other component formats",
            "raw-capture.test.mjs": "E085: BODY 1.G ignores LUT files and saves built-in names in RAW and JPEG",
        }))
        self.assertEqual(requested("%X.G\0"), expected)
        self.assertEqual(requested("%X.GX"), [])
        expected[-1] = (image, "E085_REVISED_IMAGE", {
            "version.test.mjs": "E085: Setup shows BODY 1.H and preserves the other component formats",
            "raw-capture.test.mjs": "E085: BODY 1.H ignores LUT files and saves built-in names in RAW and JPEG",
        })
        self.assertEqual(requested("%X.H\0"), expected)
        self.assertEqual(requested("%X.HX"), [])
        expected[-1] = (image, "E085_DISPLAY_IMAGE", {
            "version.test.mjs": "E085: Setup shows BODY 1.J and preserves the other component formats",
            "raw-capture.test.mjs": "E085: BODY 1.J ignores LUT files and saves built-in names in RAW and JPEG",
        })
        self.assertEqual(requested("%X.J\0"), expected)
        self.assertEqual(requested("%X.JX"), [])
        expected[-1] = (image, "E085_ZEBRA_TRIAL", {
            "version.test.mjs": "E085: Setup shows BODY 1.K and preserves the other component formats",
            "raw-capture.test.mjs": "E085: BODY 1.K ignores LUT files and saves built-in names in RAW and JPEG",
        })
        self.assertEqual(requested("%X.K\0"), expected)
        self.assertEqual(requested("%X.KX"), [])
        expected[-1] = (image, "E085_STEADY_TRIAL", {
            "version.test.mjs": "E085: Setup shows BODY 1.N and preserves the other component formats",
            "raw-capture.test.mjs": "E085: BODY 1.N ignores LUT files and saves built-in names in RAW and JPEG",
        })
        self.assertEqual(requested("%X.N\0"), expected)
        self.assertEqual(requested("%X.NX"), [])
        expected[-1] = (image, "E085_MIST_TRIAL", {
            "version.test.mjs": "E085: Setup shows BODY 1.R and preserves the other component formats",
            "raw-capture.test.mjs": "E085: BODY 1.R ignores LUT files and saves built-in names in RAW and JPEG",
        })
        self.assertEqual(requested("%X.R\0"), expected)
        self.assertEqual(requested("%X.RX"), [])
        expected[-1] = (image, "E085_PREVIEW_TRIAL", {
            "version.test.mjs": "E085: Setup shows BODY 1.U and preserves the other component formats",
            "raw-capture.test.mjs": "E085: BODY 1.U ignores LUT files and saves built-in names in RAW and JPEG",
        })
        self.assertEqual(requested("%X.U\0"), expected)
        self.assertEqual(requested("%X.UX"), [])
        expected[-1] = (image, "E085_FRAME_TRIAL", {
            "version.test.mjs": "E085: Setup shows BODY 1.X and preserves the other component formats",
            "raw-capture.test.mjs": "E085: BODY 1.X ignores LUT files and saves built-in names in RAW and JPEG",
        })
        self.assertEqual(requested("%X.X\0"), expected)
        self.assertEqual(requested("%X.XX"), [])
        expected[-1] = (image, "E085_SMOOTH_TRIAL", {
            "version.test.mjs": "E085: Setup shows BODY 1.D and preserves the other component formats",
            "raw-capture.test.mjs": "E085: BODY 1.D ignores LUT files and saves built-in names in RAW and JPEG",
        })
        self.assertEqual(requested("%X.D\0"), expected)
        self.assertEqual(requested("%X.DX"), [])
        expected[-1] = (image, "E085_COUNT_TRIAL", {
            "version.test.mjs": "E085: Setup shows BODY 1.Q and preserves the other component formats",
            "raw-capture.test.mjs": "E085: BODY 1.Q ignores LUT files and saves built-in names in RAW and JPEG",
        })
        self.assertEqual(requested("%X.Q\0"), expected)
        self.assertEqual(requested("%X.QX"), [])

    def test_only_archived_controls_can_skip_the_camera_regressions(self):
        image = Path("trial.bin")
        with patch.object(gate, "run_replays") as run, patch.object(gate, "sha256") as digest, \
                patch.object(Path, "read_bytes", return_value=b"trial"):
            live = ["E085_COLD_IMAGE", "E085_LIVE_CONTROLS"]
            display = live + ["E085_SELECTOR_IMAGE", "E085_WIDGETS_IMAGE"]
            zebra = display + ["E085_ZEBRA_IMAGE", "E085_ZEBRA_COVERAGE_IMAGE"]
            for pin, checks in [
                ("1d44fe69b74ecc91862f2f5ab81752907c7184f7f0549c130cc91fcd1bf37e57", []),
                ("15818364612284a2136d85222a24190acfde8838e0779fabbe89f1c5042c2790", []),
                ("f519d5ec977fe12cc74347b56c9fcfd9bdec19a3bf9e10def6b83ffd74079aa4", live),
                ("60adc1fca9e1afd7a30f9878a135e52b275365c2108cdb55d73353b547790ad0", live),
                ("464bbe790afae09b84916eeb2963107163f8d9a4413c6d44fbf4de3f1b080ac0", display),
                ("af0923bc6cba8d647deb0b954477a9f3d091ea4b1b9eef1e3fb09d27bd6514a8", zebra),
                ("3bf5adf8480a843255f80d025d1306f60bac9cb3f6c0be559340150c91044e9a", zebra + ["E085_REFRESH_IMAGE"]),
                ("98798ac5781609182c1a940e6e132ec313787f0a2b7031082cc772c2189c95af",
                 zebra + ["E085_REFRESH_IMAGE", "E085_MIST_IMAGE"]),
            ]:
                digest.return_value.hexdigest.return_value = pin
                gate.check_live_controls(image)
                digest.assert_called_with(b"trial")
                self.assertEqual([c.args[1] for c in run.call_args_list], checks)
                run.reset_mock()
                digest.return_value.hexdigest.return_value = pin[:-1] + ("0" if pin.endswith("f") else "f")
                gate.check_live_controls(image)
                self.assertEqual([c.args[1] for c in run.call_args_list],
                                 zebra + ["E085_REFRESH_IMAGE", "E085_PREVIEW_IMAGE", "E085_PREVIEW_IMAGE"])
                run.reset_mock()

    def test_partial_button_patch_requires_the_named_candidate_replay(self):
        stock = bytes(0xBE7E68)
        image = Path("candidate.BIN")
        with patch.object(gate, "run_replays") as run:
            gate.check_buttons(stock, stock, image)
            run.assert_not_called()
            for offset, length in [(0xBE7E64, 4), (0x414DE4, 16), (0x414E0C, 16), (0x46B5E0, 510),
                                   (0xA6E00B, 6), (0xBB89CC, 4), (0xA6EFCF, 6), (0x46B8E0, 51),
                                   (0xACBAA8, 4), (0xACBFBA, 4)]:
                for site in (offset, offset + length - 1):
                    main = bytearray(stock)
                    main[site] = 1
                    gate.check_buttons(stock, main, image)
                    run.assert_called_once_with(image, "E085_ACTIONS_IMAGE", {
                        "actions.test.mjs": "E085: Fn1 and Fn2 picker wraps, shooting actions and committed assignments",
                    })
                    run.reset_mock()

    def test_partial_description_patch_requires_a_card_replay(self):
        stock = bytes(0x8FEDAA)
        image = Path("candidate.BIN")
        with patch.object(gate, "run_replays") as run:
            gate.check_descriptions(stock, stock, image)
            run.assert_not_called()
            for at in [0x2D673D, 0x2D6741, 0x2792E0, 0x279342, 0x279359, 0x279360, 0x2793FF,
                       0x279400, 0x27941F, 0x8FEDA0, 0x2D6BE7, 0x2D6BEC, 0x279420, 0x27947D,
                       0x4704E0, 0x4732DF, 0x193366, 0x19336C, 0x108C93, 0x108C99, 0x299D33, 0x299D38]:
                main = bytearray(stock)
                if at == 0x8FEDA0:
                    main[at:] = "%X.E\0".encode("utf-16le")
                else:
                    main[at] = 1
                gate.check_descriptions(stock, main, image)
                run.assert_called_once_with(image, "E085_EXIF_IMAGE", {
                    "description.test.mjs": "E085: seven film names and two stock descriptions on the virtual card",
                })
                run.reset_mock()
            for at in [0x2792DF, 0x27935A, 0x27935F, 0x27947E, 0x2D6BE6, 0x2D6BED,
                       0x4704DF, 0x4732E0, 0x193365, 0x19336D, 0x108C92, 0x108C9A, 0x299D32, 0x299D39]:
                main = bytearray(stock)
                main[at] = 1
                gate.check_descriptions(stock, main, image)
                run.assert_not_called()

    def test_button_failure_stops_before_updater(self):
        with patch.object(sys, "argv", ["check", str(Path(__file__))]), \
                patch.object(gate, "STOCK", Path(__file__)), \
                patch.object(gate, "unpack", side_effect=[([unittest.mock.Mock(code=b"old")], b""),
                                                         ([unittest.mock.Mock(code=b"new")], b"")]), \
                patch.object(gate, "stabiliser_mode", return_value="stock"), \
                patch.object(gate, "check_buttons", side_effect=SystemExit("Fn failed")) as buttons, \
                patch.object(gate, "run") as run:
            with self.assertRaisesRegex(SystemExit, "Fn failed"):
                gate.main()
            buttons.assert_called_once_with(b"old", b"new", Path(__file__))
            run.assert_not_called()

    def test_metadata_failure_stops_before_updater(self):
        stock = bytes(0x8FEDAA)
        candidate = stock[:-10] + "%X.E\0".encode("utf-16le")
        with patch.object(sys, "argv", ["check", __file__]), patch.object(gate, "STOCK", Path(__file__)), \
                patch.object(gate, "stabiliser_mode", return_value="setting"), \
                patch.object(gate, "unpack", side_effect=[([unittest.mock.Mock(code=b)], b"")
                                                          for b in (stock, candidate)]), \
                patch.object(gate, "run_replays", side_effect=SystemExit("EXIF failed")) as replays, \
                patch.object(gate, "run", side_effect=AssertionError("updater started")):
            with self.assertRaisesRegex(SystemExit, "EXIF failed"):
                gate.main()
            self.assertEqual(replays.call_args.args[:2], (Path(__file__), "E085_EXIF_IMAGE"))

    def test_updater_card_inputs_and_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "build").mkdir()
            stock, patched = root / "stock.bin", root / "patched.bin"
            original = bytearray(0x140000)
            original[0x10adee] = 1
            stock.write_bytes(original)
            data = bytearray(stock.read_bytes())
            data[0x10adee] = 0
            data[0x137bb9:0x137bbb] = b"\xcb\xcb"
            patched.write_bytes(data)
            bad = data.copy()
            bad[0x100000] ^= 1
            flash = "FLASH: every block of the expected file is in flash"

            def unpack(raw):
                from types import SimpleNamespace
                return [SimpleNamespace(kind=0x100, code=raw)], b""

            def replay(corrupt_result, keep_stab=False):
                stopped = "[firmup] TYPE_FIRMUP_WRITE_BURE\n"
                diff = f"FLASH: MISMATCH OE 0x0100 at 0x402c0000: {1 if keep_stab else 3} bytes differ"
                if keep_stab:
                    data[:] = original
                    data[0x10adef] = 1
                    patched.write_bytes(data)
                    bad[:] = data
                    bad[0x100000] ^= 1
                expected = iter([
                    (patched, stopped + diff if keep_stab else flash + " BURE_FUZAI TYPE_FIRMUP_WRITE_OK", stock.read_bytes(), stock),
                    (stock, stopped + flash, stock.read_bytes(), stock) if keep_stab else (patched, diff, stock.read_bytes(), patched),
                    (stock, "Binary file Hakken USR Gets BURE Gets TYPE_FIRMUP_WRITE_BURE", data, None),
                    (patched, corrupt_result, bad, patched),
                ])

                def driver(cmd, image, *args):
                    if cmd == "report":
                        return self.stock if image == stock or keep_stab else self.patched
                    self.assertEqual(cmd, "update")
                    installed, result, card, compare = next(expected)
                    self.assertEqual(image, installed)
                    self.assertEqual(args[0], "--card")
                    self.assertEqual((args[1] / "DCOLYMP/E0859999.BIN").read_bytes(), card)
                    self.assertEqual(args[2:], ("--ms", 6000, "--expect", compare) if compare else ("--ms", 3000))
                    return result

                with patch.object(gate, "run", driver), contextlib.redirect_stdout(io.StringIO()) as output, \
                        patch.object(gate, "boot_checks", wraps=gate.boot_checks) as checks:
                    status = gate.main()
                self.assertEqual(checks.call_args.args[3], sha256(patched.read_bytes()).hexdigest())
                self.assertEqual(list((root / "build").iterdir()), [])
                self.assertIsNone(next(expected, None))
                return status, output.getvalue().splitlines()[-1]

            with patch.multiple(gate, ROOT=root, STOCK=stock, unpack=unpack), patch.object(sys, "argv", ["check", str(patched)]):
                refused = "checksum_error Shippai " + flash
                self.assertEqual(replay(refused), (0, "10/10 passed"))
                self.assertEqual(replay(refused + " TYPE_FIRMUP_WRITE_USR"), (1, "9/10 passed"))
                self.assertEqual(replay("checksum_error Shippai"), (1, "9/10 passed"))
                self.assertEqual(replay(refused, keep_stab=True), (0, "10/10 passed"))


if __name__ == "__main__":
    unittest.main()
