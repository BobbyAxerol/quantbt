# One Engine-Unit Diagnostic, No Wheel Or Python Account

Prospective under [repair admission](CORRECTNESS_BLOCKER_REPAIR_ADMISSION.md),
same07:13:57UTC hard stop. Main owns this critical path. The Python baseline
and diagnostic owners from the preceding lane are not rerun or relabeled.

One new test-only Rust fixture reproduces the exact recorded request: three
currencies/quantum1; opening cash1000,A2,B3; FX10/20; A bars10/30, B20/40 with
availability+1; interest5 at25; callbacks22/28; one limit20/lot1 and opportunity
price12/lot1 at35; as-of50. Same zero latency, capacities128/4096/1024,
profile4orders x8reports and original source IDs. Observations use the original
grid and cap64. No margin/clock/risk gate, economics or native source is changed.

Correction retained as a successor, not an edit to historical evidence: the
statement above about effective capacities128/4096/1024 was wrong. Native
`order_request/limits.rs::Limits::read` takes minima with carry, so this exact
request lowers to16/1024/64. The first corrected-valuation unit used128 and
completed through35/41 without reproducing the failure; retain its FAIL, owner
and output. One further diagnostic now uses the exact effective16/1024/64 and
asserts `CapacityExceeded` on cloned metadata. This tests a request-budget
hypothesis, not a clock defect. No production change or automatic larger budget.

The fixture is linked only under existing cfg(test), through reports_tests.rs.
Default production source bodies stay unchanged. It records decisions, outer
failure, failed event/action/frontier, and reconstructs the failing metadata
admission on a cloned clock to expose the precise hidden ClockError. The clone
is scheduling metadata only, not another account or financial replay. This is
diagnosis, not a successful union or future-mutation certificate.

Build exactly quantbt-engine's library test binary offline with --no-run and
JSON compiler messages. Then select the single fully qualified collected name
ending in `union_current_native_diagnostic_exposes_precise_clock_error` and
run only that node with --exact/--nocapture/--test-threads=1. Exactly one new
Rust account owner and no Python financial invocation is planned. A compile
failure is retained and does not consume an account. A different observed
failure/result is evidence to diagnose, never an automatic retry or softened
oracle. Full old unit suites and native wheel production are not admitted here.

One Cargo job, installed toolchain only, RUSTUP_AUTO_INSTALL=0, CARGO_NET_OFFLINE,
no downloads/environment installation. Cargo may use its existing offline cache
and lock metadata, never modify/delete cache payloads; all compilation products
are under this lane's registered scratch. Preserve command/env/compiler logs,
exact sources and actual binary hash before executing it. <=900seconds/command,
<=1200seconds cumulative Rust work, RSS2GiB, scratch2GiB and retained64MiB;
keep512MiB RAM available and disk5GiB plus2GiB peak forecast. Source work and
custody remain separately charged under the unchanged parent caps.
# Fixture Lowering Successor

The first diagnostic stopped during construction with `valuation dimensions/profile`,
before advancing an account. Keep its FAIL and cost. Native Python lowering expands
empty haircuts/locked arrays to one `1.0`/`false` per currency
(`rust/native_event/src/financial_request.rs`); the direct Rust fixture must use
those exact lowered defaults. One replacement diagnostic is admitted after reseal,
with unchanged request economics and all original limits. It is not a core repair.

The successor compile hit the registered scratch guard before executing tests;
its FAIL is retained. Cargo incremental output duplicates inode paths while
rebuilding. Compile the same debug unit with incremental disabled and debug
symbols disabled (`CARGO_INCREMENTAL=0`, `CARGO_PROFILE_TEST_DEBUG=0`,
`CARGO_PROFILE_DEV_DEBUG=0`). This changes diagnostic build storage only, not
default/release semantics. Forecast additional <=256MiB within the existing
2GiB scratch cap, preserving all previous products until custody cleanup.
