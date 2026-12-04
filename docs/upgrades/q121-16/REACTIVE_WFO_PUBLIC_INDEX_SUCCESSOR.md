# Reactive Public Controls: Exact Public Index Successor

18 November 2026 UTC. All twelve financial calls, original parity and 32-account
cold arithmetic remain qualified and are not rerun. Cleanup already completed.
The first finalizer index failed before publication: its lane-only `save` helper
correctly rejected the public destination (`custody path outside lane`). The
follow-up read found no index, as expected. Keep both failures and the unchanged
original finalizer/source seal.

Under the existing automatic completion authority, add one source-only successor
entry in a new private subdirectory. Its writer allows only the one exact public
index path, with exclusive creation, complete strict JSON, fsync/readback and the
unchanged 2 MiB cap. Every other path still delegates to the original lane-only
writer. Test allowed/foreign/duplicate destinations and preserve the failed
finalizer unmodified. Verify the original source seal before cold publication.
No account, native staging, optimizer, build, network, CI or release.

Use the original 13:00 UTC hard stop and cumulative 1,200 command seconds,
including all old costs and a conservative 180-second final allowance. Cold
commands at most 120 seconds/RSS 512 MiB; retained 8 MiB, scratch 8 MiB and the
prospective final-publication forecast 4 MiB remain unchanged. New pytest scratch
must be independently inventoried/host-cleaned; do not claim the earlier cleanup
removed files created afterwards. At most one remaining full protected hash pass.

## Source-Only Successor 2

The writer tests stopped at setup because the already-cleaned scratch parent
did not exist; zero test bodies/accounts ran. A following cleanup preflight also
stopped before deletion for that absent root. Keep both failures and original
source preimage. Create only the registered scratch parent before the new pure
entry. Preserve the failed JUnit/receipt; the successor reducer must explicitly
list that historical FAIL rather than requiring every historical command PASS.
It derives the same current facts from existing raw outputs and receipts, with
no changes to any financial result or threshold. Only the four unexecuted writer
tests run, then separate host cleanup, exact-path index and final custody.

The pilot's 43-second forecast covered worker bodies but omitted fresh Python
bootstrap. Keep it as a scope erratum, not a complete wall-time forecast. The
original 1,200-second guard included all subprocess lifetimes; prospective gates
were not raised. Recompute the pilot-based full-wall estimate for reconciliation
only, label it retrospective and count every command/failure in final costs.
