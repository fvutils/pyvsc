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

from vsc.model.constraint_model import ConstraintModel
from vsc.model.expr_bin_model import ExprBinModel
from vsc.model.bin_expr_type import BinExprType
from vsc.model.expr_fieldref_model import ExprFieldRefModel
from vsc.model.field_array_model import FieldArrayModel

class ConstraintUniqueModel(ConstraintModel):
    
    def __init__(self, unique_l):
        super().__init__()
        self.unique_l = unique_l
        self.expr = None 
        
    def build(self, btor, soft=False):
        ret = None

        # Elements in the unique list might be arrays. Each entry is
        # (expr, active, group): `active` is None for an always-present
        # operand, or a Boolector node that is true when the element exists.
        unique_l = []
        
        for i in self.unique_l:
            if isinstance(i, ExprFieldRefModel) and isinstance(i.fm, FieldArrayModel):
                # Collect up the array elements
                self._add_list_elems(btor, unique_l, i.fm)
            else:
                unique_l.append((i, None, None))
                
        if len(unique_l) > 1:
            for i in range(len(unique_l)):
                ei, ai, gi = unique_l[i]
                for j in range(i+1, len(unique_l)):
                    ej, aj, gj = unique_l[j]
                    t = ExprBinModel(ei, BinExprType.Ne, ej).build(btor)

                    # An element past a co-solved size does not exist, so
                    # it need not differ from anything (#203). Within one
                    # array, j < size implies i < size: guard on j only.
                    if gi is not None and gi == gj:
                        act_l = [aj]
                    else:
                        act_l = [a for a in (ai, aj) if a is not None]
                    for a in act_l:
                        t = btor.Implies(a, t)
                        
                    if ret is None:
                        ret = t
                    else:
                        ret = btor.And(t, ret)
        else:
            # Size 0,1: Always true
            ret = btor.Const(1, 1)
                    
        return ret
    
    def _add_list_elems(self, btor, unique_l, l : FieldArrayModel):
        if l._size_cosolved():
            # The size is solved with the elements, so only the elements
            # below it are present: guard each by `k < size`.
            size_n = l.size.var
            for k,f in enumerate(l.field_l):
                active = btor.Ugt(size_n, btor.Const(k, l.size.width))
                unique_l.append((ExprFieldRefModel(f), active, id(l)))
        else:
            for f in l.field_l:
                unique_l.append((ExprFieldRefModel(f), None, None))
        
    def get_nodes(self, node_l):
        node_l.append(self.expr.get_node())
        

    def accept(self, visitor):
        visitor.visit_constraint_unique(self)
        
    def clone(self, deep=False)->'ConstraintModel':
        ret = ConstraintUniqueModel(self.unique_l)
        
        return ret
        