/* Link script of the menu-row stubs (research_notes/E-P1 overlay toggles/src/rows.S) on the E-P2, E070 fw 1.3 (#136). */
ENTRY(rows_get)
PRM_GET   = 0x6F1C1124;
PRM_SET   = 0x6F1C1171;
INFO_GET  = 0x6F373A3A;
GET_BACK  = 0x6F373A3F;
SET_BACK  = 0x6F373A86;
LINK_LOOP = 0x6F3C48D9;
WGA_BACK  = 0x6F3C3CE1;
WSA_BACK  = 0x6F3C3C79;
WGB_BACK  = 0x6F3C3DB2;
WSB_BACK  = 0x6F3C3D4A;
FA_LOOP   = 0x6F3C3ADA;
FB_LOOP   = 0x6F3C3B58;
SECTIONS {
  .hget  0x6F373A3A : { *(.hget) }
  .hset  0x6F373A81 : { *(.hset) }
  .hlink 0x6F3C490A : { *(.hlink) }
  .hwga  0x6F3C3CDC : { *(.hwga) }
  .hwsa  0x6F3C3C74 : { *(.hwsa) }
  .hwgb  0x6F3C3DAD : { *(.hwgb) }
  .hwsb  0x6F3C3D45 : { *(.hwsb) }
  .hfa   0x6F3C3AF3 : { *(.hfa) }
  .hfb   0x6F3C3B71 : { *(.hfb) }
  .text  0x6F342800 : { *(.text) }
  .data  0xAF342B00 : { *(.data) }
  /DISCARD/ : { *(.comment) *(.note*) *(.bss) }
}
ASSERT(SIZEOF(.hget) == 5 && SIZEOF(.hset) == 5 && SIZEOF(.hlink) == 6, "a hook is not its whole instructions")
ASSERT(SIZEOF(.hwga) == 5 && SIZEOF(.hwsa) == 5 && SIZEOF(.hwgb) == 5 && SIZEOF(.hwsb) == 5, "a hook is not its whole instructions")
ASSERT(SIZEOF(.hfa) == 7 && SIZEOF(.hfb) == 7, "a hook is not its whole instructions")
ASSERT(SIZEOF(.text) <= 0x300 && SIZEOF(.data) <= 0x100, "over the 1 KB at 0x6F342800 (#127 0.5)")
