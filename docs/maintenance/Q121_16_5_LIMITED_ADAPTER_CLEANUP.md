# Q121-16.5 Limited Adapter Cleanup

Only the two registered ignored roots are disposable:
`.maturin/q121-16-5/attempt-001/scratch/limited-adapter-01` and
`.maturin/q121-16-5/attempt-001/scratch/limited-adapter-02`.

The host cleanup receipt in
`.maturin/q121-16-5/attempt-001/limited-adapter-02/cleanup.json` is authoritative
for PID/FD/maps review, internal fixture symlinks, protected hashes, exact paths
removed and observed free-byte delta. It must PASS before this operational exit
is called complete; cleanup never changes the source-preparation timeout to PASS.

Preserve both entries, all passing/failing tests/logs/JUnit, original failed
source copies, K01/K02 request seals/blobs, the interrupted preparation intent,
source/normalized/raw files, exact native artifact and all environments/services.
No broad cache/source/data cleanup, native restore or account was authorized.

Both delegates were closed before cleanup:
`01a1cc0a-41e3-7a81-a60a-3a010240f3f1` (packet/cold implementation) and
`01a1cc0e-051f-7460-8f22-b05b251c891a` (independent static review).
Their work did not execute finance/native or tests outside the parent controller.

See [report and remaining holds](../upgrades/q121-16-5/LIMITED_ADAPTER_REPORT.md)
and [machine exit facts](../upgrades/q121-16-5/limited_adapter_result.json).
