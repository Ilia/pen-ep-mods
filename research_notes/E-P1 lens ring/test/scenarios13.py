"""Control replies come from the E068 data-phase instructions in fake7.S."""
import scenarios12
from scenarios12 import L, SET


class PayloadSum(scenarios12.Rotation):
    label, on, off = "P13 GT", 0x12, 0x02
    wrong_on, wrong_off = 0x73, 0x63

    def submitted_ack(self, action):
        return self.on if action == SET else self.off

    def reply_byte(self, ack):
        if ack in (self.on, self.off):
            self.op("E16", L + 18, ack)
        else:
            super().reply_byte(ack)  # deliberately corrupt only negative fixtures


def build():
    return scenarios12.build(PayloadSum)
