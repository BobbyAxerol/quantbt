# Legacy Target Native Owners - Source And Offline Rust Admission

15 November2026UTC. Continuing auto-approval under
[completion](COMPLETION_EXECUTION_CONTRACT.md),
[16.7](../../../upgrade/implement.md#q121-16-7), guide15-W01/W02/W04/W06 and
[implementation map](LEGACY_NATIVE_OWNER_IMPLEMENTATION_MAP.md).
This implements the first missing native owners, not every legacy route.

## Frozen Units And Responsibility

Add a focused Python-independent invocation probe in `quantbt-domain` for reuse
by execution/engine owners. No account/order/RNG/model state, request-local
mutable cache, global counters or cloned probe in admission previews. Native
target `execute()` remains the default delegate; new opt-in observed methods
take a fresh caller-owned probe and return the identical original result.
No result fields/tuple, request fingerprint, metric, admission or accounting
change. PyO3/prepared transport and remaining session/intrabar/Numba owners stay
open and require subsequent qualification; no capability/wheel promotion here.

One probe is one invocation/account. Start is after execution preflight and
actual mutable account initialization, not request construction/queue dequeue.
Record local calendar bar entry and completion at the actual metric reduction.
**Target scored_bars includes the successfully observed opening bar0**, because
it performs real DD/exposure/baseline metric work; record its opening-baseline
observation separately. Other completed liquidation-tail steps also count;
requested length, number of return samples and retained paths do not. A bar
entered before an error stays distinguishable from a completed scoring step.
This resolves the map's explicitly unfrozen opening-bar proposal, not a change
to the reducer's six-counter units or a retroactive historical verdict.

Commands count resolved nonzero target-delta submissions at the native admission
boundary, including rejection, not raw target cells/Hold/no-op/preview phases.
Shared targets submit only after complete candidate resolution. Fills count
nonzero live commits, each split separately, before fallible report publication.
All-or-none rejected previews count0committed fills; successful previews publish
only their actual commit. Liquidation position clearing is not an exchange fill.
Do not reuse old `command_count`/public trade-count semantics as these authorities.

Counter arithmetic is checked; overflow makes affected data unavailable, never
changes finance or saturates a count. Terminal success/failure/panic/abandonment
and known progress survive through a bounded guard; original errors/panics win.
An incomplete/unstarted export cannot masquerade as a complete measured zero.
Rust internal snapshots are not a client-visible live side channel; later FFI
must enforce ownership, terminal status and receive frontier separately.

## Implementation And Tests

Exact write scope: `rust/crates/quantbt-domain/src/lib.rs`, a new focused work
module/tests there, `rust/crates/quantbt-execution/src/target.rs` and focused target
owner tests, plus qualification harness/tests/docs/plan. Preserve exact old source
preimages before edits. Independent agents may edit disjoint target/probe-test
files; finish all writers/review before sealing. No other economic source edits.

Tests: fresh/reused/misused probe, checked overflow, immutable detached snapshot,
preflight/error/unwind progress; direct flat/nonzero/rejected/liquidation cases;
shared sequential/reduce-first/pro-rata/all-or-none rollback/commit; score/compact/
audit observed-vs-default exact economics/fingerprint/metric parity and same
counter units without relying on retained detail. Compile/typecheck and execute
offline Rust unit suites for domain/execution after source/preflight gates;
existing dependent/session unit fixtures may run as regression. These are
authored Rust fixture executions, not public alpha/WFO/native Python studies.

## Budget, Custody And Exit

Opening read16:19:11UTC; harddeadline18:19:11UTC,120minutes wall. One worker/
numeric thread, <=1800combined command seconds/900perRust command, source/pure
<=600s/180percommand. SourceRSS<=512MiB/compiler+Rust<=2GiB; scratch<=2GiB,
new retained<=32MiB, RAMavailable>=512MiB/free inodes>=10000, disk>=5GiB plus
the remaining2GiB+32MiBpeak. Preserve old/new source, exact source preimages,
artifacts/data/Rust test logs/JUnit/FAILs/env/offline dependencies. No network,
wheel build/staging, Python financial account/optimizer, timing benchmark,
CI/release or scope reduction. A new failure stops, records actual debit and
requires a finite documented successor before any retry.

Use ignored `legacy-target-owner-preimages-01` for create-only old source custody
and `legacy-target-owner-01` for sealed commands. Cleanup only registered inactive
cargo/pytest/import scratch after host PID/FD/maps and protected-hash checks;
keep preimages and all evidence. Exit is source/offline-Rust qualification of
these owners, not native Python/export/full-legacy/whole-study/16.7PASS. New source
invalidates affected native/legacy certificates; historical receipts are not
rewritten and old wheel is not claimed to contain these new owners. Financial
source is not edited, but exact final native/artifact qualification still applies.
