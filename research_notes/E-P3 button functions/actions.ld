SET_HOOK   = 0x6e85bef9;
ENABLE     = 0x6e85beee;
STOCK_INIT = 0x6f060562;
INFO_GET   = 0x6e85e1d8;
GUI_SET    = 0x6f0fdbc4;
REFRESH    = 0x6f000af7;
PRM_SET    = 0x6e630db8;
DIAL       = 0x6e70fc08;
MEMORY {
    hook (rx) : ORIGIN = 0x6ea6ca00, LENGTH = 0x200
}
SECTIONS {
    .text : { *(.text) } > hook
}
