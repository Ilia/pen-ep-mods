"""Reference model of the #92 configuration record (docs/specs/issue-92-config-persistence.md, section 3.1), written from
the spec and independent of src/cfg.c: slot validity, boot choice, the write, and a generator of random record states for
the simulator test (`vectors()`), whose expected answers come from this model, not from the C code.

A slot is 32 u32 words: word 0 header (magic 0x4350 << 16 | ver << 8 | seq), words 1-30 fields F0-F29, word 31 CRC-32
(zlib's, i.e. poly 0xEDB88320, init and xor-out 0xFFFFFFFF) of words 0-30 as 124 little-endian bytes.
Slot A is array indices 4936-4967, slot B 4968-4999 of tag 0x85D4.
"""
import random, struct, zlib

N = 30                      # fields
MAGIC, VER = 0x4350, 1
HDR = MAGIC << 16 | VER << 8


def crc(words: list[int]) -> int:
    return zlib.crc32(struct.pack("<31I", *words[:31]))


def slot(seq: int, fields: list[int], ver: int = VER, magic: int = MAGIC) -> list[int]:
    """A valid slot (or, with another ver / magic, a well-formed foreign one)."""
    w = [magic << 16 | ver << 8 | seq] + list(fields) + [0] * (N - len(fields))
    return w + [crc(w)]


def seq_of(w: list[int]):
    """The sequence number when the slot is valid (magic, ver and CRC), else None."""
    if w[0] >> 8 != MAGIC << 8 | VER or crc(w) != w[31]:
        return None
    return w[0] & 0xFF


def boot(a: list[int], b: list[int]):
    """(active slot 'A' | 'B' | None, seq): A unless only B is valid or B is newer (1-127 ahead of A)."""
    qa, qb = seq_of(a), seq_of(b)
    if qb is not None and (qa is None or 1 <= (qb - qa) & 0xFF <= 127):
        return "B", qb
    return ("A", qa) if qa is not None else (None, 0)


def get(a, b, fid):
    act, _ = boot(a, b)
    return 0 if fid >= N or act is None else (a if act == "A" else b)[1 + fid]


def set_(a, b, fid, v):
    """(rc, written slot 'A' | 'B' | None, its 32 words): rc 0 stored, 1 bad id, 2 unchanged."""
    if fid >= N:
        return 1, None, None
    if get(a, b, fid) == v:
        return 2, None, None
    act, seq = boot(a, b)
    old = {"A": a, "B": b}.get(act)
    fields = list(old[1:31]) if old else [0] * N
    fields[fid] = v
    return 0, "B" if act == "A" else "A", slot((seq + 1) & 0xFF, fields)


def vectors(n: int = 2000, seed: int = 92):
    """n random (a, b, id, v) cases with the model's answers: (a, b, id, v, rc, target, expected slot, expected gets)."""
    r = random.Random(seed)

    def fields():
        return [r.choice([0, r.getrandbits(32), 0xFFFFFFFF, r.getrandbits(8)]) for _ in range(N)]

    def spoil(w):
        w = list(w)
        kind = r.randrange(6)
        i = [0, r.randrange(1, 31), 31, r.randrange(32)][r.randrange(4)]
        if kind == 0:
            w[i] ^= 1 << r.randrange(32)
        elif kind == 1:
            w[0] = (w[0] & ~0xFF00) | (r.choice([0, 2, 255]) << 8)         # unknown version
        elif kind == 2:
            w[0] = (w[0] & 0xFFFF) | (r.choice([0, 0x4351, 0xFFFF]) << 16)  # wrong magic
        elif kind == 3:
            w[31] = r.getrandbits(32)
        elif kind == 4:
            w = [0xFFFFFFFF] * 32 if r.random() < .5 else [0] * 32
        else:
            w[i] = r.getrandbits(32)
        return w

    out = []
    while len(out) < n:
        s1 = r.choice([0, 1, 2, 126, 127, 128, 129, 254, 255])
        s2 = (s1 + r.choice([0, 0, 1, 1, 2, 127, 128, 255, 100, 200])) & 0xFF
        a, b = slot(s1, fields()), slot(s2, fields())
        if r.random() < .4:
            a = spoil(a)
        if r.random() < .4:
            b = spoil(b)
        if r.random() < .15:
            a = [0] * 32
        fid = r.choice([r.randrange(N)] * 9 + [30, 31, 255, 0, 29])
        cur = get(a, b, fid)
        v = r.choice([cur, cur, 0, r.getrandbits(32), 0xFFFFFFFF, cur ^ 1])
        rc, tgt, new = set_(a, b, fid, v)
        gets = [get(a, b, i) for i in range(N)]
        out.append((a, b, fid, v, rc, tgt, new or [0] * 32, gets))
    return out


def pack(vs) -> bytes:
    """The blob the simulator test reads: per vector 130 words = A[32] B[32] id v rc tgt(0 none 1 A 2 B) gets[30] slot[32]."""
    out = bytearray()
    for a, b, fid, v, rc, tgt, new, gets in vs:
        out += struct.pack("<130I", *a, *b, fid, v, rc, {None: 0, "A": 1, "B": 2}[tgt], *gets, *new)
    return bytes(out)
