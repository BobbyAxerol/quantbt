# U04 Risk Price Offline Rust And Native Qualification

10 November 2026, UTC. **OWNER_APPROVED_PREPARE_AND_EXECUTE_WHEN_GATES_PASS**.
Source starts at `254f248`, following the preserved
[source implementation](U04_RISK_PRICE_SOURCE_REPORT.md) and
[approved price contract](U04_RISK_PRICE_DIAGNOSIS_AND_DESIGN.md#proposed-contract-for-separate-approval).
Still Q121-16.4. No original U04-U07 pilot, market study, optimizer, HTTP,
CI/push/release or16.5 is authorized.

## Sequential Gates

1. Compile/test the engine offline and locked, including19new source witnesses;
   then affected dependent crates. Preserve failures. Same-contract source/test
   corrections require recorded diagnosis and an explicitly named successor
   command, not automatic retries or relaxed oracles/margin/tolerances.
2. Build non-profiling native0.4.4 from exact current Rust into a new immutable
   wheel directory; no source or installed site-package replacement. Verify
   build/source pins, wheel RECORD, version/API/ABI and actual loaded extension.
3. Run bounded public synthetic price/fee/admission regressions plus existing
   account/carry/product/risk/order/depth/algorithm/package/family suites on the
   exact staged candidate. These are qualification fixtures, not the34sealed
   U04-U07 pilot requests; those slots remain separately gated and unchanged.
4. Reconcile all command/test/source/artifact receipts, privacy/static checks
   and cleanup. Old artifacts/failures are historical and remain unchanged;
   passing this grant does not close the whole phase or admit fresh pilots.

## Budget And Forecast

One compilation/test worker, one build and numeric/test thread; RSS<=2GiB,
scratch<=4GiB, whole-phase retained<=128MiB, command<=900seconds and aggregate
qualification<=1800seconds including failed attempts, preparation and cleanup.
Reserve>=5GiB disk, available RAM>=512MiB, free inodes>=10000. Before the first
launch require disk>=9GiB (4GiB scratch forecast plus reserve).

Entry free bytes13,185,499,136/inodes6,207,573; RAM available7,406,858,240.
Unique allocated retained125,640,704bytes, leaving8,577,024under128MiB;
conservative new retained forecast7MiB: wheel<=3.5MiB, logs/JUnit<=1.5MiB,
deduplicated pins/metadata/cleanup<=2MiB. Check per-command forecast and actual
limits; stop rather than delete evidence, truncate logs or raise a cap silently.
Earlier qualification/pilot charges stay separate; this is a new approval,
not a reset of old session counts. Timings are costs, not speedup benchmarks.

## Exact Inventory And Cleanup

Retained lane `.maturin/q121-16-4/attempt-001/risk-price-native/`;
wheel directory `native-wheel-risk-price/` and candidate receipt
`native-candidate-risk-price.json` beneath the same attempt root.
Registered ignored reproducible scratch roots, all initially absent:

- `.maturin/q121-16-4/attempt-001/scratch/risk-price-cargo`
- `.maturin/q121-16-4/attempt-001/scratch/risk-price-import`
- `.maturin/q121-16-4/attempt-001/scratch/risk-price-pytest`

No pre-launch deletion is necessary. Preserve existing `rust/target`, dependency
cache, venv, data, private alphas, old/new exact artifacts and all receipts/logs.
One temporary build cache serves this grant; no new venv/dependency downloads.
Host PID/cwd/fd/maps checks and source/artifact/evidence hashes precede deletion
of only these inactive roots. Recheck custody afterward and report actual free
bytes, not a directory-size-based recovery claim. Preserve the unrelated dirty
historical `implement.md` line and exclude it from this task's commit.
