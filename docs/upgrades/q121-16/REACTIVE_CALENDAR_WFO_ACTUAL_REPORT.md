# Reactive Calendar Actual Process And Public WFO Qualification

20 November 2026 UTC; baseline `bb3053c`.
**SCOPED ACTUAL IPC/PUBLIC CALENDAR PASS; WHOLE-WORK LEDGER STILL OPEN.**
This closes the registered actual calendar transport controls after the
[source increment](REACTIVE_CALENDAR_WFO_SOURCE_REPORT.md), under
[Q121-16.7](../../../upgrade/implement.md#q121-16-7), its
[detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [admission](REACTIVE_CALENDAR_WFO_ACTUAL_ADMISSION.md). The
[machine result](reactive_calendar_wfo_actual_result.json) requires final host
custody/cleanup before exit. This is not whole-phase or release acceptance.

## Actual Results

| Case | Native Dispatches / Slots | Actual Scalar Visits | Physical Account Steps | Python Callbacks |
| --- | ---: | ---: | ---: | ---: |
| Public Mode4 scalar, IS/shards/cold | 16 /16 | 360 | 480 | 480 |
| Public Mode1 process, IS/selection OOS/cold | 12 /12 | 300 | 420 | 420 |
| Public Mode5 fixed batch with local failed candidate | 4 /7 | 363 | 543 | 186 |
| Original metric local, IS + observer forward | 2 /2 | 76 | 76 | 76 |
| Original metric process, IS + observer forward | 2 /2 | 76 | 76 | 76 |
| Registered scalar callback error | 1 /1 | 3 | 3 | 3 |
| Registered process callback error | 1 /1 | 3 | 3 | 3 |
| **Total** | **38 /41** | **1,181** | **1,601** | **1,244** |

These are different measured units. There are 32 applicable scalar owners,
nine cold owners with scalar scoring NOT_APPLICABLE, and three shared batch
callback owners, not extra accounts. Candidate callback work is not allocated
twice. Three failed batch participants retain one-bar prefixes; two callback
errors retain three-bar prefixes. No account or optimizer was retried.

The source plans retain **69 logical tasks**: 63 planned physical tasks (41
actually entered and 22 NOT_STARTED after the two callback failures), plus six
CACHE_HIT consumers. Neither logical tasks, request slots, cache hits, returned
trial-table copies nor IPC messages are additional executed accounts. Case and
PID-ordinal together identify a journal leaf; PIDs can repeat across commands.

## What Was Proved

All seven cases join original invocation/task/window/route and physical,
reducer/calendar receipt to the original native pass, including selected cold
replay, shared batch and actual child process envelopes. Process session,
generation, request and worker PID are checked; raw transport/errors survive.
The original-metric IS/observer pair matches local/process numeric metrics and
observation Sharpe; both preserve caller Python/NumPy RNG in this control.
This is a direct boundary witness, not a new mature-meta study.

Reducer population finalization is **not** successful execution or complete
calendar coverage. Batch native code finalizes even a locally failed one-bar
candidate: reducer FINALIZED/bar-return sample1, execution FAILED, calendar
PREFIX/incomplete. The oracle now distinguishes these states instead of
repairing data. A full-grid cold audit legitimately calls `run`; sliced windows
call `run_window`. Exact source branches and negative tests qualify both.

The Mode5 case is the existing one-fold full-sample robust **fixed-matrix WFO
route**, not a new 256-proposal formal calibration study or causal OOS claim.
Its declared matrix is [-1,+1], short is pruned and the saved selected dict is
`{"direction": 1.0}`; selected trial-table copies are not new proposals. The
independent wire oracle verifies ordered bindings, not arbitrary alpha parameter
values or sampler/selector superiority.

## Accounting And Financial Parity

Independent signed-fill/cash/funding/mark arithmetic passed for **13 complete
audit-path accounts**: next-open execution, one-unit actual quantity, 1bps
slippage, fee0.0004, accepted positions, IM/MM, fees, funding cashflow totals and
terminal equity. Maximum absolute equity recombination difference is
`3.637978807091713e-12`, below the predeclared `1e-9` account-currency tolerance.
Recombining supplied funding cashflows is not independent certification of the
funding schedule/rate source.

All native financial fields in 16 Mode4 and 12 Mode1 windows match their saved
references exactly: **12,292 encoded nodes**. Only the prior explicit root timing
and physical-work sidecar exclusions apply. No capture-off account rerun was
needed. Full runtime metadata, timing, other strategies and all historical
binary behavior are not claimed equivalent.

## Tests, Failures And Resources

79 current pure/negative tests, ten publication controls and architecture PASS.
Earlier 70/73/76 test rosters are history, not added to the current total.
Four failed commands remain: batch post-return oracle, its first cold method
oracle, combined cold RNG codec, and a publication tuple-key lookup. All were
diagnosed from retained outputs; original successful public/native returns
were not rerun or replaced. The failed command receipts remain FAIL. Expected
callback errors and failed candidates are separate from these harness failures.

Exact native wheel `c02dc97b...` / ELF `c4b73cb1...`, API0.4/coreABI0.5/native0.4.4;
fresh staging, RECORD/output seal, origins, capability surface and zero-account
canonical-fold ingress passed. No source/Rust/accounting/default change or
build/optimizer/fit/network in this lane. Complete outputs precede assertions.
Largest native encoded packet44,055B/120arrays/17,934numeric bytes is within the
registered caps. Peak guarded tree RSS311,865,344B; pilot5.8027seconds is a
qualification command, not a performance/speedup benchmark. All command/cold/
failed/preparation/publication costs and exact cleanup are in the result.

## Remaining Scope

V1 summary `scored_bars=None`, `six_counter_complete=False` and
`whole_study_qualified=False` remain unchanged. Current scoped native visits
do not measure later Python metric reductions, complete every expected study
leaf, recover the lost first mature-shadow return/RNG/ledger, or certify final
installed core artifacts. Whole-work/external-metric reconciliation and remaining
R04--R07/16.7, 16.8 and P0--P3 remain open. No old study replay, CI/push/release,
venue-fidelity or default promotion. Preserve the exact native wheel, raw/public/
source packets, all errors and old receipts; delete only inactive staged/test
scratch after host PID checks and two complete protected hash passes.
