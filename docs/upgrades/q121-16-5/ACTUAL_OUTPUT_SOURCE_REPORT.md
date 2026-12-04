# I01-I04 Source / Pure Result

12 November 2026, Asia/Saigon. **SOURCE_IMPLEMENTED / PURE_FAIL_RETAINED.**
The approved package is **not complete**. Q121-16.5 and six source cases remain
OPEN/HELD. No checkpoint decode or native pilot is authorized or performed.
[Registration](ACTUAL_OUTPUT_SOURCE_REGISTRATION.md),
[machine facts](actual_output_source_result.json),
[cleanup](../../maintenance/Q121_16_5_ACTUAL_OUTPUT_SOURCE_CLEANUP.md),
[narrow successor proposal](ACTUAL_OUTPUT_DTYPE_SUCCESSOR_PROPOSAL.md).

## 1. Baseline And Actual Changes

Baseline `60ad403`; core1.2.1/native0.4.4/API0.4/ABI0.5. Production `src/`
and Rust are unchanged. No endpoint, matching, posting, risk, fee, funding,
alpha, optimizer, model, metric or default clock change. New code is research
lowering, schema/codec, independent oracles and guarded qualification tooling.
Keep the unrelated owner edit in the unified plan out of this commit.

| Package | Source implemented | Actual verification |
|---|---|---|
| I01 | Explicit `fx_lowering="source_invalidation_v1"`, v2 descriptors, reason/cause/group lineage and monotonic FX IDs/revisions; old v1 default retained |22primary tests plus7subtests PASS; synthetic only |
| I02 | Exact-wheel/source-bound roster:274getters/176arrays/59optional properties plus `risk_summary`; typed immutable domains and NPZ/NPY/JSON/gzip bounds; unknown actual inputs remainHELD | Static roster testPASS; first dynamic class fails dtype representation; remainder NOT_RUN |
| I03 | Independent committed-fill/source prefix and shared-depletion audit, freshness/limit/grid/masks, best-eligible price, terminal overlay/counters and separate money composition |58primary testsPASS; caller-declared synthetic reports, not actual native fills |
| I04 | Opt-in closed capture, mask preflight, owned immutable array bytes, native partial/operation markers, signed-alias error custody, serialized-depth guard, commit seal and failure rejection | Source written; financial/writer/roundtrip gates NOT_RUN due fail-stop |
| Sparse zero base | Explicit cold-only `native_absent_zero_v1` for no-fill/opening-base0 with full ledger checks; no row inserted, default remains require_explicit | Five targeted cases collected, NOT_RUN |

No Rust build or native rebuild is implied by a source roster. The wheel SHA
`e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa`
is a reused historical binding, not freshly opened/staged/imported in this lane.

## 2. Contracts And Authority

Native remains the only financial/matching authority. The source oracle checks
already supplied fills; it never manufactures missing fills or account state.
All report/source IDs, input units and missing/invalid statuses remain explicit.
Source/order ingress is signed-i64 scoped; report uint64 IDs stay lossless.
Unknown receive/sequence/rules remain modeled/unqualified, not historical truth.

Opt-in FX lowering closes tied source groups, distinguishes unavailable/stale/
gap/conflict, retains repeated invalid evidence without emitting one event per
hold, prevents old-economic-witness resurrection and preserves GAP quarantine.
Age equality remains valid; expiry is next nanosecond. It emits no balances/NAV.
New descriptors remain `HELD_ACTUAL_FX_OUTPUT_BOUND`; historical v1 seals/hashes
are not rewritten or bypassed. Capacity estimates are still expressly heuristic;
the future source inventory must qualify counts and shifted scheduler fanout.

Closed wire domains do not certify source-derived cardinalities. Even a finite
declared domain fitting4MiB is not actual-source admission. The guard keeps
`actual_source_certified=False`. Masks have explicit row widths; alias/history
occurrences count separately. Missing fields are UNKNOWN, never invented zeros.
Success/partial custody is distinct from financial success and economic edge.

## 3. Test Result And First Divergence

Guarded collection PASS:332primary cases across eight files. Native-denied,
source-pinned collection happened before test execution. Test command uses
`-x`:81primaryPASS,7additional subtestsPASS,1FAIL,250primaryNOT_RUN, no skips.
Architecture was NOT_RUN because the test gate failed. No automatic retry.

First failing node:
`test_actual_wire.py::test_every_declared_getter_and_callable_is_visited_in_synthetic_objects[AlgorithmExecutionCore]`.

**Cause:** source-derived `actual_roster.json` correctly uses public NumPy dtype
names (`uint64`, `int64`, `bool`, etc.). `wire_schema.Layout` accepts canonical
NumPy dtype strings (`<u8`, `<i8`, `|b1`, etc.). The new all-getter fixture passes
the named form into this canonical-only domain; it fails with
`ValueError: actual wire: primitive dtype` before capture/encoding. Canonical
normalization is also needed in roster/layout comparison. This is our new
schema integration mismatch, not evidence of native accounting being wrong.
It is **not fixed or rerun** in this receipt.

I01's22primary/7subtest witnesses cover default preservation, closed groups,
zero/delete/re-add, same-time probes, stale/equality/expiry, GAP/source cursor,
new source revisions, retries/conflicts and future mutation. I03's58primary
witnesses cover actual-report joins, no inferred fills, independent state/shared
depletion, snapshots/clipping/delete/re-add, better-price skipping, gap/reset,
ages/depth/clock/masks/units/provenance and negative corruptions.

The next five class-roster cases, wire packing/masks/partial/custody/zero-base
tests and selected legacy pure regressions have **not passed this source**.
Historical2,816combined regression witnesses cannot be relabeled as current
qualification of changed research helpers. No actual financial result exists
for this package.

## 4. Static Review And Remaining Obligations

Three static-review findings were corrected **before** source sealing/testing:
serialized `$object` wrapper depth, a manifest-link failure being misread as
success, and mask declarations checked too late. New tests are authored for
them but remain NOT_RUN. A closed writer now requires a separate commit seal;
readers reject a writer FAILURE marker. This does not promise recovery from
arbitrary disk/OS failure or authorize replaying a committed account.

Actual source output bounds remain UNKNOWN_HOLD. The full packet cap remains
4MiB/256arrays/256KiBheader/reserve9,175,040B, unchanged. Six W0/W1cases remain
NOT_RUN; prior11prepared/13blocked of24slots are not fills. No venue queue,
calibration, alpha profitability, Sharpe or decay claim follows from this work.

## 5. Resource, Cleanup And Handoff

Source seal covers1,205files; production/Rust agree with the predecessor.
Collection1.680764s; tests2.398976s. Peak sampled owned RSS75,436,032B.
Pre-cleanup charged ledger4.467906s includes registration. This is qualification
cost, not a matched performance benchmark or a product speedup claim.
The final `budget-exit.json` conservatively charges the reserved30s for
cleanup/static/metadata, giving34.467906s/600s upper debit, not measured elapsed
time. The observed cleanup command wall was0.647612s; this is not a new grant.

Host cleanupPASS:157PIDs,1,205source pins,11retained evidence files,0busy owners.
Only the registered empty scratch root was removed:0logical data bytes,
observed free-space change+4,096B. Scratch0, lane516,096B, phase nonraw46,112,768B
at cleanup; all artifacts, PASS/FAIL logs/JUnit, data and environments remain.
Source, test files and failed receipt were not edited after the failure.

Old read556.990146s/decompression1,806,944,841B and bounded native-control45/64
ledgers remain unchanged; broad historical account count stays NOT_INSTRUMENTED.
No retained payload opens/decodes, native import/account, staging, Cargo/build,
HTTP, optimizer, CI/push/release or16.6. All three delegates are closed.

Next decision: approve the narrow dtype-normalization successor and pure gates,
keeping this FAIL and all costs. Checkpoint read and native pilot remain separate.
Rollback is leave this research profile unadmitted; do not replace financial
engines or alter historical inputs/receipts to obtain PASS.

## 6. Artifact Index

Lane `.maturin/q121-16-5/attempt-001/actual-output-source-01` retains
`entry.json`, collection/test intent/log/JUnit/result/receipt and `cleanup.json`.
`final-metadata.json` and `budget-exit.json` retain the exit custody/cost scope.
The linked strict JSON binds these receipts and the actual changed source.
Reproduction must use a newly registered lane after approval; the failed lane
is spent/create-only. Its source pins are the immutable failed-source identity.
