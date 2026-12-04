# Q121-16.7 - Current Mode 1 Matched Campaign

Prospective registration, 17 November 2026 UTC, under the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[phase plan](../../../upgrade/implement.md#q121-16-7). First planning read
11:19:09 UTC; new lane hard stop **12:49:09 UTC**, not renewal of an old grant.
No production change, build, network, CI or release. Preserve all old receipts.

## Locked Comparison

Use the original `public15_cases.make_case("wfo_mode1")` without changing its
closure, data, factory, endpoint, account, optimizer, retention or defaults:
4,096 daily rows, four rolling 365D folds, global Mode1, 16 legacy-TPE attempts,
seed731, prepared-native off and execution reuse off. This is retrospective
global timing, not a causal or mature-meta economic study.

| Arm | Exact content |
|---|---|
| B0 | Published core1.2.0 wheel SHA68331929...b659 and native0.4.3 wheel SHA475a7679...bee. |
| B1 | All492 frozen ENTRY members:487 Git members at7ce836b19aeea4f68f5232f789406857791dc4b1 plus five independently retained original metadata members; native wheel e54cdfb1...c16fa / ELF b0f31794...6c65. |
| B2 | Current canonical source and default qualified native wheel796637c2...8c393 / ELF b2e51d79...ae852; no native rebuild. |

Fresh staging verifies wheel RECORD and source-member hashes before isolated
imports. Every arm must pass zero-account factory/input/class/writer preflight.
No installed/core-wheel qualification is inferred for source-tree B1/B2.
Source-only comparison established one additive config field: B1/B2 have
`wfo_financial_provider=None`, B0 has no such field. Preserve each complete raw
input fingerprint; the cross-arm fixture identity may reconcile ONLY that
explicitly inactive field against the54-field published roster. Unknown,
missing or active fields fail. All other stored defaults are source-identical.

## Calls, Clock And Output

Exactly three warmups plus20 ordered warm calls per arm, alternating arm order;
five separate fresh-process cold calls per arm. **84 public calls /1,344 proposal
slots**, not1,344 actual account starts. Warm processes may coexist idle but
only one financial/timing call runs. One numeric thread per process.

The frozen public delegate alone is bracketed by `perf_counter_ns`. Complete
data/config/ranges fingerprints and source/origin checks occur before/after,
outside timing. No Python profiler, tracing, account capture or diagnostic
observer is enabled inside any arm. Save the complete original public graph
before post-call assertions, using the qualified typed/paged prefix codec;
never replace full output with a digest, strip fields or retry failed finance.
Every retained prefix is read back. Unsupported serialization preserves failure
and stops; source-only successors may fix tooling, not rerun completed calls.

Use the unchanged20-pair, nonwrapping block4,16,384 PCG64 draws/seed731, linear
quantiles,95% per-cell intervals: p50<=1.05, p95<=1.10 and observed RSS<=1.10.
RSS comes from process-local `/proc/self/status` VmRSS/VmHWM; report warm/cold
separately. Cold calls are descriptive and do not pad warm statistical support.
No trimming, selective retries or statistical threshold changes.

Compare all financial fields and retained trial/selection lineage. Explicitly
inventory metadata differences instead of treating new provenance as financial
change. Missing legacy six-counter/native-producer authority stays UNAVAILABLE,
never0/equal. Capture-off timing does not inherit measured work from a different
control. Supported latency is only a subgate; whole-work comparability and the
historical1.106559 finding are not automatically closed by new timing.

## Finite Resources And Cleanup

One active worker/thread; source/cold RSS<=512MiB, aggregate runtime RSS<=2GiB,
RAM available>=512MiB. Source commands<=600s, all commands<=1,800s, each<=600s
(short public call<=120s). New retained allowance **384MiB**; scratch **256MiB**;
disk must have **5GiB+640MiB** before launch and>=5GiB throughout. This is a
prospective justified allowance under full-goal auto-approval, not deletion of
old protected evidence. Read-only planning/source export<=16MiB cumulative.

The retained original full public prefix occupies2,756,608 allocated bytes;
84 at that scale forecast231,555,072B. Source/identity/samples/logs reserve
80MiB and filesystem headroom72MiB give384MiB. This is an estimate, not a static
bound: retain overflow/failure in full and stop, no truncation. Each graph uses
the existing64MiB logical section /128MiB prefix ceiling and bounded wire pages;
those are separate from the unchanged native packet caps.

Only this lane's `scratch` (exact B0/B1/native consumer trees, temp/Numba/MPL
cache and synthetic tests) is disposable after host-owner checks. Source,
artifacts, all science/FAILs, original ENTRY metadata, main env and offline
cache remain. Record inventory before cleanup, verify inherited protected pins
and the eight archived source preimages, then record actual free-byte/inode
changes. Preserve the unrelated owner plan hunk. Commit a coherent local unit.

## Gates And Disposition

1. Seal source/artifacts/roster and pass pure negative tests/architecture.
2. Fresh-stage exact arms; zero-account origins/factory/input/writer readiness.
3. Run only the fixed84-call schedule, with durable intents and results.
4. Full prefix readback, input equality, financial/lineage comparison, locked
   statistics, explicit unsupported work and separate historical/current gates.
5. Host cleanup, current report/index/plan and local commit. Missing support,
   regression or scope stays visible; no whole16.7/16.8/release PASS.
