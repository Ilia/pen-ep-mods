/* E-P2 1.3 addresses of vig_ep2.S (#131 section 8.2). REC2, REC5 come from the builder (--defsym), read from RECTAB. */
ENTRY(vh)
VPTR       = 0x6F1B3E80;
RECTAB     = 0x6F1B3E84;
VIGMAP     = 0x63604A60;
MAP_CLEAR  = 0x6F1EE567;
PREVIEW    = 0x6F59C9A5;
TO_PINHOLE = 0x6F59BF2E;   /* dispatcher: call 0x6F59CF33,[d2,d3,a2,a3],52 */
TO_REST    = 0x6F59BF15;   /* dispatcher: cmp 74,d1 ... cmp 88,d1 ; bra to the common exit */
CLS1       = 0x6F59C725;   /* class predicate: mov 1,d0 ... retf */
CLS2       = 0x6F59C729;
KEY_SAME   = 0x6F59CF5A;   /* Pin Hole: size and aspect test */
KEY_NEW    = 0x6F59CF76;   /* Pin Hole: clear the map header */
TAIL       = 0x6F59CFED;
TAIL_OFF   = 0x6F59D0B8;
SF_RET     = 0x6F59CBB3;
GR_RET     = 0x6F59D1D7;
GK_MAKE    = 0x6F59D0D5;
GK_SKIP    = 0x6F59D0E1;
U1_ON      = 0x6F3FBEBD;
U1_OFF     = 0x6F3FBF30;
U2_OFF     = 0x6F409A2C;
U3_OFF     = 0x6F3E787F;
SECTIONS {
  .ha  0x6F59BF0D : { *(.ha) }
  .hp  0x6F59CF50 : { *(.hp) }
  .hs  0x6F59CBAE : { *(.hs) }
  .hg  0x6F59D1D2 : { *(.hg) }
  .hk  0x6F59D0CD : { *(.hk) }
  .ht  0x6F1EE55E : { *(.ht) }
  .hu1 0x6F3FBE9D : { *(.hu1) }
  .hu2 0x6F4099F8 : { *(.hu2) }
  .hu3 0x6F3E784B : { *(.hu3) }
  .hc1 0x6F5E53D4 : { *(.hc1) }
  .hc2 0x6F5E53F8 : { *(.hc2) }
  .text 0x6F33C500 : { *(.text) }
  /DISCARD/ : { *(.comment) *(.note*) *(.bss) *(.data) }
}
ASSERT(SIZEOF(.ha) == 8 && SIZEOF(.hp) == 10 && SIZEOF(.hs) == 5 && SIZEOF(.hg) == 5 && SIZEOF(.hk) == 8, "a post-pass site is not its whole instructions")
ASSERT(SIZEOF(.ht) == 6 && SIZEOF(.hu1) == 32 && SIZEOF(.hu2) == 16 && SIZEOF(.hu3) == 16, "a site is not its whole instructions")
ASSERT(SIZEOF(.hc1) == 16 && SIZEOF(.hc2) == 16, "class table entries")
ASSERT(SIZEOF(.text) <= 0x200, "over 0x6F33C500-0x6F33C6FF")
