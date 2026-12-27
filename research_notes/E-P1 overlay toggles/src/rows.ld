/* Link script of the menu-row stubs, value records and working tables (#50). */
ENTRY(rows_get)
PRM_GET   = 0x6F1C0401;
PRM_SET   = 0x6F1C044E;
INFO_GET  = 0x6F34CA1E;
GET_BACK  = 0x6F34CA23;
SET_BACK  = 0x6F34CA6A;
LINK_LOOP = 0x6F39BBB5;
WGA_BACK  = 0x6F39AFBD;
WSA_BACK  = 0x6F39AF55;
WGB_BACK  = 0x6F39B08E;
WSB_BACK  = 0x6F39B026;
FA_LOOP   = 0x6F39ADB6;
FB_LOOP   = 0x6F39AE34;
SECTIONS {
  .hget  0x6F34CA1E : { *(.hget) }
  .hset  0x6F34CA65 : { *(.hset) }
  .hlink 0x6F39BBE6 : { *(.hlink) }
  .hwga  0x6F39AFB8 : { *(.hwga) }
  .hwsa  0x6F39AF50 : { *(.hwsa) }
  .hwgb  0x6F39B089 : { *(.hwgb) }
  .hwsb  0x6F39B021 : { *(.hwsb) }
  .hfa   0x6F39ADCF : { *(.hfa) }
  .hfb   0x6F39AE4D : { *(.hfb) }
  .text  0x6F335C00 : { *(.text) }
  .data  0xAF335F00 : { *(.data) }
  /DISCARD/ : { *(.comment) *(.note*) *(.bss) }
}
ASSERT(SIZEOF(.hget) == 5 && SIZEOF(.hset) == 5 && SIZEOF(.hlink) == 6, "a hook is not its whole instructions")
ASSERT(SIZEOF(.hwga) == 5 && SIZEOF(.hwsa) == 5 && SIZEOF(.hwgb) == 5 && SIZEOF(.hwsb) == 5, "a hook is not its whole instructions")
ASSERT(SIZEOF(.hfa) == 7 && SIZEOF(.hfb) == 7, "a hook is not its whole instructions")
ASSERT(SIZEOF(.text) <= 0x300 && SIZEOF(.data) <= 0x100, "over the 1 KB at the end of the shared run")
