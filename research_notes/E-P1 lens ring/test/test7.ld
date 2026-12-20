ENTRY(_start)
FW_ALLOC = 0x6F1DBFF6;
FW_ENQ = 0x6F1CF2F8;
BUILDER = 0x6F1D8742;
STOCK_50 = 0x6F1D898C;
SUBMIT = 0x6F1D89BB;
RETURN = 0x6F1D89CB;
TERMINAL = 0x6F1D8C49;
SECTIONS {
	.startup 0x6F1B1A00 : { *(.startup) }
	.queue 0x6F1CF2F8 : { *(.queue) }
	.caphook 0x6F1D8985 : { *(.caphook) }
	.tail 0x6F1D898C : { *(.tail) }
	.table 0x6F2F3258 : { *(.table) }
	.text 0x6F334200 : { *(.text.entry) *entry.o(.text .text.*) *fw.o(.text .text.*) *s0.o(.text .text.* .rodata .rodata.* .rdata) }
	.ring 0x6F33D000 : { *ring.o(.text .text.* .rodata .rodata.* .rdata) *capability.o(.text) }
	.h 0x6F350000 : { *crt0.o(.text) *harness.o(.text*) *harness.o(.rodata*) *fake.o(.text) *fake7.o(.text) }
	.lvhook 0x6F52FB4E : { *(.lvhook) }
	.data 0xAF339E00 : { *s0.o(.data .data.*) }
	.ringdata 0xAF33D9C0 : { *ring.o(.data .data.*) }
	.shadow 0xAF33DA80 (NOLOAD) : { *(.shadow) }
	STATE_SIZE = SIZEOF(.ringdata);
	SHADOW_SIZE = SIZEOF(.shadow);
}
