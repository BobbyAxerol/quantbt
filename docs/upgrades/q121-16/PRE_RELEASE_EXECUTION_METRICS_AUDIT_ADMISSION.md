# Pre-Release Execution And Trade-Metric Audit

18 November 2026 UTC. **OWNER_REQUESTED_AUDIT / NO_FINANCIAL_CHANGE**.
The owner requests continuation of the existing completion goal and an audit
of same-bar entry/TP/SL, OKX order conventions and realized-PnL win rate before
release approval. This is an amendment to the existing
[16.7/16.8 plan](../../../upgrade/implement.md#q121-16-7), not a new release
authorization or a passing certificate for newly raised issues.

## Authority And Dependencies

Read [guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[execution ownership](../../architecture/execution-plan.md),
[strategy boundary](../../adr/ADR-RP-002-strategy-engine-boundary.md),
[completion authority](COMPLETION_EXECUTION_CONTRACT.md) and
[cleanup](../../BUILD_TEST_CLEANUP.md). Reuse the existing
[reporting contract](../../metrics/REPORTING_CONTRACT_V1.md) and
[intrabar contract](../../fast_intrabar.md); do not silently redefine either.

## Scope And Required Distinctions

1. Inventory static commands, Python/reactive/numeric native-event routes and
   specialized intrabar paths. Separate source-confirmed behavior, executed
   witnesses and missing evidence. OHLC ambiguity is not observed tick order.
2. Consult current official OKX documentation for attached versus standalone
   TP/SL, trigger source, trigger versus execution price, net/long-short and
   reduce-only semantics. A generic modeled bracket is not venue conformance.
3. Trace default `full_report()`/`show_metrics()` and Reporting V1. Do not
   confuse positive account periods, fill/order counts and completed net-PnL
   trades/actions. Existing report reducers are reused, not replaced.
4. Register counterexamples on completed synthetic observations: positive bars
   in a losing trade, gross profit defeated by costs, still-open partial exit,
   and insufficient ledger coverage/horizon. No inference of trades from a
   position path; no financial replay to make a report available.
5. Record proposed changes, affected evidence/artifacts and missing native
   controls in the unified plan before any financial/default migration.

## Bounded Cold Qualification

New tests: `tests/metrics/test_requested_trade_win_rate_audit.py`.
Relevant existing witnesses: `tests/metrics/test_ledger_oracle.py` and
`tests/metrics/test_ledger_reducers.py`; Python backend only, no Numba JIT.
Run the new population tests plus those two focused suites, then architecture.
Also inspect the original pure intrabar-exit resolver on four literal gap/path
counterexamples and two one-sided controls. Save actual and expected decisions
with mismatch status; this is not an account run or a passing fill certificate.
Source pins include production Python/Rust, these tests/helpers, the detailed
guide and this admission. Persist node IDs, logs, JUnit and immutable receipts.
Block `quantbt_native` import and record native-import census. This tests cold
report reducers, not native fills, installed artifacts or exchange behavior.

Fresh lane:
`.maturin/q121-16-7/attempt-001/pre-release-execution-metrics-audit-01`.
Hard stop: one hour from initialization; commands <=300s cumulative, <=120s
per command, one worker/numeric thread, RSS <=512MiB. Retained <=8MiB,
scratch <=16MiB, publication <=8MiB; disk reserve >=5GiB plus the whole32MiB
incremental forecast, RAM available >=512MiB and free inodes >=10,000.
No native staging/import/account, optimizer/model fit, build, market-data
download, service termination, CI, push or release. Official-document browsing
is read-only and does not authorize market-data collection.

Only the exact new lane's `scratch` directory is disposable. Host ownership,
source/artifact/evidence hashes and the owner's unrelated plan hunk are checked
before cleanup/commit. Historical FAILs and all existing optimizer/account
evidence remain untouched. On failure preserve the receipt and diagnose cold;
do not launch a successor financial account under this admission.

## Exit Gate And Next Step

Audit exit requires source references, named existing/missing witnesses,
current cold outcomes, honest limitations and a cleanup receipt. It does not
close16.7/16.8 or the new execution/default-reporting concerns. A later fix must
register exact semantics and migration, independent expected money/fill traces,
cross-route Python/Numba/Rust parity where applicable, retention/default
compatibility and source/artifact invalidation before execution.
