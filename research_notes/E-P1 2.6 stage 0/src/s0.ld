/* E-P1 2.6 stage 0 link script. Code and read-only data in the free block-0 run 0x6F334200-0x6F339E00, mutable
 * state in 0xAF339E00-0xAF33A000 (the same RAM through the uncached alias), the two hook stubs where the base build
 * keeps them. The camera copies this image once at reset and nothing zeroes it, so .bss must stay empty. */
ENTRY(s0_startup)

/* Stock E-P1 1.4 and v25 addresses the hand-written code calls (see fw.S, entry.S). V = bytes read, see the README */
FW_PLANE_DRAW   = 0x6F52F2C5;  /* V */
FW_PLANE_SHOW   = 0x6F520F17;  /* V */
FW_PLANE_GATE   = 0x6F5220CB;  /* V */
FW_DISPLAY_LCD  = 0x6F5342AD;  /* V */
FW_GET          = 0x6F1C0401;  /* V */
SD_BODY         = 0x6F1B300C;  /* v25 SD loader body (its trampoline 0x6F1B3000 calls it) */
PEAK_BODY       = 0x6F1B1F35;  /* v25 peaking body (its trampoline 0x6F1B1F20 calls it) */
LV_BACK         = 0x6F52FB57;  /* 0x6F52FB4E + 9: the rest of the mov task wait wrapper */
UPDATE_CHECK_NEXT = 0x6F52072E; /* the call the start-up hook replaced (v25 stub re-issues it) */

MEMORY {
	code    (rx) : ORIGIN = 0x6F334200, LENGTH = 0x5C00
	data    (rw) : ORIGIN = 0xAF339E00, LENGTH = 0x0200
	startup (rx) : ORIGIN = 0x6F1B1A00, LENGTH = 0x0020   /* v25's start-up stub site (0xFF up to the overlay stub at 0x6F1B1A20) */
	lvhook  (rx) : ORIGIN = 0x6F52FB4E, LENGTH = 0x0009   /* entry of the mov task wait wrapper */
}
SECTIONS {
	.startup : { KEEP(*(.startup)) } > startup
	.lvhook  : { KEEP(*(.lvhook)) } > lvhook
	.text    : { KEEP(*(.text.entry)) *(.text .text.*) *(.rodata .rodata.* .rdata) } > code
	.data    : { *(.data .data.*) } > data
	.bss     : { *(.bss .bss.* COMMON) } > data
	/DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) }
	ASSERT(SIZEOF(.bss) == 0, ".bss must be empty: nothing zeroes it (use initialised .data)")
	ASSERT(SIZEOF(.startup) <= 0x20, "start-up stub overruns 0x6F1B1A20")
	ASSERT(SIZEOF(.lvhook) == 9, "the hook must replace exactly the 9 bytes of whole instructions at 0x6F52FB4E")
}
