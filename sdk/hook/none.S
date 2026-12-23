/* What the live-view chain calls where a body's base has no SD loader or no marks body yet (layout.toml [default_sym]):
 * entered `call sdk_none,[d2,d3,a2,a3],20` like those, and leaves the same way. */
	.section .text.sdk_none,"ax",@progbits
	.global	sdk_none
sdk_none:
	ret	[d2,d3,a2,a3],20
