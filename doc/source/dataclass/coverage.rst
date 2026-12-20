########
Coverage
########

A covergroup is a ``@vdc.dataclass`` that inherits ``vdc.Covergroup``.
Coverpoints are fields annotated ``vdc.Coverpoint[T]``, and crosses are fields
annotated ``vdc.Cross``. The coverage semantics are IEEE 1800-2023 §19, and
vdc covergroups report through the same model and UCIS export as classic ones
(:doc:`../coverage`).

.. literalinclude:: ../../../examples/dc/04_coverage.py
   :language: python
   :start-after: import vsc.dc as vdc
   :end-before: def main():

.. code-block:: python

    cov = AluCov()
    cov.sample(Op.ADD, 0)          # push coverpoints, in declaration order
    print(cov.get_coverage())      # cumulative (type) coverage
    print(cov.get_inst_coverage()) # this instance

Coverpoints
===========

Push coverpoint
   ``vdc.coverpoint()`` with no ``ref``. Its value is passed to ``sample()``
   (by position, or by name), or set with ``cov.op.set(v)``.

Pull coverpoint
   ``vdc.coverpoint(ref=lambda s: <expr>)``, evaluated from the covergroup's
   state when it is sampled: an arithmetic expression, or a read through a
   ``cg_arg`` (below).

Bins
   ``bins=dict(name=vdc.bin(...), ...)``, with ``vdc.bin(v, ...)`` for values
   and ranges, ``vdc.bin_array(n, ...)`` for ``n`` bins over a range, and
   ``vdc.wildcard_bin(...)``. Without ``bins``, bins are automatic from the
   ``Coverpoint[T]`` width or the enum's members (``option.auto_bin_max`` caps
   the width-derived ones). ``ignore_bins=`` and ``illegal_bins=`` take the same
   specs. ``iff=lambda s: ...`` guards a coverpoint.

Sampling inputs
===============

``vdc.cg_arg()``
   A binding to an external object, given at construction:
   ``TxnCov(txn=t)``. Pull coverpoints read it.

``vdc.sample_arg()``
   A persistent sample formal that feeds pull coverpoints.

A custom ``sample()``
   Override ``sample()`` to extract values yourself, then call
   ``self.assign_from(src)`` and ``super().sample()``.

The synthesized ``sample()`` has the covergroup's real signature (push
coverpoints in declaration order, then ``sample_arg`` fields), so
``inspect.signature(cov.sample)`` and editor completion show them, and a wrong
call raises Python's own ``TypeError``. A formal you leave out keeps its
previous value. Static type checkers cannot see this generated signature; for
checker-visible code, set the typed ``sample_arg`` attributes and call
``cov.sample()``, or use ``assign_from(src)``.

Crosses
=======

``vdc.cross(lambda s: s.a, lambda s: s.b)`` crosses coverpoints; a cross of
crosses flattens to its component coverpoints.

A cross's ``ignore_bins`` and ``illegal_bins`` select cross bins with
``vdc.binsof`` (IEEE 1800 §19.6): ``vdc.binsof(s.a)`` selects a component, and
``.intersect([...])`` narrows it to values and ``(lo, hi)`` ranges. ``&``,
``|`` and ``~`` combine selections. Ignored cross bins are left out of the
coverage; illegal ones are left out and their hits are counted separately.

.. literalinclude:: ../../../examples/dc/06_cross_binsof.py
   :language: python
   :start-after: import vsc.dc as vdc
   :end-before: def main():

``binsof`` must name a component of the same cross. Selecting a named bin
(``binsof(s.a.lo)``) is not supported yet; narrow with ``.intersect(...)``.

Options and weights
===================

``vdc.coverpoint`` and ``vdc.cross`` take ``options`` (SV ``option``:
``weight``, ``goal``, ``at_least``, ``auto_bin_max``) and ``type_options`` (SV
``type_option``: ``weight``, ``goal``, ``comment``) dicts. As in IEEE 1800
§19.7, ``get_inst_coverage()`` weights coverpoints and crosses by their
``options`` weight, and ``get_coverage()`` weights them by their
``type_options`` weight. An item with weight 0 does not count, and a
covergroup whose items all have weight 0 has 0% coverage. A bin counts as
covered once it has ``at_least`` hits.

.. code-block:: python3

    @vdc.dataclass
    class cg_t(vdc.Covergroup):
        a: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
            bins=dict(lo=vdc.bin(1)),
            options=dict(weight=9), type_options=dict(weight=9))
        b: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
            bins=dict(hi=vdc.bin(2)), options=dict(at_least=2))

Covergroup-level options are not supported on the dataclass front-end yet.

Inheritance
===========

A covergroup can be subclassed. Each subclass is its own covergroup type,
reported under its own name, with the coverpoints it inherits followed by any
it declares; ``sample()`` takes them in that order. Subclass a base to extend
shared coverage, or subclass it with ``pass`` to collect identical coverage
for several entities under separate types. The classic ``@vsc.covergroup``
decorator does not support inheritance.

.. code-block:: python

    @vdc.dataclass
    class BusCov(vdc.Covergroup):
        addr: vdc.Coverpoint[vdc.u8] = vdc.coverpoint(
            bins=dict(low=vdc.bin([0, 127]), high=vdc.bin([128, 255])))

    @vdc.dataclass
    class ReadCov(BusCov):          # TYPE ReadCov: addr, burst
        burst: vdc.Coverpoint[vdc.u4] = vdc.coverpoint(
            bins=dict(single=vdc.bin(1), multi=vdc.bin([2, 15])))

    @vdc.dataclass
    class Adder0Cov(BusCov):        # TYPE Adder0Cov: addr
        pass

    @vdc.dataclass
    class Adder1Cov(BusCov):        # TYPE Adder1Cov: addr
        pass

    ReadCov().sample(10, 1)         # addr, then burst
    Adder0Cov().sample(200)

The randomize-and-sample loop
=============================

.. literalinclude:: ../../../examples/dc/05_crv_loop.py
   :language: python
   :start-after: import vsc.dc as vdc
