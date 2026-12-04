# Financial Audit Authority: Foundation Admission

22 November 2026 UTC; baseline `914a37a`. Previous goal turn made verified
progress: Close-All public closure and explicit asynchronous action reduction
are committed, with complete cleanup. Q121-16.6 remains scoped complete; this
continues EXM-04/05 and Q121-16.7, not a new phase or release grant.

Read the [approved plan](../../../upgrade/implement.md#q121-16-7),
[execution/metrics work](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [continuing contract](COMPLETION_EXECUTION_CONTRACT.md).

## Required Native Facts

The canonical account already retains committed operation history and audit
position postings with realized-before/after values. The Python projection
does not expose these completely. Package native state similarly owns exact
order/event/report memberships and physical versus received dispositions that
are absent from aggregate exports. Timestamps or terminal balances cannot
replace those identities.

Implement two reusable read-only foundations before the public capture bridge:

1. `FinancialAuditSnapshotV1`: explicit bounded capture from the current
   native account, retaining original committed operations, fees, revisions,
   cash/position postings, opening/terminal state, plan, owner/generation and
   committed frontier. No reconstructed realized PnL, replay, new account or
   inferred action. Validate budget, retention and canonical-history consistency
   before copying. Immutable owned snapshot cannot change when account advances,
   resets, fails or is dropped. Score/compact must return an explicit omitted
   result, not a complete empty history. Poisoned or inconsistent history fails.
2. Package audit-membership projection: exact package/node/order/event/report
   and account-report IDs, actor/physical dispositions and their clocks. Keep
   them distinct, preserve uint64 exactly, and detach returned nested values.
   Existing `adapt()` remains unchanged in output/retention behavior; a new
   explicit capture path enables the projection. No eager metadata expansion
   or duplication on legacy/score paths. Execution completion is not economic
   action completion; do not calculate returns from package balance snapshots.

These foundations alone do not advertise a public financial-action source.
Next integration must supply versioned opt-in request/capability handling,
complete carry dependencies, exact report-to-operation links, bounded output,
actual source/account/cost reconciliation and shared reducer/report handoff.
Those requirements remain mandatory, not waived into unsupported scope.

## Proof Ladder And Resource Admission

Before edits, save genuine preimages and original source hashes. Source tests
first: schema/ownership/budget/default-call-site checks and no-runtime census;
write Rust literal, negative and retention tests. Cases include opening basis,
partial/reversal realized counts, fee/funding sign, retries/corrections,
precommit rollback, source-ID extremes, corruption/capacity and snapshot reset
independence; package late receipts, empty/omitted membership and detached reads.
Rust source tests must later be compiled/executed; Python AST tests are not a
substitute. No public account or optimizer needs to be rerun.

Source lane starts 03:07 UTC, hard stop 05:10 UTC; <=600 command seconds,
<=180 seconds per command, one worker/thread, RSS<=512 MiB. Scratch<=64 MiB,
retained<=48 MiB plus 8 MiB publication; keep available RAM>=512 MiB, disk
>=5 GiB plus remaining 120 MiB peak and >=10,000 free inodes. No native imports,
Rust compile/build, account, optimizer, JIT or network in this source lane.
Register separate native tests/build admission before executing those gates.
No CI/release, default promotion or full EXM/16.7/16.8 claim.

Preserve every FAIL and cost; source-qualified snapshots are not public artifact
qualification. Final host PID/FD/maps checks twice, inherited hashes twice and
exact ignored inactive scratch cleanup precede a coherent local commit. Do not
delete evidence, private data, offline dependencies or the owner's plan hunk.
