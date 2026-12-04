# Q121-16.7 - Affected Final-Source Mode 1 Measurement

22 November 2026 UTC, baseline `e1343c4`, under the existing
[completion authority](COMPLETION_EXECUTION_CONTRACT.md) and
[source applicability decision](FINAL_WORK_APPLICABILITY_REPORT.md).
This is one affected benchmark, not a new research study or reopening16.6.
No production patch, build, network, additional alpha, CI or release.

## Exact Comparison

Keep the original `wfo_mode1` factory:4,096 synthetic daily rows, four rolling
365D folds, global Mode1,16legacy-TPE attempts, seed731, prepared/reuse off,
capture off and the same account, complete outputs and trial ledger.
Three arms are mandatory: B0 core1.2.0/native0.4.3 published wheels; B1 all492
original ENTRY members/native e54cdfb1; B2 current source/native315fd984.
Wheel RECORD,457current Rust pins, origins and zero-account readiness precede
finance. B1/B2 are source consumers, not installed-core qualification.

The54published config fields must all exist. Only the explicitly inactive
additions `wfo_financial_provider=None` and
`native_order_ambiguity_capture_limit=None` may be reconciled. Preserve raw
fingerprints and reject any active, unknown or missing field. Source tests
must check these exact defaults and capture-off behavior.

## Calls And Statistical Contract

Exactly84public calls:3warmups +20ordered warm measurements +5fresh-process
cold calls per arm. Alternating order; one active financial/timing worker,
idle warm processes allowed. No extra conditioning, automatic retry, replacement
or reuse of old timing.84calls imply1,344proposal slots, not measured native
account starts. Missing legacy whole-work/native counters remain unavailable.

Retain the original clock-only delegate and full prefix writer/readback outside
timing. Compare all15financial fields and trial/selection lineage before
interpreting timing. Save outputs before assertions. A new failure stops with
its intent, partial/full packet, logs and costs preserved; continuation needs a
prospective in-scope recovery, never a blind account replay.

Use the unchanged20paired observations, nonwrapping block4,16,384PCG64 draws,
seed731, linear quantiles and95% per-cell intervals: p50<=1.05x, p95<=1.10x,
RSS<=1.10x. Report cold separately, including regressions. The original whole-work
INCONCLUSIVE and historical findings remain; timing cannot fill missing counters.

## Prospective Budget And Cleanup

First read17:21:40UTC; hard stop19:21:40UTC on22November2026. Commands charge
cumulatively, at most6,000s: source/preparation<=600s, timing queue<=4,800s,
publication/host custody<=600s. Each worker response<=180s and delegate<=120s;
no guessed900s whole-queue guard. Old custody costs imply roughly25s/call;
84calls forecast2,100s plus startup/serialization headroom. Warmups are part of
the fixed roster, not an extra optimizer pilot.

One numeric thread/process; aggregate runtime RSS<=2GiB, source/cold<=512MiB,
RAM available>=512MiB. Retained<=384MiB, disposable scratch<=256MiB, disk
reserve>=5GiB plus640MiB whole peak before staging and>=5GiB throughout.
Original prefix~2.76MiB gives~232MiB for84;80MiB metadata/logs plus72MiB
headroom. Estimates are not static bounds. Preserve overflow in full and stop,
never truncate outputs or remove fields. Existing native caps are unchanged;
the qualified public graph has its separate128MiB prefix limit.

Only `.maturin/q121-16-7/attempt-001/mode1-final-matched-01/scratch` is
disposable: exact newly staged consumers and synthetic temp/Numba/MPL caches.
Before cleanup verify host PID/FD/maps ownership, exact source and inherited
protected hashes; unlink internal scratch links without following, remove only
reviewed ignored files and perform a second full protected hash pass. Preserve
all artifacts, original/failed evidence, source/data/alphas, main environment
and offline dependencies. Record actual free bytes/inodes, not nominal savings.

## Exit

Pure/negative tests and architecture before staging; three-arm zero-account
readiness before first call; exact84-call custody and locked reduction; report
and machine index; host cleanup and local commit excluding owner changes.
No whole16.7/16.8 completion or release/default promotion is inferred.
