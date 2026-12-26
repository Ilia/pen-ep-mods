/* E085 1.6: #143 film name in ImageDescription, in route A of the #138 site map (claim 0x6E87A700-0x6E87A8FF). */
PRM_GET = 0x6E630D6B;   /* settings getter (d0 tag, d1 index, a0 0) -> d0; call [d2,d3],12; keeps a2/a3 */
SER_BACK = 0x6E8D7B62;  /* exif_serialize 0x6E8D7B5D after its first two instructions (mov a0,(12,sp); mov 0x4949,d0) */
MEMORY {
	code (rx) : ORIGIN = 0x6E87A700, LENGTH = 0x80
	tab (r) : ORIGIN = 0x6E87A780, LENGTH = 0xA0
}
SECTIONS {
	.text : { *(.text) } > code
	.tab : { *(.tab) } > tab
}
