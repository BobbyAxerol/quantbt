# Committed history and native durable continuation

26 November2026UTC, after `fc0f92b`. This is actual implementation and current
installed qualification, conditional on the named two-read host custody and
local commit. Whole requested completion remains false; continue the financial
CarrySession/product/action/FX/hedge requirements afterwards. NoCI/release/push,
default promotion, private-alpha replay or unrelated arb/book/FFI phase.

[Admission](COMMITTED_HISTORY_RESTORE_ADMISSION.md),
[public continuation](COMMITTED_RESTORE_PUBLIC_ADMISSION.md),
[result](committed_history_restore_result.json),
[API/migration](../../native_session_checkpoint.md).

## Confirmed defects and repairs

Four frozen tests failed on the previous checkpoint implementation. A restored
account retained marked NAV/aggregate funding but lost both original outcome rows;
restoring owner command history panicked while draining an empty fresh tape.
Targets with different capture owners/limits and lot rules were also admitted.
The old bar-undo cursor was being reused as a whole-session history copy.

Committed snapshots now own full retained event/owner fill and mark history,
command/alias/target/protection state. Per-bar undo remains its cheap cursor
protocol. Restore checks immutable capture, lot/minimum, capacity, retention,
clock, account and caller-codec compatibility before target mutation. Native
current committed ingress state and insolvency provenance survive too. Earlier
aggregate-only checkpoint assertions do not certify restored historical rows;
this successor closes that gap. Ordinary previous matching remains supported.

The new explicit durable API uses bounded typed little-endian bytes, exact
floating bits, canonical map/set order, full immutable market identity and
SHA-256. Native output/cursor caches and explicit caller bytes are separate
from financial authority. No account replay or arbitrary Python pickling.
Source/target financial rules and output/capture configuration must agree.

## Tests and accounting evidence

| Gate | Current evidence | Limit |
|---|---|---|
| P0 accounting/matcher |953engine+166execution+12session safety PASS; independent literal fees/funding/credit and actual29fills | Existing ordinary financial bodies unchanged; new restore separately exercised |
| P1 chronology/authority |13two-process controls: funding V4, V5preemption, partialTP/remainingstop, pending conditional limit/TP, insolvency | Declared OHLC/OLHC and synthetic capacity, not recovered tick order |
| P2 outcomes | Full restored history/cache match before suffix; every fill/fee/funding and closed episode reconciled cold | Equity alone never closes an episode; insolvency credit excluded from trade PnL |
| P3 artifacts/custody |707unchanged core wheel/sdist, native06, two isolated installed targets;593original paths per target read cold | Require `committed-history-restore-13/exit-custody.json` before exit |

Open-position `runtime_status.equity` is marked NAV. Terminal figures called
cash below are flat-account values; no unrealized mark is treated as a closed
trade. Literal completed trade PnL: funded V4+16.7; V5funding closeout−140;
partialTP/stop−2.398; conditional limit/TP+2.9205; insolvency−618 with separate
credit418 and terminal cash0. These are test cases, not a pooled strategy
performance/winrate statistic. Actual owner totals reconcile separately.

13logical test owners used26successful source/restore session instances.
Two earlier stopped helper instances make28total: one output-mask preflight
refusal before bar0 and one bar0-only persistence failure. No fills/fees/funding
occurred in either. One observation bar was repeated in its named unfinished
successor; no completed financial account was replayed. All originals, the
empty failed bar0 output and failure logs remain.

The first durable test command passed8/10: its map fixture accidentally used
mixed i32/i64 keys, and its partial-fill oracle overlooked V4funding after the
second unit filled. Fix only fixture typing/oracle, retaining the original.
Another authored fixture failed compilation due to retaining a borrowed
witness across owner drop; clone its detached value. Four baseline failures
remain evidence of the actual defect. The five failed runtime commands recorded before publication are
preserved with named successful successors and work debits. Later operational
guard failures are retained separately in the exit work ledger.

## Exact current artifacts

Core wheel and sdist-derived wheel are both
`c2b6a7804bb19f41c224c326a11850c01243bce302c7e9b6d18ecdc7eb96b42f`;
sdist`52938650e9d274252fa983987239b70f29b7c3d9b5c22162a5353d7fc3560800`.
All707Python members, producer inputs and current installed core members match
exactly, so no core rebuild or repeated2071pure-node runs were needed. Their
previous source/per-target PASS is explicitly reused, not counted as fresh.
The native06 wheel/ELF hashes are in the result. It is one local LinuxCPython3.12
dev-profile build, native0.4.4 with additive exact descriptor; no release or
platform/version portability claim. Native source has481inputs.

4368existing Rust function signatures/bodies match after whitespace
normalization. Five checkpoint/restore/module-init functions intentionally
change; the old bar rollback mutation sequence is preserved exactly under its
true branch. Normal matching, funding, fill commit and cost functions are
unchanged. Current593original paths comprise486inherited plus107new paths,
including the explicitly failed empty output. Both targets read every original
without financial imports/execution. Four earlier actual Nautilus money
oracles are retained/reused, zero new Nautilus accounts; their narrow oracle
scope is not enlarged by this restore work.

## Cleanup, migration and required next work

The exact lane13scratch and superseded12consumer sites are eligible only after
host PID/FD/maps checks and two full inherited SHA reads. Keep current13targets,
all source/artifacts/logs/FAILs/offline dependencies,06native04financial source
dependency and the protected compressed Codex recovery archive. Retained budget
512+16MiB, scratch4GiB, one worker/thread and5GiB reserve remain in force. The
terminal receipt records actual deletion counts and observed free-space change.
Historical retired consumers require exact reinstallation before any future use.

The separate financial feedback/CarrySession owner, general imported/product/
corrected-cost outcomes, durable multi-action/package/FX state, arbitrary native
partial/async/general margin/dual-sided hedge and arbitrary Python strategy
codecs remain required. Do not stop at this finite successor or mark those
families PASS. Next inspect CarrySession's real account/checkpoint/obligation
state and implement its durable continuation/cost lineage under the existing
owner authority. Frozen V2/V3 reproduction, generic close-target portfolio and
Nautilus owned-stop contracts retain their declared separate models.
