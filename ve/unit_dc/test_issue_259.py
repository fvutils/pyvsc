'''
Issue #259 on the dataclass front-end: a pull coverpoint that subscripts a
list sample argument reads the list passed to sample().
'''
import vsc
import vsc.dc as vdc
from dc_test_case import DcTestCase


def _bins():
    cp = vsc.get_coverage_report_model().covergroups[0].coverpoints[0]
    return {b.name: b.count for b in cp.bins}


class TestIssue259(DcTestCase):

    def test_const_index(self):
        @vdc.dataclass
        class cg_t(vdc.Covergroup):
            arr: list = vdc.sample_arg()
            cp: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                ref=lambda s: s.arr[0],
                bins=dict(low=vdc.bin((0, 50)), high=vdc.bin((51, 255))))

        cg = cg_t()
        for v in (10, 100, 200):
            cg.sample(arr=[v, 0, 0])
        self.assertEqual(_bins(), {"low": 1, "high": 2})

    def test_var_index(self):
        @vdc.dataclass
        class cg_t(vdc.Covergroup):
            arr: list = vdc.sample_arg()
            idx: int = vdc.sample_arg()
            cp: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                ref=lambda s: s.arr[s.idx],
                bins=dict(low=vdc.bin((0, 50)), high=vdc.bin((51, 255))))

        cg = cg_t()
        arr = [10, 100, 200]
        for i in range(3):
            cg.sample(arr=arr, idx=i)
        self.assertEqual(_bins(), {"low": 1, "high": 2})
