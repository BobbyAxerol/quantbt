# Mode1 Legacy Completion Authority Review

18 November 2026 UTC. Completed read-only review at HEAD
`95d7e52b8c806cc75d861d80744cc1acd7b68607`.

**SOURCE_COMPLETION_WITNESS / TWO_PREFIX_SUCCESSFUL_START_RECONSTRUCTION_ONLY /
WHOLE_SCORING_UNKNOWN / STRICT_MODE1_OVERALL_INCONCLUSIVE_UNCHANGED.**

Preservation is authorized by the owner's request and its recorded supplement in
[CARRY_CURRENT_CLOSEOUT_RECONCILIATION_ADMISSION.md](CARRY_CURRENT_CLOSEOUT_RECONCILIATION_ADMISSION.md).
This records the completed inspection, not a new execution admission. Publication
performed no additional reads, decodes, tests, native loads, builds, financial
execution or benchmarks. Only this file is owned; main owns proof references
and review before sealing. Paths below are relative to
`/root/bobby/pool_alpha/quantbt`.

## Finding

Successful original direct-target execution initializes account state once,
observes the opening snapshot, visits every remaining calendar row, finalizes
metrics, and only then returns native output. Liquidation and skipped target
decisions do not shorten that successful calendar loop.

However, native metric sample count is an accepted-return count, not a general
visited-row counter. Daily coalescing and skip-zero-base sampling can discard
return samples while calendar observations continue. Returned `bars` echoes
template length rather than independently accumulating progress.

Two inspected successful public prefixes retain `scalar_runs=60`, incremented
after successful scalar return, plus one final native result. With their frozen
explicit-Rust route and original producer chain, this supports source-derived
60 successful scalar-account initializations plus one successful final account
per inspected invocation. The earlier blanket assertion that old artifacts have
no useful successful-start authority was too strong.

This is not captured native-start telemetry, does not cover failed/partial
attempts, and does not qualify all timing calls. Whole-study completed scoring
remains UNKNOWN under the existing no-requested-length-inference guard.

## Exact Source And Snapshot Bindings

### B0

- Core:
  `.maturin/release120-20261023/public-core/quantbt_engine-1.2.0-py3-none-any.whl`
  SHA256 `68331929bbb96a84401ab39632baffb10b8f687f8fa4495a4430347ccf03b659`.
- Native:
  `.maturin/release120-20261023/public-native/quantbt_native-0.4.3-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl`
  SHA256 `475a7679714f6dca84b1fdd58e2fe137e12c8b976ebf382c7ba5b098028e3bee`.
- ELF SHA256:
  `4e39d88ada3ba56602ba69fc461cf5a5217b6586c1926a4c7f40d556f4f55393`.
- Retained publication references:
  `.maturin/release120-20261023/native-publish-run.json`,
  `native-pypi-0.4.3-qualified.json`, and
  `native-pypi-exact-artifact-proof.json`. These join run `39860722132`,
  source `d0e6bf8b0290993fcdd0ab1ef2e4c7aa003457a8`, and the published wheel.
- Original source was read with `git show v1.2.0:<path>`; the direct-target
  file was also checked at the publication revision.
- Wheel member `quantbt/endpoint.py`, corresponding `v1.2.0` source, and
  retained snapshot
  `.maturin/qms08/m5-12-release120/cp312/stage/src/quantbt/endpoint.py`
  match SHA256
  `71d8fa32c5080e1bcf6199a402d57e525f517ad8d87551750c657680e10ed052`.
- Original B0 `rust/native_event/src/lib.rs` and the retained release120
  snapshot at that relative path match SHA256
  `e225b7bd6c74b9d5836f57f83e3c8af4fdf953faae598b23103c841008cd9b33`.

### ENTRY

- Frozen core revision:
  `7ce836b19aeea4f68f5232f789406857791dc4b1`; content authority is
  [matched consumer preparation](MODE1_MATCHED_CONSUMER_AND_COMPARATOR_REPORT.md).
- Native:
  `.maturin/q121-16-5/attempt-001/native-wheel-fx-v1/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl`
  SHA256 `e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa`.
- ELF SHA256:
  `b0f31794c6429a271e228acc85beb2cdd852cd4f7b0d212cef07d10192e46c65`.
- Identity/build references:
  `.maturin/q121-16-7/attempt-001/night-n04-02/native-candidate.json` and
  `.maturin/q121-16-5/attempt-001/fx-native-qualification-01/commands/native-build/{receipt.json,rust-pins.json}`.
  The receipt records this wheel and Rust-pin-file SHA256
  `3da77a6b84b1fad7f7b607096357858b8500089449ce26fcf474401f614ee8bc`.
- Revision `rust/native_event/src/lib.rs` matches its build pin:
  SHA256 `4f2f0bea24452e85f79043eb2e81878854fce2cb965d447c5df95e3a57c49497`.

### Matching Original Producer Bodies

Both original revisions and ENTRY's build pins match these whole-file hashes:

| Source | SHA256 |
|---|---|
| `rust/crates/quantbt-execution/src/target.rs` | `6f5dc451b19891f9b4988cb14ffff06435314bb81e9c6dbe139df3065e2e9453` |
| `rust/crates/quantbt-engine/src/metrics_v2.rs` | `8a4e937e7c2571e8e7009c14a30792b922e010011ab378da91255c901391309e` |

Exact retained copies inspected:

- `.maturin/q121-16-7/attempt-001/legacy-target-owner-preimages-01/target.rs`.
- `.maturin/qms08/m5-12-release120/cp312/stage/rust/crates/quantbt-execution/src/target.rs`.
- `.maturin/qms08/m5-12-release120/cp312/stage/rust/crates/quantbt-engine/src/metrics_v2.rs`.

These bindings are not a new installed-environment or whole-build certificate.

## Successful Native Completion Witness

Original `target.rs` line numbers apply to both matching bodies:

1. Lines 790-796 validate the market and initialize local equity, positions and
   metric reducer once. Lines 832-834 record and observe the opening snapshot.
2. Line 836 loops over `1..n_bars`. The already-liquidated branch observes
   before continuing at 842-850. Intrabar, post-funding and post-rebalance
   liquidation branches do likewise at 910-911, 966-967 and 1249-1250.
3. Skipped/no-op/unchanged/invalid target decisions at 987-1073 are inside the
   symbol loop. They do not bypass calendar observation.
4. The ordinary row observes at 1287. Finalization is at 1295-1305; successful
   result construction occurs only at 1331-1347.

Observation or execution errors propagate through `?`, not successful output.
B0 FFI `lib.rs:5782-5787` and ENTRY `lib.rs:5796` onward call
`request.execute()`, propagate its error, then adapt the typed output. This
direct route does not instantiate FullSession or expose a separate native
`Success` status field.

The distinct prepared target-WFO batch path assigns `Success` or `Liquidated`
after successful `request.execute()`
(original `rust/crates/quantbt-batch/src/target_wfo.rs:771-845`).
Prepared-native WFO was off in these inspected calls.

A successful return therefore proves all calendar observations completed,
including bankrupt-tail rows. It does not imply a return sample, target
resolution, command or fill on every row.

## Source Counterexample, Not Executed Test

Original `metrics_v2.rs` establishes:

- Lines 264-293 validate observations and count exposure observations.
- Lines 295-313 coalesce daily observations.
- Lines 318-325 install the first sample baseline and skip returns with a
  nonpositive previous equity under skip-zero-base policy.
- Lines 327-333 increment moments only for accepted returns.
- Lines 344-349 flush the last daily sample; line 420 exports
  `sample_count: self.moments.count`.

For five distinct daily observations with equities `[100,120,0,0,0]` under
`native_skip_zero_base_v1`, five observations yield only two accepted returns.
Appending zero-equity days adds observations without changing sample count.
Multiple observations in one UTC day provide another count ambiguity.

This is an analytical consequence of original source, not an executed test,
observed account sequence, benchmark or new financial run.

Returned `bars` does not supply an independent progress count:
`target.rs:1343` assigns `bar_count: n_bars`, and B0 `lib.rs:9112` copies it.
No requested-length substitution is authorized.

## Actually Inspected Evidence: Two Prefixes Only

Only these successful public invocations were concretely decoded:

- `.maturin/q121-16-7/attempt-001/mode1-current-matched-01/prefixes/B0-cold-03-0-0/`.
- `.maturin/q121-16-7/attempt-001/mode1-current-matched-01/prefixes/B1-cold-03-0-0/`.

Each retains `immediate-prefix.json`, `public-graph.json` and
`public-blobs/`. Encoded/raw blob hashes and logical chunk hashes were checked
during inspection; no SDK/native owner was reconstructed. Inspected B0
`public-graph.json` SHA256:
`922933743a4bea3ee61543c95b4d049042b8ad83c688d7a716a3ebbf87d06989`.
No unrecorded ENTRY graph/header hash is invented.

Both retain:

| Field | Value |
|---|---|
| `prepared_scoring_cache.scalar_runs` / `prepared_runs` | 60 / 60 |
| `prepared_scoring_cache.fallback_runs` | 0 |
| Final `native_metric_sample_count` | 4095 |
| Final native frequency / zero-base policy | `daily` / `native_skip_zero_base_v1` |
| Final `native_metric_liquidated` | false |
| Final `native_metric_max_drawdown` | 0.0015211839658546677 |
| Final native commands / committed fills | 37 / 37 |

The original scalar counter is a post-success observation, not requested work:
B0 `endpoint.py:5424-5426` and ENTRY `endpoint.py:5583-5585` increment
`scalar_runs` after `runner(...)` returns. The frozen factory explicitly
sets `target_runtime="rust"`
(`tools/q121_runtime/public15_cases.py:306-314`). The original backend has
no silent fallback for explicit Rust, and scalar return follows native output
and public metric computation.

This supports 60 successful scalar-account initializations plus the retained
successful final account per inspected invocation: 61 successful initializations
in that bounded source-derived sense. It is not captured native-start telemetry,
does not count failed/partial attempts, and is not extrapolated to other timing,
conditioning or failed-harness calls.

For the final account only, the retained daily fixture clock, successful return,
drawdown below one and original sampling semantics exclude zero-base skipping
and daily multi-row coalescing. Its returned count supports 4096 opening-inclusive
observations. This is not a whole-study scoring total.

Both prefixes contain 60 research evaluation rows, but no intermediate
`BacktestScalarScoreResult` objects or per-leaf native sample/progress fields.
Relevant native fields were absent from all ten decoded research-table families.
Evaluation `status="complete"` comes from the record's `pruned` flag, not
native completion (`src/quantbt/core/research_audit_artifact.py:463-464` in the
current/ENTRY-matching file). Its inspected SHA256 is
`4cc291a1cb4a1ef3dae7947b53df88e912162ecb107b45854dfd4ac9a0ec05b6`.

Earlier fixed-request B0 diagnostics separately retain native sample counts
364, 183 and 4095 for IS, forward and final roles, with daily/skip-zero policy
and no liquidation, under
`.maturin/q121-16-7/attempt-001/mode1-scorer-profile-02/commands/profile-B0/{is,forward,final}-output/`.
These are different accounts, not the missing scalar outputs of either prefix.

## Unchanged Strict Disposition

The source completion invariant and bounded successful-start reconstruction are
established. Whole-study completed scoring remains UNKNOWN under the existing
guard; no missing native counter becomes MEASURED through this document.

Do not copy the current control's 23076 steps, multiply proposals/folds,
substitute requested lengths, treat research statuses as native success, retrofit
old measurements, or backport a capture API and call it the original artifact.

[Current matched report](MODE1_CURRENT_MATCHED_REPORT.md),
[matched admission](MODE1_CURRENT_MATCHED_ADMISSION.md) and
[current acceptance status](CURRENT_ACCEPTANCE_STATUS.md) retain their scopes.
Strict Mode1 overall remains INCONCLUSIVE. The historical regression and
segmented warm limitations are unchanged. No new benchmark, financial run,
phase, cap increase, threshold/gate waiver, scope reduction, 16.7 closure or
release claim is authorized or claimed.
