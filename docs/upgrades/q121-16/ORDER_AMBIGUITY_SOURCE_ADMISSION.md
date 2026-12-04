# Order Ambiguity History Source Admission

20 November 2026 UTC, baseline `bd93311`, under
[Q121-16.7](../../../upgrade/implement.md#q121-16-7),
[P0--P3 authority](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[execution clock](../../contracts/v1_1_execution_clock.md) and
[completion contract](COMPLETION_EXECUTION_CONTRACT.md).
Previous turn PROGRESS: public controller qualification committed `bd93311`.
No live account/worker/agent is resumed or retried.

## Frozen Contract And Full Closure Target

Fix the actual EXM-02 historical stop-limit ambiguity loss. Preserve first
nonzero ambiguity bar/code independently of eventual fill ambiguity. Primary
matcher owns the observation; reporting never reconstructs it from fills or OHLC.
Never change fills/prices/quantity/fees/funding/margin/clock, event counts,
sampler/objective/Ridge or public endpoint defaults.

Versioned additive history differentiates NOT_OBSERVED (no matcher decision),
observed/no ambiguity (known code0, no first bar), observed/ambiguity (first
bar/code), OMITTED_BY_RETENTION and UNAVAILABLE unsupported producer. Identity
is submitted order instance/source-command slot, not symbol or shared parent.
Amend keeps instance history; replacement is a new instance. Canceled/expired/
rejected/no-fill orders keep observed history. Waiting/future orders are not
invented measured zeros. History is immutable/detached; independent runs/reset
cannot share mutable state. Coordinate and executed-window support stay explicit.

First source increment connects shared typed result/projection to Python static
and reactive authorities and optional Numba kernel buffers without changing its
legacy return tuple. Capture on retained terminal/audit paths only, not score
hot-path history allocation. Existing native producer cannot fabricate history;
retain explicit UNAVAILABLE until authoritative Rust/FFI capability is added.
Full target still requires Rust state/retired slots, static/reactive/chronology
transport, compiled Numba, reset/checkpoint/retention, exact artifacts and
installed consumers. This source increment does not waive or replace any target.
Do not widen chronological V1 row14/journal row24 tuples.

## Expected Traces And Ordered Gates

Before patch: four original Python public returns (fill/cancel x static/reactive)
are saved. Five hourly bars; long stop105/limit103 is armed without fill on
bar1 O100/H110/L95/C105, then fills1@102 on bar2 with current ambiguity0.
Fees0.0408, final equity19999.9592 from20000, leverage3. Cancel at bar2 instead
must remain flat/no fee. Current absence of historical data is a counterexample,
not a financial failure. Existing enum2 (stop-limit path unknown), not enum1
(generic unordered OHLC), is the first ambiguity to preserve. The original
admission/test's code1 expectation is retained as an oracle error, not a request
to change the established enum or matching policy.

After source patch: long/short x static/reactive x fill/cancel/expiry/untouched;
positive history1/bar1 versus known never-ambiguous versus unobserved inputs.
Pure schema/strict dtype/identity/sentinel/immutability, first-occurrence and
negative missing-versus-zero tests; same financial arrays/old fill metadata/event
counts on four before/four after matched controls. Run the existing frontier
matrix (6cases x2clocks x2routes x2sides =48source nodes) as
affected regression, source-only/JIT disabled. Capture every complete original
public return before assertion; failures and full outputs never overwritten.
At most256 public Python calls including tests/reference replay, one per command
invocation; do not reopen a successful optimizer/campaign. No financial native
import/call, Rust compile/build, JIT, network, CI/release or new methodology.

## Resource And Cleanup Admission

Lane `.maturin/q121-16-7/attempt-001/order-ambiguity-source-01`. New hard stop
20November2026 14:00UTC; at most900 cumulative command seconds including180
final custody,120seconds/command, one worker/numeric thread, RSS512MiB,
retained64MiB+16MiB publication/Git, scratch64MiB; RAMavailable512MiB,
diskreserve5GiB plus whole144MiB forecast, inodes10000. Source interpreter may
import Numba with DISABLE_JIT=1; this is not compiled-Numba qualification.

Archive all affected source/docs before any edit and every intermediate used
source before successor edits. Seal after writers close. Full public output
cap2MiB; overflow retained, no truncation/audit dropping. Host PID/FD/maps plus
two protected hash passes before deleting only this lane's ignored inactive
scratch. Preserve parent custody, source/Git/owner hunk, all FAILs/raw outputs,
exact artifacts/data/private alphas/current env/offline dependency cache.
Fresh staging/build/native/compiled proof requires its own registered admission
under the existing owner completion authority, not an implicit release grant.
