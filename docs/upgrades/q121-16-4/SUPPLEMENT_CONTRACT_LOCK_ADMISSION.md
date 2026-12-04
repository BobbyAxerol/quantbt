# Q121-16.4 U01-U10 Contract-Lock Admission

Date: 10 November 2026 UTC. Status: **OWNER_APPROVED_PREPARATION_ONLY**.
The owner approves locking contracts, expected traces and admission for the
necessary U01-U10 supplement, prioritizing cold checks without new finance.
Native runs and D01/D02 scope decisions require separate approval.

Read the [phase plan](../../../upgrade/implement.md#q121-16-4), its linked
authoritative guide and historical-data companion, the
[witness reconciliation](WITNESS_RECONCILIATION_REPORT.md) and original
[tuple inventory](witness_reconciliation.json). Keep that inventory, original
projection/intake and all past positive/negative receipts unchanged.

## Authorized Work

Inspect existing schemas, source contracts, frozen requests, packet metadata
and saved receipts. Produce additive per-tuple input/clock/expected-trace
contracts, provenance/normalization rules, supported-versus-blocked profiles,
separate cold/native preparation gates and explicit execution authorities.
Validate metadata and independently specified arithmetic with the existing
interpreter's standard library only. Exact Decimal/Fraction expectations are
contract fixtures, not new engine executions or economic evidence.

No runtime/test/tool/example implementation, QuantBT/native/NumPy import,
financial account or cold account recomputation, APF analysis, replay, model
fit, optimizer, test suite, build/restore/install, HTTP, CI/push/release or 16.5
execution is granted by this preparation. No new mathematical law, silent
fallback, tolerance change or capability activation. An unsupported law stays
blocked and is presented for its own decision; a proposed expected value is
not an observed/native PASS.

## Resources, Custody And Cleanup

One local metadata worker; up to two disjoint read-only reviewers, no edits or
numerical/native jobs delegated. Per metadata command: 120 seconds, 512 MiB RSS,
one numeric thread, bytecode disabled. New retained metadata at most 1 MiB;
whole-phase allocated storage at most 128 MiB; disk free at least 5 GiB plus
1 MiB incremental forecast and 10,000 free inodes. Planning inventory recorded
12,954,738,688 free bytes and 6,208,319 inodes. The sealed entry records
127,430,656 path-accounted phase bytes, conservatively counting hardlinks at
each path; physical allocation and free bytes are reported separately at exit.

No scratch or deletion is planned. Reuse the preceding historical manifest by
hash and add pins only for subsequent metadata, rather than copying it again.
Create-only root:
`.maturin/q121-16-4/attempt-001/supplement-contract-lock-01/`.
Protect every old source/data/receipt/failure/log/JUnit/wheel, private alpha,
environment and the unrelated owner hunk. Check intent count remains 57,
source/evidence hashes and zero scratch at exit; close read-only reviewers.
No host deletion proof or reclaimed-space claim when nothing is deleted.

## Exit

**CONTRACT_LOCK_PREPARED_NOT_RUNTIME_QUALIFIED** with each tuple marked cold
ready, native-awaiting-grant, capability-blocked or dependency-blocked.
Prospective execution admission must separate preparation validation from
launch authority; budgets do not themselves authorize a native session.
U11/final package, D01/D02, later phases and publication remain separate.
