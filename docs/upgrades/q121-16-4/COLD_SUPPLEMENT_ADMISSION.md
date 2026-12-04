# Q121-16.4 C1 Cold Consumer And Pure Oracle Admission

Date: 10 November 2026 UTC. **OWNER_APPROVED_COLD_IMPLEMENTATION_ONLY**.
The owner approves the next C1 step in
[contracts](SUPPLEMENT_CONTRACTS.md#admission-and-execution-order): implement
cold consumer/oracles and pure gates, with no new financial account. U08's
checkpoint convention must be presented separately before positive-chain
execution. Native runs, D01/D02 and later phases remain separately approved.

## Scope

Add focused research tooling/tests, not a new engine, APF estimator or public
endpoint. U08 reads exactly the two pinned saved packet manifests and preserves
events, clocks, revisions, masks and obligations; normalization remains blocked
on repeated sampled times. Exercise negative mapping/admission checks, not a
made-up checkpoint selection. U10 compares an independently specified limited
order/time/lot trace and diagnoses first divergence; omitted price/fee fields
remain explicit. Add pure expected-value/dimensional-transform fixtures for
U01/U03-U07 using the frozen existing laws, never a native result as oracle.

Reuse the existing safe content-addressed store. Dependency NumPy already
available may decode bounded numeric archives, with pickle disabled. A cold
import/audit boundary denies QuantBT runtime/native imports, network and process
execution inside test/readback workers. No imports of alpha, no account replay,
optimizer/fit, positive APF chain, new mathematical law/tolerance, build,
restore/install, HTTP, CI/push/release or 16.5. Pure fixture PASS is not actual
order/financial/native qualification or new whole-card PASS.

## Resources And Custody

One execution worker/thread; up to two disjoint code reviewers/workers may
prepare separate tools/test files but do not execute numerical/test jobs.
Existing interpreter only, bytecode/plugin cache disabled. Per command <=120s,
total qualification <=600s including failures; RSS <=512 MiB, available RAM
>=512 MiB; scratch <=32 MiB, incremental retained <=4 MiB, phase <=128 MiB;
free disk >=5 GiB+32 MiB and free inodes >=10,000. Retention counts logical new
files and conservative path-accounted blocks, alongside unique-inode reporting.
No truncation or new environment to fit the caps.

Create-only evidence root:
`.maturin/q121-16-4/attempt-001/cold-supplement-01/`.
Its sole deletable root is `scratch/` under that root (pytest temporary inputs
only). Preserve logs/JUnit/receipts outside scratch, previous manifests/data/
packets/failed evidence, exact native generations, source/private alpha/envs and
the unrelated owner plan hunk. Reference the earlier 2,798-file manifest plus
delta pins instead of duplicating the full historical list. Inventory/hash
checks and host-visible ownership checks precede any scratch removal.

## Gates And Exit

Seal source roster and saved input identities before tests/readback. Failures
are retained with explicit successors; no financial retry. Tests cover missing/
unknown flows, masks/FX/revisions, malformed archives, forbidden imports and
first-divergent event/field. Reconcile complete saved facts without computing a
new account path; no invalid zero fill or silent sorting/deduplication.
Check source/evidence preservation and the unchanged nine ledgers/57 intents,
record work/RSS/storage, close agents and remove only inactive registered
scratch. Update plan/journal/report and commit locally, not push.

Expected exit: **COLD_AND_PURE_SCOPE_QUALIFIED_LIMITS_RETAINED**, only after
actual tests/readback pass. U08 positive normalization and full U10/native
clauses remain unqualified; Q121-16.4 stays open. Propose checkpoint convention
for separate review, not activation by an implementation flag.
