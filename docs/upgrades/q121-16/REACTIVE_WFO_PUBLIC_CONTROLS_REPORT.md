# Reactive WFO Public Controls

18 November 2026 UTC. **PASS_SCOPED_PUBLIC_SCALAR_PROCESS_CONTROLS_NOT_WHOLE_WFO**.
Current Python source/public endpoint and one exact native wheel were exercised;
this is not installed-core-wheel, optimizer, mature-meta or whole-study proof.
[Admission](REACTIVE_WFO_PUBLIC_CONTROL_ADMISSION.md),
[cold accounting](REACTIVE_WFO_PUBLIC_COLD_CLOSEOUT.md),
[publication successor](REACTIVE_WFO_PUBLIC_INDEX_SUCCESSOR.md),
[machine results](reactive_wfo_public_controls_result.json).

## Fixed Experiment

Reuse `tests/test_phase76_reactive_wfo.py`: 180 synthetic UTC daily observations
from January 2024; rolling IS 45D/monthly OOS from March, four reset-flat folds,
two IS subperiods, seed 17, fixed `direction=1.0`, zero optimizer proposals/fits.
Account 20,000, leverage 3, maintenance 0.005, one-way fee 0.0004, slippage 1 bps,
funding enabled. Public next-open event lifecycle remains unchanged.

Eight normal calls = Mode 1/4 x scalar/process x capture off/on. Four further
calls intentionally raise the registered callback sentinel in the first IS
account. These are expected negative witnesses, not economic losses or unknown
failures. Process transport is not counted as a second account. No alpha study
was rerun. Exact native wheel SHA256:
`12f857650c8f7ed8ec3e65e5c559fd140425992019c3300cfd15decb22b2b4f9`.
Build/source/RECORD, fresh origins, ELF, capability and one-thread startup were
checked before finance. No rebuild or environment replacement.

## Actual Results

| Measurement | Qualified result |
|---|---:|
| Public calls / optimizer proposals / model fits | 12 / 0 / 0 |
| Native execution intents | 116 |
| Complete native returns / registered error intents | 112 / 4 |
| Enabled source score records, complete / failed | 40 / 2 |
| Observed score account starts | 42 |
| Observed execution attempts / committed steps | 1,326 / 1,326 |
| Observed callback dispatches | 1,326 |
| Observed commands / committed fills | 82 / 82 |
| Observed native reducer entries / completions | 1,326 / 1,326 |
| Cold-OOS audit windows not joined to work lineage | 32 |
| Current pure nodes / additional unittest subtests | 34 / 27 |

Counters belong only to the enabled score cohort, including failed callback
prefixes. A callback can fail after its native bar/metric commit. Capture-off
and unjoined work are not invented as zero. Reducer observations are not external
scored bars: six-counter/whole-study completeness remain false and `scored_bars`
null. Mode 4 has 16 windows/call (12 score + 4 cold OOS); Mode 1 has 12 (8 + 4).

Complete native outputs precede adaptation/assertions; complete public objects
precede reduction. All raw financial fields match capture off/on exactly,
excluding only seven source-grounded root timing keys and the added physical
sidecar. Public fold/trial/candidate tables, params, tasks, scores, financial
paths and orders/fills/trades also match. Full public runtime/timing metadata
parity is not claimed; all original objects remain retained.

## Accounting And Failures

Cold arithmetic reconciles all 32 audit accounts from opening cash, actual
signed fills, funding cashflows and marks. It independently checks next-open
bars, one-unit quantities, slippage, fees, accepted net quantity, initial/
maintenance margin and terminal flat equity. Maximum equity difference is
3.637978807091713e-12 versus predeclared 1e-9 account-currency recombination
tolerance; raw financial parity remains exact. Funding schedule/rate computation
is not independently proved by reconciling those same funding cashflows.

All four sentinel errors/prefixes remain; no financial invocation was retried.
Five operational failures stay separate: initial capacity admission, index
destination, absent-index follow-up read, pytest setup and absent-scratch cleanup
preflight. The successor allows only the exact public index; no guard is bypassed.
Failed setup ran zero test bodies; its four unexecuted tests subsequently passed.
No historical FAIL becomes PASS or financial source/accounting/default changes.

## Cost And Resources

Guarded command lifetimes total 92.046517069 seconds, including failed setup;
maximum observed tree RSS is 314,695,680 bytes. This is instrumented qualification,
not a benchmark. Original 1,200 command seconds, 120 seconds/command, one financial/
numeric worker, 2 GiB RSS and 5 GiB disk reserve remain unchanged.

The pilot's 43-second forecast omitted fresh Python bootstrap and stays a scope
erratum. Full-command recomputation gives 167.793496260 seconds with the same
2x headroom, retrospectively, not replacement prospective admission. The runtime
guard counted full subprocess lifetimes. A conservative 180-second allowance
covers source/diagnostic/seal/publication/final operations outside command receipts;
it is not measured speed or a zero-cost assertion.

Host cleanups removed only exact native/pytest scratch: 5 files/3 internal links,
then 2 files/4 internal links. Observed free deltas +6,279,168/+2,150,400 bytes are
not net task savings. All source/artifacts/outputs/FAILs/data/alphas/env/offline
dependencies remain. Historical 429-group dedup was not repeated.
[Cleanup receipt](../../maintenance/Q121_16_7_REACTIVE_WFO_PUBLIC_CLEANUP.md).

## Remaining Work

Complete batch/precomputed/cold-OOS joins and the entire leaf roster; qualify
original-metric/mature-meta and remaining affected routes; finish performance/
reset/cancel/soak and 16.8 installed artifacts/handoff. These fixed-param synthetic
controls do not replace long studies, prove alpha robustness or justify default/
speedup promotion. Q121-16.7/16.8 remain OPEN, no CI/push/release. Final protected
custody is required before local commit and cannot expand these conclusions.
