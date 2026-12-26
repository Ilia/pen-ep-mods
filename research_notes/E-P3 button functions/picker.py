"""Extend both E085 Button Function pickers without removing stock assignments."""
from hashlib import sha256
from struct import pack

BASE = 0x6E601420
CHOICES = ((169, 203), (392, 70))  # code and English label: Picture Mode, Image Aspect
VALUES = 0x6F1D1EC8
END = 0x6F1D5608
DISPLAY = 0x6EA79000


def copy(address, length):
    return {"copy": hex(address - BASE), "length": length}


def replacement(at, old, new, note):
    if isinstance(new, bytes):
        size, change = len(new), {"new": new.hex()}
    else:
        size = sum(p["length"] if "copy" in p else len(bytes.fromhex(p["hex"])) for p in new)
        change = {"parts": new}
    if old is None:
        guard = {"expect_sha256": sha256(b"\xff" * size).hexdigest()}
    else:
        if len(old) != size:
            raise ValueError(f"wrong size at {at:#x}")
        guard = {"expect": old.hex()}
    return dict(block=0, offset=hex(at - BASE), note=note, **guard, **change)


def picker(setting, count, record, codes, rows, dest, pointers, counts, wraps):
    label = f"Button Function {setting}"
    total = count + len(CHOICES)
    extra = b"".join(pack("<IHHI", code, text, 0, text) for code, text in CHOICES)
    yield replacement(dest, None, [copy(rows, count * 12), {"hex": extra.hex()}], label + " picker")
    for site in pointers:
        yield replacement(0x6F0C0000 + site, pack("<I", rows), pack("<I", dest), label + " picker pointer")
    for site in counts:
        yield replacement(0x6F0C0001 + site, bytes([count]), bytes([total]), label + " search limit")
    for site in wraps:
        yield replacement(0x6F0C0001 + site, bytes([count - 1]), bytes([total - 1]), label + " last index")
    extra = b"".join(pack("<H", code) for code, _ in CHOICES)
    yield replacement(dest + 256, None, [copy(codes, count * 2), {"hex": extra.hex()}], label + " values")
    yield replacement(record + 4, pack("<I", codes), pack("<I", dest + 256), label + " values pointer")
    yield replacement(record + 12, pack("<H", count * 2), pack("<H", total * 2), label + " value bytes")


def operations():
    yield from picker(72, 16, 0x6EA16204, 0x6EA151BE, 0x6F1D747C, 0x6EA78000,
                      (0xCEC8, 0xCF3A, 0xD02E, 0xD08B, 0xD0EC, 0xD18A, 0xD257, 0xD313),
                      (0xCEDC, 0xCF0B, 0xD22A, 0xD2F1, 0xD333), (0xD11A, 0xD146))
    yield from picker(74, 11, 0x6EA1622C, 0x6EA151FE, 0x6F1D75B8, 0x6EA78200,
                      (0xD3DA, 0xD419, 0xD50B, 0xD55C, 0xD5B3, 0xD5E4, 0xD6E0, 0xD83D, 0xD88D, 0xD95A),
                      (0xD3EF, 0xD406, 0xD6C7, 0xD7BD, 0xD85D, 0xD92D, 0xD9F4), (0xD7ED, 0xD819))
    # Other rows index this directory by position. Insert the new text
    # mappings immediately before the sentinel, preserving every old index.
    extra = b"".join(pack("<4I16x", setting, code, 2, text)
                     for setting in (72, 74) for code, text in CHOICES)
    yield replacement(DISPLAY, None, [copy(VALUES, END - VALUES), {"hex": extra.hex()}, copy(END, 32)],
                      "Button Function row: names of new assignments")
    for site in (0x6F0C41EF, 0x6F0C42D8, 0x6F0C4326, 0x6F0C4485):
        yield replacement(site, pack("<I", VALUES), pack("<I", DISPLAY), "Button Function row directory")
