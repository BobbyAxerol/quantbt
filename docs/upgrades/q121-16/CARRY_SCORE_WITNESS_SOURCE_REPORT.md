# Carry Score Witness Source Sidecar

Prospective source-only work, 2026-11-16 UTC. Hard stop 23:00:54 UTC.
User-specified worktree HEAD label: 3dda56a; no Git command is authorized/run.
Worktree: `/root/bobby/pool_alpha/quantbt/upgrade/local/q121-16-7-owner-followup`.

## Admission And Boundaries

Read repository AGENTS, native/measurement mapping admission, completion
contract, phase16.7 plan, detailed guide15.W04/I and cleanup runbook. This
sidecar writes exactly the two new helper/test files and this report. No
existing file edits, original packet/blob/census/data reads, native/JIT/backend
or financial execution, optimizer/model execution, network, build or commit.
The owner retains original account mapping, two cold pilots and all independent
source/economics/input signature/clock joins. No full-witness verification claim.

The parser consumes an already cold `carry167_score_supplement.declared` score:
exact dataclass/typed enum markers and actual ndarrays, not serialized class
instructions. It reconstructs the actual source FinancialWfoScore with
reporting=None solely for identity, then calls the exact existing `_report`
Python MET path. It compares every declared ReportingResult field with the
fresh result. Registry: FinancialWfoScore, FinancialWfoStatus, ReportingResult,
ReportingMetricV1 and ReportingCoverageV1 only. No arbitrary class loading.

Scope: complete finite positive daily VALID/ZERO_VARIANCE/INSUFFICIENT scores,
including empty insufficient grids. Other economic states raise without being
changed to zero/valid; main must retain their original states and resolve their
economic evidence separately. raw Sharpe is fresh MET period.sharpe;
sample_std uses the existing FinancialMetricAdapterV1 NumPy ddof=1 policy only
for VALID, otherwise null. That adapter is read as source, never imported/run.
Native physical fields/fill counts can be independently supplied for exact
crossjoins. Even then remaining coverage explicitly includes source provenance,
account/request binding, economics, input signature, independent clocks,
complete capture and native-to-daily NAV/returns derivation. Supplied physical
values are not asserted to be an authenticated or complete native packet.

## Prospective Test And Resource Plan

Run only the newly authored focused test module, no conftest/plugin discovery,
bytecode/cache disabled, existing Python environment, one numeric thread.
NoNative plus no-execution imports/call guards precede both metric and codec
imports; source package namespaces are isolated before either import. NumPy
loads under import/call guards before adding the existing runtime-IO audit hook.
Tests use only tiny authored arrays and real FinancialWfoScore/_report APIs.

Limits: <=120 aggregate command seconds, RSS <=512 MiB, source exports <=512
KiB. Forecast retained source/report <64 KiB and new test scratch 0 bytes.
Cleanup inventory is empty: no pytest temp/cache, environment, build, packet or
data outputs are created or eligible for deletion. Existing `.maturin`, target,
environment, all data/evidence/source stay untouched. Preflight disk available
9,011,113,984 bytes and 5,935,176 inodes; available RAM 6,875,422,720 bytes.
This exceeds 5 GiB plus the <64 KiB source forecast and 512 MiB RAM headroom.

## Results

Final focused source gate PASS at 22:13:21 UTC, well before 23:00:54 hard stop.
There are no current failures. No further helper/test edits or tests planned.

| Run | Result | Pytest seconds | Process elapsed seconds | Max RSS KiB |
|---|---|---:|---:|---:|
| Initial parser/reducer | 122 passed, 0 failed | 7.21 | 7.74 | 86,348 |
| Final bounded parser/result | 135 passed, 0 failed | 9.36 | 9.78 | 86,628 |

135 distinct final nodes; 257 test invocations across both runs, not 257 distinct
tests. Test command elapsed total 17.52 seconds; peak 88,707,072 bytes. Reserve
an additional conservative 20 command seconds for all source/metadata commands
and report checks: charged total 37.52/120 seconds, not a measured whole-parent
command ledger. Conservative console/source-export debit 384/512 KiB; no source
archive/export file was created, and no exact per-console-export meter was
installed. This is not a whole-grant resource/custody PASS.

Both runs printed this boundary result, with no intercepted attempt:

```json
{"execution_calls": [], "execution_import_denials": [], "native_import_denials": [], "runtime_io_denials": []}
```

The tests exercise real source FinancialWfoScore identity, the complete fresh
`_report` result, VALID including genuine zero Sharpe, ZERO_VARIANCE, one/zero
sample INSUFFICIENT, copied genuine/modified cache rejection, exact declaration
registry, every sample/physical array identity, dtype/shape/list/NaN/infinity,
typed statuses, rehashed status/reason mutations, fills, independent physical
crossjoins, metadata/array budgets and exact int64 opening clocks. Rehashed
INVALID/BANKRUPT/CENSORED/UNSUPPORTED states are explicitly rejected as outside
this reduction scope, never relabeled. Unavailable activity and empty physical
rows remain explicit gaps even when independently matching null/empty fields.

Exact final command (from the worktree; no original inputs):

```sh
timeout 30s /usr/bin/time -f 'SCORE_WITNESS_RESOURCE elapsed_s=%e user_s=%U system_s=%S max_rss_kib=%M exit=%x' env PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 /root/bobby/pool_alpha/quantbt/.venv/bin/python -B -m pytest -c /dev/null -q -s --noconftest -p no:cacheprovider tests/q12116/test_carry167_score_witness.py
```

## Exported API And Handoff

`validate_score_witness(declared_score, *, expected_physical_buffers=None,
expected_fill_count=<omitted>, max_array_bytes=64*1024**2) -> ScoreWitness`.
The callable lives in `tools.q121_runtime.carry167_score_witness`.

Pass the cold score dataclass marker itself, not a supplement envelope, raw
packet, or live score. The physical dict must have exactly physical_times_ns,
physical_nav, physical_kinds, physical_valid with actual ndarrays. Omitted fill
expectation differs from independently expected None or zero. The call returns
score/source identity, status/reason/count, fresh raw Sharpe/sample std, original
fill count/activity status, physical row count, MET Sharpe status, reporting
comparison flag, physical/fill join flags and remaining coverage.
`full_witness_verified` is an init=False dataclass field fixed to False.
`reporting_checked=True` includes verifying an absent report for the empty
insufficient grid, not asserting that an empty grid was numerically reduced.
Malformed/mismatching or out-of-scope values raise ValueError. Callers retain
original statuses/evidence on that error; do not replace them with score zero.

No metrics/codec import occurs at helper module import. Metric imports are lazy
inside the validator after initial structural/size validation; the owner must
still install the no-native/no-execution guards and isolated source namespaces
before importing codec/metrics. No public source facade, backend, optimizer or
financial adapter was imported by the focused tests.

Only three new files were written: the helper, its test and this report. Helper
13,735 bytes; test 20,217 bytes. The dependency hashes below were rechecked after
the final run and all seven are unchanged. No Git operation was run. No scratch
was created/deleted, so cleanup inventory/actual deletions remain empty, with
zero bytes claimed recovered. Final observed available disk 8,997,568,512 bytes,
inodes 5,935,117: changes -13,545,472 bytes/-59 inodes are shared-filesystem
observations, not sidecar-attributed usage or cleanup savings. No host-wide PID/
protected-original pin audit is claimed here; main owns that custody gate.

| Final file | SHA-256 |
|---|---|
| tools/q121_runtime/carry167_score_witness.py | 95d89d15402a37d9b227e7e1db394475aec541f1d28fcc5e245b61cc2473077d |
| tests/q12116/test_carry167_score_witness.py | 3725f0eae8e526f0f259da88601ad5a8e231245e966a43cddebda925507b951e |

Main has independently reported mapping all 2,536 accounts and selected pilots
0 (IS), 75 (forward). Those are owner updates, not packet/provenance findings
of this sidecar. Actual old-packet integration/readback remains NOT_RUN here.

## Source Dependencies (SHA-256)

All below are read-only source files in the worktree.

| Source | SHA-256 |
|---|---|
| src/quantbt/metrics/financial_wfo.py | f2edad6944728c16996b46ba3400faf88ffb6f37d3ac12c27ab73b2670701004 |
| src/quantbt/metrics/_financial_wfo_evidence.py | d193f0c68a3ac0e5b77d7bb506e237b41528a7f238af3ad2003d5daa69a94573 |
| src/quantbt/metrics/reporting/account.py | ae9f68cb1de8d9432c59e8f4bc8bfa77e745a40122e3073b60ce75224fc6c937 |
| src/quantbt/metrics/reporting/inputs.py | 66d10dd3e3fafca1799a6bd0b11272f1415ef9031edcd17f0cf63ecb62ffd854 |
| src/quantbt/optimization/meta_selection/financial_metrics.py | eb9e2f63b5f18a905191091941742115a5d31e26b47f0e485f4e8594cb0fd6cd |
| tools/q121_runtime/carry167_score_supplement.py | f7cdf586228f9eb276aafed0ef5355473d8bad70ad2b3ed8ecf2e75a7d37618e |
| tools/q121_runtime/packet_a_source.py | 11cdd870bb6122965713507f204fe67c322924ac7309b8a762b94d4a851db3ea |
