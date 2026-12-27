import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_e085 as gate


class ProbeGate(unittest.TestCase):
    def test_partial_probe_cannot_skip_replay(self):
        stock = bytes(0xA56F0A)
        image = Path("probe.BIN")
        with patch.object(gate, "run_replays") as run:
            gate.check_loadprobe(stock, stock, "fixed", image)
            gate.check_loadprobe(stock, stock, "stock", image)
            run.assert_not_called()
            for offset in (0x4EA, 0x4EF, 0xA56F06, None):
                main = bytearray(stock)
                if offset is None:
                    main[0x47DBE0:0x47DBEA] = "%X.P\0".encode("utf-16le")
                elif offset == 0xA56F06:
                    main[offset:] = (0x6EA7F000).to_bytes(4, "little")
                else:
                    main[offset] = 1
                with self.assertRaisesRegex(SystemExit, "fixed 1.7"):
                    gate.check_loadprobe(stock, main, "stock", image)
                if offset is None:
                    with self.assertRaisesRegex(SystemExit, "fixed 1.7"):
                        gate.check_loadprobe(stock, main, "setting", image)
                else:
                    gate.check_loadprobe(stock, main, "setting", image)
                gate.check_loadprobe(stock, main, "fixed", image)
                run.assert_called_once_with(image, "E085_LOAD_IMAGE", {
                    "loadprobe.test.mjs": "E085: extended reset copy reaches the native BODY 1.P draw",
                })
                run.reset_mock()

    def test_probe_failure_precedes_updater(self):
        stock = bytes(0x47DBEA)
        main = stock[:-10] + "%X.P\0".encode("utf-16le")
        with patch.object(sys, "argv", ["check", __file__]), patch.object(gate, "STOCK", Path(__file__)), \
                patch.object(gate, "unpack", side_effect=[([unittest.mock.Mock(code=b)], b"")
                                                          for b in (stock, main)]), \
                patch.object(gate, "stabiliser_mode", return_value="fixed"), \
                patch.object(gate, "run_replays", side_effect=SystemExit("probe failed")) as replay, \
                patch.object(gate, "run", side_effect=AssertionError("updater started")):
            with self.assertRaisesRegex(SystemExit, "probe failed"):
                gate.main()
            self.assertEqual(replay.call_args.args[:2], (Path(__file__), "E085_LOAD_IMAGE"))


if __name__ == "__main__":
    unittest.main()
