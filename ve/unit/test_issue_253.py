'''
Issue #253: options and type_options are not honoured by coverage queries.

IEEE 1800-2017 19.7.1 / 19.11:
- get_inst_coverage() weights coverpoints and crosses by option.weight
- get_coverage() (type coverage) weights them by type_option.weight
- covergroup type_option.weight weights the type in the overall total
- an item with weight 0 does not contribute; option.at_least is the
  number of hits a bin needs to count as covered
pyvsc choice: if every item of a covergroup has weight 0, its coverage is
0% (as in the PyUCIS report); a covergroup with no items is 100%.
'''

import unittest
import vsc
from vsc_test_case import VscTestCase


class TestIssue253(VscTestCase):

    def test_coverpoint_option_weight_inst(self):
        @vsc.covergroup
        class cg_t(object):
            def __init__(self):
                self.with_sample(dict(a=vsc.uint8_t()))
                self.cp_heavy = vsc.coverpoint(self.a,
                    bins={"b1": vsc.bin(1)}, options=dict(weight=9))
                self.cp_light = vsc.coverpoint(self.a,
                    bins={"b2": vsc.bin(2)}, options=dict(weight=1))
                self.cp_zero = vsc.coverpoint(self.a,
                    bins={"b3": vsc.bin(3)}, options=dict(weight=0))

        cg = cg_t()
        cg.sample(1)
        self.assertEqual(cg.get_inst_coverage(), 90.0)
        # option.weight does not apply to type coverage; type weights are 1
        self.assertAlmostEqual(cg.get_coverage(), 100.0/3, places=3)

        # The report agrees with the live API
        report = vsc.get_coverage_report_model()
        self.assertAlmostEqual(report.covergroups[0].coverage, 100.0/3, places=3)
        self.assertEqual(report.covergroups[0].covergroups[0].coverage, 90.0)

    def test_coverpoint_type_option_weight(self):
        @vsc.covergroup
        class cg_t(object):
            def __init__(self):
                self.with_sample(dict(a=vsc.uint8_t()))
                self.cp_heavy = vsc.coverpoint(self.a,
                    bins={"b1": vsc.bin(1)}, type_options=dict(weight=9))
                self.cp_light = vsc.coverpoint(self.a,
                    bins={"b2": vsc.bin(2)}, type_options=dict(weight=1))
                self.cp_zero = vsc.coverpoint(self.a,
                    bins={"b3": vsc.bin(3)}, type_options=dict(weight=0))

        cg1 = cg_t()
        cg2 = cg_t()
        cg1.sample(1)
        self.assertEqual(cg1.get_coverage(), 90.0)
        self.assertEqual(cg2.get_coverage(), 90.0)
        # Instance weights are all 1
        self.assertAlmostEqual(cg1.get_inst_coverage(), 100.0/3, places=3)
        self.assertEqual(cg2.get_inst_coverage(), 0.0)

        report = vsc.get_coverage_report_model()
        self.assertEqual(report.covergroups[0].coverage, 90.0)
        self.assertEqual(report.coverage, 90.0)

    def _cross_weight_cg(self):
        @vsc.covergroup
        class cg_t(object):
            def __init__(self):
                self.with_sample(dict(a=vsc.uint8_t(), b=vsc.uint8_t()))
                self.cp_a = vsc.coverpoint(self.a,
                    bins={"a": vsc.bin_array([], 1, 2)},
                    options=dict(weight=0), type_options=dict(weight=0))
                self.cp_b = vsc.coverpoint(self.b,
                    bins={"b": vsc.bin_array([], 1, 2)},
                    options=dict(weight=0), type_options=dict(weight=0))
                self.cr = vsc.cross([self.cp_a, self.cp_b],
                    options=dict(weight=3), type_options=dict(weight=2))
                self.cp_c = vsc.coverpoint(self.a,
                    bins={"c": vsc.bin(7)},
                    options=dict(weight=1), type_options=dict(weight=2))

        cg = cg_t()
        cg.sample(1, 1)
        return cg

    def test_cross_weights(self):
        cg = self._cross_weight_cg()
        # cross 25% (1 of 4); cp_c 0%
        self.assertEqual(cg.get_inst_coverage(), 25.0*3/4)
        self.assertEqual(cg.get_coverage(), 25.0*2/4)

    # #253: pyvsc writes the cross weight to the UCIS database, but PyUCIS
    # CoverageReportBuilder.build_cross() does not read it back (every cross
    # has weight 1 in the report). Needs a PyUCIS fix.
    @unittest.expectedFailure
    def test_cross_weights_report(self):
        self._cross_weight_cg()
        report = vsc.get_coverage_report_model()
        self.assertEqual(report.covergroups[0].coverage, 25.0*2/4)
        self.assertEqual(report.covergroups[0].covergroups[0].coverage, 25.0*3/4)

    def test_all_zero_weights(self):
        @vsc.covergroup
        class cg_t(object):
            def __init__(self):
                self.with_sample(dict(a=vsc.uint8_t()))
                self.cp = vsc.coverpoint(self.a, bins={"b1": vsc.bin(1)},
                    options=dict(weight=0), type_options=dict(weight=0))

        cg = cg_t()
        cg.sample(1)
        self.assertEqual(cg.get_inst_coverage(), 0.0)
        self.assertEqual(cg.get_coverage(), 0.0)

    def test_covergroup_weight_does_not_cascade(self):
        # A covergroup-level weight weights the covergroup, not its coverpoints
        @vsc.covergroup
        class cg_t(object):
            def __init__(self):
                self.with_sample(dict(a=vsc.uint8_t()))
                self.options.weight = 0
                self.cp = vsc.coverpoint(self.a, bins={"b1": vsc.bin(1)})

        cg = cg_t()
        cg.sample(1)
        self.assertEqual(cg.get_inst_coverage(), 100.0)
        self.assertEqual(cg.get_coverage(), 100.0)

    def test_covergroup_type_option_weight_in_total(self):
        @vsc.covergroup
        class cg1_t(object):
            def __init__(self):
                self.with_sample(dict(a=vsc.uint8_t()))
                self.cp = vsc.coverpoint(self.a, bins={"b1": vsc.bin(1)})

        @vsc.covergroup
        class cg2_t(object):
            def __init__(self):
                self.with_sample(dict(a=vsc.uint8_t()))
                self.type_options.weight = 0
                self.cp = vsc.coverpoint(self.a, bins={"b1": vsc.bin(1)})

        @vsc.covergroup
        class cg3_t(object):
            def __init__(self):
                self.with_sample(dict(a=vsc.uint8_t()))
                self.cp = vsc.coverpoint(self.a, bins={"b1": vsc.bin(1)})

        c1 = cg1_t()
        c2 = cg2_t()
        c3 = cg3_t()
        # Post-construction (before sampling) settings are honoured too
        c3.type_options.weight = 3
        c3.options.weight = 5
        c1.sample(1)
        report = vsc.get_coverage_report_model()
        # cg1: 100% weight 1; cg2: excluded; cg3: 0% weight 3
        self.assertEqual(report.coverage, 25.0)
        cg3_r = [cg for cg in report.covergroups if cg.name == "cg3_t"][0]
        self.assertEqual(cg3_r.weight, 3)
        self.assertEqual(cg3_r.covergroups[0].weight, 5)

    def test_at_least(self):
        @vsc.covergroup
        class cg_t(object):
            def __init__(self):
                self.with_sample(dict(a=vsc.uint8_t(), b=vsc.uint8_t()))
                self.options.at_least = 2
                self.cp_a = vsc.coverpoint(self.a,
                    bins={"a": vsc.bin_array([], 1, 2)})
                self.cp_b = vsc.coverpoint(self.b,
                    bins={"b": vsc.bin_array([], 1, 2)},
                    options=dict(at_least=1))
                self.cr = vsc.cross([self.cp_a, self.cp_b])

        cg = cg_t()
        cg.sample(1, 1)
        # cp_a: no bin has 2 hits; cp_b: 1 of 2; cr: none
        self.assertEqual(cg.get_inst_coverage(), round(50.0/3, 4))
        cg.sample(1, 1)
        # cp_a: 1 of 2; cp_b: 1 of 2; cr: 1 of 4
        self.assertEqual(cg.get_inst_coverage(), round((50+50+25)/3, 4))
        self.assertEqual(cg.get_coverage(), cg.get_inst_coverage())

        report = vsc.get_coverage_report_model()
        self.assertAlmostEqual(report.covergroups[0].coverage,
                               cg.get_coverage(), places=3)
