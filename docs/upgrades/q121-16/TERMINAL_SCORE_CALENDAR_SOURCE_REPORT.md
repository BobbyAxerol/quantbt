# Terminal Scalar Calendar Parity: Source Result

20 November 2026 UTC. Baseline `9325604`; still **Q121-16.7**.
[Admission](TERMINAL_SCORE_CALENDAR_ADMISSION.md),
[machine-readable result](terminal_score_calendar_source_result.json).

## Finding And Correction
The saved liquidation accounts have identical equity 0, entry fee 2 and
liquidation bar 2. Every-bar scores 32 timestamps; sparse previously scored
only 3, selecting a different daily/bar population. This is a real metric
contract mismatch, not a telemetry-on accounting change. No old account was
rerun and no historical receipt/result was edited.

The focused native helper completes only the remaining **metric** observations
of a successful liquidated scalar run, using the existing public padded-result
contract. It reads only the requested timestamps and retained terminal state.
It does not advance the account, orders, callbacks, fills, fees or funding.
`bars_processed` remains actual execution work; scorer observations are counted
only when `observe` really executes. Absolute offset/end bounds, cancellation
and the selected GIL policy are preserved. Failed batch candidates keep their
prefix; audit/no-reducer and already complete runs do not get a tail.

The reducer's V1 formulas and defaults are unchanged. For the registered
32-hour fixture, full-calendar legacy Sharpe is 0, profit factor is infinity,
return is -100% and max drawdown is 100%. These are **not** a valid bankruptcy
outcome: the existing meta observer censors liquidation before metric eligibility;
the separate financial scorer's BANKRUPT/CENSORED rules are unchanged.

## Verification
| Evidence | Result | Scope |
|---|---|---|
| Python source/cold tests | 820 PASS | 806 existing calendar/reducer/capture regressions and 14 new public-padding/placement/cancellation/meta-status checks. No native import/account/optimizer. |
| Actual engine reducer source | 21 PASS | 11 new terminal-calendar tests plus ten existing units, compiled and run from the production reducer source, unfiltered. |
| Publication controls | 9 PASS | Reject failed/filtered/wrong-scope/count unit evidence and tampered binary recovery. |
| Architecture | PASS | Focused native helper; no threshold increase. |

Independent test work covers the original prefix-only counterexample, full
terminal calendar, same-day bar population, shifted UTC/pre-epoch timestamps,
gapped submitted calendar, nonzero terminal state, actual work increments and
invalid repeated finalization. The exact exercised standalone binary is retained
losslessly. Its scalar fixtures are **not** execution-account or FFI tests.

## Limits And Next Gate
The new PyO3 helper/call sites have not yet been linked or executed. Historical
wheel `03fbdb24...` remains evidence for its old source only, not the patched
native source. Required next: full affected linked Rust/FFI qualification, one
exact native artifact and bounded actual sparse/block/batch/window controls,
including failed prefixes, cancellation and financial-state parity. Then join
actual process/WFO telemetry under its existing causal contracts.

No new scorer methodology, optimizer study, learner fit, benchmark, default
promotion, private alpha, network, CI or release. No claim of whole six-counter,
R04, P0--P3, full Q121-16.7, Q121-16.8 or final installed-pair completion.

## Custody And Cleanup
The result index requires the lane's `publication/final-custody.json` and two
host-visible protected hash passes. Cleanup removes only this lane's ignored,
inactive test/compiler scratch, preserves source/document preimages and the
exercised binary, and reports actual free-byte change. Source commands and
publication remain within the admitted 600 seconds; all earlier FAILs, account
packets, artifacts and the unrelated owner plan hunk stay intact.

One publication failure is retained: link validation ran before index creation,
after original cleanup. The cold successor verifies the retained binary against
the original cleanup inventory and fixes output ordering; no compile/unit/account
rerun. The failed publication is conservatively debited at its full 180-second
alarm, not relabelled PASS or presented as measured elapsed time.
