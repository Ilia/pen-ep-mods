ENTRY(row_get)
prm_get = 0x6e630d6b;
prm_set = 0x6e630db8;
get_back = 0x6e85e1dd;
set_back = 0x6e85e230;
link_loop = 0x6e8fa685;
nodes = 0x6ea75b00;
SECTIONS {
    . = 0x6ea71000;
    .store : { *(.text*) }
    ASSERT(. <= 0x6ea71200, "E085 row store exceeds code space")
}
