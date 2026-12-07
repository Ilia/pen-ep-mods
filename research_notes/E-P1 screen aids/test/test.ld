ENTRY(_start)
MEMORY {
	harness (rx) : ORIGIN = 0x6F350000, LENGTH = 0x8000
	code    (rx) : ORIGIN = 0x6F1B5F00, LENGTH = 0xDF0
	tget    (rx) : ORIGIN = 0x6F1C0401, LENGTH = 0x100
	tshow   (rx) : ORIGIN = 0x6F520F17, LENGTH = 0x100
	tgate   (rx) : ORIGIN = 0x6F5220CB, LENGTH = 0x100
	tdisp   (rx) : ORIGIN = 0x6F5342AD, LENGTH = 0x100
}
SECTIONS {
	.h : { crt0.o(.text) harness.o(.text*) harness.o(.rodata*) } > harness
	.hbss : { harness.o(.bss .bss.* COMMON) } > harness
	.text : { sa.o(.text) } > code
	.t_get : { fake.o(.t_get) } > tget
	.t_show : { fake.o(.t_show) } > tshow
	.t_gate : { fake.o(.t_gate) } > tgate
	.t_disp : { fake.o(.t_disp) } > tdisp
}
