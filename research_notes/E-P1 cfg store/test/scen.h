/* Scenarios of the #92 store, shared by the simulator harness (glue_sim.c: the real thunks, hooks and fakes of fake.S)
 * and the host build used for coverage (glue_host.c). See ../README.md "Tests". */
#ifndef SCEN_H
#define SCEN_H

#define TAG 0x85D4u
#define A0 4936u                         /* slot A first index, slot B = A0 + 32 */

extern unsigned arr[5000];               /* the fake settings array */
extern unsigned fake_a0, fake_val;       /* the registers the fake stock functions were entered with */
extern unsigned nrd, nwr, nbad, limit, lo, hi;
extern unsigned char fail_line_set;
extern unsigned wlog_idx[160], wlog_val[160];

/* from the platform glue */
void reboot(void);                       /* module state as at power-on (the camera reloads the image at reset) */
unsigned T_get(unsigned id);
unsigned T_set(unsigned id, unsigned v);
void T_reset(void);
void fail(int line);
void say(const char *s);

/* the fakes' logic (called by fake.S on the simulator, by the host thunks on the host) */
unsigned fake_get(unsigned tag, unsigned idx);
void fake_set(unsigned tag, unsigned idx);

#define CHK(c) do { if (!(c)) fail(__LINE__); } while (0)

unsigned T_tick(void);                   /* the live-view tick of cfg_main.c / cfg0.c (hook_tick) */
unsigned char digit_get(void);           /* the FIRMWARE minor digit cell */
void digit_set(unsigned char c);

void scen_selftest(void);
void scen_probe(void);
void scen_core(const unsigned *vecs, unsigned nvec);
void scen_stub(void);

#endif
