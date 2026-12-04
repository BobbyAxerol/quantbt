# Native recorded corrections on a working linear reduction

The original Rust audited orders endpoint retains a three-lot long position,
72 available and 22 reserved settlement counts after an observed sale of
one lot at 95. It refuses an incremental revision or bust of that fill when
the ordinary reducing order remains working. Both failed native results
retain the original cash, position, hold and fee.

The proposed native provider supports a defined ordinary reduce-only linear
position correction profile. It binds the incremental report, original
position fill and correction clocks before posterior account projection.
The native owner verifies the remaining reducible inventory and computes the
hold from the same projected corrected position. Release, re-reserve and
report installation are committed together. The actual original and revised
monetary journals remain separately available.

The opening oracle starts from explicitly retained imported four-lot
long basis 100 and 100 foreign settlement counts. Assert the exact cash
and hold after an increase and a bust. Restore before and after the correction
and book only fresh actual fills. Complete funding, proprietary order rules,
configured cross/isolated recorded margin and foreign closure are separate
qualification requirements. CI and release remain held.
