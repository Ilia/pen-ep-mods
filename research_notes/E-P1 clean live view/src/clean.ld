/* E068 clean-view diagnostic probe: fixed camera addresses, no .bss. */
ENTRY(s0_startup)

FW_PLANE_DRAW   = 0x6F52F2C5;
FW_PLANE_SHOW   = 0x6F520F17;
FW_PLANE_GATE   = 0x6F5220CB;
FW_DISPLAY_LCD  = 0x6F5342AD;
FW_GET          = 0x6F1C0401;
FW_INFO         = 0x6F34CA1E;
SD_BODY         = 0x6F1B300C;
PEAK_BODY       = 0x6F1B1F35;
LV_BACK         = 0x6F52FB57;
UPDATE_CHECK_NEXT = 0x6F52072E;
KEY_HOOK        = 0x6F1C201F;
KEY_ZERO        = 0x6F1C2024;
KEY_NEXT        = 0x6F1C2027;

MEMORY {
	code    (rx) : ORIGIN = 0x6F334200, LENGTH = 0x5C00
	data    (rw) : ORIGIN = 0xAF339E00, LENGTH = 0x0200
	startup (rx) : ORIGIN = 0x6F1B1A00, LENGTH = 0x0020
	lvhook  (rx) : ORIGIN = 0x6F52FB4E, LENGTH = 0x0009
	keyhook (rx) : ORIGIN = 0x6F1C201F, LENGTH = 0x0005
}
SECTIONS {
	.startup : { KEEP(*(.startup)) } > startup
	.lvhook  : { KEEP(*(.lvhook)) } > lvhook
	.keyhook : { KEEP(*(.keyhook)) } > keyhook
	.text    : { KEEP(*(.text.entry)) *(.text .text.*) *(.rodata .rodata.* .rdata) } > code
	.data    : { clean.o(.data.owned) clean.o(.data.probe) clean.o(.data.last_event) clean.o(.data.last_drawn) *(.data .data.*) } > data
	.bss     : { *(.bss .bss.* COMMON) } > data
	/DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) }
	ASSERT(SIZEOF(.bss) == 0, ".bss must be empty")
	ASSERT(SIZEOF(.startup) <= 0x20, "start-up stub overruns 0x6F1B1A20")
	ASSERT(SIZEOF(.lvhook) == 9, "live-view hook must be 9 bytes")
	ASSERT(SIZEOF(.keyhook) == 5, "key hook must replace exactly 5 stock bytes")
}
