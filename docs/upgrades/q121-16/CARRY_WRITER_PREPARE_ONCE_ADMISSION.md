# Carry Writer - Prepare-Once Source Admission

15 November2026UTC. Incremental16.7work under the existing owner completion
contract, not a reduced replacement for the full current Carry study.
First main source read11:12:23UTC; hardstop11:42:23UTC. One source/cold worker,
RSS<=512MiB,commands<=600s total/180s each,scratch<=64MiB,retained<=16MiB;
disk>=5GiB+remaining80MiB,RAMavailable>=512MiB,>=10000free inodes.

## Evidence And Required Direction

The eight qualified fixed controls are preserved. Their50.735--52.861s early-IS
inner durations include preparation/execution/full-capture/scoring, not native
latency. Native/callback/encoding/readback costs are not separately measured;
command-minus-inner14.759--17.377s is mixed overhead, not serialization time.
The current V2 writer calls `_prepare` to admit bytes and `put_many` prepares
those same payloads again. This duplicate compression is source-confirmed;
it is not established as the dominant hotspot or a whole-study speedup.

The compatibility archive additionally duplicates original native/request
bytes. Full-study retention must use a separately versioned lossless writer,
one authoritative native capture, explicit score/wrapper/undefined records and
complete attempts/fold/label/lineage ledgers. The current patch does not remove
that archive, implement that writer or qualify the full study. Native request
identity alone is not a policy/result cache key. No old output is rewritten.

## Bounded Patch Before Any Finance

Add a store-owned optional admission callback to `BlobStore.put_many`: prepare
exact bytes once, apply existing packet caps, pass detached references to the
writer's extra admission, then retain the existing exclusive lock, collision
checks, whole-store budget, create-only publication and fsync/readback contract.
Callback mutation must not change published bytes/references; callback rejection
must happen before any store publication. Existing callers/defaults stay valid.

Move `_Writer.segment`'s exact encoded/record/aggregate checks into that callback.
Keep all header/array/raw/encoded/segment/schema/retention checks and existing
V1/V2 format. No truncated output, larger cap, extra finance, altered financial
semantics, model, sampler, clock or hidden recovery.

Run new source tests for one compression per payload, detached references,
pre-publication rejection, original error identity, packet/store overflow,
corruption and unchanged segment bytes; existing store/packet/V1/V2 roundtrip,
failure and integrity suites; then architecture and host cleanup. Explicit
native/account/optimizer/IO guards stay active. No account, native, optimizer,
build, data decode/download, timing benchmark, CI or release. Only registered
ignored inactive pytest scratch may be removed; all source/artifacts/FAILs/
logs/evidence/data/env/offline dependencies remain protected.

## Full-Study Gate Still Open

After this patch: qualify the complete lossless study writer and measured
capture/packing/compression/publication/readback costs from retained outputs,
without rerunning the eight accounts. Separately admit remaining actual phase
measurements and the full28x128/mature-meta/public-return study. Identical pilot
capture would need108--113minutes for128IScalls, exceeding the existing one-hour
selection window; do not backdate, subtract work, extend that clock or shrink
the study. Its feasible prospective execution forecast remains unproven.
