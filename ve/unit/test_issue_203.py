"""#203: ``unique`` over a random-size list whose size is co-solved.

The issue's class: size in 1..5, ``foreach: it < l.size`` and ``unique(l)``.
Every size 1..5 has solutions; ``solve_order(l.size, l)`` picks the size
first, so the sizes should then be about uniform, as in SystemVerilog.

Boolector used to make all max-size (5) pre-allocated elements distinct,
including the ones past the size, so only size 5 was satisfiable. The
unique constraint now guards each element by ``k < size``
(ConstraintUniqueModel._add_list_elems). dv-solve has the same guard
(DvSolveExprTranslator.visit_constraint_unique).
"""
import unittest

import vsc
from vsc.impl import ctor
from vsc.model.solver.dvsolve_backend import DvSolveBackend
from vsc_test_case import VscTestCase, requires_boolector

N = 200


def _mk(order):
    @vsc.randobj
    class C(object):
        def __init__(self):
            self.l = vsc.randsz_list_t(vsc.uint8_t())

        @vsc.constraint
        def l_c(self):
            if order:
                vsc.solve_order(self.l.size, self.l)
            self.l.size > 0
            self.l.size <= 5
            with vsc.foreach(self.l, it=True) as it:
                it < self.l.size
            vsc.unique(self.l)
    return C()


class _Issue203(object):
    SOLVER = None

    def setUp(self):
        super().setUp()
        ctor.set_solver_backend(self.SOLVER)

    def tearDown(self):
        ctor.set_solver_backend(None)
        super().tearDown()

    def _sizes(self, order):
        o = _mk(order)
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
        hist = self._sizes(False)
        self.assertEqual(hist[0], 0)
        # Larger sizes have more solutions, so they are drawn more often, but
        # the size must not be pinned to 5.
        self.assertLess(hist[5], N * 0.9, hist)
        self.assertGreaterEqual(sum(1 for h in hist[1:] if h > 0), 3, hist)

    def test_solve_order_size_first(self):
        hist = self._sizes(True)
        self.assertEqual(hist[0], 0)
        for s in range(1, 6):
            # Uniform would be N/5 = 40 each.
            self.assertGreater(hist[s], N / 5 / 2, hist)
            self.assertLess(hist[s], N / 5 * 2, hist)


@requires_boolector
class TestIssue203Boolector(_Issue203, VscTestCase):
    SOLVER = "boolector"


@unittest.skipUnless(DvSolveBackend.available(), "needs dv-solve")
class TestIssue203DvSolve(_Issue203, VscTestCase):
    SOLVER = "dv-solve"


if __name__ == "__main__":
    unittest.main()
