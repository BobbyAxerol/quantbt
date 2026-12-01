# RI-06 — Frozen Trial And Candidate Bank Evidence

**Status** `EVIDENCE_SCOPE_REVIEW_READY / FULL_TRACK_OPEN`. The approved
read-only slice is complete and awaits owner acceptance. The owner accepted
the RI-05 evidence slice and approved this admission on 27 November 2026 UTC.
[Unified plan](../../../upgrade/implement.md#ri-06) ·
[Public preflight](../../diagnostics/SHARED_ALPHA_DIAGNOSTICS.md#regime-trial-evidence-preflight) ·
[Machine report](ri-06-evidence-report.json)

## Verified contract

`AlphaDiagnostics.qualify_regime_panel` binds an independently registered
candidate bank to retained `DiagnosticResearch` trials and
`DiagnosticObservation` rows. It shares the canonical observation validation
used by `AlphaDiagnostics.analyze`. Candidate IDs and active axes come from
`EffectiveGeometry`. Bank context, geometry, path family and the recorded
primary metric ID, unit and direction must match the registered evidence.
The retained scalar objective is checked for availability on the exact
scored window.

The bank must be available before the scored window. The ledger source
must cover the cohort's role, interval and readiness. Each catalog grant
binds the exact file SHA-256, role and source clocks. Reusing an old grant
with replacement bytes or a changed clock fails before payload lookup.
The reader authorizes the cohort and observation witnesses and reverifies
current catalog bytes before returning the report.

Coverage preserves attempts in producer order, including failed, pruned,
cancelled and infeasible rows. It records missing primary metrics,
out-of-bank candidates, short scored windows and unlinked observations.
Repeated evaluations and inactive parameter aliases keep their original
attempt records and have distinct support counts from bank membership.
The per-regime panel stays blocked on candidate-by-regime values and
comparable path and partition provenance.

## Verification

| Gate | Result | Evidence |
| --- | --- | --- |
| RI-06 source | **21 passed** | Common bank matching, objective ID/unit/direction, active mask, readonly attempt census, tamper, revoked grants, bank readiness and sealed trial windows. |
| Existing owner source | **528 passed** | Shared alpha diagnostics, pre-search researcher view, archive contracts, pure geometry, Quick mechanism and Q121 information-vintage coverage. |
| Retained public example | **12/12 eligible scalar candidates** | The repository's public synthetic study inputs were serialized and reopened through the public method. Candidate IDs were built from the declared grid before reading outcomes. Source bytes and catalog hashes matched. |
| Source layout and documentation | **PASS** | Canonical package source and scoped documentation links. |

The partial control retained nine attempts and recovered one of the three
declared bank members with two distinct eligible evaluations. A missing
primary value and a shorter scored window prevented coverage of the other
members. Portfolio/account execution, optimizer runs, fitting and builds
were all zero. The public source readback used only synthetic inputs.
[Shared synthetic producer](../../../examples/shared_presearch_researcher.py)

## Parallel checkpoint and custody

RI ran on `a5beffb` above Q121 `353fa51`. Parallel `ed410fe` and the
detached `f2636b3` checkpoint were compared in Git and against their
handoffs. Q121 owns live risk and work accounting, including exact uint64
capture-row IDs. RI owns canonical effective-parameter SHA-256 identities
and the read-only evidence check. A future join needs an explicit mapping
at the producer boundary. Plan hunks are separate. Apply the accepted Q121
base before RI when integrating and repeat the affected evidence gates.
[Q121 handoff](../q121-16/SESSION_HANDOFF_2026_11_24.md) ·
[Work capture owner](../q121-16/CANONICAL_WORK_SOURCE_INTEGRATION_REPORT.md)

The attempt admitted 128 MiB peak disk plus 5 GiB free reserve and one
worker. Peak command RSS was 258,080 KiB. Cleanup checked 169 host process
entries and reverified 68 protected paths twice. Available space increased
by an observed 1,462,272 bytes and 352 inodes. Scratch is zero. The sealed
synthetic control, logs, earlier archives and exact package artifacts remain
in custody.
[Custody measurements](ri-06-evidence-report.json)

## Debt, gaps and owner decision

| Owner | Debt or gap | Disposition |
| --- | --- | --- |
| RI-06 and evaluation producers | Same-candidate per-regime values with comparable realized paths, partitions and coverage | Register and qualify exact path and vintage references before constructing a panel. |
| RI-06 | Interaction, ranks, basin, sensitivity, oracle and cross-fitted estimators and selector channel | Qualify on the registered per-regime panel in later scope. |
| RI-12 and RI/Q121 integrators | Installed and integrated-base qualification for this evidence route | Recheck on the accepted candidate and preserve prior local proofs. |

**Owner review requested.** Accept this RI-06 evidence slice and separately
approve the proposed RI-07 read-only origin, maturity and comparator
qualification. [Next owner approval](../../../upgrade/implement.md#ri-next-approval)
