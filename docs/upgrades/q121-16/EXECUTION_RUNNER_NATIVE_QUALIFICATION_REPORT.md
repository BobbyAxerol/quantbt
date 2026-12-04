# Reusable Runner: Native Qualification

18 November 2026 UTC. **PASS_RUNNER_UNITS_AND_EXACT_NATIVE_METADATA_NOT_PUBLIC_SOAK**,
within [Q121-16.7](../../../upgrade/implement.md#q121-16-7), not whole-phase or
release acceptance. [Admission](EXECUTION_RUNNER_NATIVE_QUALIFICATION_ADMISSION.md),
[machine index](execution_runner_native_qualification_result.json),
[cleanup](../../maintenance/Q121_16_7_EXECUTION_RUNNER_NATIVE_CLEANUP.md).

## Planned And Actual Evidence

| Obligation | Actual result |
|---|---|
| Current source qualification | 876 pure tests, format and architecture PASS; no skipped nodes. The 812 existing protocol cases and 64 lane checks are not 876 new features. Earlier source runs remain separately retained. |
| Current FFI binary | Offline compile, exact executable retained by SHA-256, then 118/118 tests PASS; zero failed, ignored or filtered. All 107 preceding names and all 11 runner names are present. |
| Execution-library dependency proof | 66 earlier tests reused only after equality of the relevant Rust manifests/lockfile/library pins; the separately retested FFI crate is excluded from that comparison. These are not 66 new test executions. |
| Default and capture paths | Full dictionary/profile bit parity, typed arrays, repeated execution/reset, immutable fingerprint, stale capsule rejection, closed/unavailable owner, counter overflow and adapter failure/panic witnesses PASS. |
| New synthetic faults | Two test-only faults occur after a real tiny executor succeeds, before adaptation. Exact error text/type or boxed panic identity, real work prefix and owner/boundary behavior PASS. |
| Release artifact | One default offline native 0.4.4 wheel; RECORD, source/output seal, exact package/ELF origin, core 1.2.1/API 0.4/ABI 0.5/22 financial capabilities PASS. |
| New runner surface | Marker 1, existing `execute`/`execute_typed` keyword-only `work_capture=None`, and fingerprint descriptor present on that wheel. Metadata inspection constructs zero financial accounts. |

Wheel SHA-256:
`12f857650c8f7ed8ec3e65e5c559fd140425992019c3300cfd15decb22b2b4f9`.
ELF SHA-256:
`2d2fe5ef8ca13b0f4edd86c1d0c429836c8b355de37d74329c34d834b7d461a3`.
The earlier `6af46c82` wheel remains historical evidence; it does not certify
this addition. Default executor body remains unchanged. The fault state/hook
is `cfg(test)` only and is absent from the default release compilation.

The tiny runner control starts at 1,000, buys one at 100 and reduces one at
100, fee 1/128: turnover 200, total fee 1.5625, final equity 998.4375 and flat
inventory. Captured success records one start/opening, five scoring steps,
two commands and two fills. The synthetic return faults preserve this actual
completed prefix; they do not represent genuine partial-market failures.

## Failure And Scope Semantics

An injected native-return error restores the runner and charges one boundary;
an injected panic retains its original payload and leaves that owner unavailable,
without implicit retry. A distinct owner may execute independently. This is
composition evidence, not proof of every genuine executor error, partial native
progress or panic-hook behavior. No production fault switch was added.

Rust units do exercise internal synthetic accounts; their account count is not
inferred from 118 test names. External Python financial calls, optimizer/study
reruns, network, CI and release in this lane are zero. Read-only review found no
actionable Rust issue; its missing capacity-adapter finding was fixed and tested
before runtime. Existing PyO3 compatibility warnings remain disclosed; this lane
does not resolve their separate final-freeze policy.

## Resource Accounting

The initial compile launch was rejected before any compiler process/entry:
the 272 MiB forecast did not fit plus 5 GiB reserve. Keep that failed preflight
and its three-second conservative debit; no compiler/account was retried.
The previous peak was 222,023,680 bytes, **211.74 MiB**, correcting the earlier
MiB transcription. Prospective measured forecasts were then registered per
stage, with all actual RSS/scratch/retention/reserve hard gates unchanged.

Compile took 318.0471 seconds, sampled scratch 224,489,472 bytes and tree RSS
863,195,136 bytes. The single release producer took 270.7607 seconds, sampled
scratch 145,522,688 bytes and tree RSS 1,098,932,224 bytes. These are work costs,
not a speedup benchmark. Native commands total 596.7030/1,800 seconds. Source
commands, two scratch cleanups, read-only dedup audit, format, preflight debit
and the 180-second planning/final-custody allowance book 437.8491/600 seconds;
that allowance is not measured planning time. The original 08:15 UTC stop stays.
One Cargo job/numeric thread does not mean exactly one compiler OS thread.

The historical owner-approved 429-group/2,611-path dedup was **not repeated**.
Current read-only verification checked every shared read-only inode/path and
630,325,887 canonical content bytes against the original plan/hash, plus six
receipt hashes. Its old 3,021,918,208-byte observed recovery is not booked again.

Separately, qualified generated-bytecode cleanup removed exactly 4,837 files,
observed free delta +115,273,728 bytes. It preserved 4,837 sources, 131 RECORDs,
ten numeric caches, both environments and 72,601 protected files. RECORD-listed,
unsafe-header and missing-source files were not selected. Compiler/final scratch
cleanup then recovered +206,688,256/+151,568,384 observed bytes; these are not
net gains over the build's own allocations. See the cleanup receipt for custody.

## Remaining Required Work

Public static/Python/numeric/process execution-owner lifetimes and cancellation,
financial static/callback/package owners, checkpoint cuts, StudySink/APF/report
retention, financial metric-calendar authority and full mixed-WFO lineage remain
required. This unit/metadata certificate does not substitute for their actual
public controls. Keep strict Mode 1 missing-baseline authority/INCONCLUSIVE and
existing regressions unchanged. Final core wheel/sdist/installed consumers,
310-record/96-work-package reconciliation and Q121-16.8 handoff remain open.
No phase promotion, methodology change, scope reduction or publication.
