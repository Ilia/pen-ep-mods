# E-P3 (E085 1.6) #142: the look's vignette in every ART slot, through the stock "Add Pin-Hole Effect" stage.
# Sites jump here (vignette_ops.py); .text = 0x6EA7D800. VTAB[k] (k = Picture Mode value - 100) = the slot's gain table,
# 0 = the look has no vignette. Slot 105 (Pin Hole) always has one: its stage runs in stock whatever the flags say.
        .am33_2
        .text
        .globl  S1, S2, S3, W, T1, T2, F, VTAB, STOCK

# F: a1 = still record. Sets the effect master (+15590) and pin-hole (+15592) bytes when the slot's look has a vignette.
# With the master off, the other effects' bytes are cleared first, so nothing the user switched off comes on.
F:      clr     d0
        movbu   (14947,a1),d0
        add     -100,d0
        cmp     9,d0
        bhi     9f
        cmp     5,d0
        beq     9f
        asl2    d0
        mov     VTAB,a0
        mov     (d0,a0),d0
        cmp     0,d0
        beq     9f
        movbu   (15590,a1),d1
        cmp     1,d1
        beq     1f
        clr     d0
        movbu   d0,(15591,a1)
        movbu   d0,(15593,a1)
        movbu   d0,(15594,a1)
        movbu   d0,(15595,a1)
1:      mov     1,d0
        movbu   d0,(15590,a1)
        movbu   d0,(15592,a1)
9:      retf    [],0

# S1: still record filled (0x6E79402B, record d2)      S2: RAW edit record filled (0x6EB5BADA, record a2)
S1:     mov     d2,a0
        movbu   d0,(15595,a0)
        mov     d2,a1
        call    F,[],0
        jmp     S1_RET
S2:     mov     d2,a0
        movbu   d0,(a0)
        mov     a2,a1
        call    F,[],0
        mov     17601,d0
        jmp     S2_RET

# S3: ART bracketing, one filter's values copied into the record (0x6E8E2DBE, record a0). The two bytes come from the
# settings again: the copied ones carry the base filter's look.
S3:     movbu   d0,(15595,a0)
        add     -12,sp
        mov     a0,(4,sp)
        mov     25089,d0
        mov     0,a0
        clr     d1
        call    GETPRM,[d2,d3],12
        mov     (4,sp),a0
        movbu   d0,(15590,a0)
        mov     25041,d0
        mov     0,a0
        clr     d1
        call    GETPRM,[d2,d3],12
        mov     (4,sp),a1
        movbu   d0,(15592,a1)
        call    F,[],0
        add     12,sp
        ret     [d2,a2],8

# W: capture buffer plan (0x6E8E61E4; d2 = effect master setting, d3 = Picture Mode value): a vignette look is planned
# like a filter with an effect.
W:      extbu   d2
        cmp     0,d2
        bne     1f
        mov     d3,d0
        add     -100,d0
        cmp     9,d0
        bhi     2f
        asl2    d0
        mov     VTAB,a0
        mov     (d0,a0),d0
        cmp     0,d0
        beq     2f
1:      jmp     W_HEAVY
2:      jmp     W_NEXT

# T1 / T2: the two still map builds, instead of 0x6E74421A: `call Tn,[d2,d3,a2],28`, a0 = map struct; stage object at
# the caller's (4,sp) (T1, main image) or a2 (T2, preview). Then the stock body with the slot's table.
T1:     mov     (32,sp),a1
        bra     1f
T2:     mov     a2,a1
1:      mov     (76,a1),a1
        clr     d0
        movbu   (14947,a1),d0
        add     -100,d0
        cmp     9,d0
        bhi     2f
        asl2    d0
        mov     VTAB,a1
        mov     (d0,a1),d1
        mov     d1,a1
        cmp     0,d1
        bne     3f
2:      mov     STOCK,a1
3:      mov     a1,(12,sp)
BODY:   .incbin "body.bin"
        mov     (12,sp),a1
        call    BUILD,[d2,d3,a2,a3],80
        exthu   d0
        ret     [d2,d3,a2],28

        .balign 4
VTAB:   .long   0, 0, 0, 0, 0, SLOT105, 0, 0, 0, 0
STOCK:  .incbin "stock.bin"
SLOTS:  .fill   10 * 128, 1, 0xFF
