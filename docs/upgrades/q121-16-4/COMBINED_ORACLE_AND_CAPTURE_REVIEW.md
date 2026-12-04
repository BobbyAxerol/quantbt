# Q121-16.4 Combined Oracle And Capture Review

Status: COMBINED_ORACLE_UNIT_QUALIFIED / NATIVE_TRADED_LOAN_NOT_RUN /
DECLARED_FULL_CAPTURE_EXCEEDS_CURRENT_CAP_CONDITIONALLY.
Date:9 November2026 (Asia/Saigon). This source-only round runs no new finance.
Read [source readiness](CAMPAIGN_SOURCE_READINESS.md) and the
[pending long-campaign admission](LONG_CAMPAIGN_PROPOSAL.md).

## Combined Financial Oracle

New cold modules separate loan identity/law evidence from linear spot/perp
reconciliation. The unchanged no-debt oracle supplies exact actual-fill,fee,
funding and price primitives; the pure loan reference supplies principal,
per-event rounded5%Actual/365interest and interest-first repayment. Original
wallet/NAV buffers retain financing effects throughout; no cash-normalized
copy is passed off as a real account and no requested order becomes a fill.

Twenty-one hand-encoded cases PASS in`combined-oracle-guards-02/receipt.json`
under`.maturin/q121-16-4/attempt-001/`. Positive witnesses include actual-fill
partials/flips,spot residual inventory,funding,fees and financing together:

| Hand-encoded fixture field | Independent literal value |
|---|---:|
| Actual fills |6|
| Checked observations |19|
| Fees |0.21400000USDT|
| Funding |-1.00000000USDT|
| Realized derivative P&L |25.00000000USDT|
| Interest |1.09589041USDT|
| Terminal quote cash |19,982.69010959USDT|
| Terminal spot inventory |0.6ETH|
| Terminal NAV |20,066.69010959USDT|

The remaining0.6ETHis valued using its supplied140USDTprice; do not confuse
cash with NAV. In a distinct500USDTrepayment-budget witness,principal
501.09589041USDTremains and cash is20,483.786USDT; net NAV is unchanged.
This validates retained debt,not forgiveness after an attempted repayment.
Negative cases alter draw income,intermediate interest,price/fill/fee/funding,
postings,node/source/clock lineage or terminal state and must fail.

`combined-oracle-cold-01.json`then reuses three stored real-price pilot packets
(family/generic base and family fee stress):all3,102observations reconcile with
zero error,95,890,410interest counts and exact closing cash. Each has0trades;
their status explicitly says WITHOUT_TRADES. The21unit goldens are not new
observed campaigns or a native traded-loan certificate.

Scope remains one accepted quote draw and one repayment attempt;no loan fees,
recall,corrections,capitalization or arbitrary opening debt/inventory. Repayment
must follow actual fills without pending cash reservations. A cash-shortfall
repayment remains unsupported by this combined checker rather than being
misclassified as PASS;the separate pure reference retains that arithmetic.
Risk admission,policy correctness,venue realism and complete phase acceptance
are not proved by structural posting continuity or this accounting oracle.

## Capture Count: Stronger Than Linear Extrapolation

Current native/Python contract allows100,000snapshots. A new source-cited
counter has24pure tests,including same-clock timer dedup,gaps,active intervals,
late funding and distinct modeled opportunities even with no orders.
`campaign-capacity-source-02.json`binds the exact Rust/Python source and the
existing full-price/rate snapshot. It assumes the successful continuous client
package remains unstopped through repayment,zero latency and complete capture.
Here "client" is the Rust scheduler actor locus,not Python-owned accounting.

| Required component in the declared candidate | Count |
|---|---:|
| Source closes/funding/action-refresh carry inputs |39,628|
| Borrow terms + explicit daily accruals |722|
| Package configuration + risk updates |105|
| Distinct modeled opportunity inputs |416|
| Opening/daily-grid/closing boundaries |732|
| **Listed-input/boundary subtotal** |**41,603**|
| Conditional carry valuation feedback |40,349|
| Conditional risk valuation feedback |104|
| Conditional distinct active client wakes |18,441|
| Mandatory matches for distinct opportunities |416|
| **Conditional lower bound** |**100,913**|

Source clauses are in the machine receipt and
[counter](../../../tools/q121_runtime/campaign164_capacity.py). Per-carry
valuation feedback and client wakes follow native package lifecycle/runtime;
distinct opportunities schedule Match even without active orders. Same-clock
nodes are not discarded as duplicate financial records,but timer triggers are
conservatively unioned. The bound omits decisions,order commands/fills and other
feedback,so it is not an exact total or an upper bound.

Even the comparison using only first/last explicit risk updates has conditional
lower bound100,709. These are conditional **source proofs**,not measured failed
native campaigns. A rejection/stopped package can have a different path; that
does not certify successful complete capture. The earlier107,536linear pilot
screen remains retained as a historical warning,not the basis of this proof.
The existing1,000,000native cell budget is a separate constraint;no claim is
made that passing a snapshot count alone proves memory/output admission.

## Consequence And Recommended Owner Decision

Do not run the complete candidate against a known-insufficient capture contract
merely to obtain a predictable partial-output error. Do not shrink the horizon,
split independent accounts,turn off capture or silently raise caps. Economic
scope and one continuous native account remain unchanged.

Propose a narrowly versioned,explicit observation-budget request,keeping legacy
v1/defaults/canonical identities unchanged. Candidate v2ceiling:200,000snapshots
and2,000,000cells,under existing measured RSS/disk guards. A separate v2input
type/handshake should reject unsupported artifacts before mutation;output
financial buffers and economic clocks remain unchanged. It must be tested at
both budget edges,for rollback/complete-output failure,ownership/copy/reset and
v1/v2accounting/retention parity. No native core change or rebuild is approved
merely by writing this recommendation.

This is a resource-contract extension to serve the declared workload,not a
tolerance change,an economic model change or a way to relabel a failed gate.
Lossless chunk export remains an alternative architecture,but is not silently
implemented as a larger,new FFI/session feature here. Any versioned extension
requires separate owner approval and exact new native artifact qualification.
The original long-campaign resource/recipe approval also remains pending.

## Work And Operational Boundaries

New current pure scopes:21combined cases+24capacity cases,not a sum of repeated
runs. Existing74pilot and43source/loan cases are reused;unchanged accounting
primitives are not rerun as another strategy study. Combined cold audit takes
0.6326seconds;capacity/source proof1.6704seconds,including immutable preparation.
Peak cold/proof RSS210,980,864/223,944,704bytes. These are not native execution
benchmarks,speedups or economic evidence. Both source pin sets remain exact.

No new native session,network,optimizer,build,restoration,environment change,
CI,push or release. All raw/failed/passing evidence is retained. Only registered
inactive pytest scratch may be cleaned after host PID/FD/maps checks;the
terminal[cleanup handoff](../../maintenance/Q121_16_4_COMBINED_SOURCE_CLEANUP.md)
checks161hostPIDs/6,516protected files,0mismatch/busy. No scratch exists,so
removed paths and actual recovery are0;retained19.043MiB stays below64MiB.
Parent16.4is OPEN;
16.5/16.6remain sequentially waiting.
