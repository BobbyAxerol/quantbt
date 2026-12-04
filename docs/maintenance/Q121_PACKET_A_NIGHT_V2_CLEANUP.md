# Packet A V2 Host Custody And Cleanup

**PASS_HOST_CLEANUP / SOURCE-COLD ONLY / PHASE STILL OPEN.**
See [report](../upgrades/q121-16-5/NIGHT_PACKET_A_V2_REPORT.md) and
[facts](../upgrades/q121-16-5/night_packet_a_v2_result.json).

Only registered N06/N07/N09round scratch under
`.maturin/q121-16-5/attempt-001/night-packet-a-v2/` was removed. Exact source,
Git, native wheel, raw data, every prior/new receipt, full synthetic packets,
JSON overflow counterexamples, JUnit/logs and source before-images remain.
No environment/cache/service, private alpha or unrelated job was removed.

The first host cleanup stopped before deletion on the intentional negative-test
symlink. The qualified successor recognizes only the exact source-derived node
path and internal target; TAR preserves the symlink itself without traversal.
Unknown links still fail. Full member/hash readback precedes deletion; no TAR
is extracted. Empty scratch generations have no payload and never overwrite
earlier archives. Final metadata commands do not recreate scratch.

The first successful cleanup and the final successor are separate retained
receipts, not one retroactively changed PASS. Final host checks saw175PIDs twice,
2860protected files unchanged,389120allocated scratch bytes removed and385024B
observed free-space increase. Those are distinct measures, not equivalent
savings. Final scratch0. The earlier bulk cleanup's packet archives remain in
their original round directories and are referenced by its receipt.

Final source report sampled119513088Bpeak ownedRSS. At final reporting:
package retained13516800B, phase nonraw98410496B, scratch0 and free10607693824B.
Stage allocated retained at the subsequent inventory: N068093696B/10MiB,
N072834432B/10MiB, N080/120MiB, N092203648B/4MiB. Directory allocation is
included. Values are time-specific samples, not continuous peaks; all package,
stage, disk reserve and RAM budgets retained their original meaning.

Both bounded reviewers were closed before final source freeze. No native or
financial worker was launched. The main environment/offline cache/artifact
remains available. There is no current installed-consumer or release claim.

An initial Git automatic-housekeeping attempt encountered an existing
`gc.pid.lock`; the source commit succeeded. The lock and other Git owners were
not modified. Later local commits disabled auto-GC for that invocation only.

Full immutable custody roots:

- `N09/cleanup.json`: first successful bulk archive/deletion.
- `N09/cleanup-final.json`: post-writer empty generation and final fixture scratch.
- `N09/round-02/commands/host-cleanup/`: original FAIL before deletion.
- `N09/closeout.json`: earlier report snapshot, retained.
- `N09/closeout-final.json`: final source/cold/hold reconciliation.

All paths are relative to the package root above. Cleanup does not certify the
unexecuted native controls, complete error bounds or Q121-16.5exit.
