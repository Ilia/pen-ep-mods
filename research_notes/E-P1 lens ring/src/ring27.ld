/* E-P1 2.7 beta 1 keeps its entire SDK, including the live-view chain.
 * The one redirected call enters ring_tick at the start of .ring. */
ENTRY(_ring_tick)
_ov_tick = 0x6F3348F2;
_fw_get = 0x6F334276;
INFO_CALL = 0x6F1D8AF3;
POLL_CALL = 0x6F1D8B7C;
MEMORY {
	ringcode (rx) : ORIGIN = 0x6F33D000, LENGTH = 0x0900
	ringdata (rw) : ORIGIN = 0xAF33D900, LENGTH = 0x0100
	shadow (rw) : ORIGIN = 0xAF33DA00, LENGTH = 0x0200
	infohook (rx) : ORIGIN = 0x6F1D8AED, LENGTH = 6
	pollhook (rx) : ORIGIN = 0x6F1D8B66, LENGTH = 10
}
SECTIONS {
	.infohook : { KEEP(*(.infohook)) } > infohook
	.pollhook : { KEEP(*(.pollhook)) } > pollhook
	.ring : { KEEP(*(.beta)) *ring.o(.text .text.* .rodata .rodata.* .rdata) *observe.o(.text) } > ringcode
	.shadow (NOLOAD) : { *(.shadow) } > shadow
	.ringdata : { *ring.o(.data .data.*) } > ringdata
	.bss : { *(.bss .bss.* COMMON) } > ringdata
	/DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) }
	ASSERT(SIZEOF(.bss) == 0, "unexpected bss")
	ASSERT(_ring_tick == ORIGIN(ringcode), "beta hook moved")
}
