# Isolated/cross margin source comparison

26 November 2026 UTC. Base47590f3;704 source members. Owner requires both
models on common inputs. [Public contract](../../strategy_margin.md) /
[admission](STRATEGY_MARGIN_PAIR_ADMISSION.md) /
[machine result](strategy_margin_pair_result.json).

Both models are implemented through existing `backtest`/`simulate`. Separate
isolated strategy accounts versus one pooled cross NETTING owner use one
immutable market/instrument preparation, independent mutable financial state
and the same ordinary/forced committed-fill path. Qualification uses one
worker; no concurrent-performance or venue-calibration claim.

273 distinct final pure nodes PASS with Python account construction and native
imports denied.12 actual public invocations start34 physical Python owners:
11 complete comparisons/33 completed account returns and one retained stopped
audit authority. One complete comparison's reporting defect is repaired cold
from its original result.11 distinct comparison cases are accepted.42 original
packets (11 new complete returns, one new failure prefix,30 inherited original
packets) are read cold with account execution/native imports denied. No
successful account is rerun for evidence.

| Independent input geometry | Isolated total | Actual cross | Required behavior |
|---|---:|---:|---|
| Flat roundtrips |999.4|999.4|All entry/exit fees retained |
| Alpha10/beta990, alpha lacks buying power |1000|999.8|Isolated rejects; shared collateral admits |
| Alpha35/beta965, gap100 to80 |965|999.6|Alpha forced close/writeoff; pooled account survives/recovery |
| Continuous maintenance first crossing |971.7818947368421|999.6|Actual close at86.94736842105263; positive alpha residual6.7818947368421 |
| Two-symbol loss contagion |898.4|9.2011|Pooled collateral liquidation closes both symbols |
| Opposite strategy positions |999.16|999.16|Separate isolated holdings; pooled physical netting, different closed episodes |
| Funding settlement |996.4|996.4|Original configured UTC funding schedule/cost allocation retained |
| TP/stop/OCO, both V4/V5 paths |1004.795 or989.81|1004.795 or989.81|OHLC TP105; OLHC stop90; sibling canceled, other strategy limit remains ACTIVE |

Per-fill signed quantity, price and fee, terminal cash, funding, closed count,
net PnL and insolvency credit are checked against frozen literal oracles.
Independent accounting also reconciles positions and equity on every bar.
Idle strategies run real accounts. No trade-win claims are inferred
from the comparison equity panel.

Two actual integration defects were found and fixed in the new policy:

1. Independent audit assumed every liquidation was non-fill termination.
   It now audits actual forced-fill closure, fees, remaining cash and a separate
   insolvency credit. The original gap failure remains; exactly one registered
   same-request source successor passes. Old default allocation is unchanged.
2. Bar-outcome validation required a writeoff row even with positive remaining
   equity. New-policy validation independently checks fill cash and requires
   credit only for actual insolvency. The first-crossing original is reused
   cold; no financial retry. Writeoff never becomes profitable trade PnL.

Pure development failures are retained: two missed owner bindings during
mechanical shared-commit extraction, and one authored test that confused
constant scalar funding observations with event settlement. Neither executed
a financial account. The shared group/OCO preflight additionally prevents one
strategy's reused alias from canceling another strategy's protection.

Exact local source exit requires
`strategy-margin-pair-05/closure/final-validation.json` and its inherited two
full hash reads, host-owner scratch review, cleanup and exit-custody record.
Current697-member installed artifacts retain their earlier scope;704-source
wheel/sdist/installed proof is pending at this source checkpoint.

Rust/Nautilus/general async/partial-liquidity liquidation, spot-loan/FX/hedge
packages, general imported/product/corrected-funded episodes and durable
restore remain OPEN. Ordinary allocation/close-target and frozen historical
V2/V3 numerics are not promoted. Original181/3/126 register, whole16.7/16.8 and
R05 numerical INCONCLUSIVE retain their dispositions. No CI/release/push or
default promotion.
