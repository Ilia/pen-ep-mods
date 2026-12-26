STEP = 0x6F394534;
GETRAW = 0x6F34CA1E;
MEMORY {
	gate (rx) : ORIGIN = 0x6F332B00, LENGTH = 0x500
	key (rx) : ORIGIN = 0x6F333000, LENGTH = 0x40
}
SECTIONS {
	.text : { *(.text) } > gate
	.key : { *(.key) } > key
}
