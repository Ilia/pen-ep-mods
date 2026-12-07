/* Link script of the screen-aids body. FW_* are stock E-P1 1.4 functions (research_notes/E-P1 focus peaking/overlay.md). */
ENTRY(sa_body)
FW_GET   = 0x6F1C0401;
FW_SHOW  = 0x6F520F17;
FW_GATE  = 0x6F5220CB;
FW_DISP  = 0x6F5342AD;
MEMORY { code (rx) : ORIGIN = 0x6F1B5F00, LENGTH = 0xDF0 }
SECTIONS { .text : { *(.text) } > code  /DISCARD/ : { *(.comment) *(.note*) } }
