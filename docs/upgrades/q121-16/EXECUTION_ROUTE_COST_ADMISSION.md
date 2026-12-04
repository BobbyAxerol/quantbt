# Approved P3 Execution Route Cost Closure

22 November 2026 UTC, source baseline `5f1397e`. This is the remaining
performance gate of approved P0--P3, not a new phase/profile/alpha study.
Follow the [completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[scope lock](COMPLETION_SCOPE_RECONCILIATION.md),
[P3 gate](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[16.7 plan](../../../upgrade/implement.md#q121-16-7) and
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
The independent read-only review found N04's two historical routes differ in
command timestamps, retained audit and financial hashes. Keep those receipts;
they do not satisfy a matched tape/callback cost comparison.

## Exact Two Comparisons

1. Reuse `_frame(bars=24)` from `tests/test_perf_03_reactive_boundary.py`.
   Account20,000, leverage4, MM0.005, fee0.0004, funding from that frame,
   qty step0.25/min0.5/min notional25, slippage0. Native V3 next-open, audit /
   memory, Rust; callback uses legacy Python loop/single-pass. A fixed policy
   emits buy1 at close0 and reduce-only sell1 at close8. Static commands use
   those same IDs/fields at the permitted next bars1/9. Verify the actual emitted
   tape, fills, complete financial paths and retained order events; do not infer
   route equivalence from a contract name. This is a fixed expressible policy,
   not arbitrary callback compilation or a replacement100k-bar benchmark.
2. Reuse exactly `inputs({id:"facade",expected:1180,route:"facade"})` from the
   original private `intrabar-multi-tp-public-01/runtime.py`, by pinned AST body.
   Two bars, audit, actual entry10 and four TP2 plus runner2, no fee/funding,
   final equity1180. Compare a fresh public endpoint/backtest with a prepared
   runner/run. Warm preparation is timed and reported separately; cold prepared
   cost includes endpoint construction+prepare+first run. Both return the full
   BacktestResultV2, not scalar/score versus full audit. No unsupported Python
   or Numba multi-TP route is introduced.

Each comparison has3warmup pairs,20ordered measured pairs and5fresh-process
calls per arm:56financial invocations,112total,0proposals. No extra account
pilot, optimizer or old-account replay. The first complete warmup pair is the
conformance gate before further pairs. Every invocation writes its debit before
execution and all17declared result fields before assertions. Archive metadata
and diagnostics in full; explain route-specific differences instead of deleting
fields. Bind before/after input hashes and loaded source/native identities.
Capture and checks are outside the timed public expression. No profiler or
counter monkeypatch is installed during timing. Physical-work availability is
reported per producer; missing native completion/step counts remain null.
The exact shared path gate covers equity/returns/positions/closes/symbols,
capital/leverage/liquidation,fees/funding/margin plus all actual fill fields and
the actual emitted tape. Keep orders/trades/diagnostics/metadata in the archive
even if producer representations differ. Report those differences and the
retained-event comparison separately; do not call unequal whole outputs equal.

Keep20pairs/block4/16,384PCG64 draws/seed731/linear95% intervals and existing
1.05/1.10/1.10descriptive timing/RSS limits. These cross-route comparisons are
not B0/current regression certificates. Different mandatory output and missing
physical counters prevent a whole-work PASS even if financial parity passes.
Tiny control timings do not certify realistic throughput or global speedup.

## Gates, Budget And Cleanup

Lane `.maturin/q121-16-7/attempt-001/execution-route-cost-01`.
Opening19:30UTC, hard stop22:30UTC on22November; all earlier reads are charged
as source preparation240seconds. Source/negative commands<=600seconds;
runtime<=1,200seconds; custody/publication<=600seconds, all<=2,400seconds.
One worker/numeric thread; no other timing/build/finance. SourceRSS<=512MiB,
runtime aggregate<=2GiB; RAMavailable>=512MiB; per account<=120seconds.
Retained<=48MiB, scratch<=128MiB, disk>=5GiB+176MiB before staging and>=5GiB
throughout. Complete fields <=2MiB each, <=4MiB per result, measured-output
admission; no truncation. Forecast112small full results<=32MiB plus16MiB
receipts/source headroom. Guard includes every lane file; failure/overflow is
kept and stops, never automatically retried. No cap enlargement is presumed.

Seal current source, helpers, fixtures, Rust pins and exact315fd984wheel first.
Pure negatives/architecture and zero-account codec/origin/capability preflight
precede finance. No build: all457Rust pins match the existing exact build.
Full cold readback/parity/reducer precede report. Only the exact ignored inactive
lane `scratch` may be removed after host PID/FD/maps and two protected hash
passes, inheriting report-final-cost's final protected delta. Preserve every
artifact, packet, failure, data, private alpha and dependency cache. No network,
CI/release/default change or16.6reopening. Final installed proof remains16.8.
