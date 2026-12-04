# Q121-16.4 Committed Recovery Cleanup

11 November 2026, UTC. **PASS_REGISTERED_INACTIVE_SCRATCH_CLEANUP** only.
[Execution report](../upgrades/q121-16-4/U04_U07_COMMITTED_RECOVERY_REPORT.md),
[admission](../upgrades/q121-16-4/U04_U07_COMMITTED_RECOVERY_ADMISSION.md),
[machine result](../upgrades/q121-16-4/u04_u07_committed_recovery_result.json).
U04cold recovery/U05/U06PASS; U07retains native input failure/partial packet.
Operational cleanup cannot promote U07or close Q121-16.4.

## Reviewed Inventory And Host Proof

Only disposable root removed:
`.maturin/q121-16-4/attempt-001/scratch/u04-u07-native-03`.
It contained pytest temporary fixtures and exact-wheel staging. All workers
had exited; the native partial packet had been saved outside scratch, with no
unreconciled emergency output. Host `/proc/1/comm=systemd` visibility checks
160PIDs/cwd/fd/maps,0busy owners;1258current source pins,3206historical files
and63current evidence files reconcile before/after,0protected mismatches.
Reviewed internal pytest symlinks and one FIFO were removed without following
them. One read-only reviewer was closed before execution.

Source/Git, all four original/current account packets (including the U07
partial), exact wheel and historical artifacts, FAIL/PASS receipts, logs/JUnit,
manifest blobs, provider data, private alphas and environments remain. No
service or notebook kernel was stopped; no broad cache/data deletion.

## Measurements And Charges

| Measurement | Actual |
|---|---|
|Scratch allocation removed|6811648bytes|
|Free disk before / after|13044502528 /13052178432bytes|
|Observed free-byte delta|+7675904bytes; not equated with scratch allocation|
|Combined native-02/native-03retained|1368064bytes, below3MiB|
|Whole phase retained|118534144bytes, below128MiB|
|Prior charges retained|58.929099seconds|
|Current parent guard commands|59.015448seconds|
|Current entry / cleanup / external cold charge|2.728458 /6.758988 /30seconds|
|Cumulative charged / ceiling|157.431993 /1200seconds|

The raw cleanup command field117.944547seconds includes both prior charges
and current supervisor command durations. It is not117.944547new seconds and
does not use shorter child-only durations. These are recorded work charges,
not total conversation/review time or a latency benchmark.

Exactly3new financial intents:59to62, no retry and no U04rerun. U05/U06full
outputs and U07partial were saved before reduction/error propagation. The
new U04cold receipt references its original packet and retains the old FAIL.
No native build, network, optimizer, environment change, CI/push/release or16.5.

Raw receipt:
`.maturin/q121-16-4/attempt-001/u04-u07-native-03/cleanup.json`.
Scratch/staging are absent; subsequent native work requires fresh verified
restoration/identity and a separately approved U07input successor. Existing
account outcomes must be reused, not recreated to repair evidence.
