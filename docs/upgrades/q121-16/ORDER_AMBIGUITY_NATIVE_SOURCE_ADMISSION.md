# Native Primary Ambiguity Archive: Source Contract And Admission

20 November 2026 UTC, baseline80e54f6. Continuing Q121-16.7/P0--P3 under
[completion authority](COMPLETION_EXECUTION_CONTRACT.md),
[plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3) and
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
Previous turn PROGRESS: ten public compiled Numba controls, one legacy original
kernel return and full custody qualified. Native producer/FFI remain required.

## Frozen Producer Contract

Extend the existing FullSession, not another execution/account engine. Optional
bounded archive, disabled by default, records only successfully created native
order instances: immutable native creation sequence, originating command index
and exact int64 external order ID. This is NOT the complete submitted-command
population or static command slots. Rejected/skipped intents are not invented
as created instances. Amend preserves a record, replace creates a new one;
retirement/arena reuse never erase prior observations. All source coordinates
and population differences remain explicit, not forced static/reactive parity.

Latch `evaluated` and the first nonzero production `FillDecisionV1.ambiguity`
immediately after actual matcher evaluation, before no-fill/rejection exits.
Known0 has bar-1; unknown also raw0/bar-1 but evaluatedFalse and projects null.
Keep fill ambiguity, financial predicates/outputs, lifecycle events/counters,
chronological V1 rows and journal V1 tuples unchanged. No synthetic event,
OHLC replay, history reconstruction from fills or implicit routing/default.

Required stable Rust API in `session::order_ambiguity`:
`ORDER_AMBIGUITY_RECORD_LIMIT_V1=65536`;
`OrderAmbiguityRecordV1 { sequence:u64, command_index:i64, order_id:i64,
evaluated:bool, first_bar:Option<usize>, first_code:i64 }`;
`OrderAmbiguitySnapshotV1 { limit:usize, source_start_bar:usize,
source_end_bar:usize, executed_end_bar:usize, complete:bool,
records:Vec<OrderAmbiguityRecordV1> }`.
Record bars are local to market_range. `executed_end_bar` is local half-open
committed support; source_start/end bind the immutable source slice. Public
projection offsets bars exactly once and declares `native_creation_sequence`.
Completion means full declared source support, not an earlier liquidation.
Keep all signed-int64 external IDs, including negative legacy no-alias values;
the public identity is None for negative IDs while raw provenance stays exact.
Do not add a financial ID rejection just because capture was enabled.
`FullSession::set_order_ambiguity_capture(limit)` only on a ready pristine
owner before any bar/transaction/order; limit1..65536, no mid-run enable/change.
`FullSession::order_ambiguity_snapshot()` returns Result<Option<...>,String>:
None is disabled, not known zero. Reject tentative/failed/uncommitted states;
snapshot never steps, matches, finalizes or changes owner/cursors.

Capacity checks before inserting a new owner; exhaustion is explicit failure,
never truncate/drop-oldest, reject-as-financial-score or mark COMPLETE. Existing
transaction rollback must undo it. Default CountOnly has no archive/history
vector. No O(history) per-bar clone: journal only changes to pre-existing rows
and truncate appended rows on retry/abort; commit clears journal. Explicit
committed session checkpoint copies/restores archive with compatible cap and
pristine target; reset clears records and keeps declared enabled configuration.
Snapshots and independent owners cannot share mutable records.

## Transport And Consumer Contract

Add capability `native_event_order_ambiguity_history_v1` and FullReactiveSession
methods `set_order_ambiguity_capture_v1(limit)` and
`order_ambiguity_snapshot_v1()`. Dedicated FFI helper emits detached dictionary:
`header` schema `quantbt.native_event.order_ambiguity.v1`, version1,
population `ACCEPTED_NATIVE_ORDER_CREATIONS`, identity `native_creation_sequence`,
source_start_bar/source_end_bar/executed_end_bar/complete/capture_limit/record_count;
`integers` exact int64 C matrix with columns
`sequence,command_index,order_id,evaluated,first_bar,first_code`.
Fresh output storage; caller mutation cannot alter owner or later snapshots.
Validate range/shape/sequence/sentinels/codes, including IDs beyond2**53.

Shared Python immutable parser validates exact schema/types/shape/count/cap/
window, rejects aliasing or lossy casts, translates IDs only by explicit caller
mapping, offsets local bars once. Old/missing capability remains UNAVAILABLE.
This source increment does not auto-enable factories or advertise complete
public/static/reactive/native/installed parity. Those routes must use this
same producer after compiled/source/transport and exact-wheel qualification;
do not replace their pending gate by synthetic source tests.

## Work, Tests, Resources And Cleanup

One disjoint engine writer owns session.rs, session/order_ambiguity.rs and its
tests, transaction.rs, checkpoint.rs. Another owns only native_event/lib.rs and
order_ambiguity.rs FFI helper/tests. Parent owns Python parser/tests, docs,
admission, harness and final review. No test/compile/native command until all
writers close and source is sealed. Author engine tests for first/nonzero latch,
no-fill/fill/cancel/expiry/amend/replace/arena reuse, disabled/limit guard, V3/V4,
transaction retry/abort/commit, checkpoint restore/reset/independent owners and
unchanged financial/lifecycle outputs. FFI tests cover absent/shape/int64/owned
snapshot; Python pure/negative/round-trip/immutable schema gates and relevant
source regressions; architecture and formatting.

Source-only lane `.maturin/q121-16-7/attempt-001/order-ambiguity-native-source-01`:
hard stop15:30UTC,900commandseconds including180final custody,120s per command,
one test/numeric worker, RSS512MiB, scratch64MiB/retained96MiB plus16publication,
diskreserve5GiB plus whole176MiB forecast, RAMavailable512MiB/inodes10000.
Rust tests are authored NOT_RUN until a separate compiled admission; zero
compile/build/JIT/native/account/optimizer/network/CI/release. Preserve every
preimage/FAIL/cost, source/old artifacts/data/alphas/env/offline caches and owner
dirty hunk. Parent protected chain is the compiled Numba lane's final delta.
Host PID/FD/maps and two full protected hash passes, exact ignored inactive
scratch only, then local commit. No narrower phase completion or timing claim.
