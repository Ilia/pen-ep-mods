ENTRY(_start)
MEMORY {
	harness (rx) : ORIGIN = 0x6F350000, LENGTH = 0x8000
	code (rx) : ORIGIN = 0x6F334200, LENGTH = 0x5C00
	data (rw) : ORIGIN = 0xAF339E00, LENGTH = 0x0200
	/* Bounds-instrumented mutants need more code space. */
	ringcode (rx) : ORIGIN = 0x6F33D000, LENGTH = 0x1800
	ringdata (rw) : ORIGIN = 0xAF33D900, LENGTH = 0x0100
	shadow (rw) : ORIGIN = 0xAF33DA00, LENGTH = 0x0200
	startup (rx) : ORIGIN = 0x6F1B1A00, LENGTH = 0x0020
	infohook (rx) : ORIGIN = 0x6F1D8AED, LENGTH = 6
	pollhook (rx) : ORIGIN = 0x6F1D8B66, LENGTH = 10
	lvhook (rx) : ORIGIN = 0x6F52FB4E, LENGTH = 9
}
SECTIONS {
	.h : { *crt0.o(.text) *harness.o(.text*) *harness.o(.rodata*) *fake.o(.text) *fake6.o(.text) } > harness
	.startup : { *(.startup) } > startup
	.infohook : { *(.infohook) } > infohook
	.pollhook : { *(.pollhook) } > pollhook
	.lvhook : { *(.lvhook) } > lvhook
	.text : { *(.text.entry) *entry.o(.text .text.*) *fw.o(.text .text.*) *s0.o(.text .text.* .rodata .rodata.* .rdata) } > code
	.data : { *s0.o(.data .data.*) } > data
	.ring : { *(.beta) *ring.o(.text .text.* .rodata .rodata.* .rdata) *observe.o(.text) } > ringcode
	.shadow (NOLOAD) : { *(.shadow) } > shadow
	.ringdata : { *ring.o(.data .data.*) } > ringdata
	.hbss : { *harness.o(.bss .bss.* COMMON) } > harness
	.bss : { *(.bss .bss.* COMMON) } > data
	ASSERT(SIZEOF(.bss) == 0, "no bss")
}
