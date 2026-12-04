# Outer Report Call-Graph Successor

Same actual [admission](EXTERNAL_METRIC_ACTUAL_ADMISSION.md), finite accounts,
caps and 07:00 UTC hard stop; no new financial dispatch or retry.

M4 completed its 16 native dispatches and saved all original outputs without a
financial/getter exception. The oracle rejected eight outer reports because
the initial expectation covered only the four explicitly requested reports.
Cold diagnostic confirms eight records, preserving the original expectation,
FAIL and packets. Source establishes both causes: each selected cold segment
calls `_score_row_from_result(result)` once, which calls `full_report()`; later
the requested `fold_metrics()` calls each fold result's `full_report()` once.

Correct the work expectation, not the account or metric: M4 and M1 each have
four original cold reports plus four requested reports; public M5 has one plus
one. Total outer work is 18 records, including the original nine additional
requested reports. Each remains a root `BacktestResultV2.full_report` request
outside a financial task, with no invented sample count. Unit tests bind these
two call sites and reject a missing/extra report. No threshold, economics,
source producer, formula or result is changed.

The updated roster invalidates fixture-generating oracle expectations; recertify
the source/cold roster, then audit saved M4 packets without a native import or
account run. Retain its original request with `outer_reports=4` and explicitly
record the expected-work correction. Only after PASS may the four pending
cases run. Reverify the unchanged staged wheel and seal a new immutable
runtime config; never overwrite the two earlier configs or source receipts.

The first correction gate retained 27 current harness PASS nodes and stopped
on the separate literal oracle fixture, whose authored counts were still 4/4/1.
Update those three literal expectations and aggregate report totals to the same
source-derived 8/8/2 mandate; keep the failure. Reuse only that unchanged harness
prefix and requalify the oracle/schema remainder before cold/native continuation.
