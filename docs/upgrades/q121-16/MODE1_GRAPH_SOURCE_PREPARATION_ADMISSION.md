# Mode1 Whole-Graph Source Preparation

Prospective 16 November 2026 UTC, opening 09:30, hard stop 11:00.
Under the [continuing completion authority](COMPLETION_EXECUTION_CONTRACT.md),
[16.7](../../../upgrade/implement.md#q121-16-7) and the
[reviewed public-route map](MODE1_NEXT_DIAGNOSTIC_ROUTE_MAP.md#8-complete-output-and-account-custody-gates).
Detailed guide sections15.A--I /42.4--42.6 remain authoritative.
This is a new finite source task, not a reset of the preceding source grant.
Its 219.222158 s charge, FAILs, receipts and original09:42 stop remain recorded.

## Registered Work

1. Main: versioned explicit root-object references for original BacktestResultV2
   and WalkForwardResult, retaining every declared field and their real cycle.
   Reuse the existing declared/public typed-value and research codecs rather
   than pickle/repr, recursive asdict, metric recomputation or account replay.
   Undeclared/unknown types and unsupported cycles fail closed. Return a cold
   evidence graph, not reconstructed executable objects. Bound nodes/depth/
   bytes, validate reference/field rosters and roundtrip before runtime admission.
2. One disjoint source author: read the original ResearchAuditArtifactV1 plan,
   manifests, every table/chunk including empty tables, runtime and financial
   payload through an explicit adapter. Reuse chunk_payload/restore_chunk and
   typed codecs. Preserve dtype/null/nonfinite/column semantics; distinguish
   operational LRU cache from retained research payload. No to_pandas replay,
   finalize, account execution, new engine or aggregate-only substitution.
   Write synthetic and real cold artifact tests with negatives.

Only the existing detached worktree
`upgrade/local/q121-16-7-owner-followup` may receive source/test edits. No merge
into canonical source or mutation of the live Carry source, artifact, dependencies,
pins, lane or owner lock. Do not acquire the global financial runtime lock.
Main owns graph helper/tests; delegate owns research helper/tests. Both close
before sealing/testing; no source mutation while a sealed test is alive.

## Resource And Execution Gates

New source commands<=300 s combined, <=120 s each, including preparation and
up to15 s delegated reads, one cold test worker/numeric thread, RSS<=512 MiB.
Keep the existing whole-worktree cap128 MiB, proof16 MiB and scratch16 MiB;
reserve the same conservative160 MiB additional peak outside `.maturin` plus
the active Carry lane's full remaining6 GiB retention/128 MiB scratch and5 GiB
disk reserve. Keep RAM>=512 MiB and inodes>=10,000. All prior source proof
allocation counts in these inclusive caps; do not relabel it disposable scratch.
No imports/tests/runtime by the delegated author. No native/account/optimizer/
JIT/compile/build/install/benchmark/network/CI/release in this task.

Use exact no-native/no-finance cold boundaries. Actual core result classes may
be loaded from a source-pinned class AST with explicitly supplied cold types;
label that method/class-surface proof, not installed/public endpoint execution.
Existing immutable research contracts may be imported without facade/executor.
Before tests, seal full current worktree pins and both test rosters. Persist
collection/node/failure records before assertions. On failure retain custody,
diagnose and document a narrow in-scope successor; never silently rerun accounts.

Architecture, exact unaffected-proof reuse and host-visible scratch ownership/
protected hashes precede closeout. Only inactive synthetic scratch in the new
proof lane may be deleted, with inventory and no-follow checks; all evidence,
source, exact artifacts, data and required environments/dependencies remain.
Commit verified work in the detached worktree; report canonical source remains
unintegrated. Actual whole-public/native census/output budget, remaining owner
routes, matched timing and lifecycle qualification are still mandatory.
