"""Olympus "OE" firmware container: unpack, repack, checksum.

Format (from EPM2Mod docs/reference/firmware-format.md, confirmed on E-P1/E-P2/E-P3/E-PL3/E-PM2):
blocks of  header(32) | scrambled payload(len) | trailer(32 = header[0:28] + checksum word),
then an "OM" tail (stabiliser controller firmware) copied as is.
Payload: each 16-byte group permuted by LANES, every byte XOR 0xFF.
Checksum: little-endian u32 sum of header + DECODED payload + trailer == 0 (mod 2^32). No signature.

    python3 -I tools/oe.py check  firmware/*.BIN       repack(unpack(f)) == f for each file
    python3 -I tools/oe.py unpack firmware/X.BIN       decoded blocks -> build/<stem>/b<N>.bin
"""
import struct, sys
from dataclasses import dataclass
from pathlib import Path

LANES = (1, 3, 0, 2, 6, 4, 7, 5, 11, 10, 9, 8, 13, 14, 12, 15)
ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Block:
    header: bytes   # 32 bytes
    code: bytes     # decoded payload
    trailer: bytes  # 32 bytes

    @property
    def addr(self): return struct.unpack_from("<I", self.header, 8)[0]
    @property
    def kind(self): return struct.unpack_from("<H", self.header, 20)[0]
    @property
    def model(self): return self.header[2:4].hex()


def decode(p: bytes) -> bytes:
    out = bytearray(len(p))
    for g in range(0, len(p), 16):
        for o in range(16):
            out[g + o] = p[g + LANES[o]] ^ 0xFF
    return bytes(out)


def encode(c: bytes) -> bytes:
    out = bytearray(len(c))
    for g in range(0, len(c), 16):
        for o in range(16):
            out[g + LANES[o]] = c[g + o] ^ 0xFF
    return bytes(out)


def _sum(b: bytes) -> int: return sum(struct.unpack(f"<{len(b) // 4}I", b)) & 0xFFFFFFFF


def unpack(data: bytes) -> tuple[list[Block], bytes]:
    blocks, off = [], 0
    while data[off:off + 2] == b"OE":
        ln = struct.unpack_from("<I", data, off + 12)[0]
        h, tr = data[off:off + 32], data[off + 32 + ln:off + 64 + ln]
        b = Block(h, decode(data[off + 32:off + 32 + ln]), tr)
        if _sum(h + b.code + tr) != 0 or tr[:28] != h[:28]:
            raise ValueError(f"block {len(blocks)} at {off:#x}: bad checksum or trailer")
        blocks.append(b)
        off += 64 + ln
    return blocks, data[off:]


def repack(blocks: list[Block], tail: bytes) -> bytes:
    """Rebuild the file, recomputing each block's checksum word so patched code stays valid."""
    out = bytearray()
    for b in blocks:
        tr = b.trailer[:28] + b"\0\0\0\0"
        fix = (-_sum(b.header + b.code + tr)) & 0xFFFFFFFF
        out += b.header + encode(b.code) + tr[:28] + struct.pack("<I", fix)
    # ponytail: the "OM" tail is copied untouched; parse it if a patch ever needs the stabiliser's own firmware
    return bytes(out + tail)


def main(cmd: str, files: list[str]) -> None:
    for f in map(Path, files):
        data = f.read_bytes()
        blocks, tail = unpack(data)
        if cmd == "check":
            ok = repack(blocks, tail) == data
            print(f"{f.name}: {len(blocks)} blocks, model {blocks[0].model}, round-trip {'OK' if ok else 'FAILED'}")
            if not ok: sys.exit(1)
        elif cmd == "unpack":
            out = ROOT / "build" / f.stem
            out.mkdir(parents=True, exist_ok=True)
            for i, b in enumerate(blocks):
                (out / f"b{i}.bin").write_bytes(b.code)
                print(f"{out / f'b{i}.bin'}  kind {b.kind:#x} addr {b.addr:#x} {len(b.code)} bytes")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
