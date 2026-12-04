# Financial Metric Native Window Caller

20November2026UTC; baseline `fcd4c7c`.
**ONE_ACTUAL_FINANCIAL_WINDOW_ACCOUNT_AND_METRIC_JOIN_PASS / FULL_PHASE_OPEN**.
[Admission](FINANCIAL_METRIC_NATIVE_ADMISSION.md),
[retained fixture correction](FINANCIAL_METRIC_NATIVE_FIXTURE_SUCCESSOR.md),
[machine-readable index](financial_metric_native_result.json).

## What Actually Ran
One ordinary source-SDK financial window delegated to the original static
native account. `FinancialWfoWindowV1` and shared `execute_window` were used;
this is not a whole `QuantBTEndpoint.walk_forward(...).backtest(...)` scheduler
or optimizer study. Fresh-stage exact wheel SHA256`c02dc97b...`, version0.4.4,
API0.4/ABI0.5 matches all404current Rust source pins. Core source imports are
normal, not synthetic namespace substitutes. No Rust/core build was needed.

Synthetic account0 opens with1,000USD. Three accrued investment operations are
receivable+1, interest+2, receivable+4; no external capital, fees, orders or fills.
All facts/clocks are modeled fixtures, not market/venue observations.

| Measurement | Registered expectation | Actual |
|---|---|---|
| Daily NAV |1001,999,1003|Exact match|
| Daily returns |.001,-2/1001,4/999|Match within1e-12|
| Final NAV |1003|1003|
| Total return |.003|.003|
| Max DD |2/1001|.001998001998002|
| Daily Sharpe,365/ddof1 |6.378931543498444|Match within1e-12|
| USD terminal buckets |1000,0,0,0,2,5,0|Exact match|
| Orders/fills/callbacks |0/0/0|Measured0/0/0|
| Original native execution crossings |1 static batch|1; getters excluded|
| Native scored bars |N/A|N/A, not3days or72hours|

USD buckets are available,reserved,locked,principal,interest,receivable,payable.
Thus cash stays1,000, interest2/receivable5 remain outstanding; NAV increase3
is not cash realized profit. Independent oracle checks all terminal/daily/
event wallet and NAV cells, complete score/physical histories, empty positions/
reservations/flows and original activity, not merely terminal equity. The high
Sharpe on three synthetic observations has no empirical economic meaning.

## Source And Metric Evidence
Exactly one literal generation binds one `selected_replay` task and one actual
native request/account. Metric records are:

| Record | Work | Attribution |
|---|---|---|
|1|Original daily-NAV measurement|Actual task/request/account|
|2|Canonical MET inputs,3returns|Child of1, same original request/account|
|3|Full-report read inside task|Actual task/account; no new execution|
|4|Full-report read outside task|Explicitly unattributed, not assigned by guess|

Complete instrumented capture is true, financial attribution of every record is
false because of record4, and required whole-study population remains false.
Three return inputs are not native bars, unique execution steps or closed trades.
Reading the ledger does not run an account or recompute a metric. One additional
Python cold remeasurement of the original saved result confirms bit-identical
score/report/array identities; it is booked separately, not an account replay.

## Qualification And Resource Cost
10distinct current harness nodes PASS: seven unchanged initial PASS reused,
three corrected/unrun nodes then qualified. Initial pure gate's field-access
FAIL remains; it happened before staging/account and did not alter the request.
Preparation, architecture, exact surface, one native caller and independent
full-packet cold audit PASS. No completed account or optimizer was rerun.

Native capture retains140logical arrays,112,314rawB/19,253encodedB. Whole public
supplement46,340B, financial report1,382B; all original fields preserved, within
unchanged caps. Original native output was saved before adaptation/measurement.
Actual account/capture/cold segment .423s; whole control process5.302s including
SDK imports. These are resource observations, not matched latency/speedup claims.
Exact host cleanup/two protected hash passes and actual bytes/inodes/cost appear
inindex. Source, wheel, all outputs/FAILs/data/alphas/env/offline dependencies stay.

## Scope Still Open
This qualifies one static financial-window integration, not feedback, whole
WFO/candidate study, native controller scoring bars or final installed artifacts.
An independent [legacy alias/source review](FINANCIAL_LEDGER_ALIAS_SOURCE_REVIEW.md)
identified three cold-reader validation gaps; reproduction/correction is next,
not silently covered by this physical-only caller. WholeR04/R05/R07,16.7/16.8
and CI/release stay OPEN. No accounting/default/Ridge/sampler changes.
