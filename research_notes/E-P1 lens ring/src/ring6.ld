ENTRY(s0_startup)
FW_PLANE_DRAW = 0x6F52F2C5;
FW_PLANE_SHOW = 0x6F520F17;
FW_PLANE_GATE = 0x6F5220CB;
FW_DISPLAY_LCD = 0x6F5342AD;
FW_GET = 0x6F1C0401;
SD_BODY = 0x6F1B300C;
PEAK_BODY = 0x6F1B1F35;
LV_BACK = 0x6F52FB57;
UPDATE_CHECK_NEXT = 0x6F52072E;
INFO_CALL = 0x6F1D8AF3;
POLL_CALL = 0x6F1D8B7C;
MEMORY {
	code (rx) : ORIGIN = 0x6F334200, LENGTH = 0x5C00
	data (rw) : ORIGIN = 0xAF339E00, LENGTH = 0x0200
	ringcode (rx) : ORIGIN = 0x6F33D000, LENGTH = 0x0900
	ringdata (rw) : ORIGIN = 0xAF33D900, LENGTH = 0x0100
	shadow (rw) : ORIGIN = 0xAF33DA00, LENGTH = 0x0200
	startup (rx) : ORIGIN = 0x6F1B1A00, LENGTH = 0x0020
	infohook (rx) : ORIGIN = 0x6F1D8AED, LENGTH = 6
	pollhook (rx) : ORIGIN = 0x6F1D8B66, LENGTH = 10
	lvhook (rx) : ORIGIN = 0x6F52FB4E, LENGTH = 9
}
SECTIONS {
	.startup : { KEEP(*(.startup)) } > startup
	.infohook : { KEEP(*(.infohook)) } > infohook
	.pollhook : { KEEP(*(.pollhook)) } > pollhook
	.lvhook : { KEEP(*(.lvhook)) } > lvhook
	.text : { KEEP(*(.text.entry)) *entry.o(.text .text.*) *fw.o(.text .text.*) *s0.o(.text .text.* .rodata .rodata.* .rdata) } > code
	.data : { *s0.o(.data .data.*) } > data
	.ring : { *ring.o(.text .text.* .rodata .rodata.* .rdata) *observe.o(.text) } > ringcode
	.shadow (NOLOAD) : { *(.shadow) } > shadow
	.ringdata : { *ring.o(.data .data.*) } > ringdata
	.bss : { *(.bss .bss.* COMMON) } > data
	/DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) }
	ASSERT(SIZEOF(.bss) == 0, "unexpected bss")
	ASSERT(SIZEOF(.lvhook) == 9, "wrong LV span")
}
