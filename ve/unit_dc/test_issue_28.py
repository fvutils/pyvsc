'''
Issue #28 on the dataclass front-end: a coverpoint over a plain `Enum`
bins the sampled member (push and pull coverpoints). vdc names enum bins by
member name ("A"); the classic front-end uses "plain_e.A".
'''
from enum import Enum, auto

import vsc
import vsc.dc as vdc
from dc_test_case import DcTestCase


class plain_e(Enum):
    A = auto()
    B = auto()


def _bins():
    cp = vsc.get_coverage_report_model().covergroups[0].coverpoints[0]
    return {b.name: b.count for b in cp.bins}


class TestIssue28(DcTestCase):

    def test_push_plain_enum(self):
        @vdc.dataclass
        class cg_t(vdc.Covergroup):
            b: vdc.Coverpoint[plain_e] = vdc.coverpoint()

        cg = cg_t()
        cg.sample(plain_e.A)
        self.assertEqual(cg.b.get_coverage(), 50.0)
        self.assertEqual(_bins(), {"A": 1, "B": 0})
        cg.sample(plain_e.B)
        self.assertEqual(cg.b.get_coverage(), 100.0)

    def test_pull_plain_enum(self):
        @vdc.dataclass
        class cg_t(vdc.Covergroup):
            v: plain_e = vdc.sample_arg()
            b: vdc.Coverpoint[plain_e] = vdc.coverpoint(ref=lambda s: s.v)

        cg = cg_t()
        cg.sample(v=plain_e.A)
        self.assertEqual(cg.b.get_coverage(), 50.0)
        self.assertEqual(_bins(), {"A": 1, "B": 0})
