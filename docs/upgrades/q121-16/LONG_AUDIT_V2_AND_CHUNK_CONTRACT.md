# Packet B - Bounded Long Audit And Whole-Output Chunk Contract

## Prospective Scope

The continuing execution authorization covers this source extension before any
long account outcomes. Keep the completed eleven controls and all old receipts.
The one-account/coordinator contract and the five730-day research accounts are
unchanged. No downsampling of market/risk events, shortened horizon, optimizer
rerun, account reset at chunk boundaries or omitted requested audit.

## Native Audit Budget V2

Add an explicit `ta_bar_configure_v2` source event carrying the existing six
configuration values plus a finite maximum audit-row budget. Require a separate
native capability `financial_ohlc_controller_audit_v2` before mutation. Existing
V1configure payload, identities, default16384row cap and economics stay intact.
V2permits a declared budget in1..200000rows; the730-day TA maximum is bounded by
five rows/open plus two rows/completed range, so131072rows covers at most17520
open/range pairs without pretending every possible input has that horizon.
Reject excess before the affected state/financial mutation; never drop rows.

The new budget changes storage admission only: actual fills, entry basis,
fees, risk/margin, priority, clocks, partial/reversal/residual behavior and
native-currency postings remain the same. Audit V2has explicit report metadata;
V1returns the old report shape. Public summaries for V2must distinguish summary
from the complete raw native audit and attach/identify its full archive; do not
put an unbounded raw audit list into a supposedly bounded JSON projection.

## Lossless Whole-Output Archive

Persist the complete native getters, public metadata, native/public observation
histories and errors. Encode controller audit rows into reversible typed columns,
including nullable signed128-bit level intermediates, masks and exact float bits.
Do not reinterpret those values as64-bit IDs or infer missing audit fields.

One full account uses an explicit versioned manifest and multiple bounded
segments, not one oversized legacy packet. Each segment keeps the unchanged
256arrays/256KiBheader/4MiBdomain; global manifest/header remains256KiB. Split
primitive arrays losslessly, preserve dtype/shape/order and offsets, hash every
payload and commit only after all refs reconcile. Initial per-account raw
allowance128MiB/at most1024segments is a finite source/writer limit, not a
measured forecast or automatic runtime grant. Remeasure on a fixed pilot before
admitting five accounts. Unknown shape/error/overflow retains uncertified
evidence and stops; it cannot certify finance or silently trigger another run.

Chunk boundaries affect persistence only. They never reset account, position,
reservations, debt/claims, policy state, funding cursors, RNG or liquidity.
Readback reconstructs the same complete normalized result and original audit
order. A summary links to full native/archive evidence rather than claiming a
different reduced view is the raw result.

## Source And Qualification Budget

Source package: one parent and disjoint archive worker, no financial execution.
Before tests, seal all writers' finished files and the selected test roster.
Source/cold commands<=600s,RSS512MiB, scratch64MiB, new retained32MiB, disk5GiB
plus96MiBforecast. Retained is within the continuing256MiBincremental allowance.
Preserve original failed attempts; finite diagnosed successors remain explicit.

Require pure/negative tests, V1/V2same-economics Rust witnesses, budget/overflow/
rollback, handshake denial on the old wheel, lossless multi-segment roundtrip
and whole-output/accounting guards. Native build/exact-wheel qualification is
registered separately with its forecast before execution; no speculative build.
Then admit only the small fixed pilot needed for runtime/output forecast and
coordinator/own-inventory parity, before the five unchanged730-day accounts.
