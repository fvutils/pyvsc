"""#266: rand_mode on a nested rand object (a RandClass-typed rand field).

``set_rand_mode("inner", False)`` used to be ignored: composite fields never
had their rand_mode applied to the solve model.

Semantics (SV ``var.rand_mode(0)`` on a rand object handle, IEEE 1800-2017
18.8 and 18.5.8): the nested object is not randomized. Its fields hold their
values, its constraints are not solved, and its pre/post_randomize hooks do not
run -- the same as declaring the field non-rand. The object-level form,
``set_rand_mode(None, False)``, disables every rand field of the object,
including nested objects.
"""
import unittest

import vsc.dc as vdc
from vsc.impl import ctor
from dc_test_case import DcTestCase, requires_boolector, requires_dvsolve

_hooks = []


@vdc.dataclass
class _Inner(vdc.RandClass):
    x: vdc.u8 = vdc.rand()

    @vdc.constraint
    def x_c(self):
        self.x < 10

    def pre_randomize(self):
        _hooks.append("pre")

    def post_randomize(self):
        _hooks.append("post")


@vdc.dataclass
class _Outer(vdc.RandClass):
    inner: _Inner = vdc.rand()
    y: vdc.u8 = vdc.rand()


@vdc.dataclass
class _OuterRef(vdc.RandClass):
    inner: _Inner = vdc.rand()
    y: vdc.u8 = vdc.rand()

    @vdc.constraint
    def y_c(self):
        self.y == self.inner.x + 1


@vdc.dataclass
class _OuterOn(vdc.RandClass):
    """The issue's example, in vdc."""
    inner: _Inner = vdc.rand()
    y: vdc.u8 = vdc.rand()

    def pre_randomize(self):
        self.set_rand_mode("inner", True)


@vdc.dataclass
class _OuterOff(vdc.RandClass):
    inner: _Inner = vdc.rand()
    y: vdc.u8 = vdc.rand()

    def pre_randomize(self):
        self.set_rand_mode("inner", False)


@vdc.dataclass
class _OuterArr(vdc.RandClass):
    elems: list[_Inner] = vdc.rand(size=3)
    y: vdc.u8 = vdc.rand()


class _Cases(object):
    backend = None

    def setUp(self):
        super().setUp()
        ctor.set_solver_backend(self.backend)
        self.addCleanup(ctor.set_solver_backend, None)
        del _hooks[:]

    def test_disabled_nested_object_holds(self):
        o = _Outer()
        o.inner.x = 50          # violates x_c: the constraint must not be solved
        o.set_rand_mode("inner", False)
        self.assertFalse(o.get_rand_mode("inner"))
        ys = set()
        for _ in range(5):
            o.randomize()
            self.assertEqual(50, o.inner.x)
            ys.add(o.y)
        self.assertGreater(len(ys), 1)
        self.assertEqual([], _hooks)

    def test_reenable_nested_object(self):
        o = _Outer()
        o.inner.x = 50
        o.set_rand_mode("inner", False)
        o.randomize()
        o.set_rand_mode("inner", True)
        xs = set()
        for _ in range(5):
            o.randomize()
            self.assertLess(o.inner.x, 10)
            xs.add(o.inner.x)
        self.assertGreater(len(xs), 1)
        self.assertEqual(["pre", "post"] * 5, _hooks)

    def test_object_level_form_disables_nested(self):
        o = _Outer()
        o.inner.x = 50
        o.y = 3
        o.set_rand_mode(None, False)
        for _ in range(3):
            o.randomize()
            self.assertEqual((50, 3), (o.inner.x, o.y))

    def test_shared_model_across_instances(self):
        # The solve model is shared per type: a disabled instance's nested
        # values must reach the solver, not the other instance's.
        on, off = _OuterRef(), _OuterRef()
        off.inner.x = 77
        off.set_rand_mode("inner", False)
        for _ in range(4):
            on.randomize()
            self.assertLess(on.inner.x, 10)
            self.assertEqual(on.inner.x + 1, on.y)
            off.randomize()
            self.assertEqual(77, off.inner.x)
            self.assertEqual(78, off.y)

    def test_off_in_pre_randomize(self):
        o = _OuterOff()
        o.inner.x = 50
        for _ in range(3):
            o.randomize()
            self.assertEqual(50, o.inner.x)

    def test_composite_array(self):
        o = _OuterArr()
        for i, e in enumerate(o.elems):
            e.x = 60 + i
        o.set_rand_mode("elems", False)
        for _ in range(3):
            o.randomize()
            self.assertEqual([60, 61, 62], [e.x for e in o.elems])
        o.set_rand_mode("elems", True)
        o.randomize()
        self.assertTrue(all(e.x < 10 for e in o.elems))

    def test_issue_example(self):
        item = _OuterOn()
        item.randomize()
        item.randomize()
        with self.assertRaises(vdc.SolveFailure):
            with item.randomize_with() as it:
                it.y < 10
                it.y > 100
        for _ in range(3):
            with item.randomize_with() as it:
                it.y < 10
            self.assertLess(item.y, 10)


@requires_boolector
class TestIssue266Boolector(_Cases, DcTestCase):
    backend = "boolector"


@requires_dvsolve
class TestIssue266DvSolve(_Cases, DcTestCase):
    backend = "dv-solve"


if __name__ == "__main__":
    unittest.main()
