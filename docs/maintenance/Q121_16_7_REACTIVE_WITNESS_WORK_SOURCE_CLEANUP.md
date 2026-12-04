# Original Reactive Witness - Source Cleanup

17 November 2026 UTC; [report](../upgrades/q121-16/REACTIVE_WITNESS_WORK_SOURCE_REPORT.md).
Authenticated existing cleanup implementation reused with a fresh lane/parent,
source-preimage roster, authority, deadline and resource registration. Its old
qualification routine was not used for the new source/test roster.

| Measurement | Actual |
|---|---:|
| Host PIDs / protected files | 182 / 51,094 |
| Exact preimage-backed source/plan transitions | 5 |
| Inactive files / links removed | 4 / 0 |
| Observed filesystem free change | +69,632 B |
| Free after cleanup / inodes | 5,818,351,616 B / 5,886,901 |
| Scratch remaining | 0 B |
| Retained before publication / ceiling | 4,182,016 B / 32 MiB |
| Cleanup time | 9.937227772 seconds |

Only admitted synthetic scratch removed after host PID/FD/maps/protected-hash
checks. All source/evidence/old FAILs/preimages/exact artifacts/data/env/cache
kept; zero account/build and no blanket cache deletion. Final publication custody
is separate; this cleanup does not close16.7/16.8or make historical FAILs PASS.
