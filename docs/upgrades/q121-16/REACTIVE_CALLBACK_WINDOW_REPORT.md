# Callback Windows, Metric Horizon And Actual Fill Budgets

19 November 2026 UTC. Baseline `cebd2cd`. Status:
**SCOPED_CALLBACK_WINDOW_QUALIFIED / P0--P3_AND_16.7--16.8_OPEN**.
[Admission](REACTIVE_CALLBACK_WINDOW_ADMISSION.md),
[machine evidence](reactive_callback_window_result.json),
[approved plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).

## User-Visible Result

The existing prepared callback runner now executes exactly `[start,end)` with
a fresh flat account, rather than rejecting legacy non-full callback windows.
Immutable market data stays shared; account/order/strategy state is not cached.
Preload and suffix do not execute. Absolute callback/ledger bars and local result
bars have explicit offsets. Final-close/finalize intents cannot execute outside
the window merely because the parent tape contains a following row.

The same Python/Rust account owners implement this behavior. Existing native
fresh seek is exposed with a versioned capability; old wheels refuse before
account construction. Numeric W3 eligibility and deployment continuity are not
silently expanded. Non-full windows prohibit hidden oracle replay.

## Confirmed Defects And Corrections

| Defect | Retained Evidence | Correction |
| --- | --- | --- |
| Bankruptcy scalar sample stops early | Five daily equity marks are `1000,999.24,0,0,0`; old scalar stops at bar2 and reports Sharpe -13.5298057731, while the established full-horizon reducer gives -9.5621664372 | Record remaining zero-account marks, without strategy callbacks/orders; same formulas, complete requested population |
| Fill budget depends on output retention | A scalar account configured for one fill completes two actual fills while retaining zero ledger rows | Check actual account fill count after every committed bar; preserve the exceeded prefix and original error |
| Fresh native opening emits a zero funding event | Independent source review found nonzero fresh starts enter ordinary funding phases in Rust, unlike Python; an event-sensitive strategy could therefore choose differently | Existing chronology state seals its opening-observation bar and validated close marks; reset restores this rule; ordinary later funding remains active |
| Window trace confuses source/local bars | Lifecycle bars3/4 belong to local result bars1/2 for source offset2 | Localize canonical trace grouping only; preserve raw source-ledger coordinates and amounts |

The bankruptcy control still loses all capital. A less-negative corrected
Sharpe is **not** an economic improvement. Historical truncated scalar scores
must not be reused as current full-horizon scores. Legacy V2/V3 financial timing
is retained; corrected chronological execution remains explicit opt-in.

## Current Qualification

| Layer | Current Evidence |
| --- | --- |
| Python pure/source | 282 PASS, no skips; previous98 PASS/one fixture FAIL preserved, not additional unique coverage |
| Affected Rust libraries | 677 engine +128 execution +181 FFI =986 fresh PASS; complete unfiltered named rosters |
| Native artifact | Current default0.4.4 wheel SHA-256 `c4a2783f17cdb02baf570ee478a4afdb7f242554fe9e9f17b49149c888e71501`; RECORD/origin/capability PASS |
| Current clinical execution | 65 calls:57 successful returns and8 expected budget/cancellation errors; one additional same-owner reset execution, total66 |
| Saved-output readback | All65 complete result/error-prefix packets plus reset output PASS; six future-suffix mutation comparisons |
| Optimizer/study | Zero proposals, optimizer runs or market-strategy studies |

Rust unit tests also execute synthetic transitions; they are not included in
the external66-call census. Earlier64 clinical invocations and the first wheel
remain historical after the engine review fix. Requalification was caused by
source invalidation, not by retrying an adverse economic outcome.

## Financial Controls

Capital1000, multiplier1, leverage2, maintenance0.005, one-way fee0.0004,
slippage0. Both implementations and V2/V3/V4 are represented where applicable.

| Scenario | Final Equity | Actual Fills | Fee / Funding | Meaning |
| --- | ---: | ---: | --- | --- |
| Window entry100, exit110 | 1009.916 | 2 | Fee0.084 | Only the requested window trades; terminal intents do not open another position |
| Full-range constant100 | 999.92 | 2 | Fee0.08 | Established full-range financial behavior retained |
| One-bar fresh window | 1000 | 0 | Zero | Initialize/on-bar/finalize intents all remain nonexecutable |
| Insolvent opening after19@100 | 0 | 1 | Entry fee0.76 | Genuine liquidation still operates; scalar and audit use all five daily marks |
| Ordinary08:00 funding while long | 1008.916 | 2 | Fee0.084 / Funding1 | Funding remains active after the opening observation |
| Opening observation exactly08:00 | 999.912 | 2 | Fee0.088 / Funding0 | No synthetic initial settlement event; event-sensitive Python/Rust decisions match |

The funding fixtures are hourly with one explicit legacy UTC boundary, not
daily bars pretending to contain a single8-hour settlement. Audit cases also
pass the independent public accounting invariants. Fill-budget errors retain
two committed fills and zero retained fill rows; this is an after-commit guard,
not rollback or a promise that no bar can cross the configured resource limit.

## Failures, Costs And Limits

Four baseline invocations include two uncertified harness failures: a wrong
context getter before the first fill, then a slotted-state serializer after an
account completed but before its packet was saved. One baseline capture
replacement was therefore necessary; it is not called reuse or a certified
original output. The successful baseline successor actually contains two
invocations, not the erroneous three recorded in its raw summary; aggregate
baseline count remains four. Original logs/receipts are unchanged.

Two zero-account native preflights omitted required config fields; both failed
before account creation. A pure fixture expected a temporary buffer-routing
implementation that was removed in favor of direct local indexing; its failure
is retained. Both native producers succeeded. The second raw producer receipt
is preserved; a separate certificate adds its exact output hash without
overwriting or double-counting that raw receipt.

Aggregate external execution is4 baseline +64 earlier-source +66 current =134.
No financial-logic error was retried. This is correctness evidence, not a
performance benchmark, economic alpha claim, observed liquidity certificate,
or proof for arbitrary event-sensitive strategies and learned WFO pipelines.

Remaining mandatory work includes whole public/planner/WFO policy integration,
remaining error/adaptation/cancellation routes, multi-TP public integration,
venue profiles, authoritative closed-net outcome reporting, original16.7
performance/resource gates and16.8 final artifacts/installed consumers. No
CI, push, release, default promotion or full-phase PASS follows from this report.

The machine index records actual costs, exact protected-file hash passes,
host ownership checks and deletion of only this lane's inactive scratch.
