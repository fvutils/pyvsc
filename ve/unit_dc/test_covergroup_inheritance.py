'''
Covergroup inheritance on the dataclass front-end.

A vdc.Covergroup subclass is its own covergroup type: it carries the inherited
coverpoints plus its own, and is reported under its own name, never the base's.
Covers GitHub issues #32 (extended covergroups reported under the base type's
name) and #159 (identical coverage collected under distinct types). The classic
@vsc.covergroup decorator rejects inheritance. Documented in
doc/source/dataclass/coverage.rst ("Inheritance").
'''
from dc_test_case import DcTestCase
import vsc
import vsc.dc as vdc


def _types():
    return {cg.name: cg for cg in vsc.get_coverage_report_model().covergroups}


class TestCovergroupInheritance(DcTestCase):

    def _base(self):
        @vdc.dataclass
        class main_cg(vdc.Covergroup):
            cp1: vdc.Coverpoint[vdc.u4] = vdc.coverpoint(
                bins=dict(a=vdc.bin(5)))
        return main_cg

    def test_extended_types_keep_own_names(self):
        """#32: two extensions of one base report as two distinct types."""
        main_cg = self._base()

        @vdc.dataclass
        class first_extended_cg(main_cg):
            cp2: vdc.Coverpoint[vdc.u4] = vdc.coverpoint(
                bins=dict(a=vdc.bin(7)))

        @vdc.dataclass
        class second_extended_cg(main_cg):
            cp3: vdc.Coverpoint[vdc.u4] = vdc.coverpoint(
                bins=dict(a=vdc.bin(9)))

        cg1 = first_extended_cg()
        cg1.sample(5, 7)
        cg2 = second_extended_cg()
        cg2.sample(8, 9)

        types = _types()
        self.assertEqual(set(types), {"first_extended_cg", "second_extended_cg"})

        t1 = types["first_extended_cg"]
        self.assertEqual([cp.name for cp in t1.coverpoints], ["cp1", "cp2"])
        self.assertEqual(t1.coverage, 100)
        self.assertEqual([i.name for i in t1.covergroups], ["first_extended_cg"])

        t2 = types["second_extended_cg"]
        self.assertEqual([cp.name for cp in t2.coverpoints], ["cp1", "cp3"])
        self.assertEqual(t2.coverpoints[0].coverage, 0)
        self.assertEqual(t2.coverpoints[1].coverage, 100)
        self.assertEqual(t2.coverage, 50)

    def test_extensions_without_new_coverpoints(self):
        """#32 second case: subclasses that add nothing are still distinct types."""
        main_cg = self._base()

        @vdc.dataclass
        class first_extended_cg(main_cg):
            pass

        @vdc.dataclass
        class second_extended_cg(main_cg):
            pass

        cg1 = first_extended_cg()
        cg1.sample(5)
        cg2 = second_extended_cg()
        cg2.sample(8)

        types = _types()
        self.assertEqual(set(types), {"first_extended_cg", "second_extended_cg"})
        self.assertEqual(types["first_extended_cg"].coverage, 100)
        self.assertEqual(types["second_extended_cg"].coverage, 0)
        self.assertEqual(cg1.get_coverage(), 100)
        self.assertEqual(cg2.get_coverage(), 0)

    def test_identical_coverage_per_entity(self):
        """#159: one definition, one covergroup type per entity, coverage kept apart."""

        @vdc.dataclass
        class internal_coverage(vdc.Covergroup):
            carry: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(bins={
                str(7 - i): vdc.wildcard_bin("0b" + "x" * (7 - i) + "1" + "x" * i)
                for i in range(8)})

        @vdc.dataclass
        class internal_coverage_entity2(internal_coverage):
            pass

        @vdc.dataclass
        class internal_coverage_entity3(internal_coverage):
            pass

        e1 = internal_coverage()
        e2 = internal_coverage_entity2()
        e3 = internal_coverage_entity3()
        e1.sample(0x01)     # 1 of 8 bits
        e2.sample(0x03)     # 2 of 8 bits
        e3.sample(0xFF)     # all 8 bits

        types = _types()
        self.assertEqual(set(types), {"internal_coverage",
                                      "internal_coverage_entity2",
                                      "internal_coverage_entity3"})
        for t in types.values():
            self.assertEqual([cp.name for cp in t.coverpoints], ["carry"])
            self.assertEqual(len(t.coverpoints[0].bins), 8)
        self.assertEqual(types["internal_coverage"].coverage, 12.5)
        self.assertEqual(types["internal_coverage_entity2"].coverage, 25)
        self.assertEqual(types["internal_coverage_entity3"].coverage, 100)

    def test_instances_of_subclass_merge_into_its_type(self):
        """Two instances of one subclass share that subclass's type, not the base's."""
        main_cg = self._base()

        @vdc.dataclass
        class ext_cg(main_cg):
            cp2: vdc.Coverpoint[vdc.u4] = vdc.coverpoint(
                bins=dict(a=vdc.bin(7)))

        base = main_cg()
        i1 = ext_cg()
        i2 = ext_cg()
        i1.sample(5, 0)     # cp1 hit
        i2.sample(0, 7)     # cp2 hit

        types = _types()
        self.assertEqual(set(types), {"main_cg", "ext_cg"})
        self.assertEqual(types["main_cg"].coverage, 0)
        self.assertEqual(len(types["ext_cg"].covergroups), 2)
        self.assertEqual(types["ext_cg"].coverage, 100)
        self.assertEqual(i1.get_inst_coverage(), 50)
        self.assertEqual(i2.get_inst_coverage(), 50)
        self.assertEqual(base.get_coverage(), 0)

    def test_subclass_cross_over_inherited_coverpoints(self):
        """A subclass can cross an inherited coverpoint with its own."""
        main_cg = self._base()

        @vdc.dataclass
        class ext_cg(main_cg):
            cp2: vdc.Coverpoint[vdc.u4] = vdc.coverpoint(
                bins=dict(a=vdc.bin(7), b=vdc.bin(8)))
            cp1_x_cp2: vdc.Cross = vdc.cross(lambda s: s.cp1, lambda s: s.cp2)

        cg = ext_cg()
        cg.sample(5, 7)

        t = _types()["ext_cg"]
        self.assertEqual([cp.name for cp in t.coverpoints], ["cp1", "cp2"])
        self.assertEqual(len(t.crosses), 1)
        self.assertEqual(t.crosses[0].coverage, 50)
