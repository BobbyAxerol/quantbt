# Canonical Actual-Work Native Producer Qualification

17 November 2026 UTC. **SCOPED_NATIVE_PRODUCER_AND_HOST_CLEANUP_PASS**.
[Admission](CANONICAL_NATIVE_PRODUCER_ADMISSION.md),
[machine index](canonical_native_producer_result.json), SHA-256
`4dde6a8bcb2338a1d320e41ff12ba80e33c9604b39291b8dbb889426d3d764e0`.
Canonical source is `9fe2ac0`; core 1.2.1 / native 0.4.4, API 0.4 / core ABI 0.5.
This is a local producer qualification, not full 16.7/16.8 or release readiness.

## Executed And Reused Evidence

| Gate | Result and exact scope |
|---|---|
| Producer harness | 9 new pure tests PASS |
| Rust batch | 19 newly executed library tests PASS, including all ten new work-capture witnesses |
| Rust FFI | 74 newly executed tests PASS from one Cargo-JSON-authenticated retained test binary |
| Other Rust crates | 611 historical named witnesses reused only after crate/dependency source identity and receipt/log verification |
| Release build | Exactly one default, offline, locked release wheel; no extra features or release-profile override |
| Current surface | 7 new checker tests PASS; RECORD, origin, versions, 22 capabilities and target-work classes/signatures PASS |
| Host cleanup | PASS; inactive Cargo/staging scratch removed, exact wheel/test binary and every receipt retained |

The 611 reused witnesses are **not newly executed tests or proof of the current
release binary**. Rust numerical unit fixtures run internally; their account
starts were not instrumented and are not inferred from the test count.
There were **zero Python financial/account/JIT/optimizer/fit/network calls**.
The conformance-only worker-pool tests retain their declared internal exception;
this is not a multiworker timing study.

Wheel SHA-256:
`796637c2b25773981833f2a0fdb51d05e03e83397c5eea525b94dc0ab128c393`.
Extension SHA-256:
`b2e51d79c7f8188837f15a6d07190a1e2b6dc40a92b770529faf9f8e765ae852`.
The exact artifact stays private/local. It was not installed into the main
environment; the temporary stage was removed after qualification. Future
runtime use requires a fresh stage and source/artifact/origin checks.

## Preserved Failure And Narrow Recovery

The first surface checker rejected the current wheel because the historical
Packet helper required exactly 19 financial capabilities. Current Rust and
Python transport declare 22. The original FAIL, source and command receipt
remain unchanged. A new checker reads the current versioned Python capability
authority, rejects missing/extra/duplicate capabilities and wrong versions,
and retains class/descriptor/signature checks. Only metadata inspection was
repeated; no rebuild, reinstall or financial/account retry occurred.

## Resources And Custody

Command debit before cleanup: 306.539581 seconds, including the failed surface
attempt and successor checks. Release build: 210.120991 seconds, sampled peak
owned RSS 1,085,706,240 B and scratch peak 390,049,792 B. These are producer
measurements, **not a speedup or matched public-workload benchmark**.

Host cleanup checked 149 PIDs and 32,782 protected files. Original 7,977 pins
resolve as 7,969 unchanged live files plus eight exact archived source preimages;
historical seals and receipts were not rewritten. Removed 888 inactive files,
zero symlinks; scratch zero. Observed free-space increase 387,076,096 B; final
free 8,470,446,080 B / 5,919,819 inodes. Retained 12,873,728 B / 96 MiB at the
receipt. Cleanup took 10.737437 seconds, local VmHWM 39,006,208 B. Filesystem
free delta is reported separately from file allocation, not guaranteed savings.

## Still Required

Actual Python target-WFO FFI parity/ownership/reset/cancel controls, actual
Numba baseline/off/on JIT and public-route controls, complete counter joins,
matched Mode1 regression measurements, remaining native owners and plateau
soak remain open. The old Mode1 p50 finding is not cleared by this build.
Q121-16.6 stays CLOSED_SCOPED; **16.7 and 16.8 stay OPEN**. No completed alpha
study or Carry account was rerun. No CI, push, merge, tag, publication, release,
activation or scope reduction.
