ENTRY(tick)
loader = 0x6ea77000;
getter = 0x6e630d6b;
info_get = 0x6e85e1d8;
resume = 0x6e8904c9;
_active = 0x6ea75000;
_previous = 0x6ea75004;
_meter = 0x6ea75008;
_adc = 0x6ea7500c;
_battery = 0x6ea75010;
_percent_visible = 0x6ea7501c;
_percent_enabled = 0x6ea7501d;
_marks = 0x6ea75020;
after_start = 0x6e733de3;
after_tick = 0x6e734376;
get_source = 0x6e734fcb;
get_class = 0x6e86b820;
after_mark = 0x6ebc88cb;
SECTIONS {
    . = 0x6ea6d000;
    .overlay : { *(.text*) *(.rodata*) }
    ASSERT(. <= 0x6ea71000, "E085 overlay overlaps the menu hooks")
    .mutable : { *(.data*) *(.bss*) *(COMMON) }
    ASSERT(SIZEOF(.mutable) == 0, "unexpected overlay state")
}
