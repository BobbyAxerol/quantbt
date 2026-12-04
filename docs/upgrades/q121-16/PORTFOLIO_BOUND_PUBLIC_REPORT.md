# Portfolio Bound Public Caller Qualification

20 November2026UTC. **BOUNDED_ACTUAL_SOURCE_CALLER_ACCOUNT_LEDGER_PASS**;
whole16.7/16.8, WFO measurement and soak remain open. Baseline `50c947a`.
[Admission](PORTFOLIO_BOUND_PUBLIC_ADMISSION.md),
[source-only span recovery](PORTFOLIO_BOUND_PUBLIC_SPAN_SUCCESSOR.md),
[machine-readable index](portfolio_bound_public_result.json).

## Actual Work And Accounting
Ordinary SDK imports used current source with actual Numba0.65.1, Python3.12.13
and one numeric thread. No projected package/engine was used for actual controls;
no Rust module was imported. This is not installed-artifact qualification.

| Caller | Kernel calls | Submitted / committed legs | Completed calendar steps | Final equity / fees |
|---|---:|---:|---:|---:|
| Fixed/full |1|4 /4|7|999.6 /.4|
| Equity/full |1|6 /6|7|999.6 /.4|
| Equity/scalar |1|6 /6|7|999.6 /.4|
| Legacy/full, explicit allocation100 |1|4 /4|7|999.6 /.4|
| Fixed shape rejection |0|0 /0|0|Unavailable; no account|
| Fixed after shape rejection |1|4 /4|7|999.6 /.4|
| Fixed report fault after account |1|4 /4|7|999.6 /.4; public report failed|
| Fixed after report fault |1|4 /4|7|999.6 /.4|
| **Eight successor callers** |**7**|**32 /32**|**49**|Independent accounts, not a shared curve|

All seven accounts start at1,000USD and finish flat. Literal independent oracle
checks every equity/position/symbol-PnL/fee/slippage/turnover cell, liquidation,
funding and all retained attribution fields at tolerance1e-9. Equity sizing
reduces targets from(1,-2) to(.999,-1.999) after entry fees; extra two executions
are real size adjustments, not additional closed trades. Fees .4 explain the
entire loss; this constant-price fixture makes no alpha economics claim.

## Source, Failure And Ownership
Each caller has one actual strategy generation, explicitly bound to one
`selected_replay` task before account delegation. Ledger V2 explicitly maps the
opening-exclusive calendar unit; callbacks/Rust FFI remain N/A, never invented
zero. All16raw owner words match independent expected progress. The kernel is
complete even when the registered report fault makes the logical task FAILED.
The registered shape error is a closed preflight with no owner/kernel work.

Full/scalar equity original9-tuples are bit-identical; optional sidecars remain
separate retention choices. Recovery original8-tuples match fixed baseline
bit-for-bit despite shifted calendars; request hashes differ. Earlier frozen
source/work/ledger objects survive subsequent calls and pickle round trips.
This is bounded same-instance recovery, not a memory-plateau/soak certificate.

Original first controls attempt failed before any task/account: harness read a
generation ID after span closure. Keep its complete error/source/work/ledger and
FAIL. Successor reads ID while active; no financial account was rerun. Cumulative
caller attempts are9, including this source-only failure; actual kernels remain7.
SDK bootstrap/import-finder AST matches the original successful startup exactly.

## Qualification And Resources
36distinct current harness nodes:29unchanged oracle nodes reused from original
35PASS, seven affected/new runtime nodes PASS. Architecture, SDK startup, eight
actual caller dispositions and independent cold audit PASS. The six successful
public returns are preserved as complete original pickle and lossless JSON;
the two expected errors retain all available views. Largest public JSON129,304B,
within2MiB; no output fields/audit were stripped or cap raised.

Actual eight-case worker31.403s including fresh JIT/import/capture, observed tree
RSS328,577,024B. These are resource observations, not a speedup benchmark.
Original command FAIL and all cost remain charged. No optimizer, Rust build,
network, old-study/account rerun, accounting/default change, CI or release.

Exact scratch only is removed after host ownership checks; source, original
outputs/FAILs, artifacts, data/alphas, interpreter and offline dependencies stay.
The index requires the final two-pass protected custody and cleanup receipt;
their measured byte/inode/resource values are authoritative.

## Remaining Work
This closes the finite actual portfolio source-to-ledger caller witness, not
missing historical source plans or whole WFO/external metric attribution.
Required distinct portfolio/other owner lifetime, supported reset/cancel cuts,
measurement joins, unresolved matched performance and16.8final installed pair/
coverage/handoff stay OPEN. Reuse valid named witnesses; do not repeat completed
optimizers merely to attach newer telemetry.
