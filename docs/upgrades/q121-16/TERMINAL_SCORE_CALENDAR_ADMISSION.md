# Terminal Scalar Calendar Parity: Source Admission

## Authority And Reproducer
Within [Q121-16.7](../../../upgrade/implement.md#q121-16-7) and the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md), baseline `9325604`.
Follow the [detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
execution ownership, causal WFO and cleanup rules. This is not a new methodology.

The [saved actual controls](SCORING_CALENDAR_ACTUAL_REPORT.md) expose the bug:
identical liquidation at bar 2, equity 0 and entry fee 2; every-bar reduces 32
timestamps, sparse reduces 3. Legacy statistics consequently select different
daily/bar populations. The established public cold path `_pad_terminal_paths`
already carries terminal state across the submitted calendar with zero flows.
No completed financial account or optimizer is rerun to diagnose this.

## Exact Change
Complete only the successful, liquidated scalar reducer's remaining requested
calendar with the known terminal account state. Do not advance the account,
strategy, orders, fills, funding, RNG or physical `bars_processed`. Each extra
metric observation must really execute `observe` and its existing work hooks;
never set a counter from the requested length. Respect absolute window bounds
and cancellation. Audit/no-reducer, complete calendars and failed candidate
prefixes do not receive this completion. Errors retain their original prefix.

Keep V1 formulas, payload fields, defaults, daily selection and legacy zero/
infinity conventions. This fixes scalar/public calendar parity, not insolvency:
the existing meta observer marks liquidation CENSORED; the separate financial
scorer's BANKRUPT/CENSORED rules remain unchanged. Do not interpret legacy
Sharpe 0 or profit factor infinity as a valid bankrupt outcome.

## Work And Gates
One focused native helper and narrow call-site changes; independent reducer
fixtures using the actual engine source; source-placement/cancellation/error
gates and existing calendar/reducer regressions. A disjoint worker may write
only the new engine test file; no accounts, native imports or optimizers.
Compile/run the actual standalone legacy reducer unit source, retain its exact
binary and roster. Source guards are complementary, not linked FFI typecheck.
Architecture and source gates precede any later native producer admission.

This lane authorizes **zero** native wheels, installed consumers, financial
accounts, optimizer proposals, benchmark samples or ML fits. Changed native
source invalidates affected binary/runtime metric certificates. Exact-wheel,
actual sparse/block/batch/window and process/WFO proofs remain required after
a separate prospective execution admission under the same completion authority.

## Resources And Custody
Opened 2026-11-20 UTC; hard stop 01:45 UTC. Commands <=600 seconds cumulative,
including 180 seconds reserved for final publication; each <=120 seconds
(standalone compiler <=180). One worker/thread, source RSS <=512 MiB/compiler
<=2 GiB, scratch <=64 MiB, retained <=48 MiB; disk >=5 GiB plus remaining peak,
RAM available >=512 MiB. Main analysis <=16 MiB; worker <=2 MiB, disjoint reads.
Hash streaming is accounted separately from source analysis.

Lane `.maturin/q121-16-7/attempt-001/terminal-score-calendar-source-01`;
cleanup only its ignored inactive `scratch`, after host-owner checks and two
protected hash passes. Parent custody is scoring-calendar-actual-01's final
protected delta. Preserve exact source/document preimages, all FAILs, old
accounts/metrics/artifacts and the owner's unrelated plan hunk. No cache sweep,
network, CI, push, release or promotion. Failures stop; bounded source recovery
must retain the original failure and document the successor before execution.
