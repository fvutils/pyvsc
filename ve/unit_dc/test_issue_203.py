"""#203 on the dataclass front-end: ``unique`` over a random-size list whose
size is co-solved (size in 1..5, every element < size). See
ve/unit/test_issue_203.py; both APIs share ConstraintUniqueModel."""
import unittest

import vsc
import vsc.dc as vdc
from vsc.impl import ctor
from dc_test_case import DcTestCase, requires_boolector, requires_dvsolve

N = 200


@vdc.dataclass
class Plain(vdc.RandClass):
    l: list[vdc.u8] = vdc.rand(max_size=5)

    @vdc.constraint
    def c(self):
        0 < len(self.l) <= 5
        for x in self.l:
            x < len(self.l)
        vdc.unique(self.l)


@vdc.dataclass
class Ordered(vdc.RandClass):
    l: list[vdc.u8] = vdc.rand(max_size=5)

    @vdc.constraint
    def c(self):
        vdc.solve_order(len(self.l), self.l)
        0 < len(self.l) <= 5
        for x in self.l:
            x < len(self.l)
        vdc.unique(self.l)


class _Issue203(object):
    SOLVER = None

    def setUp(self):
        super().setUp()
        ctor.set_solver_backend(self.SOLVER)

    def tearDown(self):
        ctor.set_solver_backend(None)
        super().tearDown()

    def _sizes(self, cls):
        o = cls()
        o.set_randstate(vsc.RandState.mkFromSeed(203))
        hist = [0] * 6
        for _ in range(N):
            o.randomize()
            n = len(o.l)
            hist[n] += 1
            self.assertEqual(len(set(o.l)), n, "not unique: %s" % o.l)
            self.assertTrue(all(x < n for x in o.l), "element >= size: %s" % o.l)
        return hist

    def test_size_not_pinned(self):
        hist = self._sizes(Plain)
        self.assertEqual(hist[0], 0)
        self.assertLess(hist[5], N * 0.9, hist)
        self.assertGreaterEqual(sum(1 for h in hist[1:] if h > 0), 3, hist)

    def test_solve_order_size_first(self):
        hist = self._sizes(Ordered)
        self.assertEqual(hist[0], 0)
        for s in range(1, 6):
            self.assertGreater(hist[s], N / 5 / 2, hist)
            self.assertLess(hist[s], N / 5 * 2, hist)


@requires_boolector
class TestIssue203Boolector(_Issue203, DcTestCase):
    SOLVER = "boolector"


@requires_dvsolve
class TestIssue203DvSolve(_Issue203, DcTestCase):
    SOLVER = "dv-solve"


if __name__ == "__main__":
    unittest.main()
