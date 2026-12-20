'''
Issue #253 (dataclass front-end): coverpoint/cross options and type_options.

IEEE 1800-2017 19.7.1 / 19.11: get_inst_coverage() weights coverpoints and
crosses by option.weight, get_coverage() by type_option.weight; option.at_least
is the number of hits a bin needs to count as covered. If every item has
weight 0 the coverage is 0% (pyvsc choice, as in the PyUCIS report).
'''

import vsc
import vsc.dc as vdc
from dc_test_case import DcTestCase


class TestIssue253(DcTestCase):

    def test_coverpoint_option_weight_inst(self):
        @vdc.dataclass
        class cg_t(vdc.Covergroup):
            heavy: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                bins=dict(b=vdc.bin(1)), options=dict(weight=9))
            light: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                bins=dict(b=vdc.bin(2)), options=dict(weight=1))
            zero: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                bins=dict(b=vdc.bin(3)), options=dict(weight=0))

        cg = cg_t()
        cg.sample(heavy=1, light=0, zero=0)
        self.assertEqual(cg.get_inst_coverage(), 90.0)
        # option.weight does not apply to type coverage; type weights are 1
        self.assertAlmostEqual(cg.get_coverage(), 100.0/3, places=3)

        report = vsc.get_coverage_report_model()
        self.assertAlmostEqual(report.covergroups[0].coverage, 100.0/3, places=3)
        self.assertEqual(report.covergroups[0].covergroups[0].coverage, 90.0)

    def test_coverpoint_type_option_weight(self):
        @vdc.dataclass
        class cg_t(vdc.Covergroup):
            heavy: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                bins=dict(b=vdc.bin(1)), type_options=dict(weight=9))
            light: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                bins=dict(b=vdc.bin(2)), type_options=dict(weight=1))
            zero: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                bins=dict(b=vdc.bin(3)), type_options=dict(weight=0))

        cg1 = cg_t()
        cg2 = cg_t()
        cg1.sample(heavy=1, light=0, zero=0)
        self.assertEqual(cg1.get_coverage(), 90.0)
        self.assertEqual(cg2.get_coverage(), 90.0)
        self.assertAlmostEqual(cg1.get_inst_coverage(), 100.0/3, places=3)
        self.assertEqual(cg2.get_inst_coverage(), 0.0)

        report = vsc.get_coverage_report_model()
        self.assertEqual(report.covergroups[0].coverage, 90.0)

    def test_cross_weights(self):
        @vdc.dataclass
        class cg_t(vdc.Covergroup):
            a: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                bins=dict(a=vdc.bin_array([], 1, 2)),
                options=dict(weight=0), type_options=dict(weight=0))
            b: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                bins=dict(b=vdc.bin_array([], 1, 2)),
                options=dict(weight=0), type_options=dict(weight=0))
            axb: vdc.Cross = vdc.cross(lambda s: s.a, lambda s: s.b,
                options=dict(weight=3), type_options=dict(weight=2))
            c: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                bins=dict(c=vdc.bin(7)),
                options=dict(weight=1), type_options=dict(weight=2))

        cg = cg_t()
        cg.sample(a=1, b=1, c=0)
        # cross 25% (1 of 4); c 0%
        self.assertEqual(cg.get_inst_coverage(), 25.0*3/4)
        self.assertEqual(cg.get_coverage(), 25.0*2/4)

    def test_all_zero_weights(self):
        @vdc.dataclass
        class cg_t(vdc.Covergroup):
            a: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                bins=dict(b=vdc.bin(1)),
                options=dict(weight=0), type_options=dict(weight=0))

        cg = cg_t()
        cg.sample(a=1)
        self.assertEqual(cg.get_inst_coverage(), 0.0)
        self.assertEqual(cg.get_coverage(), 0.0)

    def test_invalid_type_option(self):
        @vdc.dataclass
        class cg_t(vdc.Covergroup):
            a: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                bins=dict(b=vdc.bin(1)), type_options=dict(at_least=2))

        with self.assertRaises(AttributeError):
            cg_t()

    def test_at_least(self):
        @vdc.dataclass
        class cg_t(vdc.Covergroup):
            a: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                bins=dict(a=vdc.bin_array([], 1, 2)), options=dict(at_least=2))
            b: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
                bins=dict(b=vdc.bin_array([], 1, 2)))

        cg = cg_t()
        cg.sample(a=1, b=1)
        self.assertEqual(cg.get_inst_coverage(), 25.0)
        cg.sample(a=1, b=1)
        self.assertEqual(cg.get_inst_coverage(), 50.0)
        self.assertEqual(cg.get_coverage(), 50.0)

        report = vsc.get_coverage_report_model()
        self.assertEqual(report.covergroups[0].coverage, 50.0)
