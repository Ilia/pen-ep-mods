/* Link script of the menu-row stubs (#50). REC_* are given by build_rows.py (--defsym). */
ENTRY(rows_get)
PRM_GET   = 0x6F1C0401;
PRM_SET   = 0x6F1C044E;
GET_BACK  = 0x6F34CA23;
SET_BACK  = 0x6F34CA6A;
LINK_LOOP = 0x6F39BBB5;
SECTIONS {
  .hget  0x6F34CA1E : { *(.hget) }
  .hset  0x6F34CA65 : { *(.hset) }
  .hlink 0x6F39BBE6 : { *(.hlink) }
  .text  0x6F335F00 : { *(.text) }
  .data  0xAF335FC0 : { *(.data) }
  /DISCARD/ : { *(.comment) *(.note*) *(.bss) }
}
ASSERT(SIZEOF(.hget) == 5 && SIZEOF(.hset) == 5 && SIZEOF(.hlink) == 6, "a hook is not its whole instructions")
ASSERT(SIZEOF(.text) <= 0xC0 && SIZEOF(.data) <= 0x40, "over the 256 B at the end of the shared run")
