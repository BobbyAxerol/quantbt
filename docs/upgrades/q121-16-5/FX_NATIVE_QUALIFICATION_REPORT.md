# FX Native Qualification Report

12 November 2026, Asia/Saigon. **FAIL_RETAINED_PUBLIC_COLLECTION.**
Q121-16.5 remains OPEN. This is not full FX, observed-market or release PASS.
[Execution registration](FX_NATIVE_EXECUTION_REGISTRATION.md),
[machine facts](fx_native_qualification_result.json),
[cleanup](../../maintenance/Q121_16_5_FX_NATIVE_QUALIFICATION_CLEANUP.md) and
[narrow successor proposal](FX_NATIVE_COLLECTION_SUCCESSOR_PROPOSAL.md).

## Results

| Gate | Actual result | Interpretation |
|---|---|---|
| G0 source/harness | 1,374 inputs sealed; all 1,164 preceding source pins unchanged; 42 pure tests PASS | No production/accounting/scientific change |
| G1 engine | 580 tests PASS, zero failures/ignored | Includes each of the 16 new named FX functions exactly once |
| G1 dependent crates | 82 tests PASS, zero failures/ignored | Six registered crates, not additional FX public witnesses |
| G2 release build | PASS, 230.448329s | Offline/locked/default-features, one new native wheel |
| G3 staging/identity | PASS | RECORD, wheel/source hash, actual loaded extension, API/ABI and FX capability |
| G4 public FX | FAIL at collection, exit 2 | 24 public cases collected, zero cases executed; package module import fails |
| G5 broad regression | NOT_RUN | Blocked by G4, not silently skipped to claim qualification |
| Architecture execution gate | NOT_RUN | Registered post-regression command was not launched after failure |
| G6 custody/cleanup | PASS operationally | Does not repair or promote G4 |

Engine command took101.716344s; dependent crates17.723377s. No before/after
benchmark was run and these times establish no performance improvement.
Build/test commands used one worker/job/test/numeric thread. Source stayed
unchanged at every command boundary and final cold readback.

## Exact Artifact

Core1.2.1 source with native0.4.4, API0.4/coreABI0.5.

```text
wheel SHA256:
e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa
loaded extension SHA256:
b0f31794c6429a271e228acc85beb2cdd852cd4f7b0d212cef07d10192e46c65
```

Wheel retained at
`.maturin/q121-16-5/attempt-001/native-wheel-fx-v1/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl`.
The actual descriptor advertises `financial_fx_invalidation_v1` with schema1.
Fresh staging was deleted after proof; this is not an installed-core-wheel,
CPython3.11/3.13 fleet, general manylinux compatibility or public-PyPI proof.

## Failure And Attribution

`test_fxnative165_packages.py` imports `.fxnative165_package_fixtures` relatively,
but `tests/liquidity_q121165` is not a Python package. Pytest reports
`ImportError: attempted relative import with no known parent package`.
The public test file uses a fixture import compatible with that directory and
its24cases collected; none executed because collection terminated first.

This is an implementation mistake in the new test harness, not a reproduced
accounting/FX/package-engine defect. No automatic retry, source fix, new build,
public account or regression command followed it. The original entry, log,
JUnit, source hashes, exit2 and FAIL_RETAINED receipt remain immutable.
`nonpass=[]` in the runtest-only sidecar is not a PASS: exit2/JUnit explicitly
record the collection error and there were no runtest reports.

The planned43cases/44attempted calls remain NOT_EXECUTED. Actual new Python
account/session invocations0; no market pilot, retained source/checkpoint
payload open/decode, HTTP, optimizer, CI, push or release.

## Coverage And Limits

- Rust/internal16FX witnesses are now executed. Their helper/internal coverage
  still does not substitute for public constructor/package/clock/getter tests.
- Actual loaded handshake is certified; readonly getter/account/history claims
  in the new synthetic roster have not yet been exercised.
- Positive financial public checkpoint/reset/fork is not exposed. The planned
  negative API control cannot certify positive ownership of internal package
  emission/version maps. Full-uint64 carry ingress is not claimed.
- All six real-source cases remain HELD; actual full-output bounds, source
  joins, observed task/fill targets and calibratable costs remain separate.
  No output cap/tolerance/fee/margin/clock or oracle was relaxed.

## Resources And Exit

Operational command+cleanup ledger361.332622s; cold metadata0.485202s and a
conservative30s charge for external inspection/commit metadata bring the ledger
to391.817823s before final measured documentation checks, below1800s. No retry
budget was reset. Historical normalized556.990146/600s and decompression debit
1806944841B are unchanged and do not authorize another decode.

Sampled process-tree RSS maximum1,272,578,048B; observed scratch maximum
1,977,118,720B. These are monitored samples, not a continuous-memory profiler.
The pure-command final scratch sample exceeds its polling-only peak; resource
readback uses both samples rather than treating that smaller polling value as
an exact peak. No resource guard was hit. All source-only delegates closed.

Host cleanup checked147PIDs,1418protected files, zero busy/mismatch; removed
only the three registered scratch roots, observed free-space gain1974108160B.
Free disk12405903360B and scratch0 at cleanup; phase nonraw36478976B<96MiB.
New/old wheels, failures/logs/JUnit, historical payloads, private alphas,
environments and offline caches remain; historical payload custody is stat-only,
not a fresh decoded-content certificate. No services were stopped.

Next approval should cover only the narrow import/precollection successor and
fresh exact-wheel public/regression qualification. Rust production source and
wheel need not be rebuilt for a test-import-only repair after custody checks.
