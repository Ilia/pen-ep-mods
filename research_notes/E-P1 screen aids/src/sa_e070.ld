/* Link script of the screen-aids body on the E-P2 (E070 1.3, #129 #130): sa.S assembled with --defsym E070=1. FW_* are the E-P2
 * stock functions (docs/specs/issue-129-e-p2-focus-peaking.md section 2, all V); the body's place and budget: #136 2.8. */
ENTRY(sa_body)
FW_GET   = 0x6F1C1124;
FW_SHOW  = 0x6F54E2EF;
FW_GATE  = 0x6F54F803;
FW_DISP  = 0x6F55E9CA;
MEMORY { code (rx) : ORIGIN = 0x6F354600, LENGTH = 0x800 }
SECTIONS { .text : { *(.text) } > code  /DISCARD/ : { *(.comment) *(.note*) } }
