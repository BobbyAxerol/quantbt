# RI-10 package lifecycle controls for future slot replay

Phase 8 reconciles eight owner-sealed books under terminal Q121 /51.
All eight bind physical account 7, opening cash 2,000 and reporting
currency ID 0. Each verified fill joins the original package order,
native financial operation and received report. Reservations and
releases join by native reservation ID. Cash postings verify the
physical account of a release.
[Plan](../../../upgrade/implement.md#ri-next-p08-slots) ·
[Existing slot requirements](ri-p-01-slot-inventory.md)

| Original scope | Verified facts |
| --- | --- |
| Q121 /50 direct spot | Four physical fills and fees of four counts. Closing cash is 1,996. At frontier 22, package 92 has released its order resources and still awaits its terminal receipt. At 24 the receipt arrives with the same physical fill count. |
| Q121 /51 actual conversion | At frontier 27, package 92 retains a live reservation. At 29 the eighth physical fill exists and package 92 still awaits its receipt. At 31 both obligations are resolved, fees are eight counts and cash is 2,020. |
| Q121 /51 original shared buying-power control | Eight physical fills and cash 2,060 are retained. Q121 leaves action reporting unavailable because a package spends intermediate balance before its own acquisition. |

The direct and conversion originals diverge in the registered order
roster, horizon and profile. Their common starting cash qualifies
a capital-scope control. A valid matched policy comparison still
requires original incumbent and candidate arms with the same registered
horizon and economics. The slot replay disposition remains `PLAN_ONLY`.

The synchronized source, direct wheel and sdist-rebuilt wheel pass 53
tests each and produce byte-identical cold readback. No account was
replayed. The first cold check expected account identity on every
release operation. The successful check joins it to the account cash
postings. The original failed log and scratch cleanup receipt remain.
[Machine receipt](ri-goal-p08-native-slot-readback.json)

**Debt and gaps.** RI retains the exact order and resource joins.
The Q121 execution and methodology owners must admit the matched
campaign, opportunity and admission roster, priority, rejects,
misses, expiry, protected handling at full occupancy and the
displacement comparison. These gaps leave steps 36–39 partial.

**Review.** The verified evidence requires no further approval. A
prospective evaluator launch within an admitted development
profile needs the matched registration and owner decision.
Phase 9 has advance approval for metadata admission.
