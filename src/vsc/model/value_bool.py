'''
Created on May 16, 2020

@author: ballance
'''
from vsc.model.value import Value, ValueType

class ValueBool(Value):
    
    def __init__(self, v):
        super().__init__(ValueType.Bool)
        self.v = v
        
    def toString(self):
        return "True" if self.v else "False"
    
    @property
    def val(self):
        return self.v != 0
    
    def __bool__(self):
        return self.v
    
    def __int__(self):
        return 1 if self.v else 0
    
    def __eq__(self, rhs):
        return ValueBool(self.v == rhs.v)
    
    def __ne__(self, rhs):
        return ValueBool(self.v != rhs.v)
    
    # Bitwise operators, so that comparison results can be combined with
    # '&', '|' and '^' (eg in a coverpoint 'iff' expression). Two booleans
    # give a boolean; a boolean and an integer combine as integers (True is 1).
    def __and__(self, rhs):
        if isinstance(rhs, ValueBool):
            return ValueBool(bool(self.v) and bool(rhs.v))
        from vsc.model.value_scalar import ValueScalar
        return ValueScalar(int(self) & int(rhs))

    def __or__(self, rhs):
        if isinstance(rhs, ValueBool):
            return ValueBool(bool(self.v) or bool(rhs.v))
        from vsc.model.value_scalar import ValueScalar
        return ValueScalar(int(self) | int(rhs))

    def __xor__(self, rhs):
        if isinstance(rhs, ValueBool):
            return ValueBool(bool(self.v) != bool(rhs.v))
        from vsc.model.value_scalar import ValueScalar
        return ValueScalar(int(self) ^ int(rhs))
