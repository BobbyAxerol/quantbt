# Q121-16.5 - Approved Complete Cold Verdict Diagnosis

## Scope

Owner approval on 12 November 2026 (Asia/Saigon) activates the
[diagnosis proposal](COMBINED_COLD_VERDICT_DIAGNOSIS_PROPOSAL.md) after
`82b41d1`. Reconstruct exactly the pinned D04 synthetic golden and export its
full cold verdict. No source/oracle/fixture/expectation change, pytest/suite
rerun, account/engine/native execution, market-payload read/decode, build,
network, optimizer, CI/push/release or phase16.6. Detailed rules remain the
[guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16).

## Admission And Custody

- Verify all 1,283 predecessor source pins, historical stat identities, prior
  11 evidence hashes and the failed D04 node before creating the new lane.
- New create-only lane `g-cold-verdict-01`; reuse the complete authenticated
  predecessor manifest as a reference, not another copied full source table.
  Save the exact inline diagnostic command losslessly and its hash in entry
  metadata, plus registration/predecessor identities and initial resources.
- Existing native-import, execution and retained-read guards apply. Use the
  unchanged `write_d04_packet` and `audit_combined`, no monkeypatch or fake
  actual-native provenance. Full verdict goes into a durable result before
  any assertion about its status; FAIL_CLOSED is a diagnostic finding, not a
  qualification PASS. Retain guard/exception failures and stop, no retry.
- Preserve old FAILs, logs, node journal, JUnit and costs. No assertion or
  tolerance is removed to achieve a positive verdict.

## Budget And Cleanup

Maximum15 seconds from the remaining current90-second grant. Carry source
upper811.976539/900s and current successor45.449166/90s unchanged; no new90s or
30s allowance. Diagnostic command guard<=8s, retain measured preparation/run
and cleanup plus<=2s final metadata allowance, total<=15s. One worker/thread,
RSS<=512 MiB, scratch<=32 MiB, combined retained<=2.25 MiB, phase nonraw<=96 MiB,
disk reserve>=5 GiB+512 MiB, RAM available>=512 MiB/inodes>=10,000.

Admit <=16 KiB allocated incremental evidence: entry<=8 KiB, complete diagnostic
receipt<=4 KiB and cleanup<=4 KiB. No old evidence removal or output-cap change.
Only exact ignored inactive synthetic scratch
`.maturin/q121-16-5/attempt-001/scratch/g-cold-verdict-01` is disposable after
host PID/cwd/FD/maps and source/evidence checks. Keep every source/data/private
alpha/artifact/environment and all receipts. Exit is an explained failure,
not a repair or renewed qualification; any fix needs separate approval.
