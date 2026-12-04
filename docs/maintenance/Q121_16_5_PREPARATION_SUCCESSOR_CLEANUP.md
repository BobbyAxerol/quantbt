# Q121-16.5 Preparation Successor Cleanup

[Report](../upgrades/q121-16-5/PREPARATION_SUCCESSOR_REPORT.md) and
[machine result](../upgrades/q121-16-5/preparation_successor_result.json)
bind the synthetic-only qualification and registered-but-unrun source read.

Host-authority cleanup used the stable runtime-owner lock and checked 169
host PIDs, file descriptors/maps and 5,081 protected file hashes: no busy owner
or mismatch. Only these ignored, inactive roots were removed:

- `.maturin/q121-16-5/attempt-001/scratch/preparation-successor-03`
- `.maturin/q121-16-5/attempt-001/scratch/preparation-successor-04`
- `.maturin/q121-16-5/attempt-001/scratch/preparation-successor-05`

Internal pytest fixture symlinks were reviewed and not followed outside their
registered roots. Scratch is zero. Observed disk free change is +11,968,512 B,
not the sum of directory apparent sizes. Free disk after cleanup:
12,525,019,136 B. Combined limited cold lanes: 7,204,864 B under 16 MiB;
phase nonraw: 19,464,192 B under 96 MiB. Raw allocation 192,135,168 B remains.
The subsequent compact terminal/result manifests add metadata after this capture.

Preserve original and recovered source preimages, all entries/FAILs, JUnit/logs,
profile samples and `.pstats`, source/bootstrap manifests, raw/normalized data,
exact wheels/build receipts, active environments and services. No broad cache,
image or data cleanup occurred. No new real gzip decoding, native execution,
account, build, download or finance was performed. Controller custody hashing
reads compressed payload bytes and is disclosed separately from decoding.

The first guard test failure and stale synthetic attribution failure remain
FAIL_RETAINED. Operational cleanup neither certifies the historical real-source
timeout nor closes Q121-16.5. Future real preparation recreates only its registered
scratch after separate hash-bound activation; no automatic retry or native grant.
