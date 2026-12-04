# Q121-02 Cleanup

Status: **PASS**. [Machine receipt](evidence/cleanup.json).

## Admission And Inventory

Before tests, registered32MiB retained,384MiB own scratch,512MiB incremental
peak plus5GiB disk reserve; one numeric/test worker,1GiB working RSS and
600s/suite. The lane reused the primary environment and offline Rust dependencies.
No environment, wheel, sdist or collector was created. Test fixture scratch,
Numba cache and the standalone Rust-domain target were the only disposable paths.
Intermediate unit caches remained only while final debug/release tests reused them.

After terminal test/probe sessions, both delegated workers were closed. Host
inspection verified PID1=`systemd` and162processes; `lsof -t +D` returned1 with
no open scratch PID or warning. No service, notebook or other job was stopped.
Sandbox-only process visibility was not used as host proof.

## Removed

Only these registered, ignored, inactive directories were removed:

- `.maturin/q121-02/attempt-001/scratch/pytest`
- `.maturin/q121-02/attempt-001/scratch/cargo-domain`
- `.maturin/q121-02/attempt-001/scratch/numba`

Their logical file sizes were7,199,704/70,829,881/4,427,514bytes. These figures
are **not** added and presented as physical disk recovery.

## Readback

- 560 protected file hashes verified before and after removal, including 494 source
  pins, guide/companion/package inputs, current public evidence and all passing/
  failed local receipts. No alpha, market source, source tree, Git object, primary
  environment, exact prior artifact or offline dependency cache was removed.
- Observed available bytes:16,242,245,632 ->16,317,521,920.
- Immediate observed recovery:75,276,288bytes, approximately71.79MiB. Filesystem
  activity from unrelated processes means this is an observation, not a guarantee.
- Available inodes after cleanup:6,227,750. Disk reserve remains above5GiB.
- Retained local lane before writing the cleanup receipt:886,115bytes, below32MiB.

The removed caches must be recreated for a rerun. Stored receipts remain historical
evidence; cleanup never turns a failed attempt into PASS or proves a new wheel
installed. No global cache, all-`.maturin`, Docker or system prune was performed.
