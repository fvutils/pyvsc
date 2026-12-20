"""#136: rand_mode set in pre_randomize applies to the same randomize() call.

SV semantics: pre_randomize() runs before the solve, so a rand_mode change made
there governs that call. pyvsc computed is_used_rand before calling
pre_randomize, so the change took effect one call late.
"""
import unittest

import vsc
from vsc.impl import ctor
from vsc.model.solver.dvsolve_backend import DvSolveBackend
from vsc_test_case import VscTestCase, requires_boolector


@vsc.randobj
class _Off(object):
    def __init__(self):
        self.a = vsc.rand_bit_t(16)
        self.b = vsc.rand_bit_t(20)

    def pre_randomize(self):
        with vsc.raw_mode():
            self.a.rand_mode = False


@vsc.randobj
class _OffConstrained(object):
    def __init__(self):
        self.a = vsc.rand_uint8_t()
        self.b = vsc.rand_uint8_t()

    @vsc.constraint
    def ab_c(self):
        self.b > self.a

    def pre_randomize(self):
        with vsc.raw_mode():
            self.a.rand_mode = False


@vsc.randobj
class _On(object):
    def __init__(self):
        self.a = vsc.rand_bit_t(16)

    def pre_randomize(self):
        with vsc.raw_mode():
            self.a.rand_mode = True


class _Cases(object):
    backend = None

    def setUp(self):
        super().setUp()
        ctor.set_solver_backend(self.backend)
        self.addCleanup(ctor.set_solver_backend, None)

    def test_off_in_pre_randomize_applies_first_call(self):
        o = _Off()
        o.a = 7
        bs = set()
        for _ in range(5):
            o.randomize()
            self.assertEqual(7, o.a)
            bs.add(o.b)
        self.assertGreater(len(bs), 1)

    def test_off_in_pre_randomize_randomize_with(self):
        o = _Off()
        o.a = 7
        for _ in range(5):
            with o.randomize_with() as it:
                it.b < 100
            self.assertEqual(7, o.a)
            self.assertLess(o.b, 100)

    def test_off_held_value_used_by_constraints(self):
        o = _OffConstrained()
        o.a = 200
        for _ in range(5):
            o.randomize()
            self.assertEqual(200, o.a)
            self.assertGreater(o.b, 200)

    def test_on_in_pre_randomize_applies_first_call(self):
        o = _On()
        o.a = 7
        with vsc.raw_mode():
            o.a.rand_mode = False
        vals = set()
        for _ in range(5):
            o.randomize()
            vals.add(o.a)
        self.assertNotEqual({7}, vals)


@requires_boolector
class TestIssue136Boolector(_Cases, VscTestCase):
    backend = "boolector"


@unittest.skipUnless(DvSolveBackend.available(), "needs dv-solve")
class TestIssue136DvSolve(_Cases, VscTestCase):
    backend = "dv-solve"


if __name__ == "__main__":
    unittest.main()
