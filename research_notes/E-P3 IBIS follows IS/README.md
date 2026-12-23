# #139 stubs (E-P3): assembled listing

Made with `mn10300-elf-as ibis.S -o i.o && mn10300-elf-ld -T ibis.ld -o i.elf i.o && mn10300-elf-objdump -d i.elf` (binutils 2.43.1, build/toolchain). Spec: docs/specs/issue-139-e-p3-ibis-follows-is.md.

```
6e87a680 <s1>:
6e87a680:	2c 51 31    	mov	12625,d0
6e87a683:	90 00       	mov	0,a0
6e87a685:	04          	clr	d1
6e87a686:	dd e5 66 db 	call	6e630d6b <PRM_GET>,[d2,d3],12
6e87a68a:	ff c0 0c 
6e87a68d:	a0 00       	cmp	0,d0
6e87a68f:	c9 09       	bne	6e87a698 <.L1^B1>
6e87a691:	00          	clr	d0
6e87a692:	fc 83 68 23 	movhu	d0,(60542368 <TYPE>)
6e87a696:	54 60 

6e87a698 <.L1^B1>:
6e87a698:	dc 9f e5 eb 	jmp	6e738c37 <BC_INIT>
6e87a69c:	ff 
6e87a69d:	00          	clr	d0
	...

6e87a6a0 <s2>:
6e87a6a0:	dd e9 ec eb 	call	6e739389 <BC_STATUS>,[],4
6e87a6a4:	ff 00 04 
6e87a6a7:	82          	mov	d0,d2
6e87a6a8:	2c 51 31    	mov	12625,d0
6e87a6ab:	90 00       	mov	0,a0
6e87a6ad:	04          	clr	d1
6e87a6ae:	dd bd 66 db 	call	6e630d6b <PRM_GET>,[d2,d3],12
6e87a6b2:	ff c0 0c 
6e87a6b5:	a0 00       	cmp	0,d0
6e87a6b7:	c9 08       	bne	6e87a6bf <.L1^B2>
6e87a6b9:	fc e2 ff 7f 	and	-32769,d2
6e87a6bd:	ff ff 

6e87a6bf <.L1^B2>:
6e87a6bf:	88          	mov	d2,d0
6e87a6c0:	dc ca ce fe 	jmp	6e86758a <UI_BACK>
6e87a6c4:	ff 
	...

6e87a6d0 <s3>:
6e87a6d0:	dd 48 1b e9 	call	6e70c218 <TYPE_GET>,[],0
6e87a6d4:	ff 00 00 
6e87a6d7:	a0 00       	cmp	0,d0
6e87a6d9:	c9 09       	bne	6e87a6e2 <.L1^B3>
6e87a6db:	80 02       	mov	2,d0
6e87a6dd:	dc f7 e8 eb 	jmp	6e738fd4 <R30_BACK>
6e87a6e1:	ff 

6e87a6e2 <.L1^B3>:
6e87a6e2:	fc a8 05 f5 	movbu	(6055f505 <TYPE+0x1d19d>),d0
6e87a6e6:	55 60 
6e87a6e8:	dc ec e8 eb 	jmp	6e738fd4 <R30_BACK>
6e87a6ec:	ff 
```
