"""Combine the E085 shooting aids, MIN SHUTTER and MF Face Priority edits."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_overlay import BODIES, HERE, PREFIX, ROOT, apply, check_ranges, op, source, unpack, verify
from custom_rows import checked
from min_shutter import move
import face_display
sys.path[:0] = [str(ROOT / "research_notes" / name) for name in ("E-P3 button functions", "E-P3 site map")]
import build_fn
import strip

FRAME_MODE = 0x6EA6CC00


def description(main, ops):
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        elf, raw = Path(tmp) / "desc.elf", Path(tmp) / "desc.bin"
        run([PREFIX + "gcc", "-nostdlib", "-DKEEP_DESCRIPTION", "-Wl,-T,desc.ld", "desc.S", "-o", elf],
            cwd=HERE.parent / "E-P3 film name EXIF", check=True)
        run([PREFIX + "objcopy", "-O", "binary", "-j", ".text", elf, raw], check=True)
        code = raw.read_bytes()
    if sha256(code).hexdigest() != "3156d3f39cf592897f8725a7652b3e0f28c3a6502931b6c98ceb61123c6b13c9":
        raise ValueError("unexpected EXIF description guard")
    ops[417] = op(main, 0x6E87A700, code, "Only replace the original Olympus ImageDescription on CPU 0")
    default = b"OLYMPUS DIGITAL CAMERA".ljust(31) + b"\0"
    ops.append(op(main, 0x6E87A820, default, "Stock description including padding and terminator"))


def frame_mode():
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        raw = Path(tmp) / "frame.bin"
        run([PREFIX + "gcc", "-nostdlib",
             f"-Wl,--no-relax,-Ttext={FRAME_MODE:#x},--defsym,GETTER=0x6e630d6b,"
             "--defsym,READ_INFO=0x6e85e1d8,--defsym,FACE_PATH=0x6e788738,"
             "--defsym,DONE=0x6e788752,--oformat=binary,-e,frame_mode",
             HERE / "frame_mode.S", "-o", raw], check=True)
        return raw.read_bytes()


def frame_ops(main):
    code = frame_mode()
    if sha256(code).hexdigest() != "e5e6492e6bf7bd86659cf75907318da10ab0c889c8d0de26d776b22d983952ac":
        raise ValueError("unexpected frame task code")
    site = 0x6E788733
    return [
        checked(main, FRAME_MODE, b"\xff" * len(code), code, "MOV-driven frame updates for aids without faces"),
        checked(main, site, bytes.fromhex("a000c81d72"), strip.jmp32(site, FRAME_MODE), "Choose a frame task after the face predicate"),
    ]


def controls(ops):
    actions = build_fn.assemble(refresh=True, direct=True)
    window = strip.assemble(grid=True)
    if sha256(actions).hexdigest() != "82e8c7319a961c36d5fcf778fa5e14a1f445ee77a5c2d1531ece9dd7e4e43102":
        raise ValueError("unexpected direct Picture Mode code")
    if sha256(window).hexdigest() != "95e009dd6256e179ce0115d130780f5406665e125eb1b10df8780b2a8870d65b":
        raise ValueError("unexpected Super Control Panel code")
    ops[390] = build_fn.picker.replacement(0x6EA6CA00, None, actions, "Fn direct Picture Mode and aspect refresh")
    ops[392:410] = [*strip.resources(grid=True), *strip.tables(grid=True)]
    ops[410] = strip.insert(strip.ENTRY, len(window), [dict(hex=window.hex())], "Live Control and SCP aspects")
    at = 0x6F06F42B
    ops.append(strip.patch(at, bytes.fromhex("5804a005c876"), strip.jmp32(at, 0x6EA6CBC0) + b"\xcb",
                           "Consume the Fn request before choosing a layout"))
    ops.append(strip.patch(0x6F1B9DEC, strip.u32(0x6F06F37E), strip.u32(0x6EA6CB70),
                           "Open native Picture Mode choices for Fn only"))


def review_heights(ops):
    # RecView uses display pixels, not the JPEG encoder's eight-line units.
    # Multi-exposure, primary and secondary use different registers.
    # Keep each load opcode and jump back to its native scaler in place.
    for index, height in [(268, 236), (270, 274), (274, 236), (276, 274), (280, 236), (282, 274)]:
        stub = bytearray.fromhex(ops[index]["new"])
        stub[4:6] = height.to_bytes(2, "little")
        ops[index]["new"] = stub.hex()


def combine(main, resources):
    base = source("e-p3-v27-sa", "a5c28344bd8f381ede2946c80a9f2ea12f434068230ecef69faea0becd7fe458")
    ops = move(main, resources, base)
    review_heights(ops)
    ops.extend(face_display.display_ops(main, ops, face_display.link()))
    controls(ops)
    ops.extend(frame_ops(main))
    description(main, ops)
    # Only the BODY line uses this private format. Keep the other
    # components' formatter, version fields and updater identity intact.
    ops[8].update(new="2.7\0\0".encode("utf-16le").hex(), note="Display BODY 2.7 in Setup > Firmware")
    check_ranges(ops)
    return ops


def build():
    _, name, digest = BODIES["e-p3"]
    stock = (ROOT / "firmware" / name).read_bytes()
    if sha256(stock).hexdigest() != digest:
        raise ValueError("expected stock E085 1.6")
    blocks, _ = unpack(stock)
    ops = combine(blocks[0].code, blocks[1].code)
    image, edits = apply(stock, ops)
    errors = verify(stock, image, edits)
    if errors:
        raise ValueError(errors)
    return dict(name="e-p3-v27", stock=name, stock_sha256=digest,
                description="#201, #146, #145, #144, #143, #147, #140 and #141: E-P3 BODY 2.7, MIN SHUTTER, MF Face Priority, wide review, direct Picture Mode, preserved custom descriptions, SCP aspects and MOV-driven aids on 1.Z. Emulator only.",
                ops=ops)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(build(), indent=2) + "\n")
