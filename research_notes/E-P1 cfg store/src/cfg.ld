/* #92 link script (cfg0 / cfg / cfgr). Hook and test-vehicle code in stage 0's run, the cfg unit in its own claimed
 * run 0x6F336400-0x6F3365FF, the stub in 0x6F336600-0x6F3366F7, and the state (8 B) in the last 8 B of the claimed
 * 0x6F336400-0x6F3366FF through the uncached alias (the run is RAM, copied at reset; nothing zeroes it, so .bss must stay
 * empty). */
ENTRY(s0_startup)

FW_PRM_GET        = 0x6F1C0401;  /* V: settings getter */
FW_PRM_SET        = 0x6F1C044E;  /* V: settings setter */
FW_RESET_STOCK    = 0x6F34D155;  /* V: the call ALL RESET makes at 0x6F38D507 */
SD_BODY           = 0x6F1B300C;  /* v25 SD loader body */
PEAK_BODY         = 0x6F1B1F35;  /* v25 peaking body */
LV_BACK           = 0x6F52FB57;
UPDATE_CHECK_NEXT = 0x6F52072E;

MEMORY {
	hook    (rx) : ORIGIN = 0x6F334200, LENGTH = 0x0200
	cfg     (rx) : ORIGIN = 0x6F336400, LENGTH = 0x0200
	stub    (rx) : ORIGIN = 0x6F336600, LENGTH = 0x00F8
	state   (rw) : ORIGIN = 0xAF3366F8, LENGTH = 0x0004
	state2  (rw) : ORIGIN = 0xAF3366FC, LENGTH = 0x0004
	startup (rx) : ORIGIN = 0x6F1B1A00, LENGTH = 0x0020
	lvhook  (rx) : ORIGIN = 0x6F52FB4E, LENGTH = 0x0009
}
SECTIONS {
	.startup : { KEEP(*(.startup)) } > startup
	.lvhook  : { KEEP(*(.lvhook)) } > lvhook
	.text    : { KEEP(*(.text.entry)) *entry.o(.text .text.*) *fw_cfg.o(.text .text.*) *main.o(.text .text.* .rodata .rodata.* .rdata) } > hook
	.cfg     : { KEEP(*cfg.o(.text.cfg_get .text.cfg_set .text.cfg_reset)) *cfg.o(.text .text.* .rodata .rodata.* .rdata) } > cfg
	.stub    : { KEEP(*stub.o(.text .text.*)) } > stub
	.data    : { *cfg.o(.data.cfg) } > state
	.data2   : { *main.o(.data.cfg) } > state2
	.bss     : { *(.bss .bss.* COMMON) } > state
	/DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.gnu*) }
	ASSERT(SIZEOF(.bss) == 0, ".bss must be empty: nothing zeroes it (use initialised .data)")
	ASSERT(SIZEOF(.startup) <= 0x20, "start-up stub overruns 0x6F1B1A20")
	ASSERT(SIZEOF(.lvhook) == 9, "the hook must replace exactly the 9 bytes of whole instructions at 0x6F52FB4E")
	ASSERT(SIZEOF(.cfg) <= 0x200, "cfg unit over 512 B")
}
