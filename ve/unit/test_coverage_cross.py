'''
Created on Mar 13, 2021

@author: mballance
'''
from vsc_test_case import VscTestCase
from enum import IntEnum, IntFlag, Flag, auto, Enum
import vsc
from vsc_test_case import VscTestCase
import random


class TestCoverageCross(VscTestCase):

    def test_cross_samples_all_matching_bins(self):
        @vsc.covergroup
        class Cg:
            def __init__(self):
                self.with_sample(dict(a=vsc.uint8_t(), b=vsc.uint8_t()))
                self.cp_a = vsc.coverpoint(self.a, bins={
                    "bit0": vsc.wildcard_bin("0b???????1"),
                    "bit1": vsc.wildcard_bin("0b??????1?"),
                })
                self.cp_b = vsc.coverpoint(self.b, bins={
                    "low": vsc.bin([0, 7]),
                    "three": vsc.bin(3),
                })
                self.ab = vsc.cross([self.cp_a, self.cp_b])

        cg = Cg()
        cg.sample(3, 3)   # Both bins match on both axes.
        cg.sample(1, 3)   # Only bit0 matches on the first axis.
        cg.sample(3, 10)  # No bin matches on the second axis.
        cross = cg.ab.model
        hits = {cross.get_bin_name(i): cross.get_bin_hits(i)
                for i in range(cross.get_n_bins())}
        self.assertEqual(hits, {
            "<bit0,low>": 2, "<bit0,three>": 2,
            "<bit1,low>": 1, "<bit1,three>": 1,
        })

    def test_cross_samples_overlapping_bin_array(self):
        @vsc.covergroup
        class Cg:
            def __init__(self):
                self.with_sample(dict(a=vsc.uint8_t(), b=vsc.uint8_t()))
                self.cp_a = vsc.coverpoint(self.a, bins={
                    "r": vsc.bin_array([2], [0, 7], [4, 11]),
                })
                self.cp_b = vsc.coverpoint(self.b, bins={"y": vsc.bin([0, 7])})
                self.ab = vsc.cross([self.cp_a, self.cp_b])

        cg1 = Cg()
        cg2 = Cg()
        cg1.sample(5, 1)  # 5 falls in both array ranges.
        cg2.sample(5, 1)
        for cross in (cg1.ab.model, cg1.get_model().type_cg.cross_l[0]):
            hits = {cross.get_bin_name(i): cross.get_bin_hits(i)
                    for i in range(cross.get_n_bins())}
            expected = 1 if cross is cg1.ab.model else 2
            self.assertEqual(hits, {"<r[0],y>": expected, "<r[1],y>": expected})

    def test_cross_coverpoint_iff_blocks_hit(self):
        @vsc.covergroup
        class Cg:
            def __init__(self):
                self.with_sample(dict(
                    a=vsc.uint8_t(), b=vsc.uint8_t(), en=vsc.bit_t()))
                self.cp_a = vsc.coverpoint(self.a, iff=self.en,
                                           bins={"x": vsc.bin([0, 7])})
                self.cp_b = vsc.coverpoint(self.b, bins={"y": vsc.bin([0, 7])})
                self.ab = vsc.cross([self.cp_a, self.cp_b])

        cg = Cg()
        cg.sample(1, 1, 0)  # cp_a gated off: no cross hit.
        self.assertEqual(cg.ab.model.get_bin_hits(0), 0)
        cg.sample(1, 1, 1)
        self.assertEqual(cg.ab.model.get_bin_hits(0), 1)
    
    def test_bin_names_int_enum(self):
        
        class my_e_1(IntEnum):
            A = auto()
            B = auto()
            
        class my_e_2(IntEnum):
            C = auto()
            D = auto()

        @vsc.covergroup
        class my_cg(object):
            
            def __init__(self, v1,v2):
                
                self.cp1 = vsc.coverpoint(v1, cp_t=vsc.enum_t(my_e_1))
                self.cp2 = vsc.coverpoint(v2, cp_t=vsc.enum_t(my_e_2))
                self.cp1X2 = vsc.cross([self.cp1, self.cp2])
                
        for i in range(16):
#            A=random.rand(2)
#            B=random.rand(2)
#            C=random.rand(2)
#            D=random.rand(2)
            v1 = my_e_1.A                
            v2 = my_e_2.C                
            cg = my_cg(lambda:v1,lambda:v2)
            cg.sample()
            v1 = my_e_1.B
            v2 = my_e_2.D                
            cg.sample()
        
        vsc.report_coverage(details=True)
        report = vsc.get_coverage_report_model()
        
        self.assertEqual(len(report.covergroups), 1)
        self.assertEqual(len(report.covergroups[0].coverpoints), 2)
        self.assertEqual(len(report.covergroups[0].crosses), 1)
        self.assertEqual(report.covergroups[0].coverpoints[0].coverage, 100)
        self.assertEqual(report.covergroups[0].coverpoints[1].coverage, 100)
        self.assertEqual(report.covergroups[0].crosses[0].coverage, 50)

    def test_nested_cross_basic(self):
        """Test basic nested cross: cross of (cross + coverpoint)"""
        
        @vsc.covergroup
        class nested_cross_cg(object):
            def __init__(self):
                self.with_sample(dict(
                    a = vsc.uint8_t(),
                    b = vsc.uint8_t(),
                    c = vsc.uint8_t()
                ))

                self.cp_a = vsc.coverpoint(self.a, bins={"a_bins": vsc.bin_array([4], [0, 255])})
                self.cp_b = vsc.coverpoint(self.b, bins={"b_bins": vsc.bin_array([4], [0, 255])})
                self.cp_c = vsc.coverpoint(self.c, bins={"c_bins": vsc.bin_array([4], [0, 255])})

                # Standard cross
                self.cross_ab = vsc.cross([self.cp_a, self.cp_b])

                # Nested cross: cross of a cross and a coverpoint
                # This should create a 3D matrix (A x B x C)
                self.cross_abc = vsc.cross([self.cross_ab, self.cp_c])

        cg = nested_cross_cg()
        
        # Sample various combinations (positional args match with_sample order)
        cg.sample(10, 20, 30)
        cg.sample(100, 150, 200)
        cg.sample(200, 100, 50)
        
        # Verify that the nested cross was created correctly
        # The cross_abc should have 3 coverpoints (a, b, c) flattened
        self.assertEqual(len(cg.cross_abc.target_l), 3)
        self.assertEqual(cg.cross_abc.target_l[0], cg.cp_a)
        self.assertEqual(cg.cross_abc.target_l[1], cg.cp_b)
        self.assertEqual(cg.cross_abc.target_l[2], cg.cp_c)

    def test_nested_cross_two_crosses(self):
        """Test cross of two crosses"""
        
        @vsc.covergroup
        class two_cross_cg(object):
            def __init__(self):
                self.with_sample(dict(
                    a = vsc.uint8_t(),
                    b = vsc.uint8_t(),
                    c = vsc.uint8_t(),
                    d = vsc.uint8_t()
                ))

                self.cp_a = vsc.coverpoint(self.a, bins={"a_bins": vsc.bin_array([2], [0, 255])})
                self.cp_b = vsc.coverpoint(self.b, bins={"b_bins": vsc.bin_array([2], [0, 255])})
                self.cp_c = vsc.coverpoint(self.c, bins={"c_bins": vsc.bin_array([2], [0, 255])})
                self.cp_d = vsc.coverpoint(self.d, bins={"d_bins": vsc.bin_array([2], [0, 255])})

                # Two crosses
                self.cross_ab = vsc.cross([self.cp_a, self.cp_b])
                self.cross_cd = vsc.cross([self.cp_c, self.cp_d])

                # Cross of crosses: creates 4D matrix (A x B x C x D)
                self.cross_abcd = vsc.cross([self.cross_ab, self.cross_cd])

        cg = two_cross_cg()
        
        # Sample various combinations
        cg.sample(10, 20, 30, 40)
        cg.sample(200, 220, 230, 240)
        
        # Verify that the nested cross flattened correctly
        self.assertEqual(len(cg.cross_abcd.target_l), 4)
        self.assertEqual(cg.cross_abcd.target_l[0], cg.cp_a)
        self.assertEqual(cg.cross_abcd.target_l[1], cg.cp_b)
        self.assertEqual(cg.cross_abcd.target_l[2], cg.cp_c)
        self.assertEqual(cg.cross_abcd.target_l[3], cg.cp_d)

    def test_nested_cross_deep(self):
        """Test deeply nested crosses (3+ levels)"""
        
        @vsc.covergroup
        class deep_cross_cg(object):
            def __init__(self):
                self.with_sample(dict(
                    a = vsc.uint8_t(),
                    b = vsc.uint8_t(),
                    c = vsc.uint8_t(),
                    d = vsc.uint8_t()
                ))

                self.cp_a = vsc.coverpoint(self.a, bins={"a_bins": vsc.bin_array([2], [0, 255])})
                self.cp_b = vsc.coverpoint(self.b, bins={"b_bins": vsc.bin_array([2], [0, 255])})
                self.cp_c = vsc.coverpoint(self.c, bins={"c_bins": vsc.bin_array([2], [0, 255])})
                self.cp_d = vsc.coverpoint(self.d, bins={"d_bins": vsc.bin_array([2], [0, 255])})

                # Build nested crosses progressively
                self.cross_ab = vsc.cross([self.cp_a, self.cp_b])
                self.cross_abc = vsc.cross([self.cross_ab, self.cp_c])
                self.cross_abcd = vsc.cross([self.cross_abc, self.cp_d])

        cg = deep_cross_cg()
        
        # Sample
        cg.sample(10, 20, 30, 40)
        
        # Verify deep flattening
        self.assertEqual(len(cg.cross_abcd.target_l), 4)
        self.assertEqual(cg.cross_abcd.target_l[0], cg.cp_a)
        self.assertEqual(cg.cross_abcd.target_l[1], cg.cp_b)
        self.assertEqual(cg.cross_abcd.target_l[2], cg.cp_c)
        self.assertEqual(cg.cross_abcd.target_l[3], cg.cp_d)

    def test_nested_cross_with_options(self):
        """Test nested cross with options"""
        
        @vsc.covergroup
        class nested_cross_options_cg(object):
            def __init__(self):
                self.with_sample(dict(
                    a = vsc.uint8_t(),
                    b = vsc.uint8_t(),
                    c = vsc.uint8_t()
                ))

                self.cp_a = vsc.coverpoint(self.a, bins={"a_bins": vsc.bin_array([2], [0, 255])})
                self.cp_b = vsc.coverpoint(self.b, bins={"b_bins": vsc.bin_array([2], [0, 255])})
                self.cp_c = vsc.coverpoint(self.c, bins={"c_bins": vsc.bin_array([2], [0, 255])})

                self.cross_ab = vsc.cross([self.cp_a, self.cp_b])
                
                # Nested cross with options
                self.cross_abc_nested = vsc.cross(
                    [self.cross_ab, self.cp_c],
                    options=dict(at_least=2)
                )
                
                # Non-nested cross with same options for comparison
                self.cross_abc_flat = vsc.cross(
                    [self.cp_a, self.cp_b, self.cp_c],
                    options=dict(at_least=2)
                )

        cg = nested_cross_options_cg()
        cg.sample(10, 20, 30)
        
        # Verify structure of nested cross
        self.assertEqual(len(cg.cross_abc_nested.target_l), 3)
        # Verify options were set correctly on nested cross
        self.assertIsNotNone(cg.cross_abc_nested.options)
        self.assertEqual(cg.cross_abc_nested.options.at_least, 2)
        
        # Verify structure of flat cross
        self.assertEqual(len(cg.cross_abc_flat.target_l), 3)
        # Verify options were set correctly on flat cross
        self.assertIsNotNone(cg.cross_abc_flat.options)
        self.assertEqual(cg.cross_abc_flat.options.at_least, 2)
        
        # Verify both crosses have same structure (proving flattening works correctly)
        for i in range(3):
            self.assertEqual(cg.cross_abc_nested.target_l[i], cg.cross_abc_flat.target_l[i])


    def test_cross_with_wildcard_bins(self):
        """Test that a cross containing a coverpoint with wildcard bins can be constructed"""

        @vsc.randobj
        class Item(object):
            def __init__(self):
                self.x = vsc.rand_uint8_t()
                self.y = vsc.rand_uint8_t()

        @vsc.covergroup
        class Cg(object):
            def __init__(self):
                self.with_sample(dict(it=Item()))

                self.wildcard_cp = vsc.coverpoint(
                    self.it.x,
                    bins={
                        "low":  vsc.wildcard_bin("0b0???????"),
                        "high": vsc.wildcard_bin("0b1???????")
                    }
                )

                self.plain_cp = vsc.coverpoint(
                    self.it.y,
                    bins={
                        "a": vsc.bin([0, 127]),
                        "b": vsc.bin([128, 255])
                    }
                )

                self.cross = vsc.cross([self.wildcard_cp, self.plain_cp])

        # Should not raise NotImplementedError
        cg = Cg()

        it = Item()
        # Sample values to exercise both bins
        it.x = 10   # low bin (0b0???????)
        it.y = 50   # a bin [0, 127]
        cg.sample(it)

        it.x = 200  # high bin (0b1???????)
        it.y = 200  # b bin [128, 255]
        cg.sample(it)

        # Cross should have 4 bins (2 wildcard x 2 plain)
        self.assertEqual(cg.cross.model.get_n_bins(), 4)
