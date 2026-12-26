/* E085 1.6: #139 stubs in route A of the #138 site map (the reclaimed exp debug printers 0x6E87A677-0x6E87AB4E). */
PRM_GET   = 0x6E630D6B;   /* settings getter (d0 tag, d1 index, a0 0) -> d0; call [d2,d3],12 */
TYPE_GET  = 0x6E70C218;   /* stabiliser type getter: movhu (0x60542368),d0; retf */
BC_INIT   = 0x6E738C37;   /* BC init, entered by call [],4, leaves by ret [],4 */
BC_STATUS = 0x6E739389;   /* BC status: mode | 0x8000 when the damage byte is set; call [],4 */
UI_BACK   = 0x6E86758A;   /* UI status wrapper 0x6E867574, after its call of BC_STATUS */
R30_BACK  = 0x6E738FD4;   /* request-30 handler 0x6E738FCE, after its damage-byte load */
TYPE      = 0x60542368;   /* stabiliser type, u16 */
MEMORY {
	stubs (rx) : ORIGIN = 0x6E87A680, LENGTH = 0x80
}
SECTIONS {
	.text : { *(.text) } > stubs
}
