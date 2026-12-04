# Financial Metric Source Join

20November2026UTC, baseline `9e3168c`.
**SOURCE_AND_PYTHON_MET_REDUCER_QUALIFIED / ACTUAL_FINANCIAL_CALLER_OPEN**.
[Admission](FINANCIAL_METRIC_JOIN_ADMISSION.md),
[index](financial_metric_join_result.json),
[telemetry usage](../../actual_work_telemetry.md).

## What Changed
`capture_actual_work(metrics=True,lineage=True,...)` now supplies the original
neutral Python metric capture to its financial ledger reader. Opt-in V2 composes
the original V1 ledger; V1 class/layout/default JSON remain unchanged. No native
financial getter, account, replay, metric computation or report is created by
reading the ledger. V2 validates run/revision, source/metric-parent ancestry, task/request and
original bridge identity; alias/cache reads require the explicit original task.

Financial `_report` records the canonical return inputs actually passed to MET,
after typed observations exist and before the original reducer. Exceptions retain
input support and their original failure. Repeated reductions count repeated
input work, not unique days. Capture off does not read recorder/sample fields.
Undefined/invalid measurement without a reducer does not manufacture sample0.

**These are not native scored bars.** Daily NAV rows, return inputs, native bar
visits and closed trades are distinct populations. All six original V1 counters
remain unchanged; event-only native scored bars stay N/A, unqualified controller
bars stay unavailable. New metric views do not heal missing financial evidence.
Unattributed reports, missing/foreign contexts, interrupted prefixes and missing
sample support remain explicit. An instrumented closed scope is not proof of the
required whole-study metric population; that qualification flag stays false.

## Evidence
40current new source nodes and181existing regression nodes PASS; architecture PASS.
Tests cover detached/deepcopy/pickle ownership, V1 default/layout, explicit V2
opt-in, forged run/revision/request/span/task/alias identity, absent and unbound
reports, failure/cancellation prefixes, overflow, empty support and lazy readers.
Six actual Python MET controls use synthetic three-day NAV100→101→99→104:
total return4%, max DD2/101, three returns, period hit rate2/3, and Sharpe from
the frozen365/ddof1 policy. Full MET output is exactly equal with capture off/on.
Two reductions observe3+3input samples, not six unique days. Failed reducer is
delegated exactly once and retains its exception/input without execution retry.

Cold comparison uses12synthetic source vectors (three roles × static/feedback ×
complete/failed). Default V1 metadata is exactly equal to the preserved original
module; V1 unit/ledger layout, native counter reducer and source reconciliation
AST are unchanged. This is source/schema and Python-MET evidence, not a native
account, installed SDK or full financial-WFO caller certificate.

Independent review exposed three original counterexamples: sibling metric-parent
borrowing, a conflicting source request receiving attribution, and known source
requests being mistaken for foreign when native custody was absent. The exact
initial helper and three cold demonstrations are retained. The
[review successor](FINANCIAL_METRIC_JOIN_REVIEW_SUCCESSOR.md) corrects these;
34affected join/reader nodes PASS, reusing six unchanged MET and181unchanged
regression nodes. Missing custody retains observed samples and null native
counters; contradictions/foreign identities are rejected. Initial narrower
PASS receipts are not promoted as proof of the formerly uncovered cases.

No account/JIT/optimizer/fit/native build/network/CI/release or default/accounting
change. No completed optimizer/account was rerun. Required host custody, exact
scratch cleanup, protected hashes and measured resource/cost values are inindex.
First final custody stopped before deletion due to an omitted intermediate
document preimage. The [custody successor](FINANCIAL_METRIC_JOIN_DOC_CUSTODY_SUCCESSOR.md)
reconstructs four exact document contents against their original seal SHA256s;
it does not claim original stat metadata. Original exception/cost/registrations
stay, and tests/accounts are not rerun for this operational recovery.

## Next Required Proof
Register a finite ordinary financial-window caller on the existing exact native
artifact, save native/account/request/score/metric/ledger before assertions,
independently reconcile source→account→measurement and cold-read without replay.
Keep financial math and artifacts qualified by unchanged dependencies; do not
invent historical metric captures or rerun a full study for newer telemetry.
Native controller bar authority, external unattributed reports/wholeWFO, remaining
R04/R05/R07 and16.8final artifacts/installed/coverage remain OPEN.
