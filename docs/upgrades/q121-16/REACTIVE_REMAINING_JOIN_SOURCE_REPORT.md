# Reactive Batch, Reuse And Cold-OOS Source Joins

18 November 2026 UTC, baseline `17c53f1`.
**PASS_REMAINING_REACTIVE_SOURCE_JOINS_NOT_NATIVE_OR_WHOLE_WFO**.
[Admission](REACTIVE_REMAINING_JOIN_SOURCE_ADMISSION.md),
[finite cold tail](REACTIVE_REMAINING_JOIN_COLD_TAIL.md),
[machine evidence](reactive_remaining_join_source_result.json).

## Implemented

The existing R3B scheduler now binds one actual chunk to ordered participant
source tasks and distinct request/shared-callback identities. It delegates to
the original scheduler once; shared callbacks/crossings are not multiplied by
candidate count. Logical evaluation completion and native participant validity
stay separate: a failed candidate keeps its own short native prefix and existing
pruning disposition while peers may complete.

The existing precomputed score path records capture-local origins. Consumers
become source `CACHE_HIT/REUSED` tasks linked to the earlier physical task and
generation, without another account, native capture or invented zero work.
Request/params/economics/metric/retention identity and original capture must
match. Missing/foreign/stale sources fail explicitly; no score fallback or
account replay. Reuse source slots are validated/reserved atomically before
registering any member.

Selected reset-flat cold-OOS uses the existing prepared `run_window` control
hook. It retains the original strategy/result/profile, absolute clock, funding,
fees, account and downstream score/fingerprint order. It does not force audit,
enable a native reducer, set deadlines or change cancellation. Native-disabled
metric observations remain null. Capture off follows the original delegates
without building identities or reading work getters.

All changes are opt-in telemetry/lineage. No objective, sampler, Ridge/model,
RNG draw, ranking, financial formula, endpoint, Rust or default was changed.

## Qualification

| Evidence | Result |
|---|---:|
| Current source/cold tests | 664 PASS |
| New batch/reuse tests | 15 |
| New cold-OOS tests | 13 |
| Affected regression tests executed again | 636 |
| Architecture / native-import denial | PASS / no native modules |
| Native/account/optimizer/fit/build calls in this lane | 0 |
| Guarded source-command seconds | 59.128757583 |
| Maximum observed source command tree RSS | 213,938,176 B |
| Maximum observed pytest scratch | 143,360 B |

Tests cover once-only calls, shared versus participant callbacks, local/global/
preparation/adapter errors, cache reuse without new execution, changed/foreign
origins, atomic capacity, fresh/detached captures and unchanged cold profiles.
These use source namespaces and doubles, not current native/process accounts.
Rust source pins still match the retained exact native producer; no rebuild is
required solely by this Python wiring. Actual affected public capture-on routes
must nevertheless be requalified before promotion. The prior twelve public
controls remain historical evidence for their pinned source, not this new path.

## Resources And Custody

The unchanged bytecode helper selected zero eligible files; RECORD-owned,
unsafe-source and unsafe-header files remain. No cache recovery or historical
429-group dedup was performed. Finite source-tail budgeting does not lower the
5 GiB reserve or discard evidence. Finalizer preparation failed before its seal
on forecast headroom; the follow-up found no seal. Both are retained, along with
a nonmutating metadata-read syntax error. No financial/test run was retried.

Source tests/architecture passed on their first execution. A conservative
180-second allowance covers source reads/seals/diagnostics/finalization outside
guarded command receipts; do not interpret command time as total phase wall time
or a speed benchmark. Source/Rust/guide hashes and exact document preimages are
preserved; the unrelated owner plan hunk is excluded from the local commit.

Host cleanup checked 149 PIDs and 81,273 protected paths with five authorized
source/document transitions. It removed only 35 inactive scratch files and 16
internal pytest links without following them; scratch is zero. Observed free
delta +364,544 B is not net task saving. All source, earlier failures, actual
accounts, artifacts, data/alphas, environments and offline dependencies remain.
[Cleanup](../../maintenance/Q121_16_7_REACTIVE_REMAINING_JOIN_SOURCE_CLEANUP.md).

## Still Required

Current affected native/public batch/reuse/cold-OOS and original-metric/mature-
meta qualification; complete leaf/scoring authority; performance/reset/cancel/
soak; final 16.8 artifacts/installed consumers and acceptance handoff. Source
joins do not establish no-leakage, economic robustness, a full six-counter ledger
or whole-WFO completeness. `scored_bars` remains null; Q121-16.7/16.8 OPEN.
No CI, push, merge, release or publication. Final protected custody is required
before committing this source result.

## Source Closeout After Capacity Recovery

Owner-authorized editor/Poetry cleanup restored disk headroom without deleting
project evidence or offline artifacts. The registered final custody subsequently
PASSed before its original hard stop: 81,284 protected paths, 1,038,937,620 bytes
read back, 163 host PIDs, zero scratch and 27.920180 seconds. The source result
was committed locally as `a4692ee`; all 664 source tests were reused by unchanged
seals, not rerun. Receipt:
`.maturin/q121-16-7/attempt-001/reactive-remaining-join-source-01/final-custody-result.json`.
The historical reserve/forecast failure remains retained. This is source
closeout only; every native/public and broader qualification gap above remains.
