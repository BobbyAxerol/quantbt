# Native V6 carry-in across separate audited owners

The incumbent V6 plan refused a static request with imported positions before
owner creation. Four retained controls used V2 and produced both real owners
across isolated and pooled cross margin. V2's completion horizon remains
historical. The current V6 reporting joins original action membership and
receipt authority across contiguous native books.

Each join requires identical account and instrument definitions, seven cash
buckets, positions, average basis, realized counts and any imported resources.
Pending orders, outstanding carry claims, live managed-product lifecycle and
undelivered feedback at the boundary require full-state restore. Standalone
imported holdings need their original history before closed outcomes become
available. Foreign costs and amounts require the original FX source for each
segment. The report reads the retained ledgers without replay.

The first owner establishes a one-lot long and a one-lot short at 100. The
second owner records a sell at 110 and a buy at 95. Each owner pays its own
settlement-currency fee and converts 108 at 3 or 102 at 1, with a fee of 1
in reporting currency per conversion. Terminal cash is 423 and 201 and both
foreign balances and positions are flat.

| Actual observation | Completed receipts | Net PnL | Fees | Win rate |
| --- | --- | ---: | ---: | ---: |
| 29 | Alpha 29, Beta pending | 123 | 5 | 100% |
| 35 | Alpha 29, Beta 33 | 24 | 12 | 50% |
| [33, 35] | Beta 33 | −99 | 7 | 0% |

The inclusive scope selects the actual owner immediately before its start.
The second owner supplies the 830 reporting cash baseline at 23, valuing the
actual foreign cash at the committed quote of 3 before the first conversion.
A scope starting at the shared boundary 3 uses the first owner's pre-boundary
state and its verified 600 baseline. A single-currency control where Alpha
closes in the first ledger preserves actual receipt 14. Beta closes in the
next ledger at 31. Scope starting at 15 includes Beta alone. Cross-owner
receipt tie-breaking preserves each native dispatch order within each segment.

Cold readback compares 24 candidate books with eight original books and
checks 12 import boundaries. It verifies native account state and recorded
execution separately from the V6 reporting population. Each of source, wheel
and wheel built from sdist passes 82 maintained native controls and 3,319
strict regressions. The exact native artifact retains 1,035 passing Rust
tests, with 12 ignored. Every deployment also reads the older V2 history and
V6 FX witnesses with the same persisted metadata and identities. The earlier
candidate was superseded during this compatibility check. Its logs and build
remain sealed. Local test and build scratch is reclaimed.

This validates audited physical imports and FX in the named V6 recorded
profile. Importing live native orders or opaque carry state, shared package
actions and broader venue execution, margin, FX and hedge remain OPEN. CI
and release await approval.

Scoped local scratch removal and the exact artifact checks passed.
