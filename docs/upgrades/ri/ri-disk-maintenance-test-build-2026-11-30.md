# RI storage follow-up — Generated test constants and Cargo copies

This pass removed 671 files and observed **12,394,496 bytes
(11.82 MiB)** recovered. Available bytes rose from 5,640,638,464 to
5,653,032,960. Free inodes rose from 5,641,598 to 5,642,268.
The reviewed last-link allocation was 12,431,360 bytes. Four
maintenance passes have recovered 155,484,160 observed bytes
(148.28 MiB) across their individual cleanup intervals.

| Resource | Review disposition |
| --- | --- |
| Hypothesis constants | Retired 668 generated entries after checking their headers, hashes and Git ignore status. Preserved the example database and pytest failure state. |
| Rust build outputs | Retired three old Cargo `lib_quantbt_native.so` copies for QMS04, QMS08 and release 1.2.0. Each matched the exact member of a retained, independently hash-bound wheel. The QMS04 copy also matched the original staged ELF. |
| Docker | Build cache measured 0 B. All four listed images had container references. Two running collectors referenced an additional older image identity. The volumes with zero links contained dashboard and PostgreSQL data. The daemon inventory records the references. |
| Private data and test images | The largest archived market files, Mode 5 account outputs, QMS real-review witnesses and the Q121 visual matrix are original data or pinned evidence. Custody was retained. |
| Installed environments | The current project environment and the two QMS historical environments retain build, replay or regression references. Offline dependencies remain available. |

The host checked 182 process contexts. The removed paths were outside
the 539,110-entry Q121 /96 custody chain. The cleanup reverified 150
protected hashes, three worktree fingerprints and the current native
import. Any future build requiring these Cargo outputs must regenerate
them, or extract the exact historical binary from the retained wheel.

Phase 12 recovered 370.44 MiB cumulatively from isolated build and
test scratch as each stage finished. That total measures repeated
staging and retirement. Its final PyArrow and cache retirement alone
returned 151.65 MiB, and its scratch roots were empty at exit.
[Phase 12 report](ri-full-closure-p12-installed-95.md)

Exact inventory (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-maintenance-test-constants-2026-11-30/inventory.json`) ·
Deletion journal (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-maintenance-test-constants-2026-11-30/journal.jsonl`) ·
Machine receipt (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-maintenance-test-constants-2026-11-30/receipt.json`) ·
Docker inventory (`upgrade/local/ri-v1.2/upgrade/private/ri/RI-12/disk-maintenance-test-constants-2026-11-30/docker-inventory.log`) ·
[Original test-image custody](../q121-16/DOMAIN_NATIVE_VISUAL_REPORT.md) ·
[Prior review](ri-disk-maintenance-data-images-2026-11-30.md)

Machine receipt SHA-256
`969c998dc9768fe36e6712340d26d4c6aa5a866b79eea82d389d860f4244b467`.
