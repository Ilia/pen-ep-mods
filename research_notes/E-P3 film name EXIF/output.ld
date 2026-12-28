resume = 0x6e8d800d;
SECTIONS {
    .text 0x6e87a700 : { *(.text) }
    .tail 0x6e87a840 : { *(.tail) }
    ASSERT(SIZEOF(.text) <= 128, "overlaps names")
    ASSERT(SIZEOF(.tail) <= 192, "overlaps face menu")
}
