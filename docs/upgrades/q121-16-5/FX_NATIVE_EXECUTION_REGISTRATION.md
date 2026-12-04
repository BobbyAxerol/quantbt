# FX Native Execution Registration

12 November 2026, Asia/Saigon. **OWNER_APPROVED; NOT_YET_EXECUTED.**
Successor to [admission](FX_NATIVE_QUALIFICATION_ADMISSION.md) and
[acceptance roster](FX_NATIVE_ACCEPTANCE_PLAN.md). No scientific, alpha,
accounting, margin, fee, objective or default change is authorized here.

## Scope And Order

G0 seals the new explicit `fx-v1` qualification context and test sources.
It retains all 1,164 prior source pins unchanged, including production code.
All commands run serially under the existing inode-owned Q121 runtime lock.
No arbitrary shell, automatic retries or resumption past a failure.

| Order | Controller name | Work |
|---|---|---|
| 1 | pure | New harness/capture/context tests, shared owner contracts and existing exact-wheel verifier negative controls |
| 2 | rust-engine | One full offline/locked engine suite; reconcile all 16 named FX functions, no double counting |
| 3 | rust-dependents | domain/execution/strategy-ir/batch/portfolio/package, one test thread |
| 4 | native-build | Fresh offline/locked/default-features release and immediate wheel output SHA256 seal |
| 5 | stage | Bounded RECORD/METADATA extraction into fresh isolated target, never site-packages |
| 6 | identity | Actual extension path/hash, source core, API/ABI, schema and FX capability |
| 7 | fx | Newly registered synthetic public/package controls, outputs before assertions |
| 8 | regression | Existing accounting/carry/product/risk/order/liquidity/algorithm/package/family/funding-clock and FX pure suites |
| 9 | architecture | Existing ownership/import gate, without threshold changes |
| 10 | cold exit | Reconcile source/artifact/results/counters and host-verified scoped scratch cleanup |

Implementation:
`tools/q121_runtime/fxnative165/{context,run,register,candidate,consumer,capture}.py`.
Registration emits create-only `.maturin/q121-16-5/attempt-001/fx-native-qualification-01/seal.json`.
Exact argv, source hashes and concrete test function names are in that seal.
No test result is inferred from this document or from cache presence.

## Synthetic Controls And Limitations

New files: `tests/liquidity_q121165/test_fxnative165_public.py` and
`test_fxnative165_packages.py`, with their separate local fixture modules.
The frozen files contain 24 public cases/calls and 19 package cases/20 calls:
43 cases, 44 planned attempted calls in total. N01 is the zero-account loaded
identity command; N15 uses the separate legacy regression; N16 retains the
source/output HOLD checked by the FX pure/output suite, not an output certificate.
Their ordinary inputs are tiny public synthetic facts, not retained market
payloads. Maximum 64 attempted new session/account calls combined, including
invalid inputs and failures. Persist intent before call and returned/partial
facts before assertions. A rejected malformed input is not counted as a filled
or financially committed account. Existing regression invocation count is
reported separately as not instrumented, not guessed from test count.

The roster requires real compiled constructor/reader/scheduler/package paths;
helper-only results cannot satisfy a public row. Any unavailable interface or
failed witness is reported with its exact effect. A source bug blocks the
affected qualification; it is not authority to repair production code here.
Full-output source bounds, 61/62-fill staging, derived joins, six real-source
cases, observed task/fill targets and calibration remain separate holds.

Positive financial checkpoint/reset/fork is not exposed by the public financial
owner. Its explicit rejection is tested, not relabeled as positive checkpoint
support; package internal emission/version maps likewise have no public getter.
Rust/internal ownership evidence and public behavioral evidence stay separate.
Wire identities above 2^53 are tested exactly within signed-int64 ingress;
readonly uint64 getters do not establish full-uint64 ingress capability.

Prelaunch review corrected missing source inputs, MappingProxy capture, fixed
capture-root ownership, process-exit race handling, controller preparation debit
and remaining scratch/retention headroom checks before the first test command.
Three source-only delegates are closed. This was static review, not failed-test
recovery or permission to repair production code.

## Budget And Cleanup

Owner-approved limits remain: 900 seconds per command; 1,800 seconds cumulative
including failed attempts and preparation/cleanup command costs. One worker,
build job and numeric/Rust test thread. Owned RSS at most 2 GiB, aggregate
scratch at most 4 GiB, disk reserve at least 5 GiB, available RAM at least
512 MiB, free inodes at least 10,000. Entry reserves the full scratch forecast
plus 16 MiB new retained headroom. New retained lane at most 16 MiB; whole
phase nonraw at most 96 MiB. Exactly one new wheel at most 4 MiB; expanded
members at most 64 MiB, no traversal/symlink/duplicate/unrecorded members.

Only disposable roots:

- `.maturin/q121-16-5/attempt-001/scratch/fx-native-cargo`
- `.maturin/q121-16-5/attempt-001/scratch/fx-native-import`
- `.maturin/q121-16-5/attempt-001/scratch/fx-native-pytest`

Host PID/cwd/FD/maps and shared lock checks precede deletion. Preserve all
old/new wheels, exact source/seals/receipts/logs/JUnit/failure packets, prior
market data/checkpoints/private alphas, active environments and offline cache.
No broad cache/Docker deletion or process termination. If host checks cannot
be obtained, cleanup remains blocked; a sandbox PID list is not substituted.

Pilot, raw/normalized/derived-checkpoint decoding, HTTP, optimizer, CI, push,
release and Q121-16.6 are not authorized. Local synthetic/wheel qualification
is not an installed-core wheel, multi-Python/manylinux or public-PyPI proof.
