# FX Public Successor Report

12 November 2026, Asia/Saigon. **FAIL_RETAINED_OPAQUE_OWNER_CAPTURE.**
[Registration](FX_PUBLIC_SUCCESSOR_REGISTRATION.md),
[facts](fx_public_successor_result.json),
[host cleanup](../../maintenance/Q121_16_5_FX_PUBLIC_SUCCESSOR_CLEANUP.md) and
[next narrow proposal](FX_OWNER_CAPTURE_SUCCESSOR_PROPOSAL.md).
Q121-16.5 is OPEN; no observed-market, full-public or release PASS.

## Planned And Actual

| Gate | Result |
|---|---|
| Scope/source | 1,375 inputs sealed; all1,164 original pins unchanged; production/Rust file sets and contents unchanged |
| Harness | 43 pure cases PASS, zero failures/skips |
| Collect-only | Exactly43cases:24public+19package; native imports0/account calls0 |
| Exact-wheel staging | PASS, fresh isolated target and complete RECORD/source checks |
| Loaded identity | PASS, same extension/wheel hashes, core1.2.1/native0.4.4, API0.4/ABI0.5, FXschema1/capability |
| Public execution | 23 cases PASS, then1owner capture failure; package19cases NOT_RUN |
| Broad regression/architecture execution | NOT_RUN after the new failure |
| Cold custody/host cleanup | PASS operationally, not public qualification PASS |

Only the package test's fixture import changed; registration checks its exact
byte replacement against `d6ef516`. Expected amounts, clocks, fees, risk, cases
and financial inputs are unchanged. Approved changes to qualification helpers
are individually listed in the new seal; prior helper contents are available
by hash from that commit. Original FAIL/log/JUnit/facts/seal are authenticated,
not rebaselined from arbitrary current bytes. No Cargo, Rust tests or build.

## Financial Assertions That Actually Passed

These are tiny synthetic conformance controls, not an alpha or market study.

| Passed control | Actual result asserted against the registered oracle |
|---|---|
| score/bare, compact/envelope, audit/mapping | Opening100000quote counts -> principal90000 -> fee89996; base1; NAV999.96; identical economics across all3retentions |
| Constructor, explicit history, fresh restoration | Raw balances stay89996/base1; NAV invalid while FX revoked, valid1000.96 after fresh FX101; earlier valid snapshots preserved |
| Zero buckets vs debt | Cash-only account remains valid; held asset or offsetting nonzero debt requires FX, otherwise NAV null/invalid, not0 |
| Direct-share tombstone | Underlying refresh cannot revive explicitly revoked share FX; money/quantity remains unchanged, NAV unavailable |
| Invalid ingress/provenance | Bool/float/mutable/reason/currency/unused fields and source/sequence/revision conflicts reject at their declared boundary; committed-prefix controls retain the same principal/base/fee facts |
| Readonly buffers | Exact IDs above2^53 within signed-int64 ingress; uint64/int64 getter schema, readonly independent arrays and repeated reads verified in passed cases |

Six successful financial results and17expected raised responses have durable
input/output or partial-output packets. Those17responses are intentional
negative controls, not17test failures. They account for23passing cases.
The24thattempt is the financial-owner constructor/capture case below.

## New Failure, Preserved Without Retry

`test_n07_n14_financial_owner_rejects_legacy_rewind_and_owns_output` constructs
`NativeFeedbackSessionCore.from_financial_request` through the approved exact
wheel. Construction returns a handle; `capture.encode` then enumerates all
PyO3 getters, including one belonging to legacy FullSession. That getter
correctly rejects financial callbacks:

```text
RuntimeError: legacy FullSession operation is unavailable for financial callbacks
```

The error occurs in capture.py before the test receives its owner handle.
The owner assertions/advances/terminal output are therefore NOT_EXECUTED.
Attempt24has an immutable intent but no returned-result JSON; do not invent a
terminal financial state or mark that attempt PASS. The traceback/JUnit/source
identity establish output-capture failure, not a new accounting defect.

Current results:23PASS/1FAIL,19package cases not run,24attempts consumed from64.
No automatic repair/retry, account replay, broad regression or later gate
followed the failure. Six real-source cases and full-output bounds remainHELD.
Positive public financial checkpoint/reset/fork and internal package-map
observability remain outside the claimed coverage.

## Artifact, Budget And Cleanup

Unchanged wheel SHA256:
`e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa`.
Loaded extension:
`b0f31794c6429a271e228acc85beb2cdd852cd4f7b0d212cef07d10192e46c65`.
Earlier580+82Rust results, including16FXfunctions, are reused, not rerun or
counted as new tests. This remains source core plus local native artifact,
not an installed-core-wheel, multi-Python/manylinux or public-PyPI certificate.

Carry392.721217s from the original generation. Cumulative command/cleanup
ledger406.766287s; cold metadata0.567409s plus30sconservative external metadata
charge gives437.333695s before final measured docs checks, below1800s. Failed
attempts remain charged. No speedup benchmark or economic superiority claim.

Observed new process-tree RSS maximum249155584B; scratch maximum6344704B,
both below2GiB/512MiB. Host cleanup145PIDs/1485protected files/0busy/mismatch
PASS, only two registered scratch roots removed, observedfree+6610944B.
At cleanup scratch0, free12340002816B and phase nonraw37883904B<96MiB.
New/old evidence, exact wheel, source/Git, payloads/checkpoints/private alphas,
active environments and offline cache remain. Historical payloads were checked
by file stat identity, not opened or decoded. Read-only reviewer closed.

No market pilot, retained-source/normalized/derived-checkpoint decode, HTTP,
optimizer, CI, push, release or Q121-16.6. Next work needs the narrow approval
linked above; reuse23certified cases if their source/input/artifact identity
still matches, not a broad rerun or tolerance change.
