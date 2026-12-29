"""Bind E085's film consumers to one directory, chosen at through-start."""
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack
from subprocess import check_output, run
from tempfile import TemporaryDirectory

from build_overlay import E085, HERE, PREFIX, ROOT, link, op
from custom_rows import checked

SD = HERE.parent / "E-P3 SD looks"
BANK, WORKER = 0x6EA73800, 0x6EA74600
STATE, INITIAL, PRIVATE, DEFAULT = 0x6EA71900, 0x6EA71A00, 0x6EA71B00, 0x6EA71C00
UNCACHED = 0x40000000
VIGNETTES, EFFECTS = DEFAULT + 128, DEFAULT + 168

# The first three loads serve only the still/live pairs 86/88, 85/87
# and 91/93. Dramatic Tone (96/97) chooses between two shared tables.
EXTRA = ((0x6E765744, 0x6E949664), (0x6E76574D, 0x6E949864), (0x6E765756, 0x6E949A64),
         (0x6E7657AD, 0x6E946064), (0x6E7657B8, 0x6E945E64))


def step(start, stride, n):
    return [start + stride * i for i in range(n)]


TABLES = (step(0x6E948A64, 512, 5) + [0x6EA7F200] + step(0x6E950BC2, 12, 10)
          + step(0x6E950D30, 4, 5) + [0x6E95056C, 0x6E950570, 0x6E9506FA, 0x6E87A780, 0x6EA7F728, 0x6EA78A10])
SITES = (step(0x6E7656ED, 9, 5) + [0x6E765722, 0x6E765730, 0x6E76573B]
         + step(0x6E757A33, 24, 10) + [a + i for a in step(0x6E764AA4, 15, 5) for i in (0, 6)]
         + step(0x6E757D88, 23, 5) + step(0x6E764F26, 9, 5)
         + [0x6E74CA77, 0x6E74CA80, 0x6E756E37, 0x6E756E4C, 0x6E75766B, 0x6E76407C,
            0x6E87A753, 0x6EA7F60E, 0x6EA7F6AB, 0x6EA7F6D5, 0x6EA77811, 0x6EA77867])


def jump(at, destination):
    return pack("<BiB", 0xDC, destination - at, 0xCB)


def routes(read, extra=()):
    # Use the decoded register and table from the inherited instruction.
    # No scratch register, stack use or arithmetic on the consumer path.
    instructions = ['.set PRIVATE_BANK,1', '.include "loader.S"']
    tables = TABLES + [target for _, target in extra]
    for i, at in enumerate([*SITES, *(pc for pc, _ in extra)]):
        opcode, reg, target = unpack("<BBI", read(at, 6))
        if opcode != 0xFC or not 0xDC <= reg <= 0xDF or target not in tables:
            raise ValueError(f"unexpected table load at {at:#x}")
        if i < len(SITES) and target not in TABLES:
            raise ValueError(f"unexpected original curve at {at:#x}")
        if i >= len(SITES) and (target != extra[i - len(SITES)][1] or reg != 0xDC):
            raise ValueError(f"unexpected extra curve at {at:#x}")
        dest = f"a{reg - 0xDC}"
        instructions.extend([f"route{i}:", f"mov (0xaea71900),{dest}",
                             f"mov ({4 * tables.index(target)},{dest}),{dest}", f"jmp back{i}"])
    instructions.append('.include "bank.S"')
    if extra:
        instructions.append('.include "ten.S"')
    return "\n".join(instructions) + "\n"


def assemble(read, extra=()):
    with TemporaryDirectory(dir=ROOT / "build") as tmp:
        glue, obj, elf, raw = [Path(tmp) / name for name in ("routes.o", "bank.o", "bank.elf", "bank.bin")]
        run([PREFIX + "as", "-I", SD, "-o", glue, "-"], input=routes(read, extra), text=True, check=True)
        run([PREFIX + "gcc", "-Os", "-ffunction-sections", "-fdata-sections", "-ffreestanding",
             *(["-DTEN_SLOTS"] if extra else []),
             "-fno-builtin", "-Wall", "-Werror", "-c", SD / "bank.c", "-o", obj], check=True)
        sites = [*SITES, *(pc for pc, _ in extra)]
        run([PREFIX + "ld", "--no-relax", "--gc-sections", "-T", SD / "bank.ld",
             *(f"--defsym=back{i}={at + 6:#x}" for i, at in enumerate(sites)), glue, obj, "-o", elf], check=True)
        symbols = check_output([PREFIX + "nm", elf], text=True).splitlines()
        addresses = {row[2]: int(row[0], 16) for row in map(str.split, symbols) if len(row) == 3}
        sections = []
        for section in (".bank", ".worker"):
            run([PREFIX + "objcopy", "-O", "binary", "-j", section, elf, raw], check=True)
            sections.append(raw.read_bytes())
        return addresses, *sections


def storage(main, read, ten=False):
    def empty(at, data, note):
        return checked(main, at, b"\xff" * len(data), data, note)

    vig = read(TABLES[25], 24)
    params = read(TABLES[26], 24)
    tables = TABLES.copy()
    additions = []
    if ten:
        # The first gain table starts immediately after the six pointers.
        # Move the directory, not the gains. The RAW table has the same
        # constraint: the description guard follows its eighth pair.
        tables.extend(target for _, target in EXTRA)
        tables[25] = VIGNETTES
        vig += bytes(16)
        params += b"\x80" * 16
        effects = read(0x6E87A840, 32) + pack("<4H", 14, 2304, 20, 2304)
        additions = [
            empty(VIGNETTES, vig, "Built-in vignette pointers for ten ART slots"),
            empty(EFFECTS, effects, "Recorded RAW effect and strength for ten ART slots"),
            empty(TABLES[26] + 24, params[24:], "Keep ART7–10 settings until loaded"),
            empty(0x6EA76200, bytes(736 * 4), "Private ART7–10 look rows"),
        ]
    layout = f"<{len(tables)}I"
    original = pack(layout, *tables)
    private = pack(layout, *tables[:24], 0xAEA73200, 0xAEA73300, 0xAEA73340, *tables[27:])
    return [
        empty(STATE, pack("<III", INITIAL + UNCACHED, 0, 0), "Active directory, attempt and ready mask"),
        empty(INITIAL, original, "Built-ins before through-start"),
        empty(PRIVATE, private, "Unpublished table pointers for the reader"),
        empty(DEFAULT, original, "Final built-ins for missing, late or invalid files"),
        empty(0x6EA72000, bytes(736 * 6), "Six private look rows"),
        empty(0x6EA73200, read(TABLES[24], 160), "Private film names"),
        empty(0x6EA73300, vig, "Private vignette pointers"),
        empty(0x6EA73340, params, "Private parameter defaults"),
        empty(0x6EA73400, bytes(44 * (10 if ten else 6)), "Private English labels"),
    ] + additions


def inherited(main, ops):
    image = bytearray(main)
    for change in ops:
        if change["block"]:
            continue
        start = int(change["offset"], 16)
        for part in change["parts"] if "parts" in change else [change]:
            if "copy" in part:
                src = int(part["copy"], 16)
                data = main[src:src + part["length"]]
            else:
                data = bytes.fromhex(part["hex"] if "hex" in part else part["new"])
            image[start:start + len(data)] = data
            start += len(data)
    return lambda a, n: bytes(image[a - E085:a - E085 + n])


def redirect(main, ops, at, data):
    # Grainy Film used a four-byte pointer edit inside a six-byte load.
    # The other private loads live inside existing code operations. Keep
    # their stock guards and the vignette's stock copy part intact.
    for i in (459, 460, 461, 417, 500, 514, 567):
        change = ops[i]
        offset = at - E085 - int(change["offset"], 16)
        if i in (459, 460, 461) and offset == -2:
            ops[i] = op(main, at, data, "Select Grainy Film through the active directory")
            return
        part = change["parts"][0] if i == 500 else change
        key = "hex" if i == 500 else "new"
        original = bytes.fromhex(part[key])
        if 0 <= offset <= len(original) - len(data):
            part[key] = (original[:offset] + data + original[offset + len(data):]).hex()
            return
    ops.append(op(main, at, data, "Load the selected film table"))


def extend_consumers(main, ops, read, sym):
    # Keep the inherited operations' original stock guards. Check the
    # instructions again here before changing any of their operands.
    changes = [
        (0x6E87A70F, b"\xa0\x08", b"\xa0\x0a"),
        (0x6E87A72D, bytes.fromhex("fcdd40a8876e"), b"\xfc\xdd" + pack("<I", EFFECTS)),
        (0x6EA7F607, bytes.fromhex("a005c534c832"), jump(0x6EA7F607, sym["vignette_slot"])),
        (0x6EA7F6A6, b"\xa0\x05", b"\xa0\x09"),
        (0x6EA7F6D0, b"\xa0\x05", b"\xa0\x09"),
        (0x6EA7780C, b"\xa0\x06", b"\xa0\x0a"),
        (0x6EA77862, b"\xa0\x06", b"\xa0\x0a"),
    ]
    for at, old, new in changes:
        if read(at, len(old)) != old:
            raise ValueError(f"unexpected ART consumer at {at:#x}")
        redirect(main, ops, at, new)


def install(main, ops, *, ten=False):
    read = inherited(main, ops)
    extra = EXTRA if ten else ()
    sym, bank, worker = assemble(read, extra)
    bank_pin, worker_pin = (
        ("6720e47176e939c8e81308e4c3e004f33fa27dbbaca68cf1644c46486583d21a",
         "d5b918a12a2a325864f75b16735bb7233287fee62364bbde910134aaaa246c5a") if ten else
        ("54dcc1c3a4ac54cbd3fbd216705fa4471b1aaba7ba2dadbdfb0dd40a07bb774f",
         "7f943e16572f1b81571441533d1909034e63e65d6ff027d039e92a86b6ae0102"))
    if sha256(bank).hexdigest() != bank_pin:
        raise ValueError("unexpected E085 bank code")
    if sha256(worker).hexdigest() != worker_pin:
        raise ValueError("unexpected E085 task 82 reader")
    overlay = link(marks=True, bank=True, live=ten)
    overlay_pin = ("e9afa1ac61880b35fce7d94087263dee49a347003319621683dc617f4dbf70f0" if ten else
                   "8b9d387aca1a2cbae1b17d06480bce7fed9d4f88b01bb20385c8f7d4e1d6211b")
    if sha256(overlay).hexdigest() != overlay_pin:
        raise ValueError("unexpected bank overlay")
    if read(0x6EA7171F, 6) != bytes.fromhex("fcdc90173560"):
        raise ValueError("unexpected language directory lookup")
    ops[517] = checked(main, 0x6EA6D000, b"\xff" * len(overlay), overlay, "MOV labels from the selected bank")
    resume = bytes.fromhex("004208fca4705e6060") + jump(0x6EA77009, 0x6E89AF70)[:5]
    ops[510] = checked(main, 0x6EA77000, b"\xff" * len(resume), resume, "Resume MOV without file calls")
    if ten:
        extend_consumers(main, ops, read, sym)
    ops.extend(storage(main, read, ten))
    for i, at in enumerate([*SITES, *(pc for pc, _ in extra)]):
        redirect(main, ops, at, jump(at, sym[f"route{i}"]))
    redirect(main, ops, 0x6EA7171F, jump(0x6EA7171F, sym["lookup"]))
    ops.extend([
        checked(main, BANK, b"\xff" * len(bank), bank, "Collect, select and read immutable look tables"),
        checked(main, WORKER, b"\xff" * len(worker), worker, "Delayed reader at the end of task 82"),
        checked(main, 0x6E70A0B3, pack("<BiBB", 0xDD, 0x6E621518 - 0x6E70A0B3, 0, 8),
                pack("<BiBB", 0xDD, WORKER - 0x6E70A0B3, 0, 8), "Enter reader before task termination"),
        checked(main, 0x6E89B153, bytes.fromhex("fccc00000008"), jump(0x6E89B153, sym["through"]),
                "Choose one film bank at the first through-start"),
        checked(main, 0x6E794786, bytes.fromhex("ddcf3314000004"),
                pack("<BiBB", 0xDD, sym["shot"] - 0x6E794786, 0, 4), "Refresh only the still CMIO record"),
    ])
