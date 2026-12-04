# Q121-16.7 Legacy Target Owner Cleanup

15 November2026UTC. **PASS_HOST_VERIFIED_CLEANUP** after the
[source/Rust gates](../upgrades/q121-16/LEGACY_TARGET_OWNER_REPORT.md).
Exact receipt is bound by the [result index](../upgrades/q121-16/legacy_target_owner_result.json).

Registered inventory was only `legacy-target-owner-01/scratch/{cargo,ffi-tests,
import,pytest}`. Host164PIDs/FD/maps and2,054protected files checked. Removed
91Cargo files,29synthetic pytest files and one internal test symlink without
following it; nonexistent roots were not treated as reclaimed bytes. All
source/preimages/logs/test results/real accounts/data/artifacts/environments and
offline dependencies remain. No broad cache/environment deletion.

Observed free bytes9,284,796,416->9,370,890,240 (+86,093,824), free inodes
6,124,953->6,125,126. Scratch86,102,016->4,096B; retained including preimages
1,183,744B at receipt, with later report/index metadata counted separately.
Cleanup1.235908916seconds. All1,983sealed pins and receipts were rechecked after
cleanup. No Python account/optimizer/wheel execution;0newFAILs in this lane,
all historical failures remain unchanged. No current native-Python/whole-phase
or release qualification follows from cleaning compiler scratch.
