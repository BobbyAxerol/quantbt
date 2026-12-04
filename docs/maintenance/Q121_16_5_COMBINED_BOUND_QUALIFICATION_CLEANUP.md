# Q121-16.5 - Durable Pure Successor Cleanup

See [registration](../upgrades/q121-16-5/COMBINED_BOUND_QUALIFICATION_REGISTRATION.md),
[report](../upgrades/q121-16-5/COMBINED_BOUND_QUALIFICATION_REPORT.md) and
[facts](../upgrades/q121-16-5/combined_bound_qualification_result.json).

After the new assertion FAIL, qualification stopped; architecture and final
certificate publication NOT_RUN. No repair, rerun or native/account execution.
The read-only reviewer closed before seal. Before sealing, its missing-parent
fsync finding was addressed in the new journal/JUnit helper.

Host-verified cleanup receipt checks 158 PIDs, 1,283 source pins and ten current
evidence files, zero busy owners. Only registered, ignored synthetic scratch
`g-bounds-qualification-01` was removed. Removed 1,036,288 allocated st_blocks
bytes (legacy receipt key `removed_logical_bytes`); observed free delta
+1,712,128 bytes. These are not additive duplicate savings.

All old full manifests, compact deltas, diagnostic tables, original PASS/FAILs,
source/data/private alphas, exact wheels and environments remain. The two
authenticated input hardlinks keep old bytes/mtime; phase-wide accounting
deduplicates inodes, combined separate-lane scans conservatively count them.
Journal, log, lossless JUnit and terminal case results remain. Newly generated
raw JUnit was removed only after persisted gzip roundtrip/hash checks; no old
evidence was compressed, replaced or deleted.

Receipt measures combined retained 2,301,952 bytes and phase nonraw 64,700,416
bytes before writing itself; each rises one 4 KiB block afterward, to 2,306,048
and 64,704,512 bytes, below 2.25/96 MiB. Scratch zero. Last receipt disk free
11,982,868,480 bytes, 6,201,582 inodes; later host changes are not reclaimed-space
claims. Source upper with final allowance 811.976539/900 seconds retains all
old costs; native debit unchanged. Operational cleanup PASS is not pure,
whole-packet, accounting, observed calibration or whole-phase PASS.
