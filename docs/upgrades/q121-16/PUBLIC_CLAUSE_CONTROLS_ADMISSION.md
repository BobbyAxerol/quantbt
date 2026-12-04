# Public Clause Controls: Exact Installed Admission

23 November 2026 UTC. Existing Q121-16.8 completion under the owner's standing
in-scope approval; not a new phase, methodology study or venue claim.
First read19:37:57 UTC; hard stop20:37:57 UTC. Earlier grants/costs are retained,
not reset. No CI, publication, new dependency, native/core build or optimizer.

## Fixed Questions And Expected Results

### C01Q/C01E: T03 And E121-03

Use the existing public exact numeric contract and two linear native-currency
instruments, quantity quanta0.06/0.10 and multipliers1/2. Capacity0.50 and
contract-quantity ratio1 give a shared0.30 lattice with lots5/3, residual0.20.
Sequential independent flooring0.50 ->0.48 ->0.40 must be rejected as off the
first leg's0.06 grid before account construction, not rounded silently.

Declare quantity versus exposure units explicitly. Equal underlying exposure
requires contract ratios1/0.5, so the shared exposure lattice is0.60; capacity
0.50 is infeasible and launches no account. A separate feasible capacity0.60
control uses lots10/3. This is not an automatic hedge-ratio fitting feature.

Two separate accounts, capital1,000 quote, currency quantum0.01, modeled
one-way fee1%, gross IM20%/MM10%, no funding/borrowing/slippage. Each enters
long leg0/short leg1 at100, exits reduce-only at120; all facts and freshness
are explicit. Four actual fills per account are required:

| Case | Lots | Gross realized PnL | Four-fill fees | Final cash/NAV |
|---|---|---:|---:|---:|
| C01Q, equal contract quantities | +5/-3 | -6 | 1.98 | 992.02 |
| C01E, equal economic exposure | +10/-3 | 0 | 2.64 | 997.36 |

All positions, reservations and debt must be flat/zero at the end. Preserve
every native posting/fill/clock and report that equal contract quantities are
not neutral when multipliers differ. Use the existing public financial order
route and package DAG, not a Python PnL simulator or new execution endpoint.

### C02: T40

Existing public TWAP, original demand5 lots, child cap2, cadence10ns, start/
submit2 and deadline17; one-lot opportunity at3 and late capacity at30.
All children remain limit100. Final actual fill1/5, explicit Incomplete /
DEADLINE_INCOMPLETE, no undeclared market escalation or late fill after the
declared horizon. Opening quote20,000/base0 becomes quote19,900/base1;
explicit base valuation100 makes NAV20,000. Incomplete quantity is not success.

### C03/C04: CAU-04

Only if final current public applicability cannot be discharged by the saved
exact callback witnesses, qualify their existing tiny base and future-price
mutation on the current installed pair. Economic fill10/receipt12: earlier
callback knowledge0, later knowledge5. Price100 ->101 must preserve callback
prefix before12; terminal quote19,500 ->19,495. Do not repeat native actor-clock
tests, any full account study or original completed optimizer.

## Preparation And Execution Gates

Write/seal exact builders, literal arithmetic oracle, input/output and error
custody, tiny pure/negative tests before staging. Unsupported fields or a bound
that cannot fit hold the affected case; do not raise caps or change economics.
Fresh-stage exact current core8eeb1d3f/native d8f8c07a, verify complete member
inventory/origin/API/ABI/capabilities before and after use. Current derived core
is byte-identical; identify which actual target executes, not two fake runs.

Maximum five new native account/session attempts, including failures, and zero
optimizer proposals/model fits. Debit before each attempt. Save complete raw
native/public/error output before oracle assertions. A failed oracle may be
corrected only by source-backed cold recovery; no account rerun or automatic
financial retry. Original tuples, source and all FAILs remain immutable.

## Budget And Cleanup

Lane `.maturin/q121-16-8/attempt-002/public-clause-controls-01`; one worker/
numeric/Rayon thread. Source commands<=600s (including60s initial reads),
staging/cold<=600s, financial commands<=180s, custody<=300s, total<=1,680s.
Each source/native command<=120s, staging<=180s. RSS<=512MiB source and<=2GiB
staging/financial/cold; available RAM>=512MiB. Retained<=64MiB, combined scratch
and target<=128MiB; reserve5GiB+192MiB and10,000 free inodes.

Full-output limits stay256 arrays/256KiB native header/4MiB native payload,
256KiB financial JSON and2MiB public JSON per case. Use source-informed
admission plus actual full capture checks, not an invented static certificate.
Retain overflow/error custody and stop if a limit is exceeded.

Exact disposable roots: lane `scratch` and
`/tmp/quantbt-public-clause-controls-20261123-01`. No main environment or shared
cache deletion. Disable pytest cache writes outside scratch. Preserve exact
artifacts, source, original receipts, private data/alphas and offline tooling.
Host cwd/fd/maps checks and two full inherited protected hash reads bracket
exact inactive cleanup; keep the stable owner lock. Parent delta SHA-256
`1ee1af3e09e881d75e160739a62f370fb76ba25587eaa97bc12dae3757a5917e`.
No broader310-record/96-WP, observed fidelity, economic edge or release PASS.
