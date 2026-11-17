# Reactive Original Witness - Work Source Integration

17 November 2026 UTC; baseline `a21646477040390d220d159b260a99f839b2cc96`.
New bounded lane under [completion authority](COMPLETION_EXECUTION_CONTRACT.md),
Q121-16.7/guide03/09/15/chapter42. Prior turn is PROGRESS (source bridge,
262 current nodes, protected post-commit custody); no live worker carried over.

## Contract And Scope
Complete the existing original-result metric-witness route's opt-in physical
work transport. Reuse `ReactiveWorkBindingV1`/`ReactiveWorkCaptureV1`, native
runner/account and scalar IPC sidecar. No second execution, ledger or new endpoint.
The executor creates a fresh owner-local capture only when explicitly requested;
its existing `attach` hook returns that capture to the numeric runtime. Read
work before consume and before metric/report reduction; detach/close preserve
the last immutable snapshot. Return packet/score/witness seals remain unchanged.

The metric boundary forwards the option identically for in-process and process
execution. Worker requests transport only immutable binding scalars; the actual
executor, not the unrelated scalar pool, supplies success/error work/diagnostics.
Parent preflight accepts only an explicit matching work schema on a metric
executor. Existing arbitrary/custom executors without it still reject opt-in
before worker creation. Default calls receive no new keyword or IPC key.
Original errors and valid completed accounts survive adaptation failure; no
automatic financial retry. Keep session/generation/request/PID validation,
bounded scalar-only custody, once-only capture and caller-declared identity
limits. This source lane does not certify arbitrary hash derivation, complete
WFO source/generation joins, actual fork/native execution or a full six-counter
ledger. Those remain mandatory follow-up, not waived by this focused integration.

## Gates And Resource Admission
Preserve exact preimages for the four production files and touched test before
edits. Add cold executor, in-process/process boundary, original-error, reduction
failure, unsupported executor, source-key forwarding and teardown tests. Reuse
other tests only after exact dependency checks; source changes invalidate their
affected tests, not past financial science. Run architecture and a source/negative
suite with no real native/fork/account/JIT/optimizer/build/network.

Planning starts17:30UTC, hard stop19:30UTC on17November, not an ETA. One worker /
numeric thread, source RSS<=512MiB, commands<=600s and<=1,800s cumulative;
scratch<=64MiB, retained<=32MiB, RAM available>=512MiB, disk>=5GiB plus remaining
96MiB forecast and>=10,000inodes. Cleanup only the new lane's synthetic scratch,
after host PID/FD/maps/protected-chain checks. Preserve all source/artifacts/
evidence/FAILs/data/env/cache; record actual free-space change. No blanket cleanup.

Native producer/build and actual financial/process controls require a separate
prospective admission after these source gates, under the same owner authority.
No CI/push/merge/tag/release/publication or phase transition.16.7/16.8remain OPEN.
