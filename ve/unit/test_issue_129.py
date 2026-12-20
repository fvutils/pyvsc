"""Issue #129: a random-size list bounded by a non-random field wider than
16 bits raised "Max size for array ... exceeds 100000", because the maximum
size came from the field's width, not its value. The non-random field is a
constant during the solve, so its current value bounds the size.

Each case runs on every available back-end.
"""
import vsc
from vsc.impl import ctor
from vsc_test_case import VscTestCase
from test_issue_128 import _backends


class TestIssue129(VscTestCase):

    def tearDown(self):
        ctor.set_solver_backend(None)
        super().tearDown()

    def _on_backends(self, run):
        for name in _backends():
            with self.subTest(backend=name):
                ctor.set_solver_backend(name)
                run()

    def _cls(self, mk_bound):
        @vsc.randobj
        class C:
            def __init__(self):
                self.maxListSize = mk_bound()
                self.aList = vsc.randsz_list_t(vsc.uint32_t())

            @vsc.constraint
            def list_c(self):
                self.aList.size >= 1
                self.aList.size <= self.maxListSize
        return C

    def test_wide_nonrand_bound(self):
        for mk in (lambda: vsc.bit_t(17, 10), lambda: vsc.uint32_t(10),
                   lambda: vsc.uint64_t(10)):
            C = self._cls(mk)
            def run():
                o = C()
                for _ in range(10):
                    o.randomize()
                    self.assertTrue(1 <= len(o.aList) <= 10, len(o.aList))
            self._on_backends(run)

    def test_bound_on_left(self):
        @vsc.randobj
        class C:
            def __init__(self):
                self.n = vsc.uint32_t(6)
                self.aList = vsc.randsz_list_t(vsc.uint8_t())

            @vsc.constraint
            def list_c(self):
                self.aList.size > 0
                self.n >= self.aList.size

        def run():
            o = C()
            for _ in range(10):
                o.randomize()
                self.assertTrue(1 <= len(o.aList) <= 6)
        self._on_backends(run)

    def test_bound_changes_between_solves(self):
        C = self._cls(lambda: vsc.uint32_t(10))
        def run():
            o = C()
            o.randomize()
            o.maxListSize = 3
            for _ in range(10):
                o.randomize()
                self.assertTrue(1 <= len(o.aList) <= 3)
            o.maxListSize = 50
            sizes = set()
            for _ in range(30):
                o.randomize()
                self.assertTrue(1 <= len(o.aList) <= 50)
                sizes.add(len(o.aList))
            self.assertGreater(max(sizes), 3)
        self._on_backends(run)

    def test_bound_too_large_still_reported(self):
        C = self._cls(lambda: vsc.uint32_t(200000))
        def run():
            with self.assertRaisesRegex(Exception, "exceeds 100000"):
                C().randomize()
        self._on_backends(run)
