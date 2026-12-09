/* E-P1 2.7 stage P5 (e-p1-v27-ringprobe5): ring3.ld without the ring-on thunk: the code is 0x6F33D000-0x6F33D900, the state 0xAF33D900-0xAF33D980, the shadow (11 rows)
 * 0xAF33D980-0xAF33DA9E, all inside the #117 claim 0x6F33D000-0x6F33DC00 (0x6F33DA9E-0x6F33DBFF stays free); plus the 24-byte reply-dispatcher hook 0x6F1D8B91 (askcmd.S). Everything else is stage 0's map (below, as ring3.ld). */
ENTRY(s0_startup)
/* ringprobe5: the stock pool, queue and reply-dispatch addresses askcmd.S uses (V: README section 14.2) */
FW_ASK_ALLOC    = 0x6F1DBFF6;  /* V: pool allocator, d0 = size, a0 = block; `call F,[d2,d3,a2],16` as 0x6F1CDC25 */
FW_ASK_ENQ      = 0x6F1CF2F8;  /* V: lens queue, a0 = type-5 message; `call F,[],4` as 0x6F1CDC4F */
ASK_DONE        = 0x6F1D8B81;  /* V: `movhu d0,(a3)` in the reply dispatcher: d0 = status */
ASK_DEFAULT     = 0x6F1D8BA9;  /* V: the dispatcher's default (unknown mode) */


/* Stock E-P1 1.4 and v25 addresses the hand-written code calls (see fw.S, entry.S). V = bytes read, see the README */
FW_PLANE_DRAW   = 0x6F52F2C5;  /* V */
FW_PLANE_SHOW   = 0x6F520F17;  /* V */
FW_PLANE_GATE   = 0x6F5220CB;  /* V */
FW_DISPLAY_LCD  = 0x6F5342AD;  /* V */
FW_GET          = 0x6F1C0401;  /* V */
SD_BODY         = 0x6F1B300C;  /* v25 SD loader body (its trampoline 0x6F1B3000 calls it) */
PEAK_BODY       = 0x6F1B1F35;  /* v25 peaking body (its trampoline 0x6F1B1F20 calls it) */
LV_BACK         = 0x6F52FB57;  /* 0x6F52FB4E + 9: the rest of the mov task wait wrapper */
UPDATE_CHECK_NEXT = 0x6F52072E; /* the call the start-up hook replaced (v25 stub re-issues it) */

MEMORY {
	code    (rx) : ORIGIN = 0x6F334200, LENGTH = 0x5C00
	data    (rw) : ORIGIN = 0xAF339E00, LENGTH = 0x0200
	ringcode (rx) : ORIGIN = 0x6F33D000, LENGTH = 0x0900
	shadow  (rw) : ORIGIN = 0xAF33D980, LENGTH = 0x01A0
	ringdata (rw) : ORIGIN = 0xAF33D900, LENGTH = 0x0080
	startup (rx) : ORIGIN = 0x6F1B1A00, LENGTH = 0x0020   /* v25's start-up stub site (0xFF up to the overlay stub at 0x6F1B1A20) */
	askhook (rx) : ORIGIN = 0x6F1D8B91, LENGTH = 0x0018   /* the dispatcher's two stub calls (24 B: cmp 0x50 .. bra 0x6F1D8B81, cmp 0x51 .. bra) */
	lvhook  (rx) : ORIGIN = 0x6F52FB4E, LENGTH = 0x0009   /* entry of the mov task wait wrapper */
}
SECTIONS {
	.startup : { KEEP(*(.startup)) } > startup
	.askhook : { KEEP(*(.askhook)) } > askhook
	.lvhook  : { KEEP(*(.lvhook)) } > lvhook
	.text    : { KEEP(*(.text.entry)) *entry.o(.text .text.*) *fw.o(.text .text.*) *s0.o(.text .text.* .rodata .rodata.* .rdata) } > code
	.data    : { *s0.o(.data .data.*) } > data
	.ring    : { *ring.o(.text .text.* .rodata .rodata.* .rdata) *askcmd.o(.text .text.*) } > ringcode
	.shadow (NOLOAD) : { *(.shadow) } > shadow
	.ringdata : { *ring.o(.data .data.*) } > ringdata
	.bss     : { *(.bss .bss.* COMMON) } > data
	/DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) }
	ASSERT(SIZEOF(.bss) == 0, ".bss must be empty: nothing zeroes it (use initialised .data)")
	ASSERT(SIZEOF(.startup) <= 0x20, "start-up stub overruns 0x6F1B1A20")
	ASSERT(SIZEOF(.askhook) == 24, "the hook must replace exactly the 24 bytes 0x6F1D8B91-0x6F1D8BA8")
	ASSERT(SIZEOF(.lvhook) == 9, "the hook must replace exactly the 9 bytes of whole instructions at 0x6F52FB4E")
}
