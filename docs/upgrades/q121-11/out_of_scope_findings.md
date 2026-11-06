# Pre-existing Optional Options/Nautilus Test Failures

The expanded Q121-11 regression ran2,382 cases and retained2,380 passes plus
these two failures. Neither test, the options/Nautilus adapter nor option
validation was changed in Q121-11. A source-only checkout of the approved
baseline `d7b5145d7b1b7f09d8829e8d6f1b5e06ab29d3bc`, in registered fixture scratch
with the same environment and identical tests, reproduced both failures.

| Case | Observed Failure | Disposition |
|---|---|---|
| `test_nautilus_option_two_leg_spread_and_settlement` | The result has no fill-component rows; the test expects quantity, fill_price and fee rows. | Baseline failure reproduced; not a Q121-11 native-package regression or a passing option certificate. |
| `test_nautilus_option_underlying_delta_hedge_is_labelled_future_work` | The legacy covered-call request refers to unregistered `BTC-PERP.TEST`; current validation raises `OPTION_PACKAGE_UNKNOWN_INSTRUMENT` before the old test's future-work report expectation. | Baseline failure reproduced; do not weaken the instrument guard to make the test green. |

Evidence is retained at:

- `.maturin/q121-11/attempt-001/regression-final/`: original expanded FAIL receipt.
- `.maturin/q121-11/attempt-001/legacy-baseline-check/`: actual baseline test log
  and JUnit, still containing both failed tests.
- `.maturin/q121-11/attempt-001/legacy-baseline-comparison.json`: baseline/source
  identity and explicit `TWO_PREEXISTING_FAILURES_REPRODUCED_NOT_TEST_PASS` status.

The bounded diagnostic wrapper's success means reproduction matched, NOT that
the two tests passed. The affected passing regression deselects exactly these
two named cases, with the deselection visible in its command, receipt and log.
There are no hidden mandatory package skips or replacement expected values.

Reconcile the legacy optional adapter/fixture expectations separately before
claiming the entire options suite or entire repository is green. This report
does not authorize new option semantics, full mixed-instrument support, issue
closure or an automatic follow-on phase. Q121-12's family integration remains
separately approval-gated.
