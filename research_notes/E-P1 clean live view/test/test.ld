/* Real probe sources with stock services faked at their camera addresses. */
ENTRY(_start)
KEY_HOOK = 0x6F1C201F;
MEMORY {
	harness (rx) : ORIGIN = 0x6F350000, LENGTH = 0x4000
	code    (rx) : ORIGIN = 0x6F334200, LENGTH = 0x5C00
	data    (rw) : ORIGIN = 0xAF339E00, LENGTH = 0x0200
	startup (rx) : ORIGIN = 0x6F1B1A00, LENGTH = 0x0020
	lvhook  (rx) : ORIGIN = 0x6F52FB4E, LENGTH = 0x0009
	keyhook (rx) : ORIGIN = 0x6F1C201F, LENGTH = 0x0005
}
SECTIONS {
	.h : { crt0.o(.text) harness.o(.text*) harness.o(.rodata*) fake.o(.text) fake.o(.keyzero) fake.o(.keynext) } > harness
	.startup : { KEEP(*(.startup)) } > startup
	.lvhook  : { KEEP(*(.lvhook)) } > lvhook
	.keyhook : { KEEP(*(.keyhook)) } > keyhook
	.text    : { KEEP(*(.text.entry)) clean.o(.text .text.*) clean.o(.rodata .rodata.*) fw.o(.text .text.*) } > code
	.data    : { clean.o(.data.owned) clean.o(.data.probe) clean.o(.data.last_event) clean.o(.data.last_drawn) clean.o(.data .data.*) } > data
	.hbss    : { harness.o(.bss .bss.* COMMON) } > harness
	.bss     : { *(.bss .bss.* COMMON) } > data
	ASSERT(SIZEOF(.bss) == 0, "no .bss")
}
