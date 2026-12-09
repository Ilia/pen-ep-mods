/* The real cfg.ld memory map (hook, cfg, stub, state at the production addresses), the stock addresses left to fake.S,
 * and room for the harness and the vector blob. */
ENTRY(_start)
MEMORY {
	harness (rx) : ORIGIN = 0x6F340000, LENGTH = 0x18000
	hook    (rx) : ORIGIN = 0x6F334200, LENGTH = 0x0200
	cfg     (rx) : ORIGIN = 0x6F336400, LENGTH = 0x0200
	stub    (rx) : ORIGIN = 0x6F336600, LENGTH = 0x00F8
	state   (rw) : ORIGIN = 0xAF3366F8, LENGTH = 0x0004
	state2  (rw) : ORIGIN = 0xAF3366FC, LENGTH = 0x0004
	startup (rx) : ORIGIN = 0x6F1B1A00, LENGTH = 0x0020
	lvhook  (rx) : ORIGIN = 0x6F52FB4E, LENGTH = 0x0009
	vec     (r)  : ORIGIN = 0x60100000, LENGTH = 0x200000
}
SECTIONS {
	.h : { *crt0.o(.text) *glue.o(.text*) *glue.o(.rodata*) *scen.o(.text*) *scen.o(.rodata*) *fake.o(.text) } > harness
	.startup : { KEEP(*(.startup)) } > startup
	.lvhook  : { KEEP(*(.lvhook)) } > lvhook
	.text    : { KEEP(*(.text.entry)) *entry.o(.text .text.*) *fw_cfg.o(.text .text.*) *main.o(.text .text.* .rodata .rodata.* .rdata) } > hook
	.cfg     : { *cfg.o(.text .text.* .rodata .rodata.* .rdata) } > cfg
	.stub    : { KEEP(*stub.o(.text .text.*)) } > stub
	.data    : { *cfg.o(.data.cfg) } > state
	.data2   : { *main.o(.data.cfg) } > state2
	.vec     : { *vec.o(.vec) } > vec
	.hbss    : { *glue.o(.bss .bss.* COMMON) *scen.o(.bss .bss.* COMMON) *scen.o(.data .data.*) *glue.o(.data .data.*) } > harness
	.bss     : { *(.bss .bss.* COMMON) } > state
	ASSERT(SIZEOF(.bss) == 0, "no .bss in the unit")
	ASSERT(SIZEOF(.cfg) <= 0x200, "cfg unit over 512 B")
}
