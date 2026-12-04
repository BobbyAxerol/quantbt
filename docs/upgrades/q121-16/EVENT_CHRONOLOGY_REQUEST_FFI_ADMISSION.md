# P0 Typed Chronological FFI Admission

19 November 2026 UTC; baseline `2578482`. Continuation of owner-approved
[P0--P3](../../../upgrade/implement.md#q121-16-7-execution-p0-p3), not a new phase.
Follow [guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan).

## Scope

Expose the existing Rust typed template/request/runner through focused PyO3
wrappers, with exact int64 expiry plus a separate boolean presence mask. Validate
schema/bundle, matrix shapes and command-index range before account execution;
do not translate expiry into V5 bars or redefine old classes/defaults. Reuse
FullPreparedMarketCore, FullSession and existing result field/chronology encoders.
Add a specific capability/descriptor so old wheels remain unsupported.

The result retains the complete authoritative Rust output by shared immutable
ownership. Cold export is explicit, never a financial replay; keep a committed
output on the runner before Python adaptation so adaptation failure does not
require re-execution. Report retention completeness and source/request/policy
identities without inventing a legacy result-header certificate. Reset/close
must not invalidate a previously returned output.

## Gates And Evidence

Source/format/architecture and pure ingress/encoder tests precede offline Rust
FFI tests, one default release wheel, exact RECORD/origin/capability checks and
at most24 tiny Python native executions. Register exact fixtures before runtime:
opening exit/gap/genuine liquidation, open/close/-1ns expiry, funding, parent
activation, score/audit, fresh/reset/output lifetime, malformed preflight. Retain
complete inputs/outputs before assertions and cold-check independently; no retry
of successful financial execution. Reuse the834 domain/engine/execution library
witnesses only after checking their unchanged library sources; not fresh counts.
No optimizer, alpha/study rerun, network, CI/release or default promotion.
Python cache/IR/WFO and fullP0/P1--3/16.7/16.8 stay OPEN until their actual proofs.

## Resources And Cleanup

Two-hour wall lane; at most1,800 cumulative guarded commandseconds,900 per
command; one worker/numeric thread. Source RSS512MiB, compiler/native2GiB,
available RAM512MiB; scratch4GiB, retained128MiB+16MiBpublication; reserve5GiB
plus the whole remaining4,240MiB forecast and10,000 free inodes. Test linkage
to libpython applies only to its test binary, never production wheel flags.
Exact lane `.maturin/q121-16-7/attempt-001/event-chronology-request-ffi-01/`;
only its inactive `scratch` is cleanup inventory. Preserve failed receipts,
all source/preimages/logs/binaries/wheel/data/environments and costs. Host
PID/FD/maps checks and two protected-hash passes before exit. No automatic
account/build retry; bounded source/cold recovery keeps original failures.
