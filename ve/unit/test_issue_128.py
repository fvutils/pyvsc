"""Issue #128: rangelists that change between solves, and the empty rangelist.

- ``vsc.rangelist()`` makes an empty rangelist (it used to raise).
- ``x.inside(<empty>)`` never holds (SV ``inside {}`` is false), so the solve
  fails; it used to be dropped (Boolector gave 0, dv-solve any value).
- ``x.not_inside(<empty>)`` always holds; Boolector used to fail it.
- Assigning a new rangelist to the attribute updates the one the constraints
  use; it used to be silently ignored.
- A long membership list does not hit the recursion limit.

Each case runs on every available back-end.
"""
import vsc
from vsc.impl import ctor
from vsc.model.solver.backend import select_backend
from vsc_test_case import VscTestCase


def _backends():
    out = []
    for name in ("boolector", "dv-solve"):
        try:
            if select_backend(name).available():
                out.append(name)
        except Exception:
            pass
    return out


class TestIssue128(VscTestCase):

    def tearDown(self):
        ctor.set_solver_backend(None)
        super().tearDown()

    def _on_backends(self, run):
        for name in _backends():
            with self.subTest(backend=name):
                ctor.set_solver_backend(name)
                run()

    def test_empty_rangelist_ctor(self):
        r = vsc.rangelist()
        self.assertEqual(len(r.range_l.rl), 0)
        r.append((1, 4))
        self.assertEqual(len(r.range_l.rl), 1)

    def test_inside_empty_fails(self):
        @vsc.randobj
        class C:
            def __init__(self):
                self.r = vsc.rangelist((0, 999))
                self.x = vsc.rand_uint8_t()

            @vsc.constraint
            def c(self):
                self.x.inside(self.r)

        def run():
            o = C()
            o.r.clear()
            with self.assertRaises(vsc.SolveFailure):
                o.randomize()
            # Filled again, it solves again.
            o.r.append((10, 12))
            o.randomize()
            self.assertIn(o.x, (10, 11, 12))
        self._on_backends(run)

    def test_inside_empty_ctor_fails(self):
        @vsc.randobj
        class C:
            def __init__(self):
                self.r = vsc.rangelist()
                self.x = vsc.rand_uint8_t()

            @vsc.constraint
            def c(self):
                self.x.inside(self.r)

        def run():
            with self.assertRaises(vsc.SolveFailure):
                C().randomize()
        self._on_backends(run)

    def test_not_inside_empty_holds(self):
        @vsc.randobj
        class C:
            def __init__(self):
                self.r = vsc.rangelist()
                self.x = vsc.rand_uint8_t()

            @vsc.constraint
            def c(self):
                self.x.not_inside(self.r)

        def run():
            o = C()
            seen = set()
            for _ in range(20):
                o.randomize()
                seen.add(int(o.x))
            self.assertGreater(len(seen), 1)
        self._on_backends(run)

    def test_inside_empty_list_fails(self):
        @vsc.randobj
        class C:
            def __init__(self):
                self.l = vsc.list_t(vsc.uint8_t())
                self.x = vsc.rand_uint8_t()

            @vsc.constraint
            def c(self):
                self.x.inside(self.l)

        def run():
            with self.assertRaises(vsc.SolveFailure):
                C().randomize()
        self._on_backends(run)

    def test_inside_empty_list_guarded(self):
        # The riscv-dv pattern: membership guarded by a size check.
        @vsc.randobj
        class C:
            def __init__(self):
                self.l = vsc.list_t(vsc.uint8_t())
                self.x = vsc.rand_uint8_t()

            @vsc.constraint
            def c(self):
                with vsc.if_then(self.l.size > 0):
                    self.x.inside(self.l)

        def run():
            o = C()
            o.randomize()
            o.l.append(7)
            o.l.append(9)
            for _ in range(5):
                o.randomize()
                self.assertIn(o.x, (7, 9))
        self._on_backends(run)

    def test_not_inside_empty_list_holds(self):
        @vsc.randobj
        class C:
            def __init__(self):
                self.l = vsc.list_t(vsc.uint8_t())
                self.x = vsc.rand_uint8_t()

            @vsc.constraint
            def c(self):
                self.x.not_inside(self.l)

        def run():
            C().randomize()
        self._on_backends(run)

    def test_reassign_rangelist(self):
        @vsc.randobj
        class C:
            def __init__(self):
                self.r = vsc.rangelist((0, 999))
                self.x = vsc.rand_uint16_t()

            @vsc.constraint
            def c(self):
                self.x.inside(self.r)

        def run():
            o = C()
            o.randomize()
            self.assertLessEqual(o.x, 999)
            o.r = vsc.rangelist((1000, 1999))
            for _ in range(10):
                o.randomize()
                self.assertTrue(1000 <= o.x <= 1999, o.x)
            # A plain list of values/ranges works too.
            o.r = [5, (20, 21)]
            for _ in range(10):
                o.randomize()
                self.assertIn(o.x, (5, 20, 21))
            with self.assertRaises(TypeError):
                o.r = 3.5
        self._on_backends(run)

    def test_long_rangelist(self):
        @vsc.randobj
        class C:
            def __init__(self):
                self.r = vsc.rangelist(*range(0, 2000, 2))
                self.l = vsc.list_t(vsc.uint16_t(), init=list(range(1, 2001, 2)))
                self.x = vsc.rand_uint16_t()
                self.y = vsc.rand_uint16_t()
                self.z = vsc.rand_uint16_t()

            @vsc.constraint
            def c(self):
                self.x.inside(self.r)
                self.y.inside(self.l)
                self.z.not_inside(self.r)
                self.z < 2000

        def run():
            o = C()
            for _ in range(3):
                o.randomize()
                self.assertEqual(o.x % 2, 0)
                self.assertLess(o.x, 2000)
                self.assertEqual(o.y % 2, 1)
                self.assertEqual(o.z % 2, 1)
        self._on_backends(run)
