/* test.ld for the E-P2 body (run_e070.sh): sa_body at 0x6F354600, the fakes at the E-P2 stock addresses, the harness above the body. */
ENTRY(_start)
MEMORY {
	harness (rx) : ORIGIN = 0x6F358000, LENGTH = 0x8000
	code    (rx) : ORIGIN = 0x6F354600, LENGTH = 0x800
	tget    (rx) : ORIGIN = 0x6F1C1124, LENGTH = 0x100
	tshow   (rx) : ORIGIN = 0x6F54E2EF, LENGTH = 0x100
	tgate   (rx) : ORIGIN = 0x6F54F803, LENGTH = 0x100
	tdisp   (rx) : ORIGIN = 0x6F55E9CA, LENGTH = 0x100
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
