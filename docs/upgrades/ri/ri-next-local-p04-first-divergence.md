# RI local phase 4 — Research–execution discrepancy

Steps 16–20 are ready for local acceptance. The existing APF execution
bridge reads separate sealed stage ledgers under an exact current grant.
The bridge anchors each ledger to its execution evidence and preserves
actor visibility, original source identity and each superseded revision.
[Plan](../../../upgrade/implement.md#ri-next-local-p04-first-divergence) ·
[Machine receipt](ri-next-local-p04-first-divergence.json) ·
[APF contract](../q121-14/research_contract.md#execution-and-output)

| Step | Verified result |
| --- | --- |
| 16. Matched comparison | The Q121 cross-margin control retains the same physical owner, quantities, fee rule, cohort and horizon for ordinary and late correction dispatch. Both original books have four initial order fills and one authorized revision. Both final outcome reports reconcile to two closures, net −3 and fees 6 in native counts. |
| 17. Source chain | Order 10, report 101, operation 21 and receipt 302 trace to the sealed fill records. The earlier decision, admission and arrival facts and the corresponding carry and valuation paths have precise missing dispositions. |
| 18. Clock and first difference | At cutoff 24 only ordinary dispatch has the corrected receipt. It has one closed action while the delayed case has zero. At 35, the first visible difference is the fill receipt at clocks 14 versus 32. Alpha's terminal clocks are 22 and 32. Earlier-stage gaps leave first attribution unavailable. An independent late-carry control keeps the as-known view byte-stable and reports the authorized correction at clock 31. |
| 19. Uncertainty | Changed sizing, cohort and opening-capital bindings block a paired conclusion. Incomplete mark evidence preserves the source difference and withholds the accounting claim for the original comparison. |
| 20. Claim scope | The original and independent reports export exact source and revision links. The complete synthetic accounting control qualifies its recorded-fill check. The policy-replay request retains its question and its separate evidentiary requirement. |

Source, wheel and sdist-rebuilt wheel pass 30 tests each on Q121 `/60`.
Q121 published the durable V6 receipt successor (`/61`, `7aacfe2`) before
RI's phase exit. RI staged its four changed source modules, re-ran the
30 affected source tests and reproduced the same cold report byte for byte.
The exact installed packages originate from `/60`. Q121 owns execution,
receipt custody and durable restoration. RI owns the sealed diagnostic.
The two reserve-guard stops occurred before child execution. The phase kept
the 5 GiB reserve and continued with measured remaining forecasts.
Cleanup verified 110 protected paths, recovered 118,702,080 observed bytes
and left zero scratch.

| Review item | Owner and disposition |
| --- | --- |
| Technical debt | RI-09/11 own the bounded stage projection. Multi-event stages, cross-scope allocation and a full actor clock chain need their original producer contract. |
| Evidence gap | The deployment and Q121 owners must supply matched decision, admission, arrival, carry and mark paths to establish first attribution and full recorded-fill accounting on the original cohort. Q121 retains the inherited custody gap. |
| Approval | No further approval is required for this local scope. Phase 5 has advance approval. Any fresh policy replay, holdout, CI, merge or release needs separate approval. |
