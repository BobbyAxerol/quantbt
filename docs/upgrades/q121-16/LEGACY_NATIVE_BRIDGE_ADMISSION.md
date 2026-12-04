# Legacy Native Work Consumption - Source/Cold Admission

15 November 2026 UTC. This continues the owner-approved
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[Q121-16.7](../../../upgrade/implement.md#q121-16-7), guide 15-W01/W02/W04/W06,
using the [qualified transport](LEGACY_TARGET_TRANSPORT_REPORT.md). The previous
goal turn was a status-only/no-progress turn; current inspection confirms the
missing Python consumption remains the next concrete action. Earlier source,
Rust, financial and benchmark receipts are not rewritten or rerun here.

## Contract And Write Boundary

Extend the existing opt-in legacy collector, not execution, scoring or a second
work ledger. Direct target and prepared-score calls create one fresh bounded
native capture only when the already-loaded native module declares exact
`EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION=1` and its receiver/type surface
matches. Missing capability on an older wheel is explicitly unavailable and
executes the original delegate exactly once without a capture keyword. A
malformed/unsupported advertised capability or wrong receiver fails before
dispatch. Disabled capture never imports/probes native or reads owner getters.

Freeze the expected native roster before execution: native request fingerprint,
physical input ordinal, route, runtime/generation and candidate/fold/scenario.
The existing Python signature/binding fingerprint remain separate provenance;
they are not assumed equal to native request fingerprints. Validate actual
native binding types, IDs, generation and native request identity before use.
After one execution crossing, consume the terminal capsule before score/dict
getters or adaptation can fail. Parse exactly the versioned source schema into
immutable scalar records, validating row identities, output mappings, strict
types, counters, terminal states and received-prefix privacy. Unknown owners,
unreceived work, incomplete/overflow and queued cancellation stay distinct;
missing counters are never inferred from rows, score slots or raw fill counts.

Add a separate typed native-owner snapshot/status to each existing bridge
record. Preserve the older raw-owner success-only rules and overall incomplete
six-counter/full-study status. Native failure may retain a known received work
prefix without being an economic success. Output-row identity is cross-checked
against native input/output mapping when getters return. Native snapshot or
adaptation errors do not retry accounts or mask the original exception. Keep
the returned opaque output owner and capsule on that exception when possible;
do not store mutable/large account buffers in the immutable collector record.

Write scope: focused `optimization/legacy_native_work.py` parser and
`legacy_native_bridge.py` capability/roster/consumption helpers; narrow
`legacy_work_capture.py` collector and `native_vectorized.py` call-site changes;
focused tests, qualification harness, docs/status/plan. Do not grow the
993-line prepared runtime: its existing shared invocation helper is the bridge.
No Rust/accounting/metric/optimizer/Ridge/callback/default changes. Source/cold
qualified fake owners do not certify an installed native binary/public route.

## Proof And Invalidation

Before edits retain preimages of existing production files. Delegate only
disjoint parser/tests while the main agent owns collector/call sites/harness.
Review all writers before sealing complete source, runtime/dependencies and
tests. Test old/new/malformed capability, wrong owner/type/fingerprint/runtime,
one-call/default laziness, detached snapshots and metadata, output permutation,
received/unreceived/unknown/canceled/error/overflow, getter/adaptation/capture
failures, original exception identity and available-owner custody, logical
task/context/capacity and existing legacy/financial-lineage regression. Negative
tests must include different valid Python/native fingerprints. Source/body
witnesses must use actual modified method bodies, not duplicate implementation.
Architecture limits remain unchanged. New source invalidates affected installed
bridge certificates; exact-wheel/public proof remains a required later step.

Independent pre-seal review identified four gaps, corrected before any test
execution: keep cache diagnostics conversion inside the direct custody scope;
check terminal method callability before dispatch; pin Pandas/Numba and their
active dependency closure as well as NumPy/Pytest; restrict a negative exception
fixture to refusing custody attributes, not Python traceback/notes machinery.
Exact-body witnesses cover the two direct adaptation/capture boundary changes.
Native call IDs are checked in a run-local bounded set, not by rescanning the
whole growing study for each invocation. No account/order state is shared.

## Budget And Cleanup

First current-goal source read conservatively charged from 17:35 UTC; hard stop
19:35 UTC, 120 minutes wall. New command allowance 600 seconds combined,
180 seconds/command; one source/test worker and numeric thread, RSS <=512 MiB.
Scratch <=64 MiB, new retained/preimages <=32 MiB, RAM available >=512 MiB,
inodes >=10000, disk >=5 GiB plus remaining 96 MiB forecast. Zero native account,
optimizer/model fit, Rust compile, wheel/staging, benchmark, HTTP/CI/release.
All failures/debits remain. A new failure stops its lane; any in-scope narrow
successor is documented prospectively under existing owner auto-approval.

Ignored `legacy-native-bridge-preimages-01` holds source originals;
`legacy-native-bridge-01` holds seal/receipts and only registered synthetic
pytest/import scratch. Cleanup requires host PID/FD/maps checks, no-follow link
inventory and protected hashes. Preserve all real data/evidence/logs/artifacts,
source, active environments and offline dependencies. Exit is source/cold bridge
qualification, not exact-wheel, all-route, full-study, 16.7/16.8 or release PASS.
