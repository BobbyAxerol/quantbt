# Q121-16.4 C1 Cold Consumers And Pure Oracles

Date: 10 November 2026 UTC.
**COLD_AND_PURE_SCOPE_QUALIFIED_LIMITS_RETAINED**; phase16.4 remains open.
Scope: [admission](COLD_SUPPLEMENT_ADMISSION.md),
[frozen contracts](SUPPLEMENT_CONTRACTS.md),
[machine outcome](cold_supplement_result.json). No public endpoint, account
engine, mathematical default, tolerance, native artifact or economic result
is changed. No new account, optimizer, model fit, restore/build, network,
positive APF chain, CI/release or later-phase execution.

## Implementation And Executed Gates

Focused research modules under `tools/q121_runtime/cold164/` separate safe
packet decoding, producer mapping, independent equations, limited event
comparison and the serial qualification worker. The reader reuses the existing
safe content-addressed store and bounded NumPy array parsing, disables pickle,
retains immutable byte-owned arrays and freezes nested metadata. It verifies
both main/extra manifests and blob hashes before consuming the saved facts.
No QuantBT package/native module is imported by these workers. The fail-sticky
boundary denies runtime imports, network/process execution and dynamic native
loading. Global runtime ownership, per-command resource admission, one numeric
thread and source pins bracket each final command.

Final source suite: **136 tests PASS, 0 failed/error/skipped**, plus 34 passing
unittest subtests (not 34 additional independent scenarios or market samples).

| Layer | Tests | What was checked |
|---|---:|---|
| Existing blob store | 26 | Hash/gzip/size/path/symlink/custody controls reused under the cold boundary |
| New packet transport/boundary | 23 | Exact arrays, endian/Fortran, immutable bytes, object/pickle rejection, expansion limits, pinned blobs, forbidden runtime/network/process paths |
| Producer archive mapping | 26 | All event clocks/masks/offsets, unknown flows, missing/stale FX, revisions, incomplete/terminal-only input, invalid suppression, retrospective rights |
| Independent fixture equations | 42 | Three receipt forms, payout movement, separately quantized funding, short-option margin, partial recovery/debt, free quota/grace/minimum, dynamic fee reserves and dimension-aware denomination |
| Independent limited trace | 19 | Exact clock/ID/lot projection, first divergence, missing/extra/reorder, immutable rows and explicit missing fields |

These are cold/pure tests, **not actual order admission, liquidation or
current-native execution qualification**. U01-U07 native clauses and U09 runtime
ownership/interrupt clauses still require separately admitted execution.

## U08 - Actual Saved Inputs, Not A Rerun

| Retained archive | Snapshots / distinct sampled times | Invalid | Saved terminal NAV |
|---|---:|---|---:|
| Calendar adverse family | 55 / 11 | index27: `StaleMark(InstrumentId(1))` | 20096.731681100002 |
| Shared adverse generic | 406 / 181 | none | 19565.40392921 |

Both packets are decoded without reexecution or account/NAV recomputation.
Every original array is preserved in an event-tape digest; all issues, four
clocks, revision/price provenance and offset-based account/wallet/position
groupings remain. The displayed NAVs are **saved observations**, not newly
computed economic results or independent accounting certification.

Calendar retains actual terminal lots `[599,-199]` and outstanding positions.
Shared retains quote locked1500000000000, principal50000000000 and
interest48230594 counts; no debt is subtracted from NAV again or silently
treated as a deposit. The complete request, empty capital-flow buffer and
zero history flow counts support the explicit source-bound ATTESTED_NONE
attestation. The UNKNOWN-flow control remains blocked even with zero buffers.
The selected FX rows pass the mapping checks; synthetic missing/stale/future
controls stay explicit rather than becoming peg/zero assumptions.

Both archives return:
- `CHECKPOINT_CONVENTION_NOT_APPROVED`;
- `DUPLICATE_MARK_TIMES_REQUIRE_REVIEWED_PROJECTION`;
- `canonical_returns=null`, `positive_chain_executed=false`.

This is the required **negative/admission result**, not a new engine bug or a
positive APF-chain PASS. Archive-companion revision0 names this derived producer
view, not a fabricated observed-market corrected vintage. Their historical
native generations remain different (`0554d6de...` versus `7b0fc622...`), and
their periods do not overlap: no paired contribution/fit claim follows.

## U10 - Independent First Divergence

The pinned historical triangle's nonzero report projection matches the literal
input-derived expectation at times5/15/25, lot counts1000000/1980000/980100.
Ten declared clock/identity/lot fields are checked in original report order.
Side and absent masks/codes/price/fee-currency joins remain unverified; even
available raw fee counts are not promoted to a complete fee/account proof.

An in-memory corruption changes only the second projected delta
1980000->1980001. It reports event index1, time15,
`field=fill_delta_lots`, expected1980000, actual1980001 and retains the matched
time5 prefix. Wrong clocks, missing/extra/reordered events are also tested;
nothing is sorted or deduplicated to conceal a mismatch. No old packet changes.
The result is **MATCH_LIMITED_PROJECTION / full_trace_status=NOT_QUALIFIED**,
not ECO-11 full price/fee/account/risk trace certification.

## Failures, Work And Resources

The first harness run retains 63 passing cases and26setup errors because its
pytest scratch parent did not exist. The code fix creates that registered
parent; no expectation, source packet, threshold or accounting law is changed.
The first FAIL receipt/log/JUnit is preserved. Successor suites94/125/136/136
and two cold readbacks have their own receipts and source pins; overlapping
counts are **not summed** into a unique test total.

All command receipts, logs, JUnit and source/input manifests remain in
`.maturin/q121-16-4/attempt-001/cold-supplement-01/`.
Recorded qualification time includes the failed harness and every successor;
the machine result records the aggregate, peak RSS and source dependency join.
These are operational counters, not a speedup benchmark. No optimizer or
financial run is repeated to obtain them. One subagent delivered the trace
module/tests; another was closed without a patch, and its bounded equations
were completed locally. Both are closed before cleanup.

## Cleanup And Remaining Authority

[Cleanup receipt](../../maintenance/Q121_16_4_COLD_SUPPLEMENT_CLEANUP.md) protects
all2815prior phase files and2260unchanged source pins, preserves the nine
ledgers/57existing intents, and removes only inactive registered pytest scratch.
No environment, service, private alpha, old evidence or artifact is removed.

Next proposed decision: review the separate
[U08 checkpoint convention](U08_CHECKPOINT_PROPOSAL.md). It recommends original
opening/grid/closing observations with full event/invalid sidecars and an
explicit no-external-flow scope; it is **not implemented or activated here**.
Full U10 needs adequate retained capture or a tiny native grant. Other native
fixtures/U09, D01/D02 activity/lifecycle decisions and U11/final qualification
remain separate. No new whole-card/phase PASS or 16.5 activation.
