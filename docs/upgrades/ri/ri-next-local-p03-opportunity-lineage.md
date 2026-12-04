# RI local phase 3 — Opportunity lineage and all-origin economics

Steps 11–15 are ready for local acceptance. The existing diagnostics
service reads a versioned, content-bound development roster. It keeps
genesis, refresh and reopen events, distinct eligibility cohorts, per-leg
quantities, child orders, cancellations and unwind lineage. Original
readbacks retain their producer and account identities.
[Plan](../../../upgrade/implement.md#ri-next-local-p03-opportunity-lineage) ·
[Receipt](ri-next-local-p03-opportunity-lineage.json) ·
[Public contract](../../diagnostics/RI_QUICK_PREFLIGHT.md#registered-opportunity-lifecycle)

| Step | Verified result |
| --- | --- |
| 11. Definition | Twenty observations and 19 exact duplicates leave one winning root. The three child orders include a same-leg replacement. Reopening creates a new root after the predecessor expiry. The environment and policy rosters publish their intersection and distinct members. |
| 12. Original lineage | The modeled close-ingress archive retains three mature roots with one fill, one rejection and one root with no order. A separate V5 archive retains entry 1 and two 0.5 reductions with fees totaling 0.1935 USD and terminal NAV 997.3065 USD. The exact Q121 /39 request retains the prior cancellation for insufficient native currency and the successor fills of +2, −1 and −1. |
| 13. Maturity | At cutoff 19, five roots are pending and one fill on the winning root is known. The matured view preserves a no-trade root, an unwind, a censored root, one pending reopening and a missing terminal fact. The environment has four mature roots, of which three have scorable outcomes. |
| 14. Bridge | The declared two-leg control has positive forecast, zero arrival capacity on the hedge leg, one spot unit filled and unwound and a remaining obligation of 3 USD. The reader keeps the quote-to-cash difference unallocated. A separate control leaves a 2 USD residual and withholds the aggregate. |
| 15. Outcome | The synthetic environment cohort reconciles to −10 USD against the registered zero reference. Completed-only net is +10 USD and the unwind contributes −20 USD. The policy cohort retains the origin with missing economics and withholds its aggregate. |

The funded original separately reconciles account 7 to +1,466 native
counts, with entitlement economic at 15, known at 30 and payment at 31.
Its participation evidence explicitly requires an original opportunity
roster. The registered one-account diagnostic and the separate archived
controls leave that joint funded gate open.

Q121 `/60` (`1450217`) owns corrected physical action receipts. RI owns
the derivative reader. The candidate staged terminal Q121 first and
overlaid the RI reader and tests. Q121's in-flight durable receipt work
touches the same lifecycle contract and stays with Q121. Source, direct
wheel and sdist-rebuilt wheel pass 29 tests each. The three cold report
payloads and both wheels are byte-identical. The initial cold harness
selected the incumbent /39 producer digest for the successor result.
The successor check independently pins both original producer objects
against the owner index and confirms the common request digest. Its
predecessor log remains in custody. No new account execution, optimizer,
holdout or CI was used. Cleanup checked 84 protected paths, recovered
104,386,560 observed bytes and left zero scratch.

| Review item | Owner and disposition |
| --- | --- |
| Technical debt | RI-05 and RI-10 own the reduced single-account profile. Richer lifecycle amendments, shared campaign allocation, native joint package economics and an additive quote-to-cash benchmark require a registered producer contract. |
| Evidence gap | Q121 and the strategy producer must supply the exact funded opportunity and order roster on the same original account, currency, cutoff and economic horizon. Q121 retains its inherited custody gap. |
| Approval | The verified local scope requires no further approval. Phase 4 has advance approval. New financial replay, holdout, CI, merge and release require separate approval. |
