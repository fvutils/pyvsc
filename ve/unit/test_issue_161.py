"""#161: distribution of a co-constrained pair, and of a range-bounded field.

1. The reporter's triangle: a, b <= 60 and a + b <= 50 (1326 solutions).
   A uniform draw over the solutions gives P(a) = (51 - a) / 1326. The test
   groups a into five bins and checks a chi-square against that marginal
   (df = 4; a uniform sampler gives about 4, Boolector gives over 100).
2. The 1-D example from the 2024 comment: solve_order(b, a), b == 0 -> a < 5,
   and an inline a < 2**32 - 1. With b == 0 forced, a is uniform over 0..4.
   Boolector puts most of the draws on a == 4.

dv-solve samples uniformly. Boolector's partsel swizzler draws a target in
the field's static bound and forces it bit-slice by bit-slice; slices that
conflict are dropped and the solver fills them in, which is the bias. The
Boolector tests are expected failures until that is reworked (see
issue-triage/bugs/solver.md).
"""
import unittest

import vsc
from vsc.impl import ctor
from vsc.model.solver.dvsolve_backend import DvSolveBackend
from vsc_test_case import VscTestCase, requires_boolector

N_TRI = 600
N_1D = 300
CHI2_MAX = 25.0     # df=4: p < 1e-4 for a uniform sampler


def _tri_expected():
    tot = sum(51 - a for a in range(51))
    groups = [range(0, 10), range(10, 20), range(20, 30), range(30, 40),
              range(40, 51)]
    return [sum(51 - a for a in g) / tot for g in groups]


@vsc.randobj
class Tri(object):
    def __init__(self):
        self.a = vsc.rand_bit_t(32)
        self.b = vsc.rand_bit_t(32)

    @vsc.constraint
    def ab_c(self):
        self.a <= 60
        self.b <= 60
        self.a + self.b <= 50


@vsc.randobj
class OneD(object):
    def __init__(self):
        self.a = vsc.rand_bit_t(32)
        self.b = vsc.rand_bit_t(1)

    @vsc.constraint
    def ab_c(self):
        vsc.solve_order(self.b, self.a)
        with vsc.implies(self.b == 0):
            self.a < 5


class _Issue161(object):
    SOLVER = None

    def setUp(self):
        super().setUp()
        ctor.set_solver_backend(self.SOLVER)

    def tearDown(self):
        ctor.set_solver_backend(None)
        super().tearDown()

    def _triangle_chi2(self):
        o = Tri()
        o.set_randstate(vsc.RandState.mkFromSeed(161))
        hist = [0] * 5
        for _ in range(N_TRI):
            o.randomize()
            self.assertLessEqual(o.a + o.b, 50)
            hist[min(o.a // 10, 4)] += 1
        exp = _tri_expected()
        return sum((hist[i] - N_TRI * exp[i]) ** 2 / (N_TRI * exp[i])
                   for i in range(5)), hist

    def _one_d_bins(self):
        o = OneD()
        o.set_randstate(vsc.RandState.mkFromSeed(161))
        bins = [0] * 5
        for _ in range(N_1D):
            with o.randomize_with() as it:
                it.b == 0
                it.a < 2**32 - 1
            bins[o.a] += 1
        return bins

    def check_triangle(self):
        c2, hist = self._triangle_chi2()
        self.assertLess(c2, CHI2_MAX, "a-marginal %s, chi2 %.1f" % (hist, c2))

    def check_one_d(self):
        bins = self._one_d_bins()
        # Uniform is 60 per value; Boolector gives ~260 on a == 4.
        for v in bins:
            self.assertGreater(v, N_1D / 5 / 2, bins)
            self.assertLess(v, N_1D / 5 * 2, bins)


@unittest.skipUnless(DvSolveBackend.available(), "needs dv-solve")
class TestIssue161DvSolve(_Issue161, VscTestCase):
    SOLVER = "dv-solve"

    def test_triangle_uniform(self):
        self.check_triangle()

    def test_range_bound_uniform(self):
        self.check_one_d()


@requires_boolector
class TestIssue161Boolector(_Issue161, VscTestCase):
    SOLVER = "boolector"

    # #161: the partsel swizzler is not uniform (see module docstring).
    @unittest.expectedFailure
    def test_triangle_uniform(self):
        self.check_triangle()

    # #161: the partsel swizzler is not uniform (see module docstring).
    @unittest.expectedFailure
    def test_range_bound_uniform(self):
        self.check_one_d()


if __name__ == "__main__":
    unittest.main()
