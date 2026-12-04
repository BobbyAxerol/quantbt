# RI local phase 5 — Public route and policy migration

Steps 21–25 are ready for local acceptance. The existing decision report
reads one registered migration trace and retains the source-owned account
outcome. It checks activation readiness, outstanding orders and
obligations, and whether switching costs have already been included.
[Plan](../../../upgrade/implement.md#ri-next-local-p05-reactive-migration) ·
[Receipt](ri-next-local-p05-reactive-migration.json) ·
[Public activation contract](../../wfo_callback_activation.md)

| Step | Verified result |
| --- | --- |
| 21. Public routes | The existing endpoint lowers intrabar and event-driven Mode 4/5 to their declared execution adapters. The default neither requests a regime gate nor changes Mode 5 calibration. Independent reset and continuous Mode 5 archives keep their original dictionaries and account scope. The narrow Mode 4 gate refuses these unqualified tuples. |
| 22. Original callback and incumbent | Q121 retained four actual bar/callback accounts. The base case uses the incumbent until 02:00, then fills its replacement at 03:00. The delayed case uses the incumbent through 03:00, activates at 04:00 and retains the final command with one fill on the complete account. The unbound default has the same fills and equity as the base case. |
| 23. Wait-flat and failed activation | In the registered synthetic trace, one pending order and the loan keep the incumbent active through both recorded fills. The clean case activates at 12, five clock units after the earliest bound. In the failure case the loan remains and the full-horizon account result is −5 USD. A replan requires a named owner witness. Separately, Q121 /61 restores six inherited fills and releases receipts at 31 and 32 with zero new fills. |
| 24. Switching-cost control | A 2 USD benefit floor and 3 USD incremental cost produce −1 USD and a keep decision. A net benefit with costs embedded remains unchanged. The fixed-intent readback carries its limited scope. The native Mode 4 C0/C1 archives each retain five origins, 153 scored bars and 96 fills, with the same applied choice at the mixed-regime origin and equal terminal equity. |
| 25. Verdict and unsupported tuples | The saved bar/callback control qualifies dispatch and continuity for its declared owner. Financial WFO refuses the bar activation plan before invoking a provider. The joint regime switch with original debt, order feedback and matched policy accounts remains open. |

The direct wheel, rebuilt wheel and source pass 19 tests each on terminal
Q121 `/61` (`7aacfe2`). Their cold report payloads match byte for byte.
Q121 owns the durable and in-flight FX receipt contracts. The WFO owner
owns route lowering, strategy activation and the continuous host.
RI owns the readback. Q121 was staged first in an isolated candidate.
The phase starts zero new accounts, optimizers and holdout looks.
Cleanup verified 104 protected paths, recovered 111,501,312 observed
bytes and left zero scratch.

| Review item | Owner and disposition |
| --- | --- |
| Technical debt | RI-07/08 and WFO own extension to multi-instrument position state and causal order, loan and replan authority for full reactive accounts. |
| Evidence gap | WFO, Q121 and the strategy producer must supply the original matched full-horizon reactive regime-switch policy pair with pending orders, liabilities, actual fills and approvals. Separate Mode 4, callback and durable records keep their own claims. Q121 retains inherited custody. |
| Approval | No new approval for this local scope. Phase 6 has advance approval. A fresh financial policy replay, holdout, CI, merge or release requires separate approval. |
