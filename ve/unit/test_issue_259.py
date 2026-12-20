'''
Issue #259: array subscripts in a coverpoint over a `with_sample()` list
argument must read the list passed to sample().
'''
import vsc
from vsc_test_case import VscTestCase


def _bins():
    cp = vsc.get_coverage_report_model().covergroups[0].coverpoints[0]
    return {b.name: b.count for b in cp.bins}


BINS = lambda: {"low": vsc.bin([0, 50]), "high": vsc.bin([51, 255])}


class TestIssue259(VscTestCase):

    def test_const_index(self):
        @vsc.covergroup
        class cg_t():
            def __init__(self):
                self.with_sample(dict(arr=vsc.list_t(vsc.uint8_t(), sz=3)))
                self.cp = vsc.coverpoint(self.arr[0], bins=BINS())

        cg = cg_t()
        arr = vsc.list_t(vsc.uint8_t(), sz=3)
        for v in (10, 100, 200):
            arr[0] = v
            cg.sample(arr)
        self.assertEqual(_bins(), {"low": 1, "high": 2})

    def test_var_index(self):
        @vsc.covergroup
        class cg_t():
            def __init__(self):
                self.with_sample(dict(
                    arr=vsc.list_t(vsc.uint8_t(), sz=3),
                    idx=vsc.uint8_t()))
                self.cp = vsc.coverpoint(self.arr[self.idx], bins=BINS())

        cg = cg_t()
        arr = vsc.list_t(vsc.uint8_t(), sz=3)
        arr[0] = 10
        arr[1] = 100
        arr[2] = 200
        for i in range(3):
            cg.sample(arr, i)
        self.assertEqual(_bins(), {"low": 1, "high": 2})

    def test_new_list_each_sample(self):
        # A different list object on every sample
        @vsc.covergroup
        class cg_t():
            def __init__(self):
                self.with_sample(dict(arr=vsc.list_t(vsc.uint8_t(), sz=2)))
                self.cp = vsc.coverpoint(self.arr[1], bins=BINS())

        cg = cg_t()
        for v in (10, 100, 200):
            arr = vsc.list_t(vsc.uint8_t(), sz=2)
            arr[1] = v
            cg.sample(arr)
        self.assertEqual(_bins(), {"low": 1, "high": 2})

    def test_list_in_randobj(self):
        @vsc.randobj
        class item_t(object):
            def __init__(self):
                self.arr = vsc.rand_list_t(vsc.uint8_t(), sz=2)

        @vsc.covergroup
        class cg_t():
            def __init__(self):
                self.with_sample(dict(it=item_t()))
                self.cp = vsc.coverpoint(self.it.arr[1], bins=BINS())

        cg = cg_t()
        for v in (10, 100, 200):
            it = item_t()
            it.arr[1] = v
            cg.sample(it)
        self.assertEqual(_bins(), {"low": 1, "high": 2})
