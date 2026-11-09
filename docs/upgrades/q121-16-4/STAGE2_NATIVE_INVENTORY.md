# Stage 2 Native Resource Inventory

Scope: [owner-approved gated pilot](STAGE2_NATIVE_ADMISSION.md), machine
[limits](stage2_native_admission.json). No new environment or dependency.

- Retained lane: `.maturin/q121-16-4/attempt-001/stage2-native`.
- Reproducible pytest scratch: `.maturin/q121-16-4/attempt-001/scratch/stage2-native-pytest`.
- Exact restored wheel staging: `.maturin/q121-16-4/attempt-001/scratch/observation-v2-import`.
- Both roots must be ignored, nonsymlinked and inactive before cleanup. Do not
  reuse or delete another phase's staging, caches, services or environments.
- Entry observation: 13,908,480,000 free bytes; 6,210,763 free inodes. Admission
  must recheck live capacity, disk reserve 5 GiB +512 MiB and RAM >=512 MiB.
- RSS <=2 GiB, one worker/thread; total scratch <=64 MiB. Forecast retained
  increment <=48 MiB and entire phase <=128 MiB. Retain requested outputs even
  if a measured size estimate fails: stop rather than truncate.
- Freeze full source/test roster and protected predecessor manifests before
  commands. Keep at most eight create-only native intents and complete packets,
  public metadata, callback records, original reports, cold oracle/readback,
  JUnit, logs, grant/cost and cleanup receipts. All failures remain preserved.
- Per-run 120 seconds; aggregate 1,200 seconds includes tests, preparation,
  restoration, failed commands, financial execution, writer/audit and cleanup.
- No builds, HTTP, optimizer, automatic financial retries, CI/release or 16.5.

Before terminal deletion check host PID command lines, cwd, FDs and mappings;
snapshot protected source/data/artifact/receipt hashes. Only the two exact
registered ignored scratch roots may be removed. Recheck all protected hashes,
free bytes/inodes, retained size and aggregate cost. Restored staging is not an
artifact replacement and must be restored/verified again before future use.
