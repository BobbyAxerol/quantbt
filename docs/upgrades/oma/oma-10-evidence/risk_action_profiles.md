# OMA-10 risk-action profiles on Q121 /112

| Channel | Authority and clocks | Local evidence and exit |
| --- | --- | --- |
| Cancel-effective recovery | Native command submission, account admission, cancel effectiveness and received report | Two releases at 9 and 14 reduce signed initial-margin shortfall and admit new risk only after the second. Restore preserves both release and receipt clocks. |
| Modeled linear maintenance IOC | Explicit `order_maintenance_ioc_v1`, native gross risk and the quote-opportunity matcher | Decision at 5, arrival/fill at 7, client receipt at 10. Executable depth four gives four actual lots on the affected fixture. Existing native preflight checks that fill's risk, fee and spendable funds. |
| No eligible quote or insufficient funds on the actual slice | Same native maintenance and order authority | Immediate terminal order with unfilled position and its remaining deficit. Native cash, liabilities and fee totals remain the actual ledger state. |
| Assessed recovery action | Native `RiskRequest` planner, immutable candidate operations and exact local capacities | Restrict/cancel decisions and scenario ranking are diagnostic outputs. Separately supplied action events authorize any postings. |
| Recall and attempted native repayment | Q121 carry owner and named native debt currency | Recall and repayment each retain their causal disposition. The modeled stressed case leaves a 600-count principal obligation. |
| Dated venue takeover and clearance | Q121 producer plus venue/account and settlement evidence owners | Authority pending for the applicable exact profile, forced conversion, special fee, settlement and async FX. |

The declared haircut comparison uses the same positions, marks and liabilities
under each admitted policy. Exact account-effective policy transition retains
its separate venue evidence gate. The two wheel roles use the same core bytes
and exact native ELF as the source qualification. [Local handoff](../oma-10-closeout.json) ·
[Gate dispositions](risk_action_limitations.json)
