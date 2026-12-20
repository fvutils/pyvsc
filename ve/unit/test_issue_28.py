'''
Issue #28: a coverpoint whose target is a callable returning a plain `Enum`
member, typed with `cp_t=vsc.enum_t(...)`, must bin the member it returns.
'''
from enum import Enum, IntEnum, auto

import vsc
from vsc_test_case import VscTestCase


class plain_e(Enum):
    A = auto()
    B = auto()


class int_e(IntEnum):
    A = auto()
    B = auto()


def _bins(idx=0):
    cp = vsc.get_coverage_report_model().covergroups[0].coverpoints[idx]
    return {b.name: b.count for b in cp.bins}


class TestIssue28(VscTestCase):

    def _check(self, e_t):
        @vsc.covergroup
        class cg_t(object):
            def __init__(self, b):
                super().__init__()
                self.cp = vsc.coverpoint(b, cp_t=vsc.enum_t(e_t))

        val = [e_t.A]
        cg = cg_t(lambda: val[0])
        cg.sample()
        self.assertEqual(cg.cp.get_coverage(), 50.0)
        self.assertEqual(_bins(), {"%s.A" % e_t.__name__: 1,
                                   "%s.B" % e_t.__name__: 0})
        val[0] = e_t.B
        cg.sample()
        self.assertEqual(cg.cp.get_coverage(), 100.0)

    def test_lambda_plain_enum(self):
        self._check(plain_e)

    def test_lambda_int_enum(self):
        self._check(int_e)

    def test_with_sample_plain_enum(self):
        @vsc.covergroup
        class cg_t(object):
            def __init__(self):
                self.with_sample(dict(b=vsc.enum_t(plain_e)))
                self.cp = vsc.coverpoint(self.b)

        cg = cg_t()
        cg.sample(plain_e.A)
        self.assertEqual(cg.cp.get_coverage(), 50.0)
        self.assertEqual(_bins(), {"plain_e.A": 1, "plain_e.B": 0})
