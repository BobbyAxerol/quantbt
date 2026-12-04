# Checkpoint Reader And Scanner Source Registration

12 November 2026, Asia/Saigon. **OWNER_APPROVED_SOURCE_AND_SYNTHETIC_GATES_ONLY.**

## Authority And References

Owner approves a bounded checkpoint reader/scanner and synthetic gates only.
Actual W0/W1 checkpoint/bootstrap decode and native execution need separate
approvals. Follow [phase16.5](../../../upgrade/implement.md#q121-16-5),
[derived-checkpoint contract](ACTUAL_EMITTER_AND_CASE_ADMISSION.md#7-separately-approved-derived-checkpoint-admission),
[prior sealed admission](CHECKPOINT_METADATA_SCHEMA_SUCCESSOR_REPORT.md),
[guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md)
sections9/14/35/37/40/42 and [cleanup rules](../../BUILD_TEST_CLEANUP.md).
No estimator, economic recipe, source clock, execution, accounting, endpoint,
profile, publisher, native getter or legacy default changes.

## Work And Exit Gates

1. Bytes-only decoder uses the existing immutable CheckpointPlan, strict JSON
   and original row validation. Check encoded hash/length before decompression;
   bounded zlib output, single member, CRC/EOF, no trailing bytes, exact raw
   length/hash before any rows are returned. Validate identity, canonical
   lineage types, original cursor/member, half-open clocks and integer levels.
2. Bootstrap validates exact producer schema and source/prefix binding, grids,
   unique positive retained levels and missing state. Missing snapshot is not
   the same as empty history: update-only conditional levels remain unknown-age.
   Bound decimal syntax/digits/exponents before Fraction conversion, including
   slot quote budgets. Per-price ages stay unknown; prefix tail is not fresh.
3. Aggregate pair preflight occurs before either decode. Count the one-byte
   rejection probe per gzip inside the16MiB aggregate allowance. A cap-sized
   input lacking probe headroom is rejected, not decoded with an extra debit.
   These are in-memory helpers, not a durable opening/debit grant or runner.
4. Scanner reuses source-invalidation lowering and the cold SourceEvent/_Prefix
   model without debit/matching/accounting. Export source groups, union/peak/
   terminal retained keys including zero/tombstone rows, emitted FX dependencies,
   slots and complete arrival prefixes with displayed depth/price/age bounds.
   Competition is not additive fill capacity. Input clock projections are not
   internal scheduler fanout. Internal fanout/getter bytes remain UNKNOWN/HOLD.
5. Fail closed at65,536retained keys,4slots and2MiB encoded JSON inventory.
   No truncation, sampled row evidence or favorable compression assumption.
6. Fresh collection, prior pure roster plus reader/scanner synthetic cases,
   architecture with unchanged thresholds, exact cleanup and final custody.
   Wrong hashes/CRC/member/EOF, bounds, schemas/lineage, missing/unknown age,
   tombstone retention, tied arrivals, gap/competition, mutation/determinism and
   output limits require tiny expected-value witnesses. No product-speed claim.

## Source And Budget Lock

Baseline53e912e. Change only the closed harness selector; add two focused
research modules, two test files, one context and this registration. Prior
source, scientific evidence, failed receipts and production/Rust stay intact.
Source seal binds all old source/pure evidence and current stat-only identities
of the two actual checkpoints and two bootstrap sidecars, never payload bytes.

Carry202.69870874191358s into the original600s source/pure grant, not a reset.
<=300s/command,1worker/thread, RSS<=512MiB, scratch<=64MiB, all six source/pure
lanes combined retained<=4MiB and phase nonraw<=96MiB. Reserve30s for cleanup/
static/metadata. Diskfree>=5GiB+512MiB, RAMavailable>=512MiB, freeinodes>=10,000.
Forecast new retained<=1MiB, synthetic scratch<=48MiB; actual guard is binding.

Create-only retained:
`.maturin/q121-16-5/attempt-001/checkpoint-reader-source-01`.
**Only disposable inventory:**
`.maturin/q121-16-5/attempt-001/scratch/checkpoint-reader-source-01`.
No environment/build/consumer cache is created. Host PID/cwd/FD/maps, stable
owner lock, canonical ignored path and source/evidence custody precede deletion.
Preserve all source/Git, artifacts/data/alphas, receipts/logs/JUnit, environments,
offline cache and services. Report filesystem delta separately from allocated
blocks; operational cleanup does not promote failed scientific evidence.

## Execution And Limits

Use Q121165_ACTUAL_CONTEXT=checkpoint-reader-source-01 with Python3.12/-B:
seal -> collect -> pure -> architecture -> host cleanup. First new failure
stops with evidence retained; no automatic repair/retry. Existing deny guards
remain active before collection. No actual retained checkpoint/bootstrap/raw/
normalized payload open/hash/decode, native import/stage/account/build/tests,
HTTP, optimizer, CI/push/release or16.6. Synthetic byte expansion is reported
separately, never charged as a real W0/W1 read or financial acceptance.

Actual read intents/reservation remain0, source-certified/decode/native flags
false; six source cases and actual output bounds remain HELD/UNKNOWN. Preserve
old read556.990146s, expanded debit1,806,944,841B and bounded-native45/64 ledgers.
Future real payload access additionally needs a durable reservation/intent,
safe-open/stat/hash binding, no retry and its own120s read admission; these
bytes-only functions do not authorize it. Final report/JSON, journal, cleanup
receipt and local commit close only this approved source/synthetic task.
