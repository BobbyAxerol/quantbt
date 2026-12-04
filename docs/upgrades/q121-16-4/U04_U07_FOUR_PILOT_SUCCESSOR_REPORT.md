# U04-U07 Four-Pilot Successor Result

11 November 2026, UTC. **FAIL_RETAINED_HISTORY_ORACLE / ONE_SPENT /
THREE_NOT_RUN_HELD / Q121-16.4_OPEN**.
[Owner-approved admission](U04_U07_FOUR_PILOT_EXECUTION_ADMISSION.md),
[frozen proposal](U04_U07_FOUR_PILOT_SUCCESSOR_ADMISSION.md),
[machine result](u04_u07_four_pilot_successor_result.json),
[cleanup](../../maintenance/Q121_16_4_U04_U07_FOUR_PILOT_SUCCESSOR_CLEANUP.md).
The supplement's U04/U05/U06/U07 expectations and linked detailed
Q121-04/05/06/07 guide remain unchanged. No16.5/CI/push/release.

## What Was Implemented

Explicit four-case owner and monitored-command modules replace the old
five-case/wheel-bound launch configuration for this successor only. The
existing worker, artifact checker, forecast and cleanup accept explicit owner
parameters; legacy defaults remain. Typed builders, public financial routes,
packet writer and independent financial oracle are reused, not reimplemented.
There is no production Rust/core, ledger, margin predicate, fee, price, sizing,
clock, request, expected-number or tolerance change.

Before source sealing, one read-only reviewer identified six harness hazards:
noncanonical command names; incomplete cold packet coverage; post-import hash
checks; unanchored source manifest; terminal-time charging; cleanup using
shorter child rather than supervisor durations. All were corrected before any
test or native execution. Bounded recheck found no remaining concrete findings;
direct terminal-budget/cleanup-charge regression tests were then added. The
reviewer is closed and ran no tests/accounts.

Current entry pins1254source files and3172prior phase files. Its five approved
deltas relative to the qualified1247source set are research harness modules
only, with exact before/after hashes retained in `entry.json`. All303Rust
inputs remain identical to the qualified wheel build. This is not a claim that
the old receipt tested the new harness.

## Planned Versus Executed

Evidence root: `.maturin/q121-16-4/attempt-001/u04-u07-native-02/`.

| Gate/Case | Actual Result |
|---|---|
|Create-only entry/custody|PASS, original58intents and prior evidence sealed|
|`pure-01`|225PASS,0failed/error/skipped;48new successor controls within225|
|Contract-only boundary|PASS,0violations/native/account/network/process work in pure tests|
|`restore-01`|PASS, exact wheel/RECORD/output seal/current303Rust pins; no import/account|
|`probe-01`|PASS, one probe, zero accounts; actual loaded source/core/native hashes/API/ABI and all four handshakes|
|Manifest2 `U04-cash-20`, `case-01`|One account COMPLETE/full packet saved; strict history oracle FAIL, spent/no rerun|
|Manifest5 `U05-partial-one-lot`|NOT_RUN_HELD|
|Manifest10 `U06-quota-grace-daily`|NOT_RUN_HELD|
|Manifest28 `U07-main-cancel-remainder`|NOT_RUN_HELD|
|Four-account final cold gate|NOT_RUN, unavailable because only one account executed|

Both child and parent receipts PASS for the three preparation commands.
The fourth command remains FAIL_RETAINED in both. Stop-on-failure was obeyed;
no second account, retry or final-four shortcut occurred. The historical
manifest1 cash19 failure is untouched. Original economic pilot intents now
total59=58+1;32of34original cases remain NOT_RUN (three held here plus29outside
this tranche). Failed/spent does not mean financially qualified.

Pure tests cover the fixed roster/call cap/order, changed request/expectation,
wrong wheel/build/source manifest/RECORD identity, inherited owner requirement,
missing/deleted/uncertain intents, missing/duplicate cold packets, pre-import
staging rejection, complete packet corruption/masks/schema and current-entry
gate bindings. Fixed-graph forecast remains60/75/0/137padded snapshots and
1.5MiB incremental output estimate. Passing hand-constructed positive oracle
fixtures did **not** establish actual native dispatch equivalence; the pilot
exposed that remaining coverage gap.

## Actual U04 Financial Result

Fresh public `event_driven(input_mode="orders", backend="rust",
accounting_backend="native_currency_v1", profile="audit")` executes the
unchanged sealed envelope. No fill replay or substituted fixture was used.

| Quantity | Expected | Actual Saved Output |
|---|---|---|
|Opening cash|2000counts|2000counts|
|Order admission|SELL1 accepted at1|Accepted report at1|
|Actual fill|SELL1 at10/time2|One Filled report at2, delta1/side-1/price10|
|Terminal cash/reserve/debt|3000/0/0counts|3000/0/0counts|
|Terminal position|short1, basis10|short1, basis10|
|Paid fees|0counts|0counts|
|Option liability / NAV|10 /20|10 /20|
|Terminal risk|IM20/MM10, no shortfall|Independent terminal-risk check PASS, SolventAndLiquid|

The unchanged scope, terminal counts/positions/NAV, posting continuity and
cash/fee equations, terminal risk and terminal-reservation checks pass when
read cold. These are **component results**, not a full lifecycle/history PASS.
The original pipeline stopped before its later order-audit section; raw
Accepted/Filled reports above are readback facts, not a backfilled full audit.

Native `simulate` took0.016600693seconds; full lossless encoded packet is10406
bytes and contains12history snapshots. This single tiny modeled fixture is
not a public workload benchmark, alpha result or speedup claim. Full-output
manifest SHA:
`351bee43bc7e343b35a73c37795b6b198c3527070ed6411cd293244427fa61fd`.

## Exact History Disagreement

Cold-only readback in `failure-cold-readback.json` reproduces the same error:
`pilot oracle: history position differs from supplied opportunity`.
No native import, account invocation, oracle/source change or input mutation
occurred in that readback; contract-only boundary has0violations.

| Saved Row | Clock | Dispatch Identity | Position / Cash Counts |
|---|---|---|---|
|7|sample/economic/available/received all2|external opportunity402/source402|flat /2000|
|8|same timestamp2, later dispatch|generated144115188075855874/source9367487224930631682|short1 /3000|
|9|same timestamp2, subsequent dispatch|generated144115188075855875|short1 /3000|
|10|grid2|boundary|short1 /3000|
|11|closing3|boundary|short1 /3000|

The oracle toggles `filled` immediately when it sees external opportunity402
in [oracle.py](../../../tools/q121_runtime/pilot164/oracle.py), then requires
short1 on that same observation. Existing native
[matching.rs](../../../rust/crates/quantbt-engine/src/account/carry/orders/matching.rs)
instead schedules a new exchange `Match` action; opportunity receipt and match
are separate dispatches. Existing
[runtime.rs](../../../rust/crates/quantbt-engine/src/account/carry/runtime.rs)
captures after each committed dispatch. The actual premium posting has
economic/available2, operation2305843009213693952, cash2000to3000, joined to
the later generated dispatch rather than the initial opportunity observation.

Thus the observed failure identifies a **source-opportunity versus committed-
fill boundary assumption in the cold oracle**. It is not evidence that the
terminal financial result or premium SELL admission is wrong. It also does
not independently certify every history/lifecycle invariant after the first
failed assertion. Generated IDs above identify this packet only; they must
not become hardcoded expected ordinals in a repair.

## Artifact, Costs And Cleanup

Exact wheel SHA remains
`b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b`;
extension SHA
`196a2ebe2f9a4919bc8f2dbf5c6797c71435971c4142dca8efbc211e95d62626`.
Core1.2.1/native0.4.4, API0.4/ABI0.5. RECORD6members means5hashed payloads
and1standard unhashed self-entry. This is local source-core/CPython3.12/Linux
qualification, not clean installed-core/manylinux fleet/public publication.

Parent guard durations total23.562557seconds; entry1.575983, host cleanup
3.790559 and explicit external read-only charge30 yield58.929099/1200seconds.
These are recorded guarded work charges, not total conversation/review time.
Largest observed child-process-tree RSS218198016bytes; scratch6844416bytes;
terminal incremental retained851968bytes and whole-phase118018048bytes are
under the admitted limits. No output truncation, new environment, build,
download, optimizer or service/kernel stop.

Host cleanup checks147PIDs/3172historical files/1254source pins/33current
evidence files with0busy/protected mismatches. It removes only registered
`scratch/u04-u07-native-02`, retaining all packets/logs/JUnit/FAILs/wheels.
Observed free-byte change+7733248; terminal disk13061656576bytes. Reviewed
internal pytest symlinks and one FIFO are removed without following them.
Staging is absent; future native execution needs freshly verified restoration
and identity proof, not silent reuse.
Final AST/JSON/diff and14new-document local links pass. All1254source and
3172historical hashes still match; only the explicitly updated plan differs
from the cleanup's existing-metadata pins. This is static custody, not a new
test execution or recovery of the financial FAIL.

## Next Approval

Propose a narrow **cold oracle/fixture correction**: distinguish opportunity
observation from the actual committed match using canonical posting/fill and
dispatch provenance; retain exact time2fill/cash/fee/risk expectations and
all intermediate states. Add positive two-dispatch and negative early/late/
missing/duplicate/incorrect-journal tests for the supported four-case graphs.
Audit this existing packet, never rerun its account, and keep the original FAIL.

Only after that independently specified cold/source qualification PASS,
request permission for the **three unspent pilots** on the same exact wheel,
with fresh staging/zero-account handshake and explicit successor bindings to
the retained failure/recovery receipt. No core or native rebuild is currently
indicated. No automatic continuation, oracle relaxation, full-guide acceptance
or Q121-16.5 follows from this report.
