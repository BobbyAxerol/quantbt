# RI Phase 9 — Deep evidence catalog snapshots

Steps 41 and 45 cover detached reads from the shared Mode 5 evidence
catalog. On CPython 3.12.13 with the default recursion limit, the prior
source admits, verifies and parses both named synthetic JSON shapes at
depths 997–999. Reading the admitted snapshot raises `RecursionError`
for all six inputs. Depth 996 reads successfully in both shapes.

The catalog preserves its fast recursive path for ordinary reads. If a
copy reaches the caller's recursion limit, it releases the failed copy
frames and iterates through the admitted tree with a stack proportional
to nesting depth. The same ordered dict and list contents are detached
at the root and at a selected pointer. A test lowers the caller's
recursion limit after admission, reads both snapshots and mutates both
copies. The original leaf, sorted key order and file digest verify.
Admission, source digest, grant, duplicate-key and pointer policies
continue to use the existing paths.

The focused case fails on the baseline and passes with the fix. All 152
affected Mode 5, archive, response and forward source cases pass.
The independent depth check passes 23 depths for each of the two JSON
shapes, including all six formerly failing reads. Eight matched ordinary
reads per arm of a 1,048,564-byte synthetic object array return identical
bytes. Median time in that run is 133.46 ms before and 134.01 ms after.
The timing covers a single local read workload.

RI owns catalog intake and snapshots. Q121 at terminal `2d4b436` and
OMA at `e91b131` have disjoint source and fixture changes. The next
verification is the exact composed source and two offline installed roles.
Whole-workload resource qualification and deep downstream serialization
retain their own gates. No account execution, optimizer, new replay,
CI or RI-F look ran. Cleanup verified 23 retained paths, reclaimed
3,100,672 observed filesystem bytes and left zero scratch in the two
reviewed roots.

[Machine receipt](ri-full-closure-p09-catalog-deep-snapshot-fix-139.json) ·
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p09-catalog-deep-snapshot-fix-139)
