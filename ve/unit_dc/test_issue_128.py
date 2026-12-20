"""Issue #128 on the dataclass front-end: membership in a list field.

- ``x in <empty list>`` never holds, so the solve fails; it used to be dropped.
- ``x not in <empty list>`` always holds; Boolector used to fail it.
- A reassigned list is used on the next solve.
- A 1000-entry list does not hit the recursion limit (it raised RecursionError
  in ExprBinModel.width()).

Each case runs on every available back-end.
"""
import vsc
import vsc.dc as vdc
from vsc.impl import ctor
from vsc.model.solver.backend import select_backend
from dc_test_case import DcTestCase


def _backends():
    out = []
    for name in ("boolector", "dv-solve"):
        try:
            if select_backend(name).available():
                out.append(name)
        except Exception:
            pass
    return out


class TestIssue128(DcTestCase):

    def tearDown(self):
        ctor.set_solver_backend(None)
        super().tearDown()

    def _on_backends(self, run):
        for name in _backends():
            with self.subTest(backend=name):
                ctor.set_solver_backend(name)
                run()

    def test_in_list(self):
        @vdc.dataclass
        class S(vdc.RandClass):
            avail: list[vdc.u16] = vdc.field(
                default_factory=lambda: list(range(0, 100)))
            sel: vdc.u16 = vdc.rand()

            @vdc.constraint
            def c(self):
                self.sel in self.avail

        def run():
            s = S()
            s.randomize()
            self.assertLess(s.sel, 100)
            s.avail = list(range(1000, 1100))
            for _ in range(5):
                s.randomize()
                self.assertTrue(1000 <= s.sel < 1100)
            s.avail = []
            with self.assertRaises(vsc.SolveFailure):
                s.randomize()
            s.avail = [3]
            s.randomize()
            self.assertEqual(s.sel, 3)
        self._on_backends(run)

    def test_not_in_empty_list(self):
        @vdc.dataclass
        class T(vdc.RandClass):
            avail: list[vdc.u16] = vdc.field(default_factory=list)
            sel: vdc.u16 = vdc.rand()

            @vdc.constraint
            def c(self):
                self.sel not in self.avail

        def run():
            t = T()
            seen = set()
            for _ in range(10):
                t.randomize()
                seen.add(t.sel)
            self.assertGreater(len(seen), 1)
        self._on_backends(run)

    def test_long_list(self):
        @vdc.dataclass
        class S(vdc.RandClass):
            avail: list[vdc.u16] = vdc.field(
                default_factory=lambda: list(range(0, 2000, 2)))
            sel: vdc.u16 = vdc.rand()
            other: vdc.u16 = vdc.rand()

            @vdc.constraint
            def c(self):
                self.sel in self.avail
                self.other not in self.avail
                self.other < 2000

        def run():
            s = S()
            for _ in range(3):
                s.randomize()
                self.assertEqual(s.sel % 2, 0)
                self.assertLess(s.sel, 2000)
                self.assertEqual(s.other % 2, 1)
        self._on_backends(run)
