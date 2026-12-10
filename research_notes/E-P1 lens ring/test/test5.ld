/* The real ring3.ld memory map (ringprobe5), the stock addresses left to fake.S, and RAM for the sim. */
ENTRY(_start)
ASK_DONE = 0x6F1D8B81;
ASK_DEFAULT = 0x6F1D8BA9;
MEMORY {
	harness (rx) : ORIGIN = 0x6F350000, LENGTH = 0x8000
	code    (rx) : ORIGIN = 0x6F334200, LENGTH = 0x5C00
	data    (rw) : ORIGIN = 0xAF339E00, LENGTH = 0x0200
	ringcode (rx) : ORIGIN = 0x6F33D000, LENGTH = 0x0900
	shadow  (rw) : ORIGIN = 0xAF33D980, LENGTH = 0x01A0
	ringdata (rw) : ORIGIN = 0xAF33D900, LENGTH = 0x0080
	startup (rx) : ORIGIN = 0x6F1B1A00, LENGTH = 0x0020
	askhook (rx) : ORIGIN = 0x6F1D8B91, LENGTH = 0x0018
	fakehead (rx) : ORIGIN = 0x6F1D8C00, LENGTH = 0x0100
	fakedone (rx) : ORIGIN = 0x6F1D8B81, LENGTH = 0x0010
	fakedef (rx) : ORIGIN = 0x6F1D8BA9, LENGTH = 0x0040
	lvhook  (rx) : ORIGIN = 0x6F52FB4E, LENGTH = 0x0009
}
SECTIONS {
	.h : { *crt0.o(.text) *harness.o(.text*) *harness.o(.rodata*) *fake.o(.text) *fake5.o(.text) } > harness
	.askhook : { KEEP(*(.askhook)) } > askhook
	.fakehead : { *fake5.o(.fakehead) } > fakehead
	.fakedone : { *fake5.o(.fakedone) } > fakedone
	.fakedef : { *fake5.o(.fakedef) } > fakedef
	.startup : { KEEP(*(.startup)) } > startup
	.lvhook  : { KEEP(*(.lvhook)) } > lvhook
	.text    : { KEEP(*(.text.entry)) *entry.o(.text .text.*) *fw.o(.text .text.*) *s0.o(.text .text.* .rodata .rodata.* .rdata) } > code
	.data    : { *s0.o(.data .data.*) } > data
	.ring    : { *ring.o(.text .text.* .rodata .rodata.* .rdata) *askcmd.o(.text .text.*) } > ringcode
	.shadow (NOLOAD) : { *(.shadow) } > shadow
	.ringdata : { *ring.o(.data .data.*) } > ringdata
	.hbss    : { *harness.o(.bss .bss.* COMMON) } > harness
	.bss     : { *(.bss .bss.* COMMON) } > data
	ASSERT(SIZEOF(.bss) == 0, "no .bss")
}
