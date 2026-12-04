# Carry Packed Archive - Source Contract

15 November2026UTC. Existing16.7/guide15-W02/W05 completion, under the owner
auto-approved completion contract. First main read11:21:39UTC, source hardstop
12:21:39UTC. One worker/thread,RSS<=512MiB,commands<=600s/180s each,
scratch<=64MiB,retained<=16MiB,disk>=5GiB+remaining80MiB,RAMavailable>=512MiB.

## Required Increment

Introduce an explicit packed full-output archive schema, not a reinterpretation
of V1/V2. Pack independently captured primitive array chunks into shared bounded
segments to reduce per-array files/compression/fsync overhead. Keep the shared
Capture/getter/error/audit-column tree, bounded NPZ decoder, store and immutable
array ownership. No financial/core/native/default change; no fields dropped.
Full Carry request registry, supplemental score/wrapper/undefined records and
complete study ledgers remain separate mandatory work, not replaced by this
increment. Retained accounts are not executed again.

Every physical packet keeps <=256arrays,256KiBcombined header,4MiBraw/encoded;
each logical chunk<=1MiB and packed raw data<=2MiB before exact admission.
Each array descriptor binds unique arrayID,dtype,shape,order,raw SHA and ordered
packet/field/offset pieces. Copy bytes at capture time; do not hold mutable native
views until later getters. Distinct logical arrays cannot share reconstructed
mutable ownership, even with identical content. Empty/scalar/strided/big-endian,
NaN/signed-zero,nullable/i128/controller/string columns remain lossless.

The reader may share a physical packet across array pieces but must consume
every declared field exactly once, reject duplicate/orphan/aliased pieces and
verify segment chains, exact inventory, budgets and complete byte totals. It
must release decoded packet data once consumed and never call native getters.
Keep V1/V2 explicit entry points and their existing behavior. Internal writer/
reader factories and final-consumption checks may be shared with unchanged
defaults rather than duplicating the entire publication/reader contract.

Failure keeps intent,published segments and bounded pending-custody metadata;
unpublished buffered bytes require the original owner and are never reported as
complete. Do not retry a failed publication or hide overflow. Source/pure tests
precede architecture and host cleanup. No account/native/optimizer/build/data
decode/download/benchmark/CI/release. Cold transcode of retained native packets
needs separate prospective roster/output admission after these source gates.

## Tests And Exit

Focused packed roundtrip/format/caps/snapshot mutation/duplicate/orphan/partial
and cross-version rejection tests; existing store/packet/V1/V2integrity suites.
Prove physical packing with multiple logical arrays sharing one actual packet,
not a summary replacing data. Native/import/account/optimizer/IO guards remain.
No full-study, runtime-cost, clock-feasibility or speedup qualification inferred.
Only registered ignored inactive pytest scratch is disposable after host PID/
FD/maps and protected source/artifact/evidence checks. All historical receipts,
FAILs, raw data, environments and offline dependencies remain.
