# Financial Execution Binding: Source Admission

22 November 2026 UTC; baseline `01e491f`, within Q121-16.7 EXM-04/05 and the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md). Follow
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[Reporting V1](../../metrics/REPORTING_CONTRACT_V1.md), the existing
[page/count result](FINANCIAL_OUTCOME_SOURCE_REPORT.md) and
[cleanup](../../BUILD_TEST_CLEANUP.md).

## Exact Scope

Bind the actual audited V2 request at the existing public execution boundary,
before the one static/native-feedback account invocation. Reuse the existing
typed immutable financial-request identity, including initial state, units,
operations, revisions, horizon and audit plan. Keep transport handshake identity
separate: a capability fingerprint alone is not request-content identity.

After execution, recheck that same request and bind the detached native audit
header to its actual committed owner/generation/scope. Preserve financial and
capture status separately. A callback's initial request identity does not hash
arbitrary Python behavior or pretend that generated commands were predeclared;
their actual committed facts remain the later outcome source's authority.
This is trusted-Python provenance, not a sandbox or venue-authentication claim.

Direct adaptation of a free request/result pair does not establish this witness.
The existing static replay and static/feedback order adapters create the witness
only around their original execution call. Default V1/score skips fingerprint
and getter work. Reserved binding metadata cannot be injected through the
adapter's extra metadata. Failed post-execution validation retains the same
native owner on the original exception; never retry or reconstruct an account.

Add immutable typed before/after witnesses, exact validation and copy/pickle
proof. Do not attach an automatic closed-trade/action ledger, change report keys,
PnL, costs, native accounting, Rust, methodology, Ridge or samplers in this
source increment. Official producer/report, funding/correction/action authority,
current actual public/installed qualification and remaining16.7/16.8stay OPEN.

## Tests And Work

Pure typed-request/owner-header fixtures only: before-versus-after mutation,
wrong request/result, header owner/generation/horizon/status, version/transport,
default no-hash/no-getter, reserved metadata, static/feedback adapter propagation,
single mocked invocation and native-owner error custody, immutable transport.
Mocked delegates are not financial runs or actual native boundary proof.
No original optimizer/study/control is rerun.

Genuine three-file preimages precede edits. Separate test writer closes before
seal; source/pure/negative/format/architecture and saved-header cold gates before
publication/custody. Record every FAIL and source dependency invalidation.

## Resources

Lane `.maturin/q121-16-7/attempt-001/financial-outcome-binding-source-01`, parent
the completed page/count final delta/terminal plus its post-custody read-only
validation receipt. Source600command seconds, <=180 per command, one worker /
numeric thread, RSS512MiB, scratch64MiB, retained96+16MiB, RAMavailable512MiB,
disk5GiB plus complete remaining forecast, inodes10000. Hard stop22November
12:00UTC. Zero native import/account/session/JIT/build/optimizer/network/CI/
release. Two inherited hash passes and host PID/FD/maps checks before exact
ignored inactive scratch cleanup. Preserve all evidence/private source/data,
artifacts, active environments/offline dependencies and the owner's plan hunk.
