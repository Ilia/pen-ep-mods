"""Build E108 BODY 1.Y from the pinned 1.X bank, without a branch merge."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from subprocess import check_output
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = Path.cwd()
BASE, CODE, RAM = 0x7e101020, 0x7e120100, 0xa01a35c0
NAME = "e-p5-v27-sd"
PARENT = "1662b4be39a682afab965a0af2c529cd17c2baf6b076ad294a6010146d222ccf"
MAIN = "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df"
LINK = dict(recipes=0x7e121000, neutral_preview=0x7e12fe00, neutral_display=0x7e12fe40,
            stock_weight=0x7e214718, wb_live=0x7e3a1e4c, wb_record=0x7e3ef813,
            wb_raw=0x7e3f8b4e, wb_still=0x7e3fb668, scale_wb=0x7e23f767,
            stock_y=0x7e23267b, store_wheel=0x7e23171c, scale_gains=0x7e231bbd,
            gain_caller=0x7e231d1f, multiply=0x7e2305a8, y_miss=0x7e232ba4,
            wheel_miss=0x7e2310d1, gain_miss=0x7e231cab,
            pool=0x605238ec, locked=0x7e1c8de4, exists=0x7e291b00,
            fw_open=0x7e291515, fw_read=0x7e2915ea, fw_close=0x7e291557,
            sd_recipes=RAM, _sd_recipes=RAM, _labels=RAM+0x1b00,
            enabled=RAM+0x1e00, _enabled=RAM+0x1e00, _loaded=RAM+0x1f00,
            _scratch=RAM+0x2000)


def assemble(sites):
    symbols = {key+"_return": pc+n for key, (pc, n) in sites.items()}
    prefix = str(ROOT/"build/toolchain/bin/mn10300-elf-")
    with TemporaryDirectory(dir=ROOT/"build") as tmp:
        def tool(name, *args):
            return check_output([prefix+name, *args], cwd=tmp)
        for name in ("bank", "load"):
            tool("as", "-o", name+".o", HERE/(name+".S"))
        tool("gcc", "-Os", "-ffreestanding", "-fno-builtin", "-c", HERE/"recipe.c", "-o", "recipe.o")
        script = Path(tmp)/"sd.ld"
        script.write_text("SECTIONS { .text %d : { *(.text*) *(.rodata*) } }" % CODE)
        tool("ld", "-T", script, "-e", "exposure", "-o", "sd.elf",
             *(f"--defsym={k}={v:#x}" for k, v in (LINK | symbols).items()),
             "bank.o", "load.o", "recipe.o")
        tool("objcopy", "-O", "binary", "sd.elf", "sd.bin")
        lines = tool("nm", "sd.elf").decode().splitlines()
        return (Path(tmp)/"sd.bin").read_bytes(), {k:int(v,16) for v,_,k in map(str.split,lines)}


def patch(main, pc, data, note):
    offset = pc-BASE
    old = main[offset:offset+len(data)]
    return dict(block=0, offset=hex(offset), expect_sha256=sha256(old).hexdigest(),
                new=data.hex(), note=note)


def spec(parent, main):
    if sha256(parent).hexdigest() != PARENT or sha256(main).hexdigest() != MAIN:
        raise ValueError("expected the 1.X manifest and Olympus E108 1.8 MAIN")
    image = json.loads(parent)
    ops = image["ops"]
    # Replace the fourteen inline routing branches as a unit. There is
    # another, unrelated 'balance' patch before the exposure hook.
    sites = {o["note"]:(BASE+int(o["offset"],16),len(bytes.fromhex(o["new"]))) for o in ops[7:21]}
    code, addresses = assemble(sites)
    if len(code) > 0xf00:
        raise ValueError("loader would overlap built-in recipes")
    ops[0].update(note="BODY 1.Y", new="1.Y\0".encode("utf-16le").hex())
    for o in ops[7:21]:
        key = o["note"]
        pc, n = sites[key]
        o["new"] = pack("<Bi", 0xdc, addresses[key]-pc).ljust(n,b"\xcb").hex()
    ops[21] = patch(main, CODE, code, "Film routing and SD loader")
    ops.append(patch(main, 0x7e41ad07, pack("<Bi",0xdd,addresses["startup"]-0x7e41ad07), "IMGSHARE check"))
    ops.append(patch(main, 0x7ea238f3, pack("<Bi",0xdc,addresses["menu"]-0x7ea238f3), "English labels"))
    image.update(name=NAME, description="#205: E-P5 BODY 1.Y, twelve independent LUT1 startup overrides.",
                 sha256="daeaeae72051ed1db70b1316d066f516790484a2a547d695a7f6bccb8db10717")
    return image


if __name__ == "__main__":
    result = spec((ROOT/"builds/e-p5-v27-bank-pasm.json").read_bytes(),
                  (ROOT/"build/OLY_E_108_1800_0000_0000/b0.bin").read_bytes())
    (ROOT/"builds"/f"{NAME}.json").write_text(json.dumps(result,indent=2)+"\n")
