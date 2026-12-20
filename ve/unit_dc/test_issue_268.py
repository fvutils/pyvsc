'''
Issue #268 on the dataclass front-end: an `iff` callable joining comparisons
with `&`, `|` or `^` gates sampling correctly.
'''
import vsc
import vsc.dc as vdc
from dc_test_case import DcTestCase

SAMPLES = [(5, 50), (20, 50), (20, 150), (5, 150)]


class TestIssue268(DcTestCase):

    def test_iff_bitwise_comparisons(self):
        bins = lambda: dict(a=vdc.bin((0, 255)))

        @vdc.dataclass
        class cg_t(vdc.Covergroup):
            x: int = vdc.sample_arg()
            y: int = vdc.sample_arg()
            cp_and: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(ref=lambda s: s.x,
                iff=lambda s: (s.x > 10) & (s.y < 100), bins=bins())
            cp_or: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(ref=lambda s: s.x,
                iff=lambda s: (s.x > 10) | (s.y < 100), bins=bins())
            cp_xor: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(ref=lambda s: s.x,
                iff=lambda s: (s.x > 10) ^ (s.y < 100), bins=bins())

        cg = cg_t()
        for x, y in SAMPLES:
            cg.sample(x=x, y=y)
        cps = vsc.get_coverage_report_model().covergroups[0].coverpoints
        hits = {cp.name: cp.bins[0].count for cp in cps}
        self.assertEqual(hits, dict(cp_and=1, cp_or=3, cp_xor=2))
