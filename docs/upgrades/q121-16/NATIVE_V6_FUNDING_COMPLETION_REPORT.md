# Native V6 rounded-zero funding and action completion

The previous core used the Alpha exit receipt at time 14 for a closed action
whose unpaid funding entitlement cleared at time 24. The issue appeared in
both isolated and pooled cross, including after restoring a checkpoint. It
could exclude a winning action from a reporting window starting at time 24.

V6 now binds the funding entitlement and payment to the same physical account
and the actual exchange dispatch. A payment with a cash posting continues to
gate completion through its actual client receipt. The original monetary exit
remains required. Rounded-zero funding produces zero cash postings and zero
client receipts, including after restore.

Both margin laws ran the same controls with one winning and one losing action.
The Beta action completes at time 31. Amounts are in the fixture's reporting
currency units, including 2 fee units on Alpha and 3 on Beta.

| Alpha funding case | Alpha completion | Closed count / net PnL / fees / win rate in [24, 35] |
| --- | ---: | --- |
| Original payment rounds to zero | 24 | 2 / 0 / 5 / 50% |
| Original payment posts −1 and the client receives it at 30 | 30 | 2 / −1 / 5 / 50% |
| Zero payment revised with zero cash delta | 24 | 2 / 0 / 5 / 50% |
| Zero payment revised by −1 with client receipt at 33 | 33 | 2 / −1 / 5 / 50% |

For the original zero payment, the window [20, 24] reports Alpha alone with
net PnL 8, fees 2 and win rate 100%. The same window with the monetary
payment has zero completions and an undefined win rate.

The predecessor wheel reproduced the completion error in 8 of 12 cases.
The source passed 72 tests against the current native wheel. The direct core
wheel and the wheel built from sdist each passed all 12 funding cases. Four
checkpoints, taken before and after the payment across both margin laws,
were read in a fresh process with the sdist-derived wheel. Each restore
kept the original accounting and booked zero new position fills.

Host checks found no remaining test or build scratch. Both identical wheel
paths were kept and rehashed after removing 2,359,296 duplicate disk bytes.

The tested profile is the explicit native recorded-orders V6 audit route
with disjoint physical action scopes and full-state checkpoint restore.
Previously sealed imported receipt prefixes need separate migration and
qualification. Whole-phase acceptance, general outcome and restore, and
broad native margin, partial liquidity, async, FX and hedge remain open.
The older Rust boundary lacks evidence. Nautilus remains opt-in for owned
stops. OHLC and OLHC retain their declared simulation paths. CI and release
await approval.
[Structured result](native_v6_funding_completion_result.json)
