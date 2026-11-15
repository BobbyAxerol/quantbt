# Q121-16.7 Capacity Inventory Cleanup

15 November2026UTC. **PASS_HOST_VERIFIED_SYNTHETIC_CLEANUP**, not historical
data reclamation. [Admission](../upgrades/q121-16/CARRY_FULL_QUEUE_PREPARATION_ADMISSION.md),
[report](../upgrades/q121-16/CARRY_CAPACITY_REPORT.md),
[receipt index](../upgrades/q121-16/carry_capacity_result.json).

Lanes01--04 retain three original pure failures, source preimages, two tiny stat
diagnostics, the159+2current node proof, architecture and one actual read-only
inventory. No account/native/optimizer/build/network or historical mutation.
The exact source/artifact/evidence hashes were checked before/after each cleanup.

Host PID counts167/167/168/170; protected-file counts7,042/7,435/7,936/7,976.
Only registered pytest scratch was removed:0/111/154/4regular files and0/6/8/0
internal links, plus one exact broken fixture link in each of lanes02and03.
Those two links were inventoried and unlinked after separate host checks
(168/169PIDs); targets were never followed or deleted through the links. Unused
cargo/ffi/import roots were required absent, not treated as cleanup permission.

Observed free-byte deltas-8,192/+1,003,520/+1,617,920/+53,248. Final free
9,180,389,376bytes,6,117,511inodes; all original historical evidence retained.
Four empty scratch parents total16,384bytes. Combined retained at final receipt
15,540,224bytes/32MiB; three-phase non-scratch952,594,432bytes/prospective1.25GiB.
The earlier256MiB aggregate exception remains, not retrospectively PASS.

The final cleanup took18.908430612seconds, after cumulative registered debit
335.276082252seconds which already includes earlier cleanup and a conservative
30second diagnostic allowance. Do not double count the earlier cleanup.
The runbook itself is pinned and unchanged. Source, all receipts/logs/JUnit,
science, exact artifacts, current environment and offline dependencies remain.
Potential duplicate saving3,199,324,160bytes is **not** reclaimed free space.
