/* Scenarios of the #92 store (portable C, no libc). Expected answers are written out here from the spec, or come from
 * the model (../cfg_model.py) through the vector blob; none are read from src/cfg.c. */
#include "scen.h"

unsigned arr[5000];
unsigned fake_a0, fake_val;
unsigned nrd, nwr, nbad, limit = ~0u, lo = A0, hi = A0 + 63;
unsigned wlog_idx[160], wlog_val[160];

unsigned fake_get(unsigned tag, unsigned idx)
{
	if (tag != TAG || idx < lo || idx > hi || fake_a0)
		nbad++;
	nrd++;
	return idx < 5000 ? arr[idx] : 0;
}

void fake_set(unsigned tag, unsigned idx)
{
	if (tag != TAG || idx < lo || idx > hi || fake_a0)
		nbad++;
	if (nwr < 160) {
		wlog_idx[nwr] = idx;
		wlog_val[nwr] = fake_val;
	}
	if (nwr < limit && idx < 5000)
		arr[idx] = fake_val;
	nwr++;
}

static void clear(void)
{
	unsigned i;

	for (i = A0; i < A0 + 64; i++)
		arr[i] = 0;
	nrd = nwr = nbad = 0;
	limit = ~0u;
	reboot();
}

static void slot_put(unsigned base, const unsigned *w)
{
	unsigned i;

	for (i = 0; i < 32; i++)
		arr[base + i] = w[i];
}

/* hand-computed records (zlib.crc32 of the 31 little-endian words; cfg_model.py reproduces these in test_cfg.py) */
static const unsigned REC1_CRC = 0x841FB118u;   /* seq 1, F5 = 0x1234 */
static const unsigned REC2_CRC = 0x0ED0C437u;   /* seq 2, F5 = 0x1234, F6 = 0xABCD */

static void all_defaults(void)
{
	unsigned i;

	for (i = 0; i < 30; i++)
		CHK(T_get(i) == 0);
	CHK(T_get(30) == 0 && T_get(31) == 0 && T_get(255) == 0);
}

/* the 30 fields of the active record, read through the API */
static void snap(unsigned *f)
{
	unsigned i;

	for (i = 0; i < 30; i++)
		f[i] = T_get(i);
}

static void same(const unsigned *f)
{
	unsigned i;

	for (i = 0; i < 30; i++)
		CHK(T_get(i) == f[i]);
}

/* ---- directed scenarios ---- */

static void first_boot(void)
{
	clear();
	all_defaults();
	CHK(nwr == 0);                                          /* boot and reads write nothing */
	CHK(T_set(5, 0) == 2 && nwr == 0);                      /* the default value again: no write */
	CHK(T_set(30, 1) == 1 && T_set(255, 1) == 1 && T_set(31, 0) == 1 && nwr == 0);  /* bad id: no write */
	CHK(T_set(5, 0x1234) == 0);
	CHK(nwr == 32);
	CHK(wlog_idx[0] == A0 + 1 && wlog_idx[29] == A0 + 30 && wlog_idx[30] == A0 + 31 && wlog_idx[31] == A0);  /* body, CRC, header */
	CHK(wlog_val[5] == 0x1234 && wlog_val[4] == 0 && wlog_val[30] == REC1_CRC && wlog_val[31] == 0x43500101u);
	CHK(arr[A0 + 6] == 0x1234 && arr[A0 + 32] == 0);        /* slot A written, slot B untouched */
	CHK(T_get(5) == 0x1234 && T_get(6) == 0);
	CHK(T_set(5, 0x1234) == 2 && nwr == 32);               /* unchanged: nothing more written */
	nwr = 0;
	CHK(T_set(6, 0xABCD) == 0 && nwr == 32);
	CHK(wlog_idx[0] == A0 + 33 && wlog_idx[30] == A0 + 63 && wlog_idx[31] == A0 + 32);   /* now slot B */
	CHK(wlog_val[5] == 0x1234 && wlog_val[6] == 0xABCD && wlog_val[30] == REC2_CRC && wlog_val[31] == 0x43500102u);
	CHK(T_get(5) == 0x1234 && T_get(6) == 0xABCD);
	CHK(arr[A0] == 0x43500101u);                            /* slot A is still the old, valid record */
	nwr = 0;
	CHK(T_set(7, 1) == 0);
	CHK(wlog_idx[31] == A0 && wlog_val[31] == 0x43500103u && wlog_val[5] == 0x1234 && wlog_val[6] == 0xABCD && wlog_val[7] == 1);
	CHK(nbad == 0);
	reboot();
	CHK(T_get(5) == 0x1234 && T_get(6) == 0xABCD && T_get(7) == 1 && T_get(8) == 0);
}

static void lazy_init(void)
{
	clear();
	CHK(nrd == 0);
	CHK(T_get(3) == 0);
	CHK(nrd == 2);                                          /* both headers read, both invalid (0), nothing more */
	CHK(T_get(3) == 0 && nrd == 2);                         /* init runs once; defaults need no read */
	CHK(T_get(30) == 0 && nrd == 2);                        /* a bad id does not even initialise */
	clear();
	CHK(T_get(99) == 0 && nrd == 0);
	slot_put(A0, (const unsigned[32]){0x43500105u});        /* valid magic and version, CRC wrong */
	reboot();
	CHK(T_get(0) == 0);
	CHK(nrd == 2 + 30 + 1);                                 /* A: header + 30 words + CRC; B: header only */
	nrd = 0;
	CHK(T_get(0) == 0 && nrd == 0);                         /* nothing valid: still no read */
}

/* active slot by sequence numbers, with real CRCs from the helper below */
static unsigned crc32w(const unsigned *w, unsigned n)
{
	unsigned c = ~0u, i, j;

	for (i = 0; i < n; i++) {
		c ^= w[i];
		for (j = 0; j < 32; j++)
			c = (c >> 1) ^ (0xEDB88320u & -(c & 1));
	}
	return ~c;
}

/* a slot with the given header word and F0 = tag, fields 1-29 = 0, valid CRC (own bitwise CRC here: the vector run
 * and the record constants above check the C code against zlib) */
static void mk(unsigned *w, unsigned hdr, unsigned f0)
{
	unsigned i;

	for (i = 0; i < 32; i++)
		w[i] = 0;
	w[0] = hdr;
	w[1] = f0;
	w[31] = crc32w(w, 31);
}

static void order(void)
{
	static const unsigned char sa[] = {254, 255, 0, 1, 7, 255, 0, 128, 0, 100};
	static const unsigned char sb[] = {255, 0, 1, 2, 7, 127, 127, 0, 128, 228};
	/* B is active iff valid and 1-127 ahead of A: 254/255 B, 255/0 B, 0/1 B, 1/2 B, 7/7 A (equal), 255/127 A (B is
	 * 128 behind... (127-255)&255 = 128 -> not newer), 0/127 B, 128/0 A (0 is 128 ahead: not newer), 0/128 A, 100/228 A */
	static const unsigned char wantB[] = {1, 1, 1, 1, 0, 0, 1, 0, 0, 0};
	unsigned i, w[32];

	for (i = 0; i < 10; i++) {
		clear();
		mk(w, 0x43500100u | sa[i], 0xAAAA0000u | i);
		slot_put(A0, w);
		mk(w, 0x43500100u | sb[i], 0xBBBB0000u | i);
		slot_put(A0 + 32, w);
		reboot();
		CHK(T_get(0) == ((wantB[i] ? 0xBBBB0000u : 0xAAAA0000u) | i));
		CHK(nwr == 0);
	}
	/* a write after 255 wraps to seq 0 and that slot is then the newer one */
	clear();
	mk(w, 0x435001FEu, 0xAAAA0001u); slot_put(A0, w);
	mk(w, 0x435001FFu, 0xBBBB0001u); slot_put(A0 + 32, w);
	reboot();
	CHK(T_get(0) == 0xBBBB0001u);
	nwr = 0;
	CHK(T_set(0, 0xCCCC0001u) == 0);
	CHK(wlog_idx[31] == A0 && wlog_val[31] == 0x43500100u);          /* A, seq 255 + 1 = 0 */
	reboot();
	CHK(T_get(0) == 0xCCCC0001u);                                    /* A (seq 0) beats B (seq 255) */
	nwr = 0;
	CHK(T_set(0, 0xDDDD0001u) == 0 && wlog_idx[31] == A0 + 32 && wlog_val[31] == 0x43500101u);
	reboot();
	CHK(T_get(0) == 0xDDDD0001u);
	CHK(nbad == 0);
}

static void foreign(void)
{
	unsigned w[32], i;
	static const unsigned hdrs[] = {0x43500200u, 0x43500000u, 0x43510100u, 0x42500100u, 0x03500100u, 0x43500100u ^ 0x100u};

	for (i = 0; i < 6; i++) {                      /* unknown version, magic off by a bit: invalid although the CRC fits */
		clear();
		mk(w, hdrs[i] | 3, 0x55);
		slot_put(A0, w);
		reboot();
		CHK(T_get(0) == 0);
		CHK(nwr == 0);
		CHK(T_set(1, 9) == 0 && wlog_idx[31] == A0 && wlog_val[31] == 0x43500101u);   /* the next set overwrites */
		CHK(T_get(0) == 0 && T_get(1) == 9);
	}
	clear();                                       /* an unknown record in B, nothing in A: first set goes to A */
	mk(w, 0x43500203u, 0x55);
	slot_put(A0 + 32, w);
	reboot();
	CHK(T_set(0, 7) == 0 && wlog_idx[31] == A0);
	reboot();
	CHK(T_get(0) == 7);
}

/* one flipped bit anywhere in a slot makes it invalid: the other slot (or the defaults) answers */
static void flips(void)
{
	unsigned wa[32], wb[32], i, bit, k, f[30];

	clear();
	mk(wa, 0x43500105u, 0);
	mk(wb, 0x43500104u, 0);
	for (i = 1; i <= 30; i++)
		wa[i] = 0x1000u + i, wb[i] = 0x2000u + i;     /* field j = word j + 1 */
	wa[31] = crc32w(wa, 31);
	wb[31] = crc32w(wb, 31);
	slot_put(A0, wa);
	slot_put(A0 + 32, wb);
	reboot();
	snap(f);
	CHK(f[0] == 0x1001u && f[1] == 0x1002u && f[29] == 0x101Eu);
	for (k = 0; k < 2; k++)                        /* k 0: flip a bit of A -> B; k 1: also flip B -> defaults */
		for (i = 0; i < 32; i++)
			for (bit = 0; bit < 32; bit++) {
				unsigned j, ok = 1;

				slot_put(A0, wa);
				slot_put(A0 + 32, wb);
				arr[A0 + i] ^= 1u << bit;
				if (k)
					arr[A0 + 32 + (i * 7 + bit) % 32] ^= 1u << ((bit * 5 + i) % 32);
				reboot();
				nwr = 0;
				CHK(T_get(1) == (k ? 0u : 0x2002u));
				for (j = 0; j < 30 && ok; j++)
					ok &= T_get(j) == (k ? 0u : 0x2001u + j);
				CHK(ok);
				CHK(nwr == 0);                 /* booting with a bad slot never writes */
			}
	CHK(nbad == 0);
}

/* the power cut: only the first `limit` stores of a write reach the array; the next boot must give the old or the new record */
static void cuts(void)
{
	unsigned w[32], k, c, i, f[30], g[30], ok;

	for (c = 0; c < 3; c++)                       /* 0: nothing stored, 1: A valid, 2: B valid at seq 255 (wrap) */
		for (k = 0; k <= 32; k++) {
			clear();
			if (c == 1) { mk(w, 0x43500100u | 7, 0x1111); w[2] = 0x2222; w[31] = crc32w(w, 31); slot_put(A0, w); }
			if (c == 2) { mk(w, 0x43500100u | 255, 0x1111); w[2] = 0x2222; w[31] = crc32w(w, 31); slot_put(A0 + 32, w);
				      mk(w, 0x43500100u | 254, 0x3333); slot_put(A0, w); }
			reboot();
			snap(f);
			limit = k;
			CHK(T_set(3, 0xFEEDu) == 0);
			CHK(nwr == 32);
			reboot();
			snap(g);
			ok = 1;
			for (i = 0; i < 30; i++)
				ok &= g[i] == (k == 32 ? (i == 3 ? 0xFEEDu : f[i]) : f[i]);
			CHK(ok);                               /* all old below 32 stores, all new at 32: never a mix */
			if (c)
				CHK(T_get(0) == 0x1111u && T_get(1) == 0x2222u);
		}
	/* cut during the first write after a boot with garbage in both slots */
	for (k = 0; k <= 32; k++) {
		clear();
		arr[A0 + 3] = 0xDEAD;
		arr[A0 + 40] = 0xBEEF;
		reboot();
		limit = k;
		CHK(T_set(0, 5) == 0);
		reboot();
		CHK(T_get(0) == (k == 32 ? 5u : 0u));
		CHK(T_get(1) == 0);
	}
}

static void reset(void)
{
	unsigned i;

	clear();
	CHK(T_set(2, 22) == 0 && T_set(3, 33) == 0);
	nwr = 0;
	T_reset();
	CHK(nwr == 2 && wlog_idx[0] == A0 && wlog_idx[1] == A0 + 32 && wlog_val[0] == 0 && wlog_val[1] == 0);
	all_defaults();
	reboot();
	all_defaults();
	CHK(nbad == 0);
	nwr = 0;
	T_reset();                                    /* nothing stored: nothing written */
	CHK(nwr == 0);
	CHK(T_set(4, 44) == 0 && wlog_idx[31] == A0 && wlog_val[31] == 0x43500101u);   /* seq restarts at 1, in A */
	reboot();
	CHK(T_get(4) == 44 && T_get(2) == 0);
	/* the sequence restarts after a reset without a power cycle in between */
	clear();
	CHK(T_set(1, 1) == 0 && T_set(1, 2) == 0 && T_set(1, 3) == 0);        /* seq 3, in A */
	T_reset();
	nwr = 0;
	CHK(T_set(1, 9) == 0 && wlog_idx[31] == A0 && wlog_val[31] == 0x43500101u);
	/* one header already zero, one not: exactly one store */
	clear();
	arr[A0 + 32] = 0x77;
	nwr = 0;
	T_reset();
	CHK(nwr == 1 && wlog_idx[0] == A0 + 32 && arr[A0 + 32] == 0);
	/* reset before any other call (lazy init never ran) */
	clear();
	CHK(T_set(1, 1) == 0);
	reboot();
	T_reset();
	reboot();
	all_defaults();
	/* a cut after the first of the two header stores (A, then B): B newer, so its record survives; A newer, so the older B
	 * comes back (the 10 us window of a battery pull inside ALL RESET; a second ALL RESET clears it) */
	for (i = 0; i < 3; i++) {
		clear();
		CHK(T_set(0, 1) == 0 && T_set(0, 2) == 0);           /* A seq 1 (1), B seq 2 (2) */
		limit = i;
		nwr = 0;
		T_reset();
		reboot();
		CHK(T_get(0) == (i == 2 ? 0u : 2u));
		clear();
		CHK(T_set(0, 1) == 0 && T_set(0, 2) == 0 && T_set(0, 3) == 0);   /* A seq 3 (3), B seq 2 (2) */
		limit = i;
		nwr = 0;
		T_reset();
		reboot();
		CHK(T_get(0) == (i == 2 ? 0u : i == 1 ? 2u : 3u));
	}
	CHK(nbad == 0);
}

static void pcycles(void)
{
	unsigned i, j;

	clear();
	for (i = 1; i <= 300; i++) {                  /* 300 changes with a power cycle after each: seq passes 255 */
		CHK(T_set(28, i) == 0);
		reboot();
		CHK(T_get(28) == i && T_get(29) == 0);
		for (j = 0; j < 28; j++)
			CHK(T_get(j) == 0);
	}
	CHK(nbad == 0);
}

/* ---- vectors from the model ---- */
static void vectors(const unsigned *v, unsigned n)
{
	unsigned i, j, t, rc;
	const unsigned *p;
	unsigned *slot;

	for (i = 0; i < n; i++) {
		p = v + 130 * i;
		clear();
		slot_put(A0, p);
		slot_put(A0 + 32, p + 32);
		reboot();
		for (j = 0; j < 30; j++)
			CHK(T_get(j) == p[68 + j]);
		CHK(T_get(30) == 0 && T_get(255) == 0);
		CHK(nwr == 0);
		rc = T_set(p[64], p[65]);
		CHK(rc == p[66]);
		t = p[67];
		if (rc == 0) {
			CHK(nwr == 32 && t);
			slot = &arr[A0 + (t == 2 ? 32 : 0)];
			for (j = 0; j < 32; j++)
				CHK(slot[j] == p[98 + j]);
			for (j = 0; j < 32; j++)
				CHK(arr[A0 + (t == 2 ? 0 : 32) + j] == p[(t == 2 ? 0 : 32) + j]);   /* the other slot untouched */
			CHK(wlog_idx[30] == A0 + (t == 2 ? 32 : 0) + 31 && wlog_idx[31] == A0 + (t == 2 ? 32 : 0));
			CHK(T_get(p[64]) == p[65]);
			reboot();
			CHK(T_get(p[64]) == p[65]);
		} else
			CHK(nwr == 0 && t == 0);
		for (j = 0; j < 30; j++)
			CHK(T_get(j) == (rc == 0 && j == p[64] ? p[65] : p[68 + j]));
	}
	CHK(nbad == 0);
}

void scen_core(const unsigned *vecs, unsigned nvec)
{
	unsigned w[32];

	/* the power-on image, before any reboot(): the state must say "not initialised", so a record already in the array is found */
	mk(w, 0x43500104u, 0x5150);
	slot_put(A0, w);
	CHK(T_get(0) == 0x5150u);
	first_boot();
	lazy_init();
	order();
	foreign();
	flips();
	cuts();
	reset();
	pcycles();
	if (vecs)
		vectors(vecs, nvec);
}

/* ---- cfg_main.c: the self-test vehicle ---- */
void scen_selftest(void)
{
	unsigned i;

	for (i = 0; i < 32; i++)
		arr[4936 + i] = arr[4968 + i] = 0;
	nrd = nwr = nbad = 0;
	digit_set('x');
	CHK(T_tick() == 0 && digit_get() == '2');            /* the first tick on the power-on image: `done` starts at 0, nothing stored yet */
	for (i = 0; i < 32; i++)
		arr[4936 + i] = arr[4968 + i] = 0;
	nrd = nwr = nbad = 0;
	reboot();
	digit_set('x');
	CHK(T_tick() == 0);                                  /* the hook always returns 0: peaking runs as in v25 */
	CHK(digit_get() == '2');                                     /* marker written and read back */
	CHK(T_get(29) == 0x600DCAFEu && T_get(28) == 1);
	CHK(nwr == 64);                                        /* two sets: marker, then boot count */
	nwr = 0;
	digit_set('x');
	CHK(T_tick() == 0 && digit_get() == 'x' && nwr == 0);      /* once per boot */
	reboot();
	CHK(T_tick() == 0 && digit_get() == '7');                  /* the marker survived: kept */
	CHK(T_get(28) == 2);
	reboot();
	T_tick();
	CHK(digit_get() == '7' && T_get(28) == 3);
	/* the store does not take our writes: marker written but not read back -> '3' */
	reboot();
	for (i = 0; i < 32; i++)
		arr[4936 + i] = arr[4968 + i] = 0;
	limit = 0;
	T_tick();
	CHK(digit_get() == '3');
	limit = ~0u;
	CHK(nbad == 0);
	/* power cycle 25 times: each boot changes F28 and writes the other slot */
	for (i = 0; i < 32; i++)
		arr[4936 + i] = arr[4968 + i] = 0;
	for (i = 1; i <= 25; i++) {
		reboot();
		T_tick();
		CHK(T_get(28) == i);
		CHK(digit_get() == (i == 1 ? '2' : '7'));
	}
	CHK(nbad == 0);
}

/* ---- cfg0.c: the C0 probe ---- */
void scen_probe(void)
{
	unsigned i;
	static const char want[] = {'1', '2', '5', '1', '2', '5'};

	lo = 4310;
	for (i = 0; i < 5000; i++)
		arr[i] = 0;
	nrd = nwr = nbad = 0;
	digit_set('x');
	CHK(T_tick() == 0 && digit_get() == '1');            /* the first tick on the power-on image: `done` starts at 0 */
	for (i = 0; i < 5000; i++)
		arr[i] = 0;
	nrd = nwr = nbad = 0;
	for (i = 0; i < 6; i++) {                              /* boots 1, 2, 3, 4, ...: digits 1 2 5 1 2 5 */
		reboot();
		digit_set('x');
		nwr = nrd = 0;
		CHK(T_tick() == 0);
		CHK(digit_get() == want[i]);
		CHK(nrd == 690);                                   /* 688 spare cells, then the two probe cells */
		CHK(nwr == (want[i] == '1' ? 2u : want[i] == '2' ? 1u : 2u));
		nwr = 0;
		digit_set('x');
		CHK(T_tick() == 0 && digit_get() == 'x' && nwr == 0);  /* once per boot */
		CHK(arr[4936] == (want[i] == '1' ? 0xC0DE0001u : want[i] == '2' ? 0xC0DE0003u : 0u));
		CHK(arr[4999] == (want[i] == '5' ? 0u : 0xC0DE0002u));
	}
	/* a non-zero entry anywhere else in 4310-4999: digit 4 and no write, whatever the probe cells hold */
	for (i = 4310; i < 5000; i += 17) {
		unsigned j, save;

		if (i == 4936 || i == 4999)
			continue;
		for (j = 0; j < 5000; j++)
			arr[j] = 0;
		arr[i] = 1;
		reboot();
		nwr = 0;
		T_tick();
		CHK(digit_get() == '4' && nwr == 0 && arr[4936] == 0 && arr[4999] == 0);
		save = arr[i];
		(void)save;
	}
	{
		static const unsigned edge[] = {4310, 4311, 4935, 4937, 4998};

		for (i = 0; i < 5; i++) {
			unsigned j;

			for (j = 0; j < 5000; j++)
				arr[j] = 0;
			arr[edge[i]] = 0x80000000u;
			reboot();
			nwr = 0;
			T_tick();
			CHK(digit_get() == '4' && nwr == 0);
		}
	}
	for (i = 0; i < 5000; i++)
		arr[i] = 0;
	arr[4309] = 1;                                         /* outside the probed range: ignored */
	reboot();
	T_tick();
	CHK(digit_get() == '1');
	/* the two cells in a state the sequence cannot produce: digit 3, nothing written */
	{
		static const unsigned cells[][2] = {{1, 0}, {0, 1}, {0xC0DE0001u, 0}, {0xC0DE0002u, 0xC0DE0002u}, {0xC0DE0003u, 0},
						    {0xC0DE0003u, 0xC0DE0001u}, {0xC0DE0001u, 0xC0DE0003u}, {0xC0DE0000u, 0xC0DE0002u}, {0, 0xC0DE0002u},
						    {0xC0DE0003u, 0xC0DE0003u}};

		for (i = 0; i < 10; i++) {
			unsigned j;

			for (j = 0; j < 5000; j++)
				arr[j] = 0;
			arr[4936] = cells[i][0];
			arr[4999] = cells[i][1];
			reboot();
			nwr = 0;
			T_tick();
			CHK(digit_get() == '3' && nwr == 0);
		}
	}
	CHK(nbad == 0);
}
