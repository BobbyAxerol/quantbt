# Native funding handoff /143

The audited V6 recorded stream can carry native funding entitlements,
the current payment amount and revision, and registered future
funding events across a detached owner boundary. The entitlement
keeps its original account, instrument, eligible lots and exact
reference price. The native executor applies payments and corrections
at their original availability times. Existing account receipts carry
already booked effects until their original client delivery.

A new correction can reference an earlier paid funding entitlement.
A repeated revision is rejected at admission even if its external
event identity changes. An entitlement economically at or before the
inclusive cutoff requires its original position history and fails
explicitly when the detached route lacks that history.

## Matching and accounting

The exact /142 pair refused eight cases with registered pending
funding and two newly learned revisions referencing a payment in
the predecessor. The /143 pair matches the uninterrupted native
book in isolated and pooled cross margin.

- Before entitlement, after entitlement and after booking cutoffs
  preserve one eligible lot, an original payment of -1 and its
  correction delta of -1. Final cash is 106 and 92, fees 5,
  net PnL -2 and closed-action win rate 50%.
- Rounded-zero payment discharges at its actual exchange time 24.
  A zero monetary revision creates no client receipt. A nonzero
  revision received at 33 retains that completion time.
- The foreign-currency control values the original payment at
  reporting FX 2 and the correction at 3. Recorded funding cost
  is 5 after conversion. Reporting balances are 1318 and 1276.
  Both foreign balances clear through the original spot operations.
- The relabeled revision and historically effective entitlement
  refusals preserve the owner generation. The first retains cash
  and permits the qualified append afterward.

## Local qualification

- 14 new funding controls and adjacent source
  tests pass on the exact source and native pair. 746
  installed cases pass, including 20 /94–/95 controls.
  The core wheels share one installed regression because their bytes match.
  The offline sdist-wheel install and import took 6.83 seconds.
- 2 new checkpoints and two sealed /142 checkpoints
  restore with the expected receipt clocks and native books.
- Rust passes 1,095 tests with 12 ignored.
  The module ownership gate passes. Cleanup reclaims
  309,211,136 filesystem bytes.
  The original refusals and source diagnostics are retained.

## Remaining scope

Economically historical entitlements whose eligibility time precedes
or equals the detached cutoff require original position history.
General scheduled product effects, depth/queue inputs, shared strategy
or package execution, general outcome and restore, native
margin/partial/async/FX/hedge, and Q121-16.7 and 16.8 stay open.
The historical Rust case still lacks boundary evidence. Nautilus stays
opt-in for owned stops. OHLC and OLHC are declared paths. CI and release
await approval.

[Machine-readable result](native_funding_handoff_result.json).
