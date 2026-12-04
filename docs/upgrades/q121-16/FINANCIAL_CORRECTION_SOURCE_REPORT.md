# Same-Quantity Correction Attribution: Source And Saved-Packet Proof

22 November 2026 UTC, Q121-16.7 EXM-04/05/06. **1,423 current source tests,
architecture and saved A05 cold projection PASS.** Final host custody is required
by the [result index](financial_correction_source_result.json). This is not a
new live-owner/installed proof, whole correction/action/16.7/16.8 or release PASS.

[Admission](FINANCIAL_CORRECTION_SOURCE_ADMISSION.md) /
[public reporting](../../metrics/PUBLIC_REPORTING.md) /
[plan](../../../upgrade/implement.md#q121-16-7).

## Financial Result And Meaning

Saved actual A05, in native currency0 with quantum0.01:

| Item | Original observed fills | Current-known correction view |
|---|---:|---:|
| Original physical fills | 2 | **2**, not3 |
| Closed position episodes | 1 | **1**, not2 |
| Realized gross | 20.00 | **16.00** |
| Effective signed fees | 0.08 | **0.12** |
| Net | 19.92 | **15.88** |
| Terminal cash from1,000 | 1,019.92 before correction | **1,015.88** |

Correction operation3 targets original entry1, replacement revision1. Native
realized-count delta is-400 and fee difference+4 counts. They belong to the
original episode, not a new fill or whichever episode happens to be active
when the correction arrives. Physical exit remains at20; revision knowledge
arrives at25 and this saved account is observed as of30. No historical decision
or raw packet is rewritten. These are tiny accounting controls, not alpha edge.

Cold readback authenticates every original A05 file and page interval before
using the production count projection. It preserves the full derived result
before assertions and checks the independent original accounting oracle. It
does not restore a live owner, invent a native getter, overwrite the historical
UNAVAILABLE report or execute the account again.

## Implemented Contract

The new `corrected_static_linear_position_episode_v1` profile uses the existing
before-bound financial source, shared producer and official closed-outcome
reducer. Exact native position/cash postings, original target/replacement IDs,
revision progression and all signed fee facts are joined and reconciled.
`native_correction_attribution` exposes each delta, target, episode, revision
and knowledge cutoff in report provenance. Multiple revisions allocate fee
differences once, not original plus final fee twice.

For physical episode boundaries only, the projection subtracts accumulated
recorded correction offsets from cumulative native realized counts, then adds
those same deltas to the target episode. This is explicitly a derived count
projection, not fabricated native fills, price-based PnL, another ledger or a
causal restatement of the strategy. Currency/unit/horizon, complete-population,
cash continuity, identity, immutability and two-pass source checks remain.

Synthetic shared-report fixtures return gross16/fee0.12/net15.88, one closed win,
with unchanged estimator and explicit unavailable `closed_action`. Before-close
and after-close corrections, old versus currently open episodes, partial exits,
multiple instruments/revisions, rebates/noops, forged clocks/IDs/cash/fees,
missing populations, copy/pickle and immutable prior snapshots are covered.
Changing a price string alone does not recalculate the authoritative PnL.

Quantity-changing/void revisions, corrected reversal fills, reserved/order/
carry/product obligations, mixed currencies and missing carry-in lifetime
authority require broader effect/boundary sources. They remain UNAVAILABLE,
not zero outcomes or a waived requirement. A valid native account whose
derived offset exceeds the signed field representation is also UNAVAILABLE,
not incorrectly INVALID. Contradictory native facts remain INVALID.

## Verification And Failure Ledger

| Current shard | Distinct PASS |
|---|---:|
| New correction attribution/reporting | 52 |
| Affected static source/binding/pages/reporting | 805 |
| Funding source/attribution/reporting regression | 364 |
| Order source and shared completed-outcome regression | 202 |
| **Total** | **1,423** |

These are fresh current shard executions. The initial new-test invocation
reached45PASS/1FAIL because a synthetic before-close fixture moved the correction
but did not reorder fee rows. The codec correctly rejected it. SuccessorS1 sorts
only that fixture's fee rows and requalifies its affected file, including those
45nodes; they are not45additional distinct tests. Original FAIL/JUnit/stages and
6.804165seconds remain. A preseal lint FAIL exposed factored local references;
it was fixed before the source seal and retained. Independent read-only review
also found the derived-offset representation limit and obtained its negative
test/explicit status before execution.

The previous malformed correction test now expects INVALID for contradictory
target/replacement topology; the new supported capability no longer rejects
every correction as merely unsupported. Other unsupported-profile assertions
and all native/source/accounting guards remain unchanged. No financial account,
optimizer proposal, native import/JIT/build or network/CI/release was invoked.
Command147.588970seconds includes failed and successful source/cold/architecture
attempts; formatter/lint, delegated reads, bounded metadata allowance, publisher
tests and custody are additionally charged by the terminal receipt.

## Scope, Source Invalidation And Cleanup

Only Python cold attribution/reporting and related docs/tests changed. Native
account arithmetic, current exact wheel, fills, fee rules, margin, order clocks,
sampler, objective, Ridge and legacy uncorrected profiles did not change.
Current installed-core artifacts/consumers are invalidated where they include
these Python modules and require final16.8 qualification; unchanged native
source does not justify a duplicate native build.

Final custody hashes all inherited protected evidence twice, checks host
PID/FD/maps ownership twice and removes only this lane's ignored inactive
scratch. Genuine preimages cover every existing edited file. Retain all failed
attempts/raw accounts, source, artifacts, private data/alphas, environments and
offline dependencies. The linked terminal receipt supplies actual bytes/inodes,
disk change, work and remaining scratch; apparent directory size is not savings.

The first custody attempt stopped before deletion: its coordinator omitted the
two updated public-doc paths from the replacement-pin roster, although their
genuine preimages were already retained. The old hash correctly failed. Keep
that69.128332second FAIL. A descendant adds exactly those paths and authenticates
the existing preimages, reuses the11unchanged publisher tests and adds four
coordinator tests. No source suite, account or successful finance is replayed.

Async-action review separately confirms that current audit exports already
contain package membership and order/report-to-financial-operation links.
The old report's missing-membership wording is historical, not a current-source
gap. An exhaustive action-scoped obligation/terminal seal is still absent;
flat legs or capture COMPLETE cannot certify economic action completion.
Implement that remaining authority, broader correction boundaries, actual public
qualification, R04/R05 and remaining16.7 before final16.8. Do not rerun completed
optimizers/studies just for a new receipt. No CI/release authority is implied.
