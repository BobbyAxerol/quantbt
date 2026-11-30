# Recorded product claim correction with FX and imported cash

The current Rust `recorded_orders` pair handles grouped historical linear
futures corrections, funding in the settlement currency, actual conversion
fills and independent account receipts together. The controls run with
isolated and pooled cross margin. Each strategy has its own physical account.
The two funding payments use different original FX fixings. The revised
fill fee uses the FX fixing of its original execution, before the correction.

| Actual recorded control | Reconciled outcome in reporting currency |
| --- | --- |
| Two long physical accounts | Cash ends at 1,371 and 1,107. Net PnL is +171 and −93, total 78. Fees are 10, funding cost is 11 and win rate is 1/2. |
| Opposite long and short accounts on the same instrument | The short's approved correction changes its original −5 claim to −10 and leaves 6 payable after the initial payment. It retains the original funding credit of 2 in the settlement currency. Cash ends at 1,371 and 1,091. Net PnL is +171 and −109, total 62. Fees are 10, signed funding cost is −1 and win rate is 1/2. |
| First conversion receipt only | Cash already reflects both conversions. Only the action with receipt at 33 enters the closed outcome. The other action enters at 35. |
| Detached owner with foreign cash | Import at 31 rejects the outstanding receipt. Import at 32 carries the sealed product, funding, cash, FX and receipt history. The new owner runs only the two scheduled conversions and receives them at 41 and 43. Full-lifetime results match continuous execution. |
| Inclusive report starting at the second imported conversion receipt | The report uses opening Available of 2,478 and includes one outcome, with PnL −93, fees 1, funding cost 6 and win rate 0%. |

The candidate reuses the exact authorized source and native/core artifacts
from /116. No production source or package behavior changed. The first
fixture run incorrectly read currency from the funding trace. The corrected
fixture verifies the currency and amount on the native SettledCashflow operation.
Both sets of results are retained.

The 10 focused controls are included in 97 passing tests per environment
on source, the direct wheel and the wheel built from the sdist. Four
checkpoint restores read two separately sealed predecessor histories in a
fresh process. Each restore executes exactly two new conversion fills.
The resident hedge cases retain four inherited fills. The detached cases
retain zero native fills locally and obtain the predecessor evidence from
their sealed history. The architecture gate passes. The /116 Python and
Rust results remain linked to the exact reused production artifacts.

Cleanup confirms all nine scratch roots were removed. It verifies 1,884
retained hashes twice. The earlier wheel deduplication remains in place.
Free disk changed by −4,096 bytes during the final custody check. Historical
custody remains incomplete.

This covers the named recorded linear futures resident and detached-owner
routes. Same-account hedge or strategy partitions, pending product claims
across detached owners, general native FX and partial liquidity, and general
outcome/restore remain open. Q121-16.7 and 16.8 remain open. Older Rust
boundary evidence remains unavailable. Nautilus remains opt-in for owned
stops. OHLC/OLHC remain declared simulation paths. CI and release await
approval. [Structured result](product_claim_correction_fx_result.json)

The /119 successor covers the pending product payment receipt boundary
that the /116 artifact refused in this report. [Successor report](IMPORTED_PRODUCT_RECEIPTS_REPORT.md)
