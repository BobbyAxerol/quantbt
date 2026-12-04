# P0 Typed Chronological Request Admission

19 November 2026 UTC; baseline `2a55d9d`. Owner-approved P0--P3 continuation
within [16.7](../../../upgrade/implement.md#q121-16-7-execution-p0-p3), following
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan).

## Implementation

Add an immutable typed chronological command tape with explicit optional i64
UTC-nanosecond expiry, never V5 bar-index coercion or sentinel ambiguity. Keep
legacy V5/V1 contracts and fingerprints unchanged. Use the same FullSession,
command lifecycle, accounting, online metric reducer and static output collector.
Reject unsupported or malformed requests before account mutation. Bind a
versioned request to the V2 template, commands, retention and execution policy.
Retain chronological facts with explicit bounded retention and completeness,
not a legacy audit falsely described as the full chronological trace.

## Qualification

Pure typed shape/units/identity guards precede tiny synthetic Rust financial
controls. Cover exact open versus close expiry, Some(-1) versus None, negative
and large clocks, replacement, future suffix, first observation, fees/funding,
opening risk, parent path, score/compact/audit accounting and independent
fresh/reset owners. Execute affected domain/engine/execution library rosters
from exact offline compiler binaries, with format/architecture gates. These
tests execute synthetic financial transitions; no Python public accounts,
optimizer/study reruns, FFI/wheel producer, network, CI or release. Current
native artifact/FFI/Python cache/IR/WFO qualification remains required later.

## Resources And Custody

Two-hour lane from initialization; at most 1,800 cumulative guarded command
seconds, 900 per compile command. One worker/numeric thread; source RSS512MiB,
compiler/tests2GiB, RAM available512MiB. Registered scratch3GiB; retained96MiB
plus8MiB publication. Require disk reserve5GiB plus whole remaining3,176MiB
forecast and10,000 inodes before launch. No automatic account retry: retain
every FAIL, source preimage, complete command log, binary/roster and cost.

Exact lane: `.maturin/q121-16-7/attempt-001/event-chronology-typed-01/`.
Parent custody is the immutable preparation lane's final protected delta.
Cleanup inventory is only this lane's inactive `scratch`; host PID/FD/maps
checks and two protected-hash passes before exit. Preserve all source, data,
environments, artifacts and historical receipts. This admission is not a claim
that full P0--P3, 16.7 or 16.8 has passed.
