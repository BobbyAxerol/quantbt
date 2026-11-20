# Ambiguity Source Custody Gate Recovery

20 November 2026 UTC. Finalizer stopped before cleanup because the earlier
`gates.json` version was not in a preimage archive. Current gate only adds the
qualified cold receipt; no source/account/test output was changed by the failure.

Recover the exact earlier bytes and require equality with their original used
registration SHA256 before archiving. Do not change the live gate or claim old
stat metadata. Keep separate failed-publication metadata and its reported
command cost. Re-seal current sources/docs, then repeat only host custody and
exact scratch cleanup; both hash passes remain mandatory. No tests, account,
optimizer, JIT, build or native execution is retried and no cap/deadline changes.

A second preflight found the same class of gap for the intermediate worker's
cold-output filename spelling. Recover its exact bytes against the tail used
registration; audit every used source pin together before another finalizer.
Current worker stays unchanged. Its exact asynchronous command duration was not
retained, so charge the full180-second alarm upper bound conservatively, not a
fabricated measured time. Both original preflight FAILs remain; no deletion or
financial work occurred in either. Command/deadline caps are not increased.
