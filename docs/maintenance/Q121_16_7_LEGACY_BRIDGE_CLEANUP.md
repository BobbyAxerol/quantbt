# Q121-16.7 Legacy Bridge Cleanup

15 November2026UTC. Two **PASS_HOST_VERIFIED_CLEANUP** receipts under
`.maturin/q121-16-7/attempt-001/legacy-bridge-source-01` and `-02`.
[Qualification/result](../upgrades/q121-16/LEGACY_BRIDGE_SOURCE_REPORT.md) links
the exact receipts and protected-manifest hashes; original architectureFAIL kept.

Only registered ignored inactive pytest scratch was eligible. Host PID/FD/maps
checks covered169then165PIDs; source/artifact/evidence checks covered5184then
2423files. First cleanup removed35synthetic files/no links; second removed an
empty pytest root. No data, source, Git, receipt, artifact, environment or offline
dependency cache was deleted. No native/account/optimizer/build ran.

Observed free deltas were+548864B and-4096B, not directory sizes claimed as disk
recovery. Final free9382445056B, combined retained18780160B/32MiB and8192Bempty
scratch parents at receipt. Peak observed RSS232722432B/scratch299008B. Commands
23.926909927s plus cleanup2.813907472s; both original and successor costs retained.
Subsequent writes are report/index metadata only, with no new scratch or deletion.
Full legacy-owner/current-study/performance/16.8qualification stays separate.
