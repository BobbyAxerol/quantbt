# Native Primary Ambiguity Archive: Source Qualification

20 November 2026 UTC, baseline `80e54f6`.
**SOURCE_IMPLEMENTED_AND_PURE_QUALIFIED / NATIVE_NOT_COMPILED_OR_EXECUTED**.
[Admission](ORDER_AMBIGUITY_NATIVE_SOURCE_ADMISSION.md),
[index](order_ambiguity_native_source_result.json),
[preceding compiled Numba proof](ORDER_AMBIGUITY_NUMBA_REPORT.md).
This advances Q121-16.7/P0--P3; neither the whole phase nor native runtime passes.

## Implementation

The existing Rust FullSession owns a default-off, bounded archive of accepted
native order creations. Matcher evaluation records the first nonzero ambiguity
before no-fill/rejection exits. Retirement, cancellation and arena reuse cannot
erase that observation; amend retains an instance, replace creates another.
Created orders later rejected by matching remain in this declared population;
rejected/skipped commands without a creation are not fabricated records.

The key is native creation sequence, not external order ID or static command
slot. Raw signed-int64 IDs, including negative legacy values and IDs beyond
2**53, remain exact. Never evaluated is unknown/null, not measured zero.
Source windows are absolute, matcher bars local, with one public offset.
Complete means the entire declared source horizon was committed, not an early
liquidation. Snapshot rejects tentative/failed/uncommitted owners and never
advances execution.

Per-bar transaction undo stores only changed old records and truncates new
ones on retry/abort; it does not clone all history on each bar. Explicit session
checkpoints copy records and require matching capture limits. Reset clears
history while retaining its configuration. Capacity exhaustion fails explicitly
before insertion/replacement retirement; no truncation or dropped-oldest policy.

Dedicated FFI methods expose detached versioned header and six int64 columns;
the shared Python parser checks exact schema, bounds, support, sentinels and
explicit ID mapping, then returns immutable values. Missing capability/data
cannot inject AVAILABLE history. Existing financial predicates, event/fill
tuples, counters and default route are intentionally unchanged. Compiled parity
is still required before making an actual-native unchanged-economics claim.

## Verification Actually Executed

**323 Python source/harness nodes PASS**, no skips, plus formatting and
architecture PASS. These are synthetic transport/ownership and shared-contract
tests, not native matching or accounting runs. They cover lossy dtype rejection,
strict header/row validation, maximum65,536 records, window/completion support,
negative/exact-large IDs, detached metadata/deepcopy/pickle and capability guards.

**22 engine and15 FFI tests are authored NOT_RUN.** The engine roster includes
V2/V3/V4, first/no-fill/fill/cancel/expiry/amend/replace, partial/depleted matching,
retry/abort/commit, checkpoint/reset/independence, CountOnly and capacity guards.
It also includes a populated typed-static stop-limit tape across score/compact/
audit, comparing capture on/off financial and lifecycle outputs. This is an
expected witness, not an executed financial result. FFI witnesses cover exact
schema/int64/owned matrices, invalid fields and existing-owner getters.

Zero Rust compiles/tests, native imports/accounts, JIT, optimizer proposals,
wheel builds, network or CI/release in this lane. Two disjoint source writers
were closed before the sealed tests. No source qualification failures occurred.
All exercised document/preformat/baseline preimages and command costs remain.
Final host ownership, two full protected hash passes and exact inactive scratch
cleanup are mandatory in the index's required exit custody receipt.

## Remaining Required Work

Compile and execute the actual engine/FFI witnesses; build and qualify the exact
native artifact. Then connect and verify the intended public static/reactive/
chronological/prepared consumers using this producer, including retention,
checkpoint/reset and unsupported old-wheel behavior. Public factories are not
automatically enabled by this source increment. The previous native audit
adapter's UNAVAILABLE status is not silently upgraded by synthetic parser tests.

R04/R05/R07, the remaining P0--P3 obligations, final installed core/native pair,
performance and Q121-16.7/16.8 remain OPEN. No default promotion, live-venue
fidelity or speedup is claimed; no completed study/account was rerun.
