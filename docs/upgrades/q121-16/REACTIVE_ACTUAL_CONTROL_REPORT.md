# Reactive Actual Work - Native, Original Result And Process Controls

17November2026UTC. **PASS_ACTUAL_REACTIVE_TINY_CONTROLS_NOT_FULL_PHASE**.
[Admission](REACTIVE_ACTUAL_CONTROL_ADMISSION.md),
[process-return recovery](REACTIVE_PROCESS_RETURN_SUCCESSOR.md),
[machine index](reactive_actual_control_result.json),
[cleanup](../../maintenance/Q121_16_7_REACTIVE_ACTUAL_CONTROL_CLEANUP.md).
Source baseline db2506c; no production/Rust/accounting change in this lane.
Existing wheel a678b03a/ELF2b878690 was freshly RECORD-staged, not rebuilt.

## What Actually Ran

The frozen fixture has32hourly UTC bars, constant price100, capital1000,
leverage5, fee0.001one-way, no funding/slippage. Trading controls buy1at the
next open after bar0and close1after bar3. This is a hand-computable execution
and measurement control, not evidence of an alpha's edge or long-run economics.

| Actual route | Accounting/retention outcome | Measured capture-on work |
|---|---|---|
| R1 audit |Final999.8, fee0.2, flat;32path observations match Decimal oracle |1start/32steps/32callbacks/2commands/2fills; reducer disabled, not zero |
| R1 scalar |Same finances, native scalar retention contract |1/32/32/2/2;32reducer observations |
| R2 sparse flat |Final1000, noorders/fills |1start/32steps/**1wake**;32reducer observations |
| R3 block flat |Final1000, noorders/fills |1start/32steps/**1block callback**;32observations |
| R3B two flat candidates |Two independent1000accounts |2starts/64steps/64observations;**32shared callbacks**, not64 |
| Callback raises at2after staging exit |Actual committed equity999.9/position1; committed bar2, poisoned; no successful terminal report |1start/3steps/3callbacks/3observations/1submitted command/1fill |
| Original-result witness, local |Same999.8and sealed metric witness |1/32/32/2/2;32observations |
| Original-result witness, process |Same finances and typed witness through actual fork/IPC |1/32/32/2/2;32observations |
| Scalar process |Same finances and scalar row through actual fork/IPC |1/32/32/2/2;32observations |

Each successful pair ran capture-off/on. Every deterministic raw field matched,
excluding only seven expressly registered runtime timing fields and the work
sidecar checked independently. Timestamp fields are not excluded. Local/process
original-result witness packets matched within each valid pair. Full numeric
raw output was durably saved before Python padding/adaptation/assertions and
losslessly read back. No audit field was removed to meet a cap.

Direct runner reset did not mutate retained native arrays or detached output
work. This is a short ownership check, not the required persistent-memory soak.
Actual process session/generation/request/PID/binding checks passed. One active
financial child at a time; startup proved an explicit all-1thread plan and a
single OS-thread parent. Sampling is not a complete per-instruction RSS census.

## Counts, Failure And Recovery

Registered17logical dispatches/19account slots became **18actual dispatches/
20account slots** after one documented harness-output replacement. Batch calls
each own two accounts. Capture-on totals are10starts,291committed steps,
259enabled reducer observations,197physical shared-root callbacks,11commands
and11committed fills. Ten capture-off slots remain **unmeasured**, not zero.
These are distinct units, not one six-counter work total.

The first process witness account completed, and its full raw finances/strategy
were saved. The private harness incorrectly unpacked the returned typed packet
as a pair, losing the public packet before saving it. Original FAIL remains;
cold oracle proved the raw finances and equality to the local control but did
not manufacture an observed IPC packet. A prospective successor fixed only
return handling, passed four typed-return tests, and ran exactly one replacement.
The three unopened process controls then completed. No prior PASS control was
rerun; no native/core/recipe change was needed. All old/new costs remain counted.

66initial pure/negative tests passed; their unchanged relevant helper/fixture
proofs remain, plus4successor tests. Architecture/source/origin/zero-account
startup and all17valid control receipts PASS. The original failed process
receipt is not relabeled PASS; the intentionally failed callback is separately
an expected-prefix control, not a successful account report.

## Resources And Remaining Work

Guarded commands including the failed attempt and qualification consumed
66.636408078seconds; cleanup10.869101606seconds, not a latency benchmark.
Largest sampled owned process-tree RSS301,674,496B; scratch peak6,443,008B.
Host cleanup checked175PIDs/51,419protected files/one plan preimage transition,
removed7inactive files/four internal pytest symlinks without following them,
scratch0, observed free increase6,512,640B. Final free5,774,921,728B/
5,886,444inodes; retained6,782,976B before report publication, cap64MiB.
All artifacts/source/full outputs/failures/data/env/offline cache preserved.

Declared capture hashes are caller bindings, **not automatic full-WFO source/
generation/role lineage**. Full public-WFO joins, financial scoring-calendar
authority, remaining owner families, active cancellation/reset/plateau soak,
affected performance and final16.8artifacts remain required. No speedup,
whole-phase, independent economic, portability, CI or release qualification.
