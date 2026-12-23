# #143 stub (E-P3): assembled listing

mn10300-elf-as desc.S; mn10300-elf-ld -T desc.ld; objdump -d (binutils 2.43.1). Spec: docs/specs/issue-143-e-p3-film-name-exif.md.

```
6e87a700 <s>:
6e87a700:	43 0c       	mov	a0,(12,sp)
6e87a702:	92          	mov	a0,a2
6e87a703:	97          	mov	a1,a3
6e87a704:	30 50 80    	mov	(8050 <PRM_GET-0x6e628d1b>),d0
6e87a707:	a0 00       	cmp	0,d0
6e87a709:	c9 51       	bne	6e87a75a <out>
6e87a70b:	fc cc 81 94 	mov	38017,d0
6e87a70f:	00 00 
6e87a711:	90 00       	mov	0,a0
6e87a713:	04          	clr	d1
6e87a714:	dd 57 66 db 	call	6e630d6b <PRM_GET>,[d2,d3],12
6e87a718:	ff c0 0c 
6e87a71b:	1c          	exthu	d0
6e87a71c:	28 9c       	add	-100,d0
6e87a71e:	a0 0a       	cmp	10,d0
6e87a720:	c6 3a       	bcc	6e87a75a <out>
6e87a722:	54          	asl2	d0
6e87a723:	54          	asl2	d0
6e87a724:	fc dc 80 a7 	mov	1854384000,a0
6e87a728:	87 6e 
6e87a72a:	f1 60       	add	d0,a0
6e87a72c:	f0 44       	movbu	(a0),d1
6e87a72e:	a5 00       	cmp	0,d1
6e87a730:	c8 2a       	beq	6e87a75a <out>
6e87a732:	fa d2 a8 05 	add	1448,a2
6e87a736:	8a 1f       	mov	31,d2
6e87a738:	8f 10       	mov	16,d3

6e87a73a <copy>:
6e87a73a:	f0 44       	movbu	(a0),d1
6e87a73c:	a5 00       	cmp	0,d1
6e87a73e:	c8 0c       	beq	6e87a74a <pad>
6e87a740:	f0 56       	movbu	d1,(a2)
6e87a742:	41          	inc	a0
6e87a743:	49          	inc	a2
6e87a744:	2a ff       	add	-1,d2
6e87a746:	2b ff       	add	-1,d3
6e87a748:	c9 f2       	bne	6e87a73a <copy>

6e87a74a <pad>:
6e87a74a:	85 20       	mov	32,d1

6e87a74c <.L1^B1>:
6e87a74c:	aa 00       	cmp	0,d2
6e87a74e:	c8 09       	beq	6e87a757 <end>
6e87a750:	f0 56       	movbu	d1,(a2)
6e87a752:	49          	inc	a2
6e87a753:	2a ff       	add	-1,d2
6e87a755:	ca f7       	bra	6e87a74c <.L1^B1>

6e87a757 <end>:
6e87a757:	04          	clr	d1
6e87a758:	f0 56       	movbu	d1,(a2)

6e87a75a <out>:
6e87a75a:	9d          	mov	a3,a1
6e87a75b:	2c 49 49    	mov	18761,d0
6e87a75e:	dc 04 d4 05 	jmp	6e8d7b62 <SER_BACK>
6e87a762:	00 
```
