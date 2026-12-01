# OMA-10 liquidation, cash and liability checkpoints

## Cancel-effective recovery

All values are in the fixture's reporting units. The mark remains 50 and
actual initial margin is 100. Pending charges use the native working lots
at the fixture's 20% initial rate.

| As of | Economic NAV | Working lots on orders 10 / 20 | Signed initial margin after pending charge |
| ---: | ---: | --- | ---: |
| 5, before funding payment | 220 | 8 / 3 | 10 |
| 8, first cancel pending | 110 | 8 / 3 | −100 |
| 9, first cancel effective | 110 | 0 / 3 | −20 |
| 13, second cancel pending | 110 | 0 / 3 | −20 |
| 14, second cancel effective | 110 | 0 / 0 | 10 |

## Maintenance, collateral and retained debt

| Case | Actual close lots | Remaining position | Charges | Economic NAV | Maintenance shortfall | Outstanding recalled principal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Mark 75, no eligible depth | 0 | 10 | 0 | −50 | 57.5 | 0 |
| Mark 75, funded depth 4 at 76 | 4 | 6 | 2 | −48 | 52.5 | 0 |
| Mark 75, actual ten-lot slice unfunded | 0 | 10 | 0 | −50 | 57.5 | 0 |
| Joined debt case, collateral factor 0.8 | 0 | 10 | 0 | 350 | 0 | 600 |
| Joined debt case, collateral factor 0.5 | 4 | 6 | 2 | 352 | 152.5 | 600 |

The fixed-fact coarse path samples 100 and 98 for 2% drawdown. The finer
path samples 100, 110, 80, 95 and 98 for 27.27%, with the same execution
identity. The independent atomic spot control posts 100 out and 100 in
with NAV 200 at all retained observations. [Exact native trace](breach_and_terminal_traces/native_recovery.json)
