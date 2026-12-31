import json
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch
import sys
from subprocess import check_output
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/"builds/e-p5-v27-sd.json").is_file())
sys.path.insert(0,str(HERE))
import build_sd as sd

PARENT = (ROOT/"builds/e-p5-v27-bank-pasm.json").read_bytes()
STOCK = (ROOT/"build/OLY_E_108_1800_0000_0000/b0.bin").read_bytes()
EXPECTED = json.loads((ROOT/"builds/e-p5-v27-sd.json").read_bytes())


class Build(TestCase):
    def test_pinned(self):
        # The local volume folds case. Require portable tool and source
        # paths, and keep the assembly scratch files in this worktree.
        def run(argv, **kwargs):
            for item in (argv[0],*(p for p in argv if isinstance(p,Path))):
                path = Path(item)
                while path != ROOT and path != path.parent:
                    self.assertIn(path,path.parent.iterdir())
                    path = path.parent
            return check_output(argv,**kwargs)

        def temporary(*,dir):
            self.assertEqual(dir,ROOT/"build")
            return TemporaryDirectory(dir=dir)

        with patch.object(sd,"ROOT",ROOT), patch.object(sd,"check_output",run), \
                patch.object(sd,"TemporaryDirectory",temporary):
            result = sd.spec(PARENT,STOCK)
        self.assertEqual(result,EXPECTED)
        self.assertEqual(result["name"],sd.NAME)
        self.assertEqual(sd.NAME,"e-p5-v27-sd")
        self.assertEqual(result["sha256"],"daeaeae72051ed1db70b1316d066f516790484a2a547d695a7f6bccb8db10717")
        self.assertEqual(result["ops"][22:-2],json.loads(PARENT)["ops"][22:])
        for op in result["ops"]:
            if op["note"] == "Film routing and SD loader":
                size = len(bytes.fromhex(op["new"]))
                self.assertEqual(STOCK[0x1f0e0:][:size],b"\xff"*size)

    def test_source_and_boundary(self):
        for parent,stock in [(PARENT+b" ",STOCK),(PARENT,STOCK[:-1])]:
            with self.assertRaisesRegex(ValueError,r"^expected the 1\.X manifest and Olympus E108 1\.8 MAIN$"):
                sd.spec(parent,stock)
        with patch.object(sd,"assemble",return_value=(bytes(3841),{})):
            with self.assertRaisesRegex(ValueError,"^loader would overlap built-in recipes$"):
                sd.spec(PARENT,STOCK)
        with patch.object(sd,"assemble",return_value=(bytes(3840),{})):
            with self.assertRaisesRegex(KeyError,"exposure"):
                sd.spec(PARENT,STOCK)


if __name__ == "__main__":
    main()
