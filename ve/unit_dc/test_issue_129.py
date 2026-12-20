"""Issue #129 on the dataclass front-end: a random-size list bounded by a
non-random 32-bit field needed ``max_size=``; without it the solve raised
"Max size for array ... exceeds 100000". The field is a constant during the
solve, so its current value bounds the size.

Each case runs on every available back-end.
"""
import vsc.dc as vdc
from vsc.impl import ctor
from dc_test_case import DcTestCase
from test_issue_128 import _backends


class TestIssue129(DcTestCase):

    def tearDown(self):
        ctor.set_solver_backend(None)
        super().tearDown()

    def test_nonrand_bound(self):
        @vdc.dataclass
        class S(vdc.RandClass):
            maxListSize: vdc.u32 = vdc.field(default=10)
            aList: list[vdc.u32] = vdc.rand()

            @vdc.constraint
            def c(self):
                len(self.aList) >= 1
                len(self.aList) <= self.maxListSize

        for name in _backends():
            with self.subTest(backend=name):
                ctor.set_solver_backend(name)
                self._check(S)

    def _check(self, S):
        s = S()
        for _ in range(10):
            s.randomize()
            self.assertTrue(1 <= len(s.aList) <= 10)
        s.maxListSize = 2
        for _ in range(10):
            s.randomize()
            self.assertTrue(1 <= len(s.aList) <= 2)
