/* Feature configuration store (#92): one versioned, checksummed, two-slot record in the spare tail of the camera's
 * own settings array (tag 0x85D4, indices 4936-4999). See docs/specs/issue-92-config-persistence.md. */
#ifndef CFG_H
#define CFG_H

#ifdef CFG_HOST                                  /* host build for coverage (test/glue_host.c) */
#define CFG_SECTION
extern volatile unsigned char host_digit;
#define VERSION_DIGIT host_digit
#else
#define CFG_SECTION __attribute__((section(".data.cfg")))     /* the state window of cfg.ld */
#define VERSION_DIGIT (*(volatile unsigned char *)0xAF36DA73) /* FIRMWARE minor digit (imm of mov 0x35,d0 at 0x6F36DA72) */
#endif

#define CFG_N 30u                       /* fields F0-F29, u32 each, 0 = "default" for every field */

unsigned cfg_get(unsigned char id);              /* 0 when id >= CFG_N or no valid record */
unsigned char cfg_set(unsigned char id, unsigned v); /* 0 stored, 1 bad id, 2 unchanged (nothing written) */
void cfg_reset(void);                            /* both slot headers := 0: all fields back to default */

/* thunks (fw_cfg.S, or the host fake): the settings array tag 0x85D4 is fixed inside them, index in d0 */
unsigned fw_cfg_rd(unsigned idx);
void fw_cfg_wr(unsigned idx, unsigned val);

#endif
