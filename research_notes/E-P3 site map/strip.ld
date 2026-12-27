window = 0x6ea7e800;
source = 0x6ea7e850;
LOOKUP_BACK = 0x6f0b735c;
PRIMARY_BACK = 0x6f0b35d5;
SECONDARY_BACK = 0x6f0c0ec0;
ALIAS = 0x6ea7e3ec;
NATIVE_43 = 0x6effbc02;
NATIVE_CODE = 0x6effbbef;
SAVE_ITEM = 0x6effbc40;
NATIVE_ITEM = 0x6f0468a6;
SHOW_ITEM = 0x6f0468c4;
MEMORY {
    strip (rx) : ORIGIN = 0x6ea7e900, LENGTH = 0x220
}
SECTIONS { .text : { *(.text) } > strip }
