# RI local phase 7 — Native risk and physical slot controls

Steps 31–35 are ready for local acceptance. This phase verifies existing
Q121 and APF owners against original attestations and an independent
shock control. The matched portfolio slot-policy gate remains open.
[Plan](../../../upgrade/implement.md#ri-next-local-p07-risk-and-slots) ·
[Receipt](ri-next-local-p07-risk-and-slots.json)

| Step | Verified result |
| --- | --- |
| 31. Native sources | The cold audit links four original native lifetimes, eight committed-price risk observations and eight original package books. The account, risk profile, collateral, cash, scenario and reservation scopes stay with their source. |
| 32. Cash and shock | The original certified Q121-11 test records NAV 59, available settlement cash 12 and due 103. Shortfall is 91. The original raw packet at cutoff 24 remains unavailable. The separately retained terminal packet shows NAV 55. The independent isolated long fixture has root 3/38 and observed bracket 5–10%. A nonmonotone grid keeps only tested breach evidence. The unsupported native grid remains unavailable. |
| 33. Reservation and expiry | Q121 /38 records GTD expiry with zero remaining reserve and two opening fills only. The two-partial variant retains reserve 82 then 41, ending with zero reserve and 142 cash. A separate Q121-11 cancel-effective boundary adds one order report and preserves the three prior fills and residual exposure. |
| 34. Protected and pending actions | The competing transfer is refused and the reduce-only order fills one lot at 60. The /42 stale-liquidity control cancels without a new fill. The Q121-11 coherent joint hedge accepts two fills while the basis-stress case admits none. The matched full-slot regime remains unavailable. |
| 35. Claim limits | Native liquidation retains two actual fills, terminal equity 60 and net −140 USD. APF retains the 0, 0.1 and 0.2 mixture sizes with no matching native risk, and its cap blocks 0.7. The slot study remains `PLAN_ONLY`. |

Forty-seven tests pass on exact synchronized Q121 `/61`
(`7aacfe2`) source. Q121 owns the physical, valuation and FX facts.
RI and APF own the separate retained and modeled claims. The in-flight
FX receipt work shares the cash and settlement contract and stays with
Q121. The phase needed no new build, replay, holdout or optimizer.
Cleanup verified 82 protected paths, recovered 37,650,432 observed
bytes and left zero scratch.

| Review item | Owner and disposition |
| --- | --- |
| Technical debt | RI-09/10 need an authoritative bounded scenario path and an exact mapping from declared capital to physical resources. Q121 owns the native model and clock qualification. |
| Evidence gap | Q121 and the portfolio owner need the original cutoff-24 cash-shortfall packet, matched size/resource arms, and slot campaign IDs for rejected or expired entries, reversal, hedges and actual release at full occupancy. Q121 retains inherited custody. |
| Approval | The verified local scope requires no further approval. Phase 8 has advance approval. A new actual slot replay, holdout, CI, merge or release requires separate approval. |
