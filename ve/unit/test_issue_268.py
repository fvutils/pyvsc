'''
Issue #268: a coverpoint `iff` that joins comparisons with `&`, `|` or `^`
must evaluate (no TypeError on ValueBool) and gate sampling correctly.
'''
import vsc
from vsc_test_case import VscTestCase

# (x, y) covering every truth pair of (x > 10, y < 100)
SAMPLES = [(5, 50), (20, 50), (20, 150), (5, 150)]


class TestIssue268(VscTestCase):

    def test_iff_bitwise_comparisons(self):
        @vsc.randobj
        class item_t:
            def __init__(self):
                self.x = vsc.rand_uint8_t()
                self.y = vsc.rand_uint8_t()

        @vsc.covergroup
        class cg_t:
            def __init__(self):
                self.with_sample(dict(it=item_t()))
                b = lambda: {"a": vsc.bin([0, 255])}
                self.cp_and = vsc.coverpoint(self.it.x,
                    iff=(self.it.x > 10) & (self.it.y < 100), bins=b())
                self.cp_or = vsc.coverpoint(self.it.x,
                    iff=(self.it.x > 10) | (self.it.y < 100), bins=b())
                self.cp_xor = vsc.coverpoint(self.it.x,
                    iff=(self.it.x > 10) ^ (self.it.y < 100), bins=b())

        cg = cg_t()
        item = item_t()
        for x, y in SAMPLES:
            item.x = x
            item.y = y
            cg.sample(item)

        hits = [cp.get_model().get_bin_hits(0)
                for cp in (cg.cp_and, cg.cp_or, cg.cp_xor)]
        self.assertEqual(hits, [1, 3, 2])

    def test_iff_comparison_and_integer(self):
        # A comparison combined with an integer is an integer operation
        # (True is 1): (x > 10) & n is nonzero only for odd n.
        @vsc.covergroup
        class cg_t:
            def __init__(self):
                self.with_sample(dict(x=vsc.uint8_t(), n=vsc.uint8_t()))
                self.cp = vsc.coverpoint(self.x,
                    iff=(self.x > 10) & self.n,
                    bins={"a": vsc.bin([0, 255])})

        cg = cg_t()
        for n in (2, 3, 4, 5):
            cg.sample(20, n)
        self.assertEqual(cg.cp.get_model().get_bin_hits(0), 2)
