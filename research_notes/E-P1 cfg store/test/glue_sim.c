/* Simulator harness (mn10300-elf-run): the real cfg.c, fw_cfg.S thunks, hooks and entry.S, with the fakes of fake.S for the
 * stock functions. Exit code 0 = pass; on a failure prints "FAIL line N" (the first failing CHK in scen.c / here). */
#include "scen.h"

#ifndef REPORT
#define REPORT 0
#endif
#define LOG ((volatile unsigned int *)0x60300000)
#define RB(a) (*(volatile unsigned char *)(a))
#define RW(a) (*(volatile unsigned int *)(a))
#define DIGIT RB(0xAF36DA73)
#define STATE_S 0xAF3366F8u          /* cfg.c's state (base u16, seq, spare); checked against the ELF by test_cfg.py */

extern unsigned run_get(unsigned) __asm__("_run_get");
extern unsigned run_set(unsigned, unsigned) __asm__("_run_set");
extern void run_reset(void) __asm__("_run_reset");
extern unsigned run_tick(void) __asm__("_run_tick");
extern unsigned run_start(void) __asm__("_run_start");
extern unsigned run_lv(void) __asm__("_run_lv");
extern unsigned run_stub(void) __asm__("_run_stub");

/* the compiler may emit these for struct initialisers */
__attribute__((optimize("no-tree-loop-distribute-patterns"))) void *memset(void *d, int c, unsigned n)
{
	unsigned char *p = d;

	while (n--)
		*p++ = c;
	return d;
}

__attribute__((optimize("no-tree-loop-distribute-patterns"))) void *memcpy(void *d, const void *s, unsigned n)
{
	unsigned char *p = d;
	const unsigned char *q = s;

	while (n--)
		*p++ = *q++;
	return d;
}

static int fail_at;
void fail(int line) { if (!fail_at) fail_at = line; }

void say(const char *s) { (void)s; }

static void regs_ok(void)
{
	CHK(LOG[0x100 / 4] == 0x11111111 && LOG[0x104 / 4] == 0x22222222 && LOG[0x108 / 4] == 0x33333333 &&
	    LOG[0x10C / 4] == 0x44444444);
	CHK(LOG[0xF0 / 4] == LOG[0xF4 / 4]);                       /* sp balanced */
}

unsigned T_get(unsigned id) { unsigned r = run_get(id); regs_ok(); return r; }
unsigned T_set(unsigned id, unsigned v) { unsigned r = run_set(id, v); regs_ok(); return r; }
void T_reset(void) { run_reset(); regs_ok(); }

#define DONE 0xAF3366FCu            /* the self-test / probe `done` byte: its own state word, after the cfg unit's */

void reboot(void)
{
	RW(STATE_S) = 0x0000FFFFu;       /* base = NOT_INITED, seq 0 */
	RB(DONE) = 0;
}

unsigned T_tick(void) { unsigned r = run_tick(); regs_ok(); return r; }
unsigned char digit_get(void) { return DIGIT; }
void digit_set(unsigned char c) { DIGIT = c; }

#if VARIANT == 1
extern const unsigned vecs[] __asm__("_vecs");
extern const unsigned nvecs[] __asm__("_nvecs");
#endif

#if VARIANT == 2            /* entry.S: start-up stub and live-view hook with the tick of cfg_main.c */
static void entry_scen(void)
{
	unsigned i;

	for (i = 0; i < 64; i++)
		arr[4936 + i] = 0;
	reboot();
	RW(0x60300000 + 0x84) = 0;
	DIGIT = 'x';
	run_start();
	CHK(DIGIT == '0');                                     /* "no tick yet" */
	CHK(RW(0x60300000 + 0x84) == 1);                       /* the replaced call was re-issued */
	CHK(LOG[0xF0 / 4] == LOG[0xF4 / 4]);
	RW(0x60300000 + 0x74) = 0;
	RW(0x60300000 + 0x78) = 0;
	run_lv();
	CHK(LOG[0x74 / 4] == 1 && LOG[0x78 / 4] == 1);         /* SD loader, tick, peaking: both v25 bodies each run once */
	CHK(DIGIT == '2');                                     /* the tick ran the self-test */
	CHK(LOG[0x80 / 4] == 0x0AD7D861u);                     /* the replayed `mov 0x0AD7D861,d0` before the jump back */
	CHK(LOG[0x100 / 4] == 0x11111111 && LOG[0x104 / 4] == 0x22222222 && LOG[0x108 / 4] == 0x33333333 && LOG[0x10C / 4] == 0x44444444);
	DIGIT = 'x';
	run_lv();
	CHK(DIGIT == 'x' && LOG[0x74 / 4] == 2 && LOG[0x78 / 4] == 2);
	CHK(nbad == 0);
}
#endif

#if VARIANT == 4            /* cfg_reset_hook */
static void stub_scen(void)
{
	unsigned i, r;

	for (i = 0; i < 64; i++)
		arr[4936 + i] = 0;
	CHK(T_set(3, 33) == 0 && T_set(4, 44) == 0);
	nwr = 0;
	RW(0x60300000 + 0x70) = 0;
	r = run_stub();
	CHK(LOG[0xF0 / 4] == LOG[0xF4 / 4]);
	CHK(LOG[0x100 / 4] == 0x11111111 && LOG[0x104 / 4] == 0x22222222 && LOG[0x108 / 4] == 0x33333333 && LOG[0x10C / 4] == 0x44444444);
	CHK(r == 0x7777);                                      /* the stock function ran and its result came back */
	CHK(RW(0x60300000 + 0x70) == 1);                       /* exactly once */
	CHK(LOG[0x60 / 4] == 0xA0A0A0A0u && LOG[0x64 / 4] == 0xB1B1B1B1u && LOG[0x68 / 4] == 0xC2C2C2C2u && LOG[0x6C / 4] == 0xD3D3D3D3u);
	CHK(arr[4936] == 0 && arr[4968] == 0);                 /* cfg_reset ran: both headers zero */
	CHK(nwr == 2);
	CHK(T_get(3) == 0 && T_get(4) == 0);
	reboot();
	CHK(T_get(3) == 0);
	nwr = 0;
	r = run_stub();                                        /* nothing stored: no write */
	CHK(nwr == 0 && r == 0x7777);
	CHK(nbad == 0);
}
#endif

int main(void)
{
#if VARIANT == 1
	scen_core(vecs, nvecs[0]);
#elif VARIANT == 2
	scen_selftest();
	entry_scen();
#elif VARIANT == 3
	scen_probe();
#elif VARIANT == 4
	stub_scen();
#endif
	if (fail_at)
		return 100 + ((fail_at >> (7 * REPORT)) & 0x7F);      /* the first failing line, 7 bits per run (run.sh runs it twice) */
	return 0;
}
