# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#  http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.


# Created on Jul 28, 2019
#
# @author: ballance

from vsc.model.expr_rangelist_model import ExprRangelistModel
from vsc.model.expr_range_model import ExprRangeModel


from vsc.model.expr_model import ExprModel
from vsc.model.expr_bin_model import ExprBinModel
from vsc.model.bin_expr_type import BinExprType
from vsc.model.expr_fieldref_model import ExprFieldRefModel
from vsc.model.field_array_model import FieldArrayModel
from vsc.model.expr_literal_model import ExprLiteralModel

def or_terms(terms, op=BinExprType.Or):
    """Combine ``terms`` with ``op`` (Or, or And) as a balanced tree, so a long
    membership list (a 1000-entry table) does not nest deeper than the
    recursion limit (#128). No terms is the constant false for Or, true for And."""
    if not terms:
        return ExprLiteralModel(int(op == BinExprType.And), False, 1)
    while len(terms) > 1:
        nxt = [ExprBinModel(terms[i], op, terms[i+1])
               for i in range(0, len(terms)-1, 2)]
        if len(terms) % 2:
            nxt.append(terms[-1])
        terms = nxt
    return terms[0]


class ExprInModel(ExprModel):
    
    def __init__(self, lhs : ExprModel, rhs : ExprRangelistModel):
        super().__init__()
        self.lhs = lhs
        self.rhs = rhs
        
    def build(self, btor, ctx_width=-1):
        terms = []
        for r in self.rhs.rl:
            if isinstance(r, ExprRangeModel):
                terms.append(ExprBinModel(
                    ExprBinModel(self.lhs, BinExprType.Ge, r.lhs),
                    BinExprType.And,
                    ExprBinModel(self.lhs, BinExprType.Le, r.rhs)))
            elif isinstance(r, ExprFieldRefModel) and isinstance(r.fm, FieldArrayModel):
                # Need to build out for each element
                arr : FieldArrayModel = r.fm

                if arr.is_rand_sz:
                    # field_l holds the elements up to the maximum size;
                    # only the first `size` are members. When the size is
                    # already solved it's a constant here, and Boolector
                    # folds the guard away.
                    for i in range(len(arr.field_l)):
                        terms.append(ExprBinModel(
                            ExprBinModel(
                                ExprFieldRefModel(arr.size),
                                BinExprType.Gt,
                                ExprLiteralModel(i, False, 32)),
                            BinExprType.And,
                            ExprBinModel(
                                self.lhs,
                                BinExprType.Eq,
                                ExprFieldRefModel(arr.field_l[i]))))
                else:
                    for i in range(int(arr.size.get_val())):
                        terms.append(ExprBinModel(
                            self.lhs,
                            BinExprType.Eq,
                            ExprFieldRefModel(arr.field_l[i])))
            else:
                terms.append(ExprBinModel(self.lhs, BinExprType.Eq, r))

        # No entry at all (an empty rangelist, or only empty arrays) is the
        # empty set, which has no members: SV 'inside {}' is false (#128).
        return or_terms(terms).build(btor)

    def val(self):
        # Same membership as build(): a range is inclusive, an array matches
        # any of its first `size` elements, and the empty set has no members.
        from vsc.model.value_bool import ValueBool
        v = int(self.lhs.val())
        for r in self.rhs.rl:
            if isinstance(r, ExprRangeModel):
                if int(r.lhs.val()) <= v <= int(r.rhs.val()):
                    return ValueBool(True)
            elif isinstance(r, ExprFieldRefModel) and isinstance(r.fm, FieldArrayModel):
                arr = r.fm
                n = min(int(arr.size.get_val()), len(arr.field_l))
                if any(int(f.val) == v for f in arr.field_l[:n]):
                    return ValueBool(True)
            elif int(r.val()) == v:
                return ValueBool(True)
        return ValueBool(False)

    def is_signed(self):
        return False
    
    def width(self):
        return 1
    
    def accept(self, visitor):
        visitor.visit_expr_in(self)
        
