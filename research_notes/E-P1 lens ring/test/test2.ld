/* The real ring2.ld memory map (ringprobe2), the stock addresses left to fake.S, and RAM for the sim. */
ENTRY(_start)
MEMORY {
	harness (rx) : ORIGIN = 0x6F350000, LENGTH = 0x8000
	code    (rx) : ORIGIN = 0x6F334200, LENGTH = 0x5C00
	data    (rw) : ORIGIN = 0xAF339E00, LENGTH = 0x0200
	ringcode (rx) : ORIGIN = 0x6F33D000, LENGTH = 0x0880
	shadow  (rw) : ORIGIN = 0xAF33D8C0, LENGTH = 0x0140
	ringdata (rw) : ORIGIN = 0xAF33D880, LENGTH = 0x0040
	startup (rx) : ORIGIN = 0x6F1B1A00, LENGTH = 0x0020
	lvhook  (rx) : ORIGIN = 0x6F52FB4E, LENGTH = 0x0009
}
SECTIONS {
	.h : { *crt0.o(.text) *harness.o(.text*) *harness.o(.rodata*) *fake.o(.text) } > harness
	.startup : { KEEP(*(.startup)) } > startup
	.lvhook  : { KEEP(*(.lvhook)) } > lvhook
	.text    : { KEEP(*(.text.entry)) *entry.o(.text .text.*) *fw.o(.text .text.*) *s0.o(.text .text.* .rodata .rodata.* .rdata) } > code
	.data    : { *s0.o(.data .data.*) } > data
	.ring    : { *ring.o(.text .text.* .rodata .rodata.* .rdata) *ringcmd.o(.text .text.*) } > ringcode
	.shadow (NOLOAD) : { *(.shadow) } > shadow
	.ringdata : { *ring.o(.data .data.*) } > ringdata
	.hbss    : { *harness.o(.bss .bss.* COMMON) } > harness
	.bss     : { *(.bss .bss.* COMMON) } > data
	ASSERT(SIZEOF(.bss) == 0, "no .bss")
}
