# Q121-16.3 Observation Round Cleanup

Status, 2026-11-08 UTC: **OPERATIONAL_PASS / PARENT_PHASE_OPEN**.
This is not a performance, economics, installed-core, remote or release proof.

## Reviewed Inventory

The [registered inventory](../upgrades/q121-16-3/test_execution_plan.json)
permits only exact inactive children of
`.maturin/q121-16-3/attempt-001/scratch`:
`cargo`, `native-import`, `native-import-v2`, `pytest`, `numba`, `hypothesis`,
`matplotlib`, `download-staging`. Native extraction/caches are reproducible;
the wheel, raw/normalized market pack, all receipts/logs and source pins are not.

All serial build/test/pilot/profile processes and helper agents were terminal
before cleanup. Host PID/cwd/fd/maps checks, not sandbox-only process listings,
verified inactivity. No notebook, primary environment, shared offline dependency
cache, private alpha or unrelated service was stopped or removed.

## Actual Receipts

All paths below are under `.maturin/q121-16-3/attempt-001`.

| Receipt | Protected files | Host PIDs | Busy/mismatch | Free bytes recovered |
|---|---:|---:|---|---:|
| `cleanup-observation-round-01.json` | 4,904 | 158 | None | 171,761,664 |
| `cleanup-observation-round-02.json` | 4,914 | 159 | None | 5,120,000 |

Round 1 removed the exact inactive Cargo target, both native import directories,
pytest scratch and Numba cache. Round 2 removed only restored native-import-v2 and
new pytest scratch. Other registered roots were absent; no broad removal ran.
The two actual filesystem deltas total 176,881,664 bytes (168.6875 MiB), distinct
from apparent directory sizes. Final measured available bytes: 14,661,214,208;
free inodes: 6,215,763. The retained lane was about 15 MiB, under 64 MiB.

## Verified Restoration

After round 1, `native-observation-candidate-restore-01` restored candidate `002`
from its retained exact wheel after build/source/member checks. The sealed
candidate receipt stayed identical. `native-observation-restored-import-01`
then verified current source/member custody and cold-imported that extraction,
without modifying site-packages. Round 2 removed that staging after terminal
ownership checks. Future native runs must restore it again; an old successful
receipt does not mean a cleaned environment is still installed.

Historical/current wheel hashes, failed 300-second pilot receipts, differential
outputs, Rust/Python test logs and all market archives remain protected. The
[result report](../upgrades/q121-16-3/OBSERVATION_SPECIALIZATION_REPORT.md)
retains the negative performance result and NOT_ADMITTED long-study status.
No CI, push, release or Q121-16.4 activation occurred.
