"""#136: what pre_randomize() changes applies to the same randomize() call.

SV runs pre_randomize() before the solve. vdc loaded the instance into the
solve model first and called the hook during the solve, so set_rand_mode()
and field assignments made in pre_randomize took effect one call late.
"""
import unittest

import vsc.dc as vdc
from vsc.impl import ctor
from dc_test_case import DcTestCase, requires_boolector, requires_dvsolve


@vdc.dataclass
class _Off(vdc.RandClass):
    a: vdc.u16 = vdc.rand()
    b: vdc.u32 = vdc.rand()

    def pre_randomize(self):
        self.set_rand_mode("a", False)


@vdc.dataclass
class _On(vdc.RandClass):
    a: vdc.u16 = vdc.rand()

    def pre_randomize(self):
        self.set_rand_mode("a", True)


@vdc.dataclass
class _Lim(vdc.RandClass):
    lim: vdc.u8 = 0
    a: vdc.u8 = vdc.rand()

    @vdc.constraint
    def c(self):
        self.a < self.lim

    def pre_randomize(self):
        self.lim = 5


@vdc.dataclass
class _Inner(vdc.RandClass):
    x: vdc.u8 = vdc.rand()

    def pre_randomize(self):
        self.set_rand_mode("x", False)


@vdc.dataclass
class _Outer(vdc.RandClass):
    inner: _Inner = vdc.rand()
    y: vdc.u8 = vdc.rand()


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

    def test_on_in_pre_randomize_applies_first_call(self):
        o = _On()
        o.a = 7
        o.set_rand_mode("a", False)
        vals = set()
        for _ in range(5):
            o.randomize()
            vals.add(o.a)
        self.assertNotEqual({7}, vals)

    def test_value_set_in_pre_randomize_reaches_solver(self):
        o = _Lim()
        for _ in range(10):
            o.lim = 200
            o.randomize()
            self.assertEqual(5, o.lim)
            self.assertLess(o.a, 5)

    def test_nested_pre_randomize_rand_mode(self):
        o = _Outer()
        o.inner.x = 33
        for _ in range(4):
            o.randomize()
            self.assertEqual(33, o.inner.x)


@requires_boolector
class TestIssue136Boolector(_Cases, DcTestCase):
    backend = "boolector"


@requires_dvsolve
class TestIssue136DvSolve(_Cases, DcTestCase):
    backend = "dv-solve"


if __name__ == "__main__":
    unittest.main()
