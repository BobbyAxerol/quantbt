# RI full closure Phase 4 — Canonical cash flows, FX and economics

Steps 16–20 are complete in the admitted scope. Candidate `820315d`
composes RI `668cd34` and the tested overlay on Q121 /70 `55e0595`.
The composed source and exact offline native wheel passed 248 cases.
The Target WFO capture case advances with Phase 6.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p04) ·
[Machine receipt](ri-full-closure-p04-economics.json)

| Step | Verification |
| --- | --- |
| 16 | Bound full NAV, external-flow events, eligible FX marks, native cost and action clocks to the canonical return, original journal and Research owners. Verified cash, fee, carry, partial cancel, expiry and historical FX receipts within their original scopes. |
| 17 | One EUR account with a deposit and a withdrawal has USD external flows 62.50 and −20.40. Exact TWR periods are 0.32, 15/11−1 and −1. Stale or late FX, missing boundary marks and conflicting fixing revisions block the affected return without substituting a rate. |
| 18 | State attribution preserves the terminal `UNKNOWN` loss and total monetary PnL −142.10 USD. Soft development attribution conserves its own registered cohort. The selected-period oracle gives +21% in A, while the actual account ends −3.2% with 20% maximum drawdown. Episodes retain actual canonical opening and closing marks. Policy comparison needs its registered execution evidence. |
| 19 | The native local account reconciles gross 12.00, fee −0.22 and carry −1.08 to net 10.70. Retained receipts preserve original entitlement, recognition, cash settlement and owned action clocks. The terminal return keeps the loss, with a null log. Recapitalization starts a separate capital segment. |
| 20 | Quick, the canonical APF panel and the dossier agree on the same admitted EUR/USD account. Research preserves the incoming evidence identity and returns `NO_EXTERNAL_FLOW_ATTESTATION_REQUIRED` for that tuple. The native same-currency cost route has its own positive evidence. |

Canonical APF now keeps `FX_REVISION_CONFLICT` when simultaneous
authorized marks disagree. The two initial native cases stopped before
dispatch on the ambient 0.4.2 artifact. Their logs, JUnit and inputs are
retained. Reinstallation of the pinned native 0.4.4 wheel passed both
cases and the wider suite. These two synthetic integration fixtures
used no newly registered development data, strategy or optimizer runs.
The owner audit rechecked 359 preserved archive and artifact paths from
Q121 /68–/70. Cleanup verified 481 protected paths, recovered 48,181,248
observed bytes and left zero scratch.

| Review item | Owner and disposition |
| --- | --- |
| Technical debt | RI-04/11 and APF own dedicated selected-growth presentation and general producer-bound soft account memberships. RI-05/07 and Q121 own wider reporting-currency Research cost authority. |
| Evidence gap | Q121 and data owners retain native producer-backed joint flow/FX profiles outside the tested account. The actual matched policy counterfactual stays with its Phase 8 registration. Final installed core formats and native qualification remain in Phase 12. |
| Coverage | `MET-02` has scoped combined-flow and FX evidence. The matrix now has 208 scoped and eight unestablished requirements. |
| Approval | Phase 5 has advance approval. New data rights, registered replay or optimizer, RI-F, CI, merge and release retain their separate approvals. |
