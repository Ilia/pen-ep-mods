/* The real s0.ld with the stock addresses left to fake.S, and RAM for the sim. */
ENTRY(_start)
MEMORY {
	harness (rx) : ORIGIN = 0x6F350000, LENGTH = 0x4000
	code    (rx) : ORIGIN = 0x6F334200, LENGTH = 0x5C00
	data    (rw) : ORIGIN = 0xAF339E00, LENGTH = 0x0200
	startup (rx) : ORIGIN = 0x6F1B1A00, LENGTH = 0x0020
	lvhook  (rx) : ORIGIN = 0x6F52FB4E, LENGTH = 0x0009
}
SECTIONS {
	.h : { crt0.o(.text) harness.o(.text*) harness.o(.rodata*) fake.o(.text) } > harness
	.startup : { KEEP(*(.startup)) } > startup
	.lvhook  : { KEEP(*(.lvhook)) } > lvhook
	.text    : { KEEP(*(.text.entry)) s0.o(.text .text.*) s0.o(.rodata .rodata.*) fw.o(.text .text.*) } > code
	.data    : { s0.o(.data .data.*) } > data
	.hbss    : { harness.o(.bss .bss.* COMMON) } > harness
	.bss     : { *(.bss .bss.* COMMON) } > data
	ASSERT(SIZEOF(.bss) == 0, "no .bss")
}
