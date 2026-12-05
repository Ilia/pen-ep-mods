        .text
        .am33_2
base:
# NP: d0 != 0 unless P/A/S/M (65 == 0 and 168 == 0). call NP,[],4
NP:     mov 65,d0
        call getset,[d2,d3,a2,a3],20
        exthu d0
        cmp 0,d0
        bne 1f
        mov 168,d0
        call getset,[d2,d3,a2,a3],20
        exthu d0
1:      ret [],4
# H: LC up/down handler for transitions into the PICTURE MODE row (calls)
H:      add -4,sp
        call NP,[],4
        cmp 0,d0
        bne 2f
        add 4,sp
        jmp updown
2:      mov 4,d0
        ret [],4
# J: LC open handler (calls); skip the goto when the remembered item is 174 outside P/A/S/M
J:      add -4,sp
        call remem,[],4
        exthu d0
        cmp 174,d0
        bne 3f
        call NP,[],4
        cmp 0,d0
        bne 4f
3:      add 4,sp
        jmp open
4:      jmp openrest
        .set getset,   base + 0x6F394668 - 0x6F1B4300
        .set updown,   base + 0x6F3E346A - 0x6F1B4300
        .set remem,    base + 0x6F3B823A - 0x6F1B4300
        .set open,     base + 0x6F3E33C1 - 0x6F1B4300
        .set openrest, base + 0x6F3E33D9 - 0x6F1B4300
