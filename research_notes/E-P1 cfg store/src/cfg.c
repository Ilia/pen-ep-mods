/* #92 feature configuration store. Freestanding C, linked into the claimed run 0x6F336400-0x6F3365FF.
 *
 * Record: two slots of 32 u32 words in tag 0x85D4 (indices 4936-4967 = A, 4968-4999 = B), the part of the array that
 * no stock code reads or writes. Word 0 = header (magic "PC", version, sequence), words 1-30 = fields F0-F29,
 * word 31 = CRC-32 of words 0-30. A write never touches the active slot: it fills the other slot, checksum and header
 * last, so a power cut at any store leaves the old record valid and the new one invalid.
 * State (4 B, .data, written through the uncached alias): base (0 none, else the active slot's first index), seq, inited. */
#include "cfg.h"

#define SLOT_A 4936u
#define SLOT_B 4968u
#define MAGIC_VER 0x435001u             /* magic 0x4350 "PC", version 1: header bits 31..8 */

#define NOT_INITED 0xFFFFu
#define OTHER(b) (((b) ? (b) : SLOT_B) ^ 0x20u)     /* the other slot (A = 0x1348, B = 0x1368); none -> A */

static struct { unsigned short base; unsigned char seq, spare; } s CFG_SECTION = {NOT_INITED, 0, 0};

static __attribute__((noinline)) unsigned crc_step(unsigned crc, unsigned w)   /* CRC-32 (0xEDB88320, reflected) over one little-endian word */
{
	unsigned i;

	crc ^= w;
	for (i = 0; i < 32; i++)
		crc = (crc >> 1) ^ (0xEDB88320u & -(crc & 1));
	return crc;
}

/* CRC-32 of header word h and words 1-30 of the slot at base (the stored checksum is word 31) */
static unsigned crc_slot(unsigned base, unsigned h)
{
	unsigned crc = crc_step(~0u, h), i;

	for (i = 1; i < 31; i++)
		crc = crc_step(crc, fw_cfg_rd(base + i));
	return ~crc;
}

/* sequence number (0-255) of a valid slot, -1 for an invalid one */
static int slot_seq(unsigned base)
{
	unsigned h = fw_cfg_rd(base);

	return h >> 8 == MAGIC_VER && crc_slot(base, h) == fw_cfg_rd(base + 31) ? (int)(h & 0xFF) : -1;
}

/* A is read first; B wins only when it is valid and newer (1-127 ahead) */
static void cfg_init(void)
{
	unsigned a, base = 0, seq = 0;
	int q;

	for (a = SLOT_A; a <= SLOT_B; a += 32) {
		q = slot_seq(a);
		if (q >= 0 && (!base || ((q - seq - 1) & 0xFF) < 127)) {
			base = a;
			seq = q;
		}
	}
	s.base = base;
	s.seq = seq;
}

unsigned cfg_get(unsigned char id)
{
	if (id >= CFG_N)
		return 0;
	if (s.base == NOT_INITED)
		cfg_init();
	return s.base ? fw_cfg_rd(s.base + 1 + id) : 0;
}

unsigned char cfg_set(unsigned char id, unsigned v)
{
	unsigned old, tgt, hdr, i;

	if (id >= CFG_N)
		return 1;
	if (cfg_get(id) == v)
		return 2;
	old = s.base;
	tgt = OTHER(old);
	hdr = (MAGIC_VER << 8) | ((s.seq + 1u) & 0xFF);
	for (i = 0; i < CFG_N; i++)
		fw_cfg_wr(tgt + 1 + i, i == id ? v : old ? fw_cfg_rd(old + 1 + i) : 0);
	fw_cfg_wr(tgt + 31, crc_slot(tgt, hdr));          /* the checksum, then the header: the slot turns valid at the last store */
	fw_cfg_wr(tgt, hdr);
	s.base = tgt;
	s.seq = hdr & 0xFF;
	return 0;
}

void cfg_reset(void)
{
	unsigned a;

	for (a = SLOT_A; a <= SLOT_B; a += 32)
		if (fw_cfg_rd(a))
			fw_cfg_wr(a, 0);
	s.base = 0;
	s.seq = 0;
}
