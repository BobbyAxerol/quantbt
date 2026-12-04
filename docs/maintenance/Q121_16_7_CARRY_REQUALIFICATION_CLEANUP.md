# Complete Carry Requalification - Cleanup Receipt

16November2026UTC. **PASS_HOST_VERIFIED_CLEANUP** for the exact source/cold
lane `.maturin/q121-16-7/attempt-001/carry-complete-requalification-01`.
[Admission](../upgrades/q121-16/CARRY_COMPLETE_PREPARATION_REQUALIFICATION_ADMISSION.md),
[result](../upgrades/q121-16/carry_complete_preparation_requalification_result.json).

The registered four scratch roots were checked; only synthetic pytest scratch
existed. Host checks covered171PIDs and16,540protected files. The cleaner
removed1,768inactive files and unlinked two reviewed internal pytest symlinks
without following their targets. All original114preparations, metadata, encoded
objects, old/new receipts/logs/JUnit, source, exact wheel, data, active environment
and offline dependencies remain unchanged.

| Measurement | Actual |
|---|---:|
| Scratch before / after |14,266,368B /4,096B |
| Removed allocated file bytes |7,909,376B |
| Observed filesystem free increase |14,221,312B |
| Final free / inodes |12,319,887,360B /6,107,383 |
| Final retained / cap |10,665,984B /32MiB |
| Global retained / cap |1,137,012,736B /1.25GiB |
| Cleanup elapsed |25.978663950seconds |

The empty scratch parent is retained. Directory/block reclamation and concurrent
filesystem activity can make observed free delta differ from file allocation;
neither figure is a new dedup saving or a benchmark. Detailed inventory, protected
hashes and before/after telemetry are in the lane's immutable cleanup directory.
No financial/account/optimizer/native/build/network work occurred. Historical
FAILs remain FAIL; no blanket cache or evidence-root deletion was performed.
