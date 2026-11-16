# Mode 1 Graph Failure And Cold Recovery

Prospective 16 November 2026 UTC, under the full completion contract and
[original admission](MODE1_ACTUAL_RUNTIME_ADMISSION.md). Same 18:57:11 UTC
hard stop and all cumulative command/resource/output allowances; no renewal.

The single original call returned, with 16 attempts (seven COMPLETE, nine
duplicate PRUNED), 61 retained native return packets and 60 scalar sections.
The raw writer then rejected the graph at its monolithic 2 MiB value budget.
The execution receipt remains FAIL_RETAINED, not a financial or performance
PASS. The original public result graph and phase-span snapshot were not durably
published before the writer closed. They cannot be reconstructed faithfully
from native outputs alone; do not silently relabel a derived graph as original.
The full cProfile file and original available source/native/scalar files remain.

## Cold Work Only

Read back the existing native packets/scalars/source chunks and full cProfile,
with source/native/optimizer/JIT execution denied. Inventory complete/missing
sections and derive timing attribution without claiming matched latency or an
explanation of the historical 10.66% regression. Bound new cold reads to 256 MiB,
one worker/thread, RSS 512 MiB, each command 120 s; charge to the original totals.

Fix the storage limitation prospectively, not this failed receipt: an explicit
`chunked_v2` graph transport may use the already registered 64 MiB logical-section
codec and <=1 MiB source pieces, each encoded wire <=2 MiB. Keep monolithic_v1
default/2 MiB bound, all financial/native/header/whole-archive caps and complete
graph semantics. References, buffers and research data cannot be omitted.
Version the transport kind and validate the declared choice during cold readback;
test both old/default and chunked roundtrips, tampering, overflow and ownership.
Use independent failure custody outside a failed archive for any future run.

No account or optimizer rerun is authorized by this source/cold recovery. Future
matched qualification remains a separate required lane/admission; it cannot
erase this original capture failure. Keep all preimages, failures and debits.
Run affected source tests and architecture; host cleanup only registered
synthetic/staging scratch after immutable source/artifact/evidence checks.
