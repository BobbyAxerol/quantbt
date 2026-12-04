# Atomic Parent Public Controls: Source Preparation

This is the next finite ATM-10 step in existing
[Q121-16.8](../../../upgrade/implement.md#q121-16-8), under the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md). The
[native checkpoint](ATOMIC_PARENT_NATIVE_REPORT.md) is terminal; its grant is not
reset. Do not reopen16.6, completed optimizers or economic studies. This lane
admits **source/pure preparation only**, not build, staging or financial execution.

## Frozen Economic Fixture

Use the public scheduled financial route and an account opening with20,000QUOTE.
QUOTE quantum0.01; BASE quantum1; no opening position, debt or hidden credit.
One package unit buys2BASE spot and sells3linear contracts at price10; contract
quantum1/multiplier1QUOTE per point. Explicit BASE FX10 and derivative mark10,
QUOTE FX1, all economic/available0 with maximum age1,000ns. Gross risk uses
IM100%/MM5%, fully eligible stated collateral, no future observations.

Each actual leg fill pays exactly0.01QUOTE through rate0/minimum1 native count.
Net quote prices exclude fees explicitly (`fees_included=False`); signed net
notional is-1,000QUOTE counts per package unit. This signed net quote is not
spendable principal credit: spot purchases debit actual cash and the derivative
opens at zero MTM. Native fees remain payable separately. No funding/borrow or
venue-observed claim is involved.

Original target10, package starts10/deadline100, abandonment on exhausted
resources, bounded32steps/32attempts, retry delay1. Firm modeled quote capacities
3 at time5 (eligible at start10),2 at22,7 at28; separate quote IDs, prices10,
half-open validity through90. Request20/effect24/receipt28 with submit0,
cancel/amend latency4 and feedback4, except explicitly named controls below.
All times are finite synthetic nanosecond clock controls, not market latency
calibration. Keep graph, account, price, fee and risk rules identical within
paired comparisons.

## Prospective Roster

|ID|Control|Expected physical result at closing100 unless noted|
|---|---|---|
|C01|Native RFQ cancel|M5/A10/E0/C5;4fills, fee4counts, cash1,989,996counts, BASE10, derivative-15, NAV19,999.96|
|C02|Native RFQ TOTAL8|M8/A8;6fills, fee6counts;cash1,983,994, BASE16, derivative-24, NAV19,999.94; final quote retains4units|
|C03|TOTAL4 below physical5|Reject, A10 retained; M10 at final quote;6fills, fee6counts|
|C04|Exact logical retry of C01 at21|Same money/target/first request-effect-receipt clocks as C01; extra transport retained|
|C05|Stale revision1 to2|Reject without reset; M10/A10;6fills|
|C06|Client queued attempt, submit latency15|Cancel effective24 supersedes queued commit25: M0, no fills/fees/quote debit|
|C07|Client commit23 then cancel24, submit latency13|M3/known3 at close; late receipt27 delivered once;2fills/fee2counts, no revival|
|C08|Original target3, upward TOTAL8 at24|Completed parent rejects revival;M3/A3;2fills|
|C09|TOTAL5 equals matched5|Accept A5, M5, no further fill;4fills|
|C10|One allowed atomic attempt|M3, resources cannot reset on parent command; terminal E0/C7 retained|
|C11|Cancel request18/effect22 equals second quote availability|Cancel precedes generated execution at later microstep: M3;2fills|
|C12|Prefix close23 of C01|M5/A10, request pending, effectiveness/receipt not delivered;4fills|
|C13|C12 with future quote28 price/capacity changed|Earlier executed orders, fills, balances, parent state and delivered knowledge equal C12; do not compare future input inventories as executed facts|
|C14|C01 compact retention|Same full financial state/counters and parent quantities; optional trace may differ|
|C15|C01 score retention|Same full financial state/counters and parent quantities; no invented zero fills from omitted detail|
|C16|Modeled native-spread C01|Same economic/quantity golden, not venue-native fidelity|
|C17|Sim-account-atomic with enough public depth for all10 at10|M10 complete before cancel, later cancel rejects;2fills; no forced partial/FOK reinterpretation|
|C18|Absent-component V1 counterpart of C17|Same financial state; no parent-control payload, not whole-packet metadata equality|

General closed-form accounting for matched M and actual leg-fill count F:
cash counts=2,000,000-2,000M-F; BASE=2M; derivative=-3M;
fee counts=F; NAV=20,000-0.01F at the explicit mark/FX. Test these independently,
including negative fees/counts, absent rows and false zero masks. No mini PnL
engine or ranking objective is introduced.

## Exact Preparation Work

Implement local ignored immutable request builders, explicit roster/arithmetic
oracle and pure/negative tests using actual source contracts under isolated
package namespaces. No eager SDK facade, native/JIT/optimizer import. Validate
units, quote/net-price feasibility, affordability/risk arithmetic, causal input
namespaces, retries, profile binding and source identity before outcomes.
Capture/oracle adapters must retain all requested arrays/getters and distinguish
input inventories from executed facts and physical state from known state.
Do not call the proposed18accounts or claim this roster already passed.

An independent delegate may implement only the stdlib closed-form oracle/tests;
main owns request builders and cold harness. Close all writers before sealing.
Reuse521Python contracts and896/339native units only within their unchanged
dependencies; do not execute old account studies. Later final core wheel/sdist,
installed parent/APF/report consumers and18actual controls require a separate
gated admission after source/output proofs. Native wheel remains exact
`d8f8c07a5393602cd45a7e644aedc67264738b176b8a3b129ae9ce0c6416d50c`.

## Budget, Failure Custody And Cleanup

Lane `.maturin/q121-16-8/attempt-002/atomic-parent-public-prep-01`. Capture opening
and immutable90-minute wall stop before edits. Book main180s/delegate60s; pure
commands<=240s, source/booked<=600s, whole including custody<=1,800s. One source
worker/thread, RSS<=512MiB, scratch<=64MiB, retained<=64MiB; keep RAM512MiB and
disk5GiB plus128MiB whole forecast. Only `lane/scratch` is disposable.
Protect predecessor native/source receipts, binaries, artifacts, source,
private inputs/alphas, environments and offline tooling. Keep all failures;
diagnose and register any narrow recovery prospectively, no automatic retry or
deadline reset. Host cwd/fd/maps ownership, two inherited full-hash reads and
exact cleanup receipt are required before committing. No HTTP/build/native/
account/optimizer/benchmark/CI/push/release is authorized by this preparation.
