"""#131 film-only test build: the live-view hook that triggers the SD look loader when the shared C image (#136, whose
`.lvhook` calls SD_BODY 0x6F1B300C) is not in the build. Never part of the whole 2.7 build: it ports xpn21 op 5 (replaced by
the SDK hook in 2.7) and reduces xpn21 op 430 (the peaking trampoline at 0x6F1B1F20) to the hook's replay, so `collect`
refuses it next to area_sa ("ported twice")."""
import struct

from port_ep2 import P2, Port, code_site

V = "V"
HOOK2, BACK2 = 0x6F559FF4, 0x6F559FFD          # #127 s4: the E-P2 live-view hook and its resume point
REPLAY = bytes.fromhex("004208fca430094760")  # clr d0; mov d0,(8,sp); mov (0x60470930),d0 (9 B, whole instructions)


def ports() -> list[Port]:
    if P2.at(HOOK2, 9) != REPLAY:
        raise ValueError("E-P2 live-view hook bytes changed")
    hook = code_site(5, HOOK2, V, "live-view hook -> the loader trampoline 0x6F1B3000 (film-only build)",
                     counterpart="E-P2 hook 0x6F559FF4 (#127 s4): the same three instructions, timeout cell 0x60470930")
    at = 0x6F1B1F20
    tail = REPLAY + b"\xdc" + struct.pack("<i", BACK2 - (at + 9))
    return [hook, Port(430, 0, at, tail, V, "the loader trampoline's return (0x6F1B1F20): replay of the hook's 9 bytes, "
                                            "jmp 0x6F559FFD (film-only build; in 2.7 the peaking trampoline is here)")]
