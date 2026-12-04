# Native Campaign Action Artifact Qualification

21 November 2026; baseline `9b7287a`. Approved P0--P3/EXM04--05 within16.7.
[Admission](INTRABAR_ACTION_NATIVE_ADMISSION.md),
[source](INTRABAR_ACTION_SOURCE_REPORT.md),
[index](intrabar_action_native_result.json),
[cleanup](../../maintenance/Q121_16_7_INTRABAR_ACTION_NATIVE_CLEANUP.md).
Final acceptance requires the index's terminal custody receipt.

## Actual Results

| Gate | Result |
|---|---|
| Harness source |8nodes PASS, then8requalified after exact fixture/verifier correction; not16distinct nodes |
| Architecture |PASS; final architecture and publication gates also required |
| Execution library |**166/166 PASS**, zero failed/ignored/filtered |
| FFI library |**252/252 PASS**, zero failed/ignored/filtered |
| New action tests |Five compiled/executed witnesses are subsets of418, not additional tests |
| Native artifact |One offline default release wheel, native0.4.4/API0.4/ABI0.5 |
| Fresh metadata |RECORD/hash/origin/new capability and unchanged financial descriptor/five snapshot classes PASS |
| Cold archive/output |Exact exercised binaries, rosters and wheel readback PASS |
| External Python accounts/optimizer |0; internal Rust unit fixtures do execute synthetic transitions |

Wheel SHA-256:
`2585355867aa28f4bcd24ffa1bbb1744f3c985c6cab608c98ca735da470ce648`.
Exact ELF and full source/library/output hashes are in the index. This is the
new action-membership producer; the historical5860wheel remains preserved and
is not retrospectively assigned this capability.

The new tests cover actual campaign IDs on reversal/open residual, partial
target/stop and flat funding, exact huge uint64 export, audit truncation/invalid
sidecar and legacy non-MTP key absence. Existing affected library regressions
also run in full. Complete account/fill/fee/funding parity on public Python
routes is still **NOT_EVALUATED_BY_THIS_METADATA_INCREMENT**, not inferred from
test counts or a successful import.

## Preserved Failure And Narrow Correction

The first execution-test compile failed before any test ran: a newly authored
fixture assigned Vec<f64> to Box<[f64]>. The
[successor](INTRABAR_ACTION_NATIVE_FIXTURE_SUCCESSOR.md) archives the genuine
test/verifier preimages and adds only `.into_boxed_slice()` to that fixture.
Expected values and production financial code did not change. The original
19.969146s FAIL and all command costs remain. Eight affected harness nodes were
requalified before the successor compile; no account or producer was retried.

The documentation now names the exact official key `closed_outcomes_v1`;
the previous spelling and genuine document image are retained. This is a text
correction, not a renamed public field.

## Cost, Resources And Cleanup

Measured default-wheel build220.706489s, observed owned-tree peak RSS
1,192,165,376B and scratch peak429,563,904B. These are finite build/resource
observations, not a SDK execution speedup or a universal peak guarantee.
All source/compile/metadata commands, including the failed compiler, are
charged in the index; thresholds and reserve were not relaxed.

Host PID/FD/maps twice and two full inherited hash passes guard final cleanup.
Keep the exact exercised executables losslessly compressed, complete rosters,
logs/FAIL, wheel, source, dependency cache and environments. Remove only the
registered inactive compiler/staging scratch after per-file inventory/hash and
readback checks. Fresh staging is required for subsequent native use.

## Meaning And Remaining Work

The current artifact supports the versioned native campaign sidecar and passes
the affected native regression. It does not certify a new execution model,
venue-native queue/fill accuracy or all generic/financial closed actions.
Next: finite actual endpoint controls for once-only net action metrics/open
runner and mirrored short carried-gap semantics, then remaining partial-parent/
venue lifecycle and final installed artifact qualification. Existing completed
optimizers/research accounts will not be rerun. P0--P3/R04/R05/16.7/16.8 remain
open. No CI, push, release, publication or default promotion.
