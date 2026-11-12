# Q121-16.5 Actual Checkpoint Inventory Cleanup

12 November2026, Asia/Saigon. **OPERATIONAL_PASS; READ_INVENTORY_PASS_NATIVE_HELD.**
[Registration](../upgrades/q121-16-5/CHECKPOINT_INVENTORY_READ_REGISTRATION.md),
[report](../upgrades/q121-16-5/CHECKPOINT_INVENTORY_READ_REPORT.md),
[facts](../upgrades/q121-16-5/checkpoint_inventory_read_result.json).

Seal/11protocol tests/architecture PASS. Real2checkpoint+2bootstrap opens once
each, hashes/CRC/EOF/rows/lineage PASS;6scans/cold inventory roundtrips PASS.
No raw/normalized archive reread or native staging/account. Output/fanout still
UNKNOWN; native HELD despite conditional owner permission, no gate bypass.

Host stable-owner-lock/PID/cwd/FD/maps checks161PIDs/0busy. Reconcile1,231source
pins/153metadata hashes/974historical stats and31current evidence files before/
after deletion. Four original payloads checked by stat at exit, no byte reopen.
Exact disposable root only:
`.maturin/q121-16-5/attempt-001/scratch/checkpoint-inventory-read-01`.
Removed139,264allocated bytes; observedfree+303,104B. Neither is a second
measurement of logical-file lengths. Source/Git, all old/new FAILs/log/JUnit/
receipts, six inventory blobs, original data/alphas/artifacts, environment/cache
and services protected. All owned workers terminal; reviewer closed.

At cleanup scratch0, retained790,528B/2MiB, phase nonraw51,470,336B/96MiB;
diskfree12,171,223,040B/inodes6,202,931, RAMavailable7,159,914,496B. Final compact
metadata is additional. Source upper343.553230/600s and new read upper52.156673/
120s retain prior costs; actual command read/scan32.156673s. Original16MiB
reservation immutable; successful exit exact charge12,367,908B gives cumulative
1,819,312,749B. Old native45/64 unchanged; no16.6/CI/push/release.
