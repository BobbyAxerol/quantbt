# Archive Logical Count - Correct The Parent's Over-Strict Guard

Source-04 has 112 passing authored tests and architecture PASS, but subsequent
parent review found the added FINAL count guard was stricter than the actual
reader contract. The reader uses `256 * limits.max_segments`, not `256 * actual
emitted_segments`. The independent review's example explicitly set max_segments=2;
the parent boundary fixtures mistakenly left the default 1024 in place.

Do not claim those green tests prove unchanged valid-input compatibility. Retain
their receipts and full fixtures, and qualify a successor with the correct
contract. Keep the EARLY array-allocation count guard using max_segments; it
already counts V2 metadata and prevents the actual writer/reader mismatch.
Remove only the unnecessary final stricter guard. Boundary fixtures must set
max_segments=1 for V1 and 2 for V2; add positive default-budget 257/512-empty-array
roundtrips to prove the parent did not silently narrow valid archives.

Preserve all financial/account/clock/byte caps, V1/default limits, source-04
receipts and reviewed failure cases. Source-05 recertifies the full affected
roster; earlier passing cohorts are historical, not extra current experiments.
Snapshot exact source/controller/test preimages before changing them; existing
host cleanup and fixture archives remain untouched.

Prospectively increase only this source package's combined retained allowance
from 16 to 24 MiB: source-04 ended at 15,192,064 bytes and a new source seal,
JUnit/receipt roster and full lossless fixture archive require up to another
6 MiB. Keep 22:21 UTC, 600 cumulative command seconds, 180 seconds/command,
RSS512MiB, scratch64MiB and disk reserve5GiB plus88MiB forecast. This is not
a larger financial/native packet cap or long replay admission. Native, account,
optimizer, build, network, CI and release remain zero.
