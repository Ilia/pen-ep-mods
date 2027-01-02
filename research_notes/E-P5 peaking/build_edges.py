"""Build the E108 live peaking camera trial in the frozen lab."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack_from
from subprocess import check_output
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
LAB = next(p / "build/lab" for p in HERE.parents if (p / "build/lab/emulator/e108").is_dir())
sys.path.insert(0, str(LAB / "research_notes/E-P5 button functions"))
from build_picker import BASE, Tables

NAME = "e-p5-v27-edges"
CODE, LABELS, LOW, HIGH = 0x7E126F00, 0x7E127400, 0x7E127800, 0x7E127C00
WHITE = 0x7E4500C0
SITES = dict(button=(0x7E9FC17F, 10), assist=(0x7EA07544, 8), live=(0x7E3AA605, 13),
             curve=(0x7E213DA2, 8), colour=(0x7E213D71, 5), label=(0x7EA238F3, 5),
             cadence=(0x7E39F94D, 7))
LINK = dict(button_white=0x7E9FC189, button_black=0x7E9FC196, assist_done=0x7EA0754C,
            effect=0x7E3AA612, upload=0x7E213DAA, native_rgb=0x7E213D76,
            rgb_done=0x7E2246EA, rgb_exit=0x7E213D8D, y_exit=0x7E213DB8,
            labels=LABELS, rate_done=0x7E39F954,
            low_delta=LOW-WHITE, high_delta=HIGH-WHITE)


def assemble():
    prefix = str(LAB / "build/toolchain/bin/mn10300-elf-")
    with TemporaryDirectory(dir=LAB / "build") as tmp:
        def tool(name, *args):
            return check_output([prefix + name, *args], cwd=tmp)
        tool("as", "-o", "edges.o", HERE / "edges.S")
        tool("ld", "-Ttext", hex(CODE), "-e", "button", "-o", "edges.elf",
             *(f"--defsym={k}={v:#x}" for k, v in LINK.items()), "edges.o")
        tool("objcopy", "-O", "binary", "edges.elf", "edges.bin")
        symbols = tool("nm", "edges.elf").decode().splitlines()
        return (Path(tmp) / "edges.bin").read_bytes(), {k: int(v, 16) for v, _, k in map(str.split, symbols)}


def profiles(t):
    # Keep White and Black first, including their original help. Store
    # both dimensions in one byte rather than reusing an unrelated row.
    names = ["Red", "Yellow"] + [f"{c} {level}" for level in ("Low", "High")
                                 for c in ("White", "Black", "Red", "Yellow")]
    names += [f"The subject outline will appear\r\n{colour} when peaking is running."
              for colour in ("red", "yellow")]
    labels = bytearray(4 * len(names))
    for i, name in enumerate(names):
        labels[i*4:i*4+4] = pack("<I", LABELS + len(labels))
        labels.extend((name + "\0").encode("utf-16le"))
    t.edit(LABELS, labels, "Peaking colour and level names")
    t.pos = 0x7E126A00
    values = t.extend(0x7E547E29, 2, bytes(range(3, 13)), "Peaking values")
    t.edit(0x7E54A788, pack("<I", values), "Peaking value list")
    for addr in (0x7E54A790, 0x7EDA19E6, 0x7EDE1E68):
        t.edit(addr, pack("<H", 12), "Peaking count")
    # The third list supplies help, not the picker label. Reuse the
    # native White/Black translations at both additional sensitivities.
    help_ids = (0x700A, 0x700B, 2107, 2108) * 2 + (0x700A, 0x700B)
    label_ids = range(0x7000, 0x700A)
    for addr, ids in ((0x7EDA1A14, label_ids), (0x7EDE1E6C, label_ids), (0x7EDE1E70, help_ids)):
        rows = b"".join(pack("<IH16xH", i+3, text, 4) for i, text in enumerate(ids))
        source, = t.read(addr, "I")
        target = t.extend(source, 48, rows, "Peaking choices")
        t.edit(addr, pack("<I", target), "Peaking list pointer")


def spec(main, parent):
    if sha256(main).hexdigest() != "dfe255e4d5a43329712c1fdfd6861ee1f3ef54a268b6096628bf045d8cc590df":
        raise ValueError("expected E108 1.8 MAIN")
    if sha256(parent).hexdigest() != "84b679e5130f1698d37327e34ca141f365cc1b556828b0a42318f739d8a11781":
        raise ValueError("expected BODY 1.R")
    image = json.loads(parent)
    image.update(name=NAME, description="#322: BODY 2.E, retain peaking through OK and shorten live table uploads.",
                 sha256="c2ab92ed067dcb67ec558a974bd1bb610b343d4fca8f21d6796461333015b90c")
    image["ops"][0].update(new="2.E\0".encode("utf-16le").hex(), note="BODY 2.E")
    t = Tables(main, image["ops"])
    profiles(t)
    # In the OK panel's entry list only, replace action 26 (peaking
    # Off) with the native empty action 16. Keep the final action 28.
    t.edit(0x7EC43C7B, b"\x10", "Keep peaking on OK panel entry")
    code, symbols = assemble()
    if len(code) > LABELS - CODE:
        raise ValueError("peaking code overlaps labels")
    t.edit(CODE, code, "Peaking hooks")
    for name, (pc, size) in SITES.items():
        t.edit(pc, pack("<Bi", 0xdc, symbols[name]-pc).ljust(size, b"\xcb"), name)
    # Move the onset 14 steps either way without changing the stock
    # ramp or its endpoints. Black uses the reversed input axis.
    stock = unpack_from("<256H", main, WHITE-BASE)
    for address, shift in ((LOW, -14), (HIGH, 14)):
        curve = [stock[min(255, max(0, i+shift))] for i in range(256)]
        t.edit(address, pack("<512H", *curve, *reversed(curve)), "Peaking mask response")
    return image


if __name__ == "__main__":
    result = spec((LAB / "build/OLY_E_108_1800_0000_0000/b0.bin").read_bytes(),
                  (LAB / "builds/e-p5-v27-residency.json").read_bytes())
    (LAB.parents[1] / f"builds/{NAME}.json").write_text(json.dumps(result, indent=2) + "\n")
