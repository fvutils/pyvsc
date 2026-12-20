"""#266: object-level rand_mode on a randobj (``obj.rand_mode = en``).

Before the fix, ``_int_rand_info`` was never created: the first assignment made
a plain attribute that did nothing, and later randomize_with() calls raised
AttributeError.

Semantics (SV ``obj.rand_mode(en)``, IEEE 1800-2017 18.8): applies to every
declared-rand field of the object, including nested rand_attr objects, which
are disabled as handles. The object's own constraints still apply. The getter
reports whether all of the object's declared-rand fields are enabled.
"""
import unittest

import vsc
from vsc.impl import ctor
from vsc.model.solver.dvsolve_backend import DvSolveBackend
from vsc_test_case import VscTestCase, requires_boolector


@vsc.randobj
class _Inner(object):
    def __init__(self):
        self.x = vsc.rand_uint8_t()


@vsc.randobj
class _OuterOn(object):
    """The issue's example."""
    def __init__(self):
        self.inner = vsc.rand_attr(_Inner())
        self.y = vsc.rand_uint8_t()

    def pre_randomize(self):
        with vsc.raw_mode():
            self.inner.rand_mode = True


@vsc.randobj
class _OuterOff(object):
    def __init__(self):
        self.inner = vsc.rand_attr(_Inner())
        self.y = vsc.rand_uint8_t()

    @vsc.constraint
    def y_c(self):
        self.y == self.inner.x + 1

    def pre_randomize(self):
        with vsc.raw_mode():
            self.inner.rand_mode = False


@vsc.randobj
class _InnerC(object):
    def __init__(self):
        self.x = vsc.rand_uint8_t()
        self.z = vsc.rand_uint8_t()

    @vsc.constraint
    def xz_c(self):
        self.z > self.x


class _Cases(object):
    backend = None

    def setUp(self):
        super().setUp()
        ctor.set_solver_backend(self.backend)
        self.addCleanup(ctor.set_solver_backend, None)

    def test_issue_example(self):
        item = _OuterOn()
        item.randomize()
        with self.assertRaises(vsc.SolveFailure):
            with item.randomize_with() as it:
                it.y.inside(vsc.rangelist((0, 10)))
                it.y.inside(vsc.rangelist((100, 200)))
        for _ in range(3):
            with item.randomize_with() as it:
                it.y.inside(vsc.rangelist((0, 10)))
            self.assertLessEqual(item.y, 10)

    def test_off_in_pre_randomize_holds_nested_fields(self):
        o = _OuterOff()
        o.inner.x = 41
        for _ in range(4):
            o.randomize()
            self.assertEqual(41, o.inner.x)
            self.assertEqual(42, o.y)

    def test_getter_and_reenable(self):
        o = _Inner()
        self.assertTrue(o.rand_mode)
        o.x = 9
        o.rand_mode = False
        self.assertFalse(o.rand_mode)
        for _ in range(3):
            o.randomize()
            self.assertEqual(9, o.x)
        o.rand_mode = True
        self.assertTrue(o.rand_mode)
        vals = set()
        for _ in range(5):
            o.randomize()
            vals.add(o.x)
        self.assertNotEqual({9}, vals)

    def test_object_constraints_still_apply(self):
        o = _InnerC()
        o.rand_mode = False
        o.x = 10
        o.z = 20
        o.randomize()
        self.assertEqual((10, 20), (o.x, o.z))
        o.z = 5
        with self.assertRaises(vsc.SolveFailure):
            o.randomize()


@requires_boolector
class TestIssue266Boolector(_Cases, VscTestCase):
    backend = "boolector"


@unittest.skipUnless(DvSolveBackend.available(), "needs dv-solve")
class TestIssue266DvSolve(_Cases, VscTestCase):
    backend = "dv-solve"


if __name__ == "__main__":
    unittest.main()
