# Async Action Completion And Reporting

22 November 2026 UTC; source baseline `9564691`. Approved EXM-04/05 inside
Q121-16.7. [Admission](ASYNC_ACTION_COMPLETION_SOURCE_ADMISSION.md).

**265 current source/cold/report nodes, 21 custody tests and architecture PASS.**
No native account, optimizer, model fit, build, network, CI or release.

## What Changes

`ActionRosterV2` carries explicit `ActionCompletionV1` authority. The shared
ledger reducer distinguishes a complete closed economic action from an open
action whose currently known position outcomes happen to be closed. A pending
order, repayment, claim or settlement is not erased by flat inventory.

The legacy `ActionRoster` still means a complete synchronous roster and keeps
its fields, serialized identity and closure semantics. Reporting is cold and
opt-in: no financial simulation or scientific objective changes. The same
Reporting V1 reducer feeds official `full_report(reporting=...)`,
`show_metrics(reporting=...)` and JSON/text output.

## Literal Meaning

| Recorded Condition | Required Result |
| --- | --- |
| Legs +117/-80, shared cost -5; repayment pending | +32 realized outside the closed population; open action count 1, closed count 0, win rate undefined; unrealized N/A without its own valuation witness |
| Same members and costs, complete economic terminal witness | One closed action, net +32; costs counted once |
| Last leg closes at 11, settlement completes at 24 | Scope and streak order use terminal 24, not leg 11 |
| Membership not sealed | Whole closed-action population unavailable, not 0 wins or a selected favorable subset |
| Foreign result/cutoff, future availability, terminal before a member closes | Reject malformed authority; do not invent completion |

The terminal witness can report a fully unwound failed package as economically
closed, or a successfully executed package as still open. It does not predict
future costs. Pending/open realized PnL is not a finalized win.

## Qualification

| Current Module | Executed PASS Nodes |
| --- | ---: |
| New typed completion, literal costs, scope, valuation and negative controls | 96 |
| Official full_report/show_metrics, cache isolation and legacy float-order regression | 5 |
| Existing ledger reducers and independent oracle | 39 |
| Existing overflow/status/cost-allocation tests | 24 |
| Existing synchronous intrabar action producer/report controls | 101 |
| **Current source total** | **265** |

All named nodes ran, none skipped. The 24 overflow tests include Python and
disabled-JIT NumPy/Numba branches: this is source/statistics parity, not compiled
nopython or performance certification. Official methods use literal completed
observations, not newly simulated financial accounts or installed artifacts.

Initial 264 source nodes and 20 custody tests also passed; these are historical
receipts, not added again to current counts. Final review identified a candidate
legacy-only floating addition-order change. The
[prospective source successor](ASYNC_ACTION_LEGACY_SUM_SUCCESSOR.md) preserves
the original record order: A=1e16, B=-1e16, A=1 must sum to 1, not regrouped 0.
Affected source tests were requalified with the added regression. No financial
account was rerun and no native code, fee, position or margin rule changed.

The largest observed source command RSS was 169,652,224 B. Command and custody
costs, including initial/successor invocations, are recorded in the final index.
No execution speedup or full async native-route claim follows from these tests.

Final exit first stopped before hashing/cleanup: a publication fixture's
monkeypatch redirected progress output into synthetic scratch. All 60 original
setup/call/teardown records were recovered byte-for-byte, with original paths,
hashes and complete scratch archive retained. The
[cold recovery](ASYNC_ACTION_PROGRESS_RECOVERY.md) freezes the future progress
root; 21 current custody nodes passed with complete correctly placed telemetry.
The failed exit remains FAIL, its cost is charged, no account was rerun, and the
265 unchanged source/report nodes were not rerun for this instrumentation fix.

## Native Financial Authority Still Required

A separate read-only source review identified these exact export boundaries:

- `rust/native_event/src/financial_output.rs` retains terminal lots/basis and
  realized totals, plus position postings, but not before/after realized counts
  for every position posting. Cash postings lack typed cost/channel attribution.
- `order_output/packages.rs` retains package/leg aggregates, but not the full
  authoritative order/event/report membership and physical/known completion
  clocks already held by `PackageLegStateV1`.
- Native `execution_operations` links order/report to committed operations;
  this exact relationship must be exported rather than guessed from timestamps.
- Funding entitlement/payment/correction needs its original instrument and
  dependency linkage. Current aggregate carry trace is not a substitute.

These are not newly executed native tests. Shared typed caller observations are
usable through explicit ReportingRequest, but do not automatically qualify a
native-currency package/action producer. Request/source strings are provenance,
not signatures; an adapter must verify their binding to its original request
and complete owner facts. Financial `COMPLETE`, entry Filled, package execution
completion and account-wide outstanding counts are not action PnL authority.

## Remaining And Exit

Automatic generic/financial/async source integration, final lifecycle matrix,
R04 actual-work lineage, affected R05 performance, remaining Q121-16.7 and final
16.8 source/artifact/installed/privacy qualification stay OPEN. Native accounting
and previously saved account outputs are not changed or rerun by this lane.

Final [result index](async_action_completion_source_result.json) and
[cleanup receipt](../../maintenance/Q121_16_7_ASYNC_ACTION_COMPLETION_SOURCE_CLEANUP.md)
are created only after complete source gates and two-pass host custody. They
do not turn unsupported routes or historical FAILs into PASS.
