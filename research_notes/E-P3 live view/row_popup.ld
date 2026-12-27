ENTRY(show)
context = 0x6f0a1167;
after_show = 0x6f0cb6c6;
stock_up = 0x6f0cb746;
stock_down = 0x6f0cb798;
notify = 0x6f0cb77a;
stock_save = 0x6f0cb7ea;
gui_set = 0x6f0fdbc4;
info_get = 0x6e85e1d8;
after_up = 0x6f0cb721;
after_down = 0x6f0cb728;
after_save = 0x6f0cb736;
SECTIONS {
    . = 0x6ea71200;
    .popup : { *(.text*) *(.rodata*) }
    ASSERT(. <= 0x6ea71700, "E085 popup exceeds code space")
    .mutable : { *(.data*) *(.bss*) *(COMMON) }
    ASSERT(SIZEOF(.mutable) == 0, "unexpected popup state")
}
