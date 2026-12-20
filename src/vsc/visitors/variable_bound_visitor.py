

# Created on Apr 4, 2020
#
# @author: ballance

from typing import Dict, List

from vsc.model.bin_expr_type import BinExprType
from vsc.model.constraint_block_model import ConstraintBlockModel
from vsc.model.constraint_foreach_model import ConstraintForeachModel
from vsc.model.constraint_if_else_model import ConstraintIfElseModel
from vsc.model.constraint_implies_model import ConstraintImpliesModel
from vsc.model.constraint_inline_scope_model import ConstraintInlineScopeModel
from vsc.model.constraint_soft_model import ConstraintSoftModel
from vsc.model.constraint_unique_model import ConstraintUniqueModel
from vsc.model.constraint_unique_vec_model import ConstraintUniqueVecModel
from vsc.model.enum_field_model import EnumFieldModel
from vsc.model.expr_array_subscript_model import ExprArraySubscriptModel
from vsc.model.expr_bin_model import ExprBinModel
from vsc.model.expr_fieldref_model import ExprFieldRefModel
from vsc.model.expr_in_model import ExprInModel
from vsc.model.expr_literal_model import ExprLiteralModel
from vsc.model.field_array_model import FieldArrayModel
from vsc.model.field_model import FieldModel
from vsc.model.field_scalar_model import FieldScalarModel
from vsc.model.model_visitor import ModelVisitor
from vsc.model.variable_bound_bounds_max_propagator import VariableBoundBoundsMaxPropagator
from vsc.model.variable_bound_bounds_min_propagator import VariableBoundBoundsMinPropagator
from vsc.model.variable_bound_enum_model import VariableBoundEnumModel
from vsc.model.variable_bound_eq_propagator import VariableBoundEqPropagator
from vsc.model.variable_bound_expr_max_propagator import VariableBoundExprMaxPropagator
from vsc.model.variable_bound_expr_min_propagator import VariableBoundExprMinPropagator
from vsc.model.variable_bound_in_propagator import VariableBoundInPropagator
from vsc.model.variable_bound_max_propagator import VariableBoundMaxPropagator
from vsc.model.variable_bound_min_propagator import VariableBoundMinPropagator
from vsc.model.variable_bound_model import VariableBoundModel
from vsc.model.variable_bound_scalar_model import VariableBoundScalarModel
from vsc.model.variable_bound_vareq_propagator import VariableBoundVarEqPropagator
from vsc.visitors.is_const_expr_visitor import IsConstExprVisitor
from vsc.visitors.is_nonrand_expr_visitor import IsNonRandExprVisitor
from vsc.visitors.model_pretty_printer import ModelPrettyPrinter
from vsc.visitors.expr2field_visitor import Expr2FieldVisitor
from vsc.visitors.refs_used_rand_visitor import refs_used_rand


# Range-inequality operators whose narrow-field propagators are skippable on the
# declared_only (dv-solve) path — the native core re-derives these bounds and its
# narrow-field sampler is uniform regardless of declared-domain width.
_RANGE_OPS = frozenset((
    BinExprType.Lt, BinExprType.Le, BinExprType.Gt, BinExprType.Ge))

# Fields at or below this width sample uniformly on the native path even when
# handed their full declared domain (validated across u8/u16/u32, incl. tiny
# feasible fractions). Wider fields (esp. 64-bit) show boundary bias unless given
# the tightened domain, so their range propagators are always kept.
_DECLARED_ONLY_NARROW_MAX_WIDTH = 32


def _symbolic_subscript(e):
    """True for ``arr[idx]`` or ``objs[idx].v`` (a reference whose chain has
    an index the solver chooses). It names no particular field, and the
    field its index's current value names must not be bounded."""
    from vsc.model.expr_indexed_field_ref_model import (
        ExprIndexedFieldRefModel, ref_alternatives, is_symbolic)
    if isinstance(e, ExprArraySubscriptModel) \
            and isinstance(e.lhs, ExprFieldRefModel):
        return refs_used_rand(e.rhs)
    if isinstance(e, (ExprArraySubscriptModel, ExprIndexedFieldRefModel)):
        return is_symbolic(ref_alternatives(e))
    return False


class VariableBoundVisitor(ModelVisitor):
    """Establishes bounds for each variable based on constraints"""
    
    def __init__(self):
        super().__init__()
        self.field_info_m : Dict[FieldModel, VariableBoundVisitor.VarInfo] = {}
        # Collect variables during phase1
        # Compute bounds during phase2
        self.phase = 0
        self.bound_m : Dict[FieldModel, VariableBoundModel] = {}
        self._propagator = None
        self._expr = None
        self.depth = 0
        self.process_subscript = True
        # Stage 1 declared_only (dv-solve): narrow-field range propagators are
        # skipped so the native core re-derives them. See process().
        self.declared_only = False
        self.propagators = []
        
        # Result data from processing expressions
        self.field = None
        self.const = None
        
    def process(self,
                variables,
                constraints,
                process_subscript=True,
                declared_only=False) -> Dict[FieldModel, 'VarInfo']:
        """Establish a VariableBoundModel per field.

        ``declared_only`` (dv-solve path, ``derives_bounds`` capability): a
        *narrowed* propagation. Phase 0 (declared domains) and the phase-1 walk
        still run, but range-inequality propagators (``< <= > >=``) targeting a
        **narrow** field (width <= ``_DECLARED_ONLY_NARROW_MAX_WIDTH``) are
        skipped: the native back-end re-derives those bounds itself and, for
        narrow fields, its sampler is uniform regardless of the declared-domain
        width (validated — see doc/notes/dv_solve_native_full_problem_plan.md,
        Stage 1 / Option A). The propagators that are KEPT are the ones the
        native path can't reconstruct or that the sampler needs:

          - **Eq** (``==`` pins) and **In** (``inside`` / rangelist folds) — the
            back-end's sole carriers for a wide literal or a bounds-only fold; if
            dropped the constraint is silently lost.
          - **range propagators on WIDE fields** (width > threshold) — the wide
            (>32-bit) sampler exhibits boundary bias unless ``add_var`` is handed
            the tightened domain.

        This trims the expensive propagation over narrow array elements (the
        ~24% cold cost) while preserving correctness and distribution. Not
        bit-identical: skipped narrow fields reach the back-end with their
        declared domain, changing its search path (results stay valid/uniform).
        """
        self.bound_m : Dict[FieldModel, 'VarInfo'] = {}
        self.process_subscript = process_subscript
        self.declared_only = declared_only

        # Tracks how deep we are in expressions, so we know
        # how to process expressions
        self.depth = 0

        self.phase = 0
        for v in variables:
            v.accept(self)
        for c in constraints:
            c.accept(self)

        self.phase = 1
        for v in variables:
            v.accept(self)
        for c in constraints:
            c.accept(self)

        # Now, process propagators until we stabilize
        changed = True
        count = 0
        limit = 100
        while changed and count < limit:
            changed = False
            for p in self.propagators:
                changed |= p.propagate()
            count += 1

        if count >= limit:
            print("Note: variable bounds model failed to converge in " + str(limit) + " iterations")

        # Update data calcuated from domain ranges
        for f,b in self.bound_m.items():
            b.update()
#            print(b.toString())
            
    def visit_constraint_block(self, c:ConstraintBlockModel):
        if c.enabled:
            super().visit_constraint_block(c)

    def visit_constraint_if_else(self, c:ConstraintIfElseModel):
        self.depth += 1
        super().visit_constraint_if_else(c)
        self.depth -= 1
    
    def visit_constraint_implies(self, c:ConstraintImpliesModel):
        self.depth += 1
        super().visit_constraint_implies(c)
        self.depth -= 1
            
    def visit_constraint_inline_scope(self, c:ConstraintInlineScopeModel):
        for cc in c.constraint_l:
            cc.accept(self)
    
    def visit_constraint_foreach(self, f:ConstraintForeachModel):
        # Don't go into an unexpanded foreach block. This 
        # construct is a meta-constraint that will be expanded
        pass
    
    def visit_constraint_soft(self, c : ConstraintSoftModel):
        # Ignore soft constraints, since they may be at odds with reality
        pass
    
    def visit_constraint_unique(self, c:ConstraintUniqueModel):
        # Don't go into an unexpanded unique block. This 
        # construct is a meta-constraint that will be expanded
        pass

    def visit_constraint_unique_vec(self, c:ConstraintUniqueModel):
        # Don't go into an unexpanded unique block. This 
        # construct is a meta-constraint that will be expanded
        pass
    
    def visit_expr_bin(self, e:ExprBinModel):
        # TODO: We'll need to deal with expressions that involve variables
        # An alias is the simplest relationship. A == B means that there is
        # a single bound for both variables, and all relationships on A and B
        # contribute to this single bound

        # Don't attempt to deal with subscripts when we're
        # establishing array domains.        
        if self.phase == 0 or self.depth > 0:
            super().visit_expr_bin(e)
        else: # phase==1

            if not self.process_subscript and (
                isinstance(e.lhs, ExprArraySubscriptModel) or 
                isinstance(e.rhs, ExprArraySubscriptModel)):
                return

            # arr[idx] with a random idx selects no particular element.
            if _symbolic_subscript(e.lhs) or _symbolic_subscript(e.rhs):
                return
            
            lhs_fm = Expr2FieldVisitor().field(e.lhs, fail_on_failure=False)
            rhs_fm = Expr2FieldVisitor().field(e.rhs, fail_on_failure=False)

            # Check whether the expressions involve *any* random variables            
            lhs_is_nonrand = IsNonRandExprVisitor().is_nonrand(e.lhs)
            rhs_is_nonrand = IsNonRandExprVisitor().is_nonrand(e.rhs)

            if lhs_fm is not None and lhs_fm in self.bound_m.keys():                
                lhs_bounds = self.bound_m[lhs_fm]
            else:
                lhs_bounds = None
                
            if rhs_fm is not None and rhs_fm in self.bound_m.keys():
                rhs_bounds = self.bound_m[rhs_fm]
            else:
                rhs_bounds = None

            # Stage 1 (declared_only): skip a range-inequality propagator when its
            # target field is narrow — the native back-end re-derives that bound
            # and samples it uniformly regardless of declared-domain width. Eq
            # pins and wide-field ranges fall through and are still built (they
            # are the back-end's sole carrier / the wide sampler needs the tight
            # domain). See process() docstring.
            if self.declared_only and e.op in _RANGE_OPS:
                target_fm = lhs_fm if lhs_bounds is not None else rhs_fm
                tw = getattr(target_fm, "width", None)
                if tw is not None and tw <= _DECLARED_ONLY_NARROW_MAX_WIDTH:
                    return

            propagator = None

            # A signed and an unsigned operand compare as unsigned bit
            # patterns (SV), not by value; these propagators work on values.
            if bool(e.lhs.is_signed()) != bool(e.rhs.is_signed()) and (
                    not lhs_is_nonrand and not rhs_is_nonrand):
                return

            if lhs_bounds is not None and rhs_bounds is not None and (
                    lhs_is_nonrand == rhs_is_nonrand):
                # Two-sided relationship involving fields. When only one side
                # is random, the other is a constant for this solve: bound by
                # its current value (below), not by its width domain (#129).
                propagator = self.lhsvar_rhsvar_propagator(
                    lhs_bounds, 
                    e.op, 
                    rhs_bounds)
                pass
            elif lhs_bounds is not None and rhs_is_nonrand:
                # left-hand field and no (random) right-hand field
                propagator = self.lhsvar_rhsnre_propagator(
                    lhs_bounds,
                    e.op,
                    e.rhs)
            elif rhs_bounds is not None:
                # right-hand field and no (random) left-hand field
                if lhs_is_nonrand:
                    propagator = self.lhsnre_rhsvar_propagator(
                        e.lhs, 
                        e.op, 
                        rhs_bounds)

            if propagator is not None:
                self.propagators.append(propagator)
                
    def lhsvar_rhsvar_propagator(self,
                    lhs_bounds,
                    op,
                    rhs_bounds):
        propagator = None

        if op == BinExprType.Lt:
            # <v1> < <v2> <-> <v1.max> <= <v2.max-1>
            propagator = VariableBoundBoundsMaxPropagator(
                lhs_bounds, rhs_bounds, -1)
        elif op == BinExprType.Le:
            # <v1> <= <v2> <-> <v1.max> <= <v2.max>
            propagator = VariableBoundBoundsMaxPropagator(
                lhs_bounds, rhs_bounds)
        elif op == BinExprType.Gt:
            # <v1> > <v2> <-> <
            propagator = VariableBoundBoundsMinPropagator(
                lhs_bounds, rhs_bounds, 1)
        elif op == BinExprType.Ge:
            propagator = VariableBoundBoundsMinPropagator(
                lhs_bounds, rhs_bounds)
        elif op == BinExprType.Eq:
            propagator = VariableBoundVarEqPropagator(
                lhs_bounds,
                rhs_bounds)
            
        if propagator is not None:
            lhs_bounds.add_propagator(propagator)

        return propagator
    
    def lhsvar_rhsnre_propagator(self,
                    lhs_bounds,
                    op,
                    rhs_e):
        propagator = None
        if op == BinExprType.Lt:
            # The max bound is 
            propagator = VariableBoundExprMaxPropagator(
                lhs_bounds,
                ExprBinModel(
                    rhs_e,
                    BinExprType.Sub,
                    ExprLiteralModel(1, False, 4)))
        elif op == BinExprType.Le:
            # The max bound is 
            propagator = VariableBoundExprMaxPropagator(
                lhs_bounds,
                rhs_e)
        elif op == BinExprType.Gt:
            # The minimum bound is 1+RHS
            propagator = VariableBoundExprMinPropagator(
                lhs_bounds,
                ExprBinModel(
                    rhs_e,
                    BinExprType.Add,
                        ExprLiteralModel(1, False, 4)))
        elif op == BinExprType.Ge:
            # The minimum bound is 1+ RHS
            propagator = VariableBoundExprMinPropagator(
                lhs_bounds,
                rhs_e)
        elif op == BinExprType.Eq:
            # Know that the right-hand side is a non-rand quantity
            # This pins the left-hand variable to a single value
            propagator = VariableBoundEqPropagator(
                lhs_bounds,
                rhs_e,
                True)

        if propagator is not None:
            lhs_bounds.add_propagator(propagator)
            
        return propagator
    
    def lhsnre_rhsvar_propagator(self,
                    lhs_e,
                    op,
                    rhs_bounds):
        propagator = None
        if op == BinExprType.Lt:
            # <expr> < <var>  <-> <var> >= <expr>+1
            # Sets the minimum bound for the variable
            propagator = VariableBoundExprMinPropagator(
                rhs_bounds,
                ExprBinModel(
                    lhs_e,
                    BinExprType.Add,
                    ExprLiteralModel(1, False, 4)))
        elif op == BinExprType.Le:
            # <expr> <= <var> <-> <var> >= <expr>
            propagator = VariableBoundExprMinPropagator(
                rhs_bounds,
                lhs_e)
        elif op == BinExprType.Gt:
            # <expr> > <var> <-> <var> <= <expr>-1
            propagator = VariableBoundExprMaxPropagator(
                rhs_bounds,
                ExprBinModel(
                    lhs_e,
                    BinExprType.Sub,
                        ExprLiteralModel(1, False, 4)))
        elif op == BinExprType.Ge:
            # <expr> >= <var> <-> <var> <= <expr>
            propagator = VariableBoundExprMaxPropagator(
                rhs_bounds,
                lhs_e)
        elif op == BinExprType.Eq:
            propagator = VariableBoundEqPropagator(
                rhs_bounds,
                lhs_e,
                True)

        if propagator is not None:
            rhs_bounds.add_propagator(propagator)        
        return propagator

    def visit_expr_in(self, e : ExprInModel):
        if self.phase == 1:
            if self.depth > 0 or _symbolic_subscript(e.lhs):
                pass
            else:
                lhs_fm = Expr2FieldVisitor().field(e.lhs, fail_on_failure=False)

            # Check whether the expressions involve *any* random variables            
#            lhs_is_nonrand = IsNonRandExprVisitor().is_nonrand(e.lhs)
#            rhs_is_nonrand = IsNonRandExprVisitor().is_nonrand(e.rhs)
                    
                if lhs_fm is not None and lhs_fm in self.bound_m.keys():
                    lhs_bounds = self.bound_m[lhs_fm]
                else:
                    lhs_bounds = None
                    
                if lhs_bounds is not None:
                    is_nre_v = IsNonRandExprVisitor()

                    # Confirm that all expressions are non-random
                    is_nre = True
                    for r in e.rhs.rl:
                        if isinstance(r, list):
                            is_nre &= is_nre_v.is_nonrand(r[0])
                            is_nre &= is_nre_v.is_nonrand(r[1])
                        elif isinstance(r, ExprFieldRefModel):
                            # For now. This is likely a reference
                            # to an array
                            is_nre = False
                        else:
                            is_nre &= is_nre_v.is_nonrand(r)
                    
                        if not is_nre:
                            break

                    if is_nre:
                        propagator = VariableBoundInPropagator(lhs_bounds, e.rhs)
                        lhs_bounds.add_propagator(propagator)
                        propagator.propagate()
                    
    def visit_expr_array_subscript(self, s):
        # This only exists until we flatten out array references
        pass
                
    def visit_expr_fieldref(self, e):
        if self.phase == 0:
            # Collect fields that may just be referenced
            e.fm.accept(self)
        elif self.phase == 1:
            # TODO: We're collecting fields that are part of 
            # a limiting expression. Need to add the propagator
            # to these variables as well
            if e.fm in self.bound_m.keys():
                bounds = self.bound_m[e.fm]
                bounds.constrained = True
#                bounds.add_propagator(self._propagator)
            else:
                raise Exception("Field " + e.fm.fullname + " not in map")

    def visit_expr_unary(self, e):
        # Ignore negated terms
        pass
            
    def visit_scalar_field(self, f:FieldScalarModel):
        if self.phase == 0:
            # Fill in basic bound info
            if not f in self.bound_m.keys():
                bounds = VariableBoundScalarModel(f)
                self.bound_m[f] = bounds
                
    def visit_enum_field(self, f:EnumFieldModel):
        if self.phase == 0:
            if not f in self.bound_m.keys():
                bounds = VariableBoundEnumModel(f)
                self.bound_m[f] = bounds
                
                
