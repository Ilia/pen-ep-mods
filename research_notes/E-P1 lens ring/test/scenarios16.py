"""Use the observed receiver CALL and the default and alternate E068 tables."""
import scenarios15
from scenarios14 import AV, TICKET


class Observed(scenarios15.Receive):
    label, caller = "P16 GT", 0x6F3BA231

    def reset_ui(self):
        super().reset_ui()
        self.put(AV + 92, 0)
        self.put(AV + 96, 0)


def build():
    s = scenarios15.build(Observed)
    s.ready(1, 62)
    s.run()
    s.put(AV + 64, 2)
    s.blocked(9)
    s.expect(TICKET + 12, 0x6F3C1153)
    s.expect(AV + 96, 0)

    s.ready(1, 62)
    s.run()
    s.put(AV + 92, 1)
    s.blocked(12)
    s.expect(TICKET + 4, 0x6F4B2BF8)
    s.expect(TICKET + 12, s.caller)
    s.expect(AV + 96, 41)
    s.put(AV + 92, 0)
    s.ui()
    s.expect(AV + 40, 0)

    s.ready(1, 62)
    s.run()
    s.ui()
    s.expect(AV + 96, 41)
    s.expect(TICKET, 3)
    s.expect(TICKET + 8, 0)
    s.expect(TICKET + 12, s.caller)
    s.expect(AV + 32, 4)
    s.expect(AV + 40, 1)
    return s
