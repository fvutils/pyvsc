"""#161 on the dataclass front-end: the triangle (a, b <= 60, a + b <= 50)
and the 1-D range example (solve_order(b, a), b == 0 -> a < 5, inline
a < 2**32 - 1). See ve/unit/test_issue_161.py for the statistics and the
Boolector cause; the Boolector tests are expected failures."""
import unittest

import vsc
import vsc.dc as vdc
from vsc.impl import ctor
from dc_test_case import DcTestCase, requires_boolector, requires_dvsolve

N_TRI = 600
N_1D = 300
CHI2_MAX = 25.0     # df=4: p < 1e-4 for a uniform sampler
NEW_RANGE = 0xFFFFFFFF    # 2**32 - 1 (the parser takes no wide `**`)


def _tri_expected():
    tot = sum(51 - a for a in range(51))
    groups = [range(0, 10), range(10, 20), range(20, 30), range(30, 40),
              range(40, 51)]
    return [sum(51 - a for a in g) / tot for g in groups]


@vdc.dataclass
class Tri(vdc.RandClass):
    a: vdc.u32 = vdc.rand()
    b: vdc.u32 = vdc.rand()

    @vdc.constraint
    def ab_c(self):
        self.a <= 60
        self.b <= 60
        self.a + self.b <= 50


@vdc.dataclass
class OneD(vdc.RandClass):
    a: vdc.u32 = vdc.rand()
    b: vdc.u1 = vdc.rand()

    @vdc.constraint
    def ab_c(self):
        vdc.solve_order(self.b, self.a)
        if self.b == 0:
            self.a < 5


class _Issue161(object):
    SOLVER = None

    def setUp(self):
        super().setUp()
        ctor.set_solver_backend(self.SOLVER)

    def tearDown(self):
        ctor.set_solver_backend(None)
        super().tearDown()

    def check_triangle(self):
        o = Tri()
        o.set_randstate(vsc.RandState.mkFromSeed(161))
        hist = [0] * 5
        for _ in range(N_TRI):
            o.randomize()
            self.assertLessEqual(o.a + o.b, 50)
            hist[min(o.a // 10, 4)] += 1
        exp = _tri_expected()
        c2 = sum((hist[i] - N_TRI * exp[i]) ** 2 / (N_TRI * exp[i])
                 for i in range(5))
        self.assertLess(c2, CHI2_MAX, "a-marginal %s, chi2 %.1f" % (hist, c2))

    def check_one_d(self):
        o = OneD()
        o.set_randstate(vsc.RandState.mkFromSeed(161))
        bins = [0] * 5
        for _ in range(N_1D):
            with o.randomize_with() as it:
                it.b == 0
                it.a < NEW_RANGE
            bins[o.a] += 1
        for v in bins:
            self.assertGreater(v, N_1D / 5 / 2, bins)
            self.assertLess(v, N_1D / 5 * 2, bins)


@requires_dvsolve
class TestIssue161DvSolve(_Issue161, DcTestCase):
    SOLVER = "dv-solve"

    def test_triangle_uniform(self):
        self.check_triangle()

    def test_range_bound_uniform(self):
        self.check_one_d()


@requires_boolector
class TestIssue161Boolector(_Issue161, DcTestCase):
    SOLVER = "boolector"

    # #161: the partsel swizzler is not uniform (ve/unit/test_issue_161.py).
    @unittest.expectedFailure
    def test_triangle_uniform(self):
        self.check_triangle()

    # #161: the partsel swizzler is not uniform (ve/unit/test_issue_161.py).
    @unittest.expectedFailure
    def test_range_bound_uniform(self):
        self.check_one_d()


if __name__ == "__main__":
    unittest.main()
