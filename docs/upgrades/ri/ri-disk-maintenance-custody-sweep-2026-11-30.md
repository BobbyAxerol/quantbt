# RI storage sweep — Test data, images and installed copies

The fifth maintenance pass recovered **17,846,272 bytes (17.02 MiB)**
and 101 free inodes over its removal interval. Available space rose
from 5,461,872,640 to 5,479,718,912 bytes, leaving 105.87 MiB above the 5 GiB reserve.

| Reviewed resource | Disposition |
| --- | --- |
| Optional XGBoost CPU 3.1.1 | Retired the 55-file private extraction and eight empty directories. All 55 members matched the retained, hash-bound offline wheel. Recreate that installed target from the wheel if a later approved workload needs it. |
| Build and interpreter caches | Retired 12 inactive Numba files and 26 Python bytecode files with retained source counterparts. The current native import and project, regression and offline tooling remain available. |
| Docker images and build cache | Build cache measured 0 B. All four listed images had container references and two running collectors also referenced an older image. The volumes with zero links held dashboard and PostgreSQL data. |
| Test data, images and incomplete installations | The large market/account records and published or failure-bound renders remain in custody. The old QMS regression and receipt test fixtures are covered by their own cleanup manifest. The interrupted Q121 sdist target is explicitly sealed as original failed-install evidence. |

The host audit checked 171 processes. The removed files were outside
the 539,195-path Q121 custody index and 3,419 additional historical QMS
path keys. All 49 selected SHA-256 hashes, three Git worktree
fingerprints and the current native import matched on exit. Q121 owns
its in-flight imported-FX checkpoint. RI owns the maintenance result.
The original and installed-consumer gates remain in the unified plan.
The optional Parquet rerun still needs its own disk admission.
[Unified plan](../../../upgrade/implement.md#ri-disk-maintenance-custody-sweep-2026-11-30) ·
Exact inventory (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-maintenance-custody-sweep-2026-11-30/inventory.json`) ·
Deletion journal (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-maintenance-custody-sweep-2026-11-30/journal.jsonl`) ·
Machine receipt (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-maintenance-custody-sweep-2026-11-30/receipt.json`) ·
Docker readback (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-maintenance-custody-sweep-2026-11-30/docker.log`) ·
[Historical QMS fixture custody](../../maintenance/QMS_PRE_E06_05_CLEANUP.md)

Machine receipt SHA-256
`aec8662c1f8d20b29e5cb2fba7f512c6b02617d606f1e05b7cb2ccfc9473a053`.
