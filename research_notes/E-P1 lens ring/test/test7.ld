ENTRY(_start)
FW_ALLOC = 0x6F1DBFF6;
FW_ENQ = 0x6F1CF2F8;
BUILDER = 0x6F1D8742;
STOCK_50 = 0x6F1D898C;
PAGE = 0x6F1D8927;
DISPATCH = 0x6F1D89D3;
SUBMIT = 0x6F1D89BB;
RETURN = 0x6F1D89CB;
TERMINAL = 0x6F1D8C49;
AV_NORMALIZE = 0x6F34AAD5;
AV_FILTER = 0x6F34AA9B;
SECTIONS {
	.avsend 0x6F1A04C5 : { *(.avsend) }
	.startup 0x6F1B1A00 : { *(.startup) }
	.readers 0x6F1BD30A : { *(.readers) }
	.queue 0x6F1CF2F8 : { *(.queue) }
	.timerhook 0x6F1D895F : { *(.timerhook) }
	.after45 0x6F1D8964 : { *(.after45) }
	.caphook 0x6F1D8985 : { *(.caphook) }
	.tail 0x6F1D898C : { *(.tail) }
	.table 0x6F2F3258 : { *(.table) }
	.text 0x6F334200 : { *(.text.entry) *entry.o(.text .text.*) *fw.o(.text .text.*) *s0.o(.text .text.* .rodata .rodata.* .rdata) *ring.o(.p10) *avtable.o(.text) *receive.o(.text) *av.o(.text) *(.selector) }
	.ring 0x6F33D000 : { *ring.o(.text .text.* .rodata .rodata.* .rdata) *capability.o(.text) *timer.o(.text) }
	.rx 0x6F34A98C : { *(.rx) }
	.rxhook 0x6F34AA96 : { *(.rxhook) }
	.rxafter 0x6F34AA9B : { *(.rxafter) }
	.raw 0x6F34CA1E : { *(.raw) }
	.dialgate 0x6F3545A6 : { *(.dialgate) }
	.h (SIZEOF(.dialgate) ? 0x6F355000 : 0x6F350000) : { *crt0.o(.text) *harness.o(.text*) *harness.o(.rodata*) *fake.o(.text) *fake7.o(.text) }
	.avprev 0x6F39445D : { *(.avprev) }
	.avnext 0x6F394534 : { *(.avnext) }
	.avchanged 0x6F395584 : { *(.avchanged) }
	.observed 0x6F3BA22A : { *(.observed) }
	.tables 0x6F3BA35A : { *(.tables) }
	.avstock 0x6F3C0063 : { *(.avstock) }
	.shooting 0x6F3C114C : { *(.shooting) }
	.other 0x6F3C192D : { *(.other) }
	.alternate 0x6F3C8A31 : { *(.alternate) }
	.avhook 0x6F4B3BE4 : { *(.avhook) }
	.rxinject 0x6F4B3BE8 : { *(.rxinject) }
	.lvhook 0x6F52FB4E : { *(.lvhook) }
	.data 0xAF339E00 : { *s0.o(.data .data.*) }
	.ringdata 0xAF33D9C0 : { *ring.o(.data .data.*) }
	.shadow MAX(0xAF33DA80, ADDR(.ringdata) + SIZEOF(.ringdata)) (NOLOAD) : { *(.shadow) }
	STATE_SIZE = SIZEOF(.ringdata);
	SHADOW_SIZE = SIZEOF(.shadow);
}
