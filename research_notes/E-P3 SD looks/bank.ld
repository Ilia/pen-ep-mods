ENTRY(_read_lut)
fw_open = 0x6e7b7518;
fw_read = 0x6e7b75d8;
fw_close = 0x6e7b7540;
_file = 0xaea78400;
native_update = 0x6e8d7b55;
native_through = 0x6e89b159;
delay = 0x6e6214fc;
terminate = 0x6e621518;
slot_index = 0x6ea7f60d;
slot_return = 0x6ea7f63d;
SECTIONS {
    .bank 0x6ea73800 : { *(.text*) *(.rodata*) }
    ASSERT(. <= 0x6ea74600, "bank overlaps worker")
    .worker 0x6ea74600 : { KEEP(*(.worker)) }
    ASSERT(. <= 0x6ea74700, "worker exceeds reservation")
    .mutable : { *(.data*) *(.bss*) *(COMMON) }
    ASSERT(SIZEOF(.mutable) == 0, "unexpected mutable bank storage")
}
