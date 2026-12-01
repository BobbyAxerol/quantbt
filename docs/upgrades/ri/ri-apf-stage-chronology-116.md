# RI-09 — Economic chronology for the first verified stage difference

A stage with the same timestamp and value on both sides only
supports a first attribution if it belongs to the preceding
economic sequence for that origin. Previously a matching fill
at 6 could support a first carry difference at 5. A matching
decision could also come after matching admission. Both cases
incorrectly yielded `FIRST_VERIFIED_DIFFERENCE`.

The public comparison now checks the preceding matched stages
backward from the earlier economic clock of the divergent pair.
An out-of-order stage remains visible as a matched observation
and enters `earlier_stage_gaps`. The visible difference remains
available, with first attribution withheld. Same-clock
predecessors qualify when they are available at the requested
cutoff. A receipt known after the historical cutoff can support
the restated comparison without appearing in the historical view.

Both causal violations reproduced on the preimage. All 20
stage, bridge and dossier source cases pass after the change.
The draft test initially expected a coverage verdict for a stage
absent on both sides at the historical cutoff. Its exact fixture
and failed log remain pinned. The corrected test verifies the
absence directly. Cleanup reclaims 1,552,384 measured tmpfs bytes
from the two completed checks and leaves zero active scratch.
There were zero financial dispatches, original payload reads
or holdout looks.

RI owns the `V12-50` stage comparison. Q121 owns canonical
execution and receipts. The original actor, account and
deployment evidence remains open with its owners. The installed
successor reruns this reader before any wider delivery claim.
[Machine receipt](ri-apf-stage-chronology-116.json)
