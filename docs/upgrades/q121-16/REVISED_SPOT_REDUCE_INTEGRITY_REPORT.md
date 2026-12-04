# Funded native spot reductions after correction and restore

An earlier recorded spot sale had one filled unit and one canceled unit.
The incumbent later revised the sale to two units even after a separate
reduce-only order had sold the remaining original unit. The revised book
generated base available of −1 while allocating the second order's hold.
The later original sale consumed that hold. The old terminal book carried
415 quote and −1 base. The control without a second exit finished with
309 quote and zero base under the same correction.

The existing native correction pass now records an unfunded base sell when
it rebuilds the affected account. The recorded order owner checks those
facts against the original reduce-only operation roots before commit. The
calculation uses actual available base, the same order's reserve and any
positive fee charged in base. The shared account commit path also refuses
a raw base-fee revision that invalidates an earlier funded sale.

The contradictory correction stops with both original fills, 310 quote and
zero base. The audited checkpoint decoder checks revised cash even when a
reserve operation first made base negative before an owned sale consumed
that reserve. Valid older checkpoints restore without replaying a fill.
Bad checkpoints stop before a restored owner is published.

General spot borrowing, arbitrary cross-product debt, package, venue
settlement and margin/hedge composition remain OPEN. Original and revised
audit evidence keep their actual clocks and scope. CI and release await approval.

The Rust, native integration and strict regressions pass 1,035, 128
and 3,319 cases respectively. The Python suites pass on each of the
three artifacts. Each artifact also passes both closeout policies in
OHLC and OLHC windows, including restored native source timestamps.
Local build and test scratch was reclaimed.
