# Financial Controller Capture And Source Join Admission

20 November 2026 UTC, baseline `07c6442`, within
[Q121-16.7](../../../upgrade/implement.md#q121-16-7),
[completion authority](COMPLETION_EXECUTION_CONTRACT.md) and the detailed
[Q121-15 guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
Previous turn is PROGRESS: current1015 Rust units/exactcd5274b8 wheel qualified;
no public Python controller account or whole-WFO proof follows from that.

## Confirmed Gap And Contract

`FinancialWorkCollector._observe` reads only the legacy22-field snapshot.
The raw controller producer is therefore not yet retained by shared capture.
Add `financial_controller=False` to `capture_actual_work`, requiring explicit
native binding and lineage when enabled. Disabled calls import/read nothing
new. Keep all existing V1 snapshot/dataclass/pickle/default metadata unchanged.

An enabled collector requires the separately versioned controller capability,
schema/class and exact qualified native origin. Read the sidecar getter once
per original terminal/recovery observation; retain immutable scalar records
by original bridge invocation/request/source. Missing, raising, conflicting,
foreign-owner/generation or wrong-type observations never become zero.
Ordinary failures retain known prefixes; errors do not mask the original
exception. No financial execute/advance/submit or additional mutable-account
snapshot invocation, callback or replay is added. Opt-in capability/sidecar/
scalar decoding does add read-only getter/metadata work; it is not a free
operation or included in existing execution-crossing counters.

Compose an additive V3 financial-ledger view. Its controller population is
`native_bar_controller_completed_ohlc_range_phases_v1`, distinct from daily NAV
and Sharpe samples. Preserve all legacy counters/coverage/reasons unchanged.
Join raw rows to original bridge/task/request/source/account identities; aliases
are consumers, not new execution. Open/missing/unattributed or uncertain
populations keep explicit support/unknowns. The view does not claim full-study
expected-leaf coverage, checkpoint deltas or a new scored-bar mapping. A
checkpoint's inherited prefix cannot be advertised as newly executed work.
The new V3 JSON is normalized: capture header plus one copy of every complete
raw observation in joined records. Test exact original-capture reconstruction;
do not duplicate raw scalars in both a capture tree and its source-join tree.
All original fields remain, not truncation or removal of requested evidence.

## Gates And Follow-Up

Archive exact touched source/document preimages, implement focused modules and
closed-packet tests, then source/negative/default compatibility regressions,
cold saved-V1 comparisons and architecture. Include getter laziness, class/
capability substitution, disabled/event-only/zero/missing/overflow/failure,
retry/frozen/pickle/owner-thread/identity and alias/source conflicts. No native
or financial execution in this lane. The unchanged Rust cd5274b8 artifact is
reused, never rebuilt for a Python-only capture change. Public static/feedback
requests, independent money goldens, full output and runtime admission follow
source gates; existing campaigns/optimizers are not rerun for newer receipts.

## Resources And Cleanup

Lane `.maturin/q121-16-7/attempt-001/financial-controller-capture-source-01`.
Hard stop20 November2026 13:00UTC; <=600 command seconds including180 final
custody reserve, <=120 seconds/command, one worker/thread, RSS512 MiB,
scratch64 MiB, retained48 MiB plus16 MiB publication/Git. Disk>=5 GiB plus
remaining128 MiB forecast, RAM available>=512 MiB, inodes>=10000. No native,
account/JIT/optimizer/fit/build/network/CI/release. Preserve every failure/cost.

Parent custody is financial-controller-work-native-01's final protected delta.
Seal only after all writers finish. Host PID/FD/maps and two protected hash
passes precede deletion of only this lane's ignored inactive scratch. Keep
all source/Git/evidence/FAILs/artifacts/data/alphas/env/offline dependencies;
leave the unrelated owner plan hunk and all services alone.
