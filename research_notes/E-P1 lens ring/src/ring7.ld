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
FW_ALLOC = 0x6F1DBFF6;
FW_ENQ = 0x6F1CF2F8;
STOCK_50 = 0x6F1D898C;
PAGE = 0x6F1D8927;
DISPATCH = 0x6F1D89D3;
SUBMIT = 0x6F1D89BB;
RETURN = 0x6F1D89CB;
TERMINAL = 0x6F1D8C49;
AV_STOCK = 0x6F3C0063;
AV_SEND = 0x6F1A04C5;
AV_NEXT = 0x6F394534;
AV_PREV = 0x6F39445D;
AV_CHANGED = 0x6F395584;
AV_NORMALIZE = 0x6F34AAD5;
AV_FILTER = 0x6F34AA9B;
AV_TABLE = 0x6F3BA35A;
MEMORY {
	code (rx) : ORIGIN = 0x6F334200, LENGTH = 0x5C00
	data (rw) : ORIGIN = 0xAF339E00, LENGTH = 0x0200
	ringcode (rx) : ORIGIN = 0x6F33D000, LENGTH = 0x09C0
	ringdata (rw) : ORIGIN = 0xAF33D9C0, LENGTH = 0x0240
	avhook (r) : ORIGIN = 0x6F4B3BE4, LENGTH = 4
	rxhook (rx) : ORIGIN = 0x6F34AA96, LENGTH = 5
	startup (rx) : ORIGIN = 0x6F1B1A00, LENGTH = 0x0020
	timerhook (rx) : ORIGIN = 0x6F1D895F, LENGTH = 5
	caphook (rx) : ORIGIN = 0x6F1D8985, LENGTH = 7
	lvhook (rx) : ORIGIN = 0x6F52FB4E, LENGTH = 9
}
SECTIONS {
	.startup : { KEEP(*(.startup)) } > startup
	.timerhook : { KEEP(*(.timerhook)) } > timerhook
	.caphook : { KEEP(*(.caphook)) } > caphook
	.lvhook : { KEEP(*(.lvhook)) } > lvhook
	.avhook : { KEEP(*(.avhook)) } > avhook
	.rxhook : { KEEP(*(.rxhook)) } > rxhook
	.text : { KEEP(*(.text.entry)) *entry.o(.text .text.*) *fw.o(.text .text.*) *s0.o(.text .text.* .rodata .rodata.* .rdata) *ring.o(.p10) *avtable.o(.text) *receive.o(.text) *av.o(.text) *(.selector) } > code
	.data : { *s0.o(.data .data.*) } > data
	.ring : { *ring.o(.text .text.* .rodata .rodata.* .rdata) *capability.o(.text) *timer.o(.text) } > ringcode
	.ringdata : { *ring.o(.data .data.*) } > ringdata
	.shadow MAX(0xAF33DA80, ADDR(.ringdata) + SIZEOF(.ringdata)) (NOLOAD) : { *(.shadow) } > ringdata
	.bss : { *(.bss .bss.* COMMON) } > data
	/DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) }
	ASSERT(SIZEOF(.bss) == 0, "unexpected bss")
	ASSERT(SIZEOF(.lvhook) == 9, "wrong LV span")
	ASSERT(SIZEOF(.caphook) == 7, "wrong mode-50 span")
}
