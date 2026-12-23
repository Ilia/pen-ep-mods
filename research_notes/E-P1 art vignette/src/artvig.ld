/* Link script of the #113 gate stubs (src/artvig.S). REC2, REC5, TS and TG are given by the builder (--defsym), read from the base image. */
ENTRY(ss)
PREVIEW = 0x6F56F682;   /* the stock preview / thumbnail maker, a0 = obj */
SF_RET  = 0x6F56F89F;   /* Soft Focus after its preview call: exthu d0 ; ret [d2,a2],80 */
GR_RET  = 0x6F56FB1A;   /* Grainy after its preview call: mov d0,d2 ; mov d2,d0 ; exthu d0 ; ret [d2,a2],80 */
SECTIONS {
  .hs   0x6F56F89A : { *(.hs) }
  .hg   0x6F56FB15 : { *(.hg) }
  .text 0x6F1B3F92 : { *(.text) }
  /DISCARD/ : { *(.comment) *(.note*) *(.bss) *(.data) }
}
ASSERT(SIZEOF(.hs) == 5 && SIZEOF(.hg) == 5, "a site is not the whole 5-byte call")
ASSERT(SIZEOF(.text) <= 0x3E, "over the pocket 0x6F1B3F92-0x6F1B3FCF")
