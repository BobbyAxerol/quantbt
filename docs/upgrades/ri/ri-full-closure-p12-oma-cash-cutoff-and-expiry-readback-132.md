# RI Phase 5/12 — OMA native cash cutoff and expiry readback

Steps 21, 24 and 56–57 reverify the OMA `e1842fa3db298be0bd66700a4f2263d7ae8a71b7`
source and both installed roles. The comparison uses OMA's two
predeclared modeled cash-spot packages and original retained audit
pages. RI joins the fill order IDs to native operation and fee rows
and recomputes each signed quote movement and closing receipt.

| Cutoff | Physical fills | Registered packages | Closed net counts (91, 92) | Posted / allocated fee counts | Wallet quote counts |
| --- | ---: | ---: | --- | --- | ---: |
| 17 | 3 | 2 | unavailable · unavailable | 3 / 0 | 1,817 |
| 18 | 3 | 2 | +18 · unavailable | 3 / 2 | 1,817 |
| 21 | 4 | 2 | +18 · unavailable | 4 / 2 | 1,996 |
| 23 | 4 | 2 | +18 · unavailable | 4 / 2 | 1,996 |
| 24 | 4 | 2 | +18 · −22 | 4 / 4 | 1,996 |

The second package sells physically at 21 and closes in the available
population at receipt 24. A foreign completion binding refuses the
cutoff-21 result. The sale-price sensitivity retains the first three
fills and gives −12 on package 92. The cash-cap arm keeps both registered
members and recognizes +18 and two fee counts for the single closed
package. The existing RI Close and Quick routes return typed refusals
for this source. The RI/APF owner needs a typed cash-population ingress
with the exact account identity, signed integer units, member status
and availability contract. The broader RI-05 originals remain open.

All exact roles refuse 48 invalid expiry inputs each. Sixteen stop at
typed construction and 32 at dispatch across four routes. The archives
record zero native import attempts and account results for the guards.
The `financial_replay.py` Git blob matches between Q121 /122 and the
sealed /132 tip. OMA's isolated guard and RI's adopted /132 matrix keep
their distinct results. The latter has 102 bare-component failures
across its compatibility pairs. Q121 owns adoption and successor
verification. Independent review remains with its recorded owner.

RI rechecks 70 file pins, including both cleanup inventories,
with zero scratch and no fresh financial execution.
[Machine receipt](ri-full-closure-p12-oma-cash-cutoff-and-expiry-readback-132.json) ·
[Prior portable guard](ri-full-closure-p12-expiry-authority-portability-129.md) ·
[Phase 5](../../../upgrade/implement.md#ri-full-closure-p05)
