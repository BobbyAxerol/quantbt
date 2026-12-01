# RI follow-on phase 3 — Conditional risk and regime mix

**Ready for local review.** Steps 11–15 qualify the opt-in conditional
risk route, a separate closed-campaign review and an ordered return
control. The original C0 account covers 153 consecutive scored daily
periods, opens at 20,000 USD and closes at 20,001.99218640028 USD.
The diagnostic windows contain 60 and 88 periods, with 5 more retained
as `UNKNOWN`. The original return and net PnL paths reconcile.
[Phase plan](../../../upgrade/implement.md#ri-follow-on-p03-economic-risk) ·
[Metric dictionary](../../diagnostics/RI_QUICK_METRICS.md#conditional-risk) ·
[Artifact and machine receipt](ri-follow-on-p03-conditional-risk.json)

| Check | Observed |
| --- | --- |
| Periodic ratios | Quick and full Reporting V1 match on 153 common observations for Sharpe, Sortino, Omega and return PF. Independent cases verify short support, zero variance and the all-observation Sortino denominator. |
| Weighted tail | Tied losses and a fractional boundary produce ES 0.2083333333 in the unequal-weight hand case. The 30% tail contains two full 12.5% atoms and 5% from the boundary. |
| Monetary versus campaign concentration | In independent controls the positive share for B is 2/3 of state net PnL and 1/6 of positive completed campaign mass. A separate original native MTP campaign has one closed action, a 60.776 USD loss and no positive mass. An unfinished action remains visible outside the completed denominator. |
| Composition | Weights 40%, 50% and 10% assign the last share explicitly to `UNKNOWN`. Expected mean is 0.0000006294598386 and total population variance is 0.00000000003966597291, with separate within and between terms. |
| Chronology | The observed period order has maximum drawdown 0.01337496%. The arithmetic permutation has 0.03292284%, with its own path identity. Composition-only output leaves drawdown unavailable. |

The source, direct wheel and sdist-rebuilt wheel each passed 195 tests
on Q121 /53 and again on the terminal /54 `c8f4660` delta. The original
C0 and campaign report hashes match across all six targets. JSON
transport, Quick dossier export and reopen preserve the same risk
table. Initial failures from a hand-calculated variance value and a
cold harness path were retained. The arithmetic oracle now recomputes
variance from the original ten observations. No new account, optimizer
or holdout read took place.

The final synchronized core candidate is `b186a418f1264e4d9a026df7e67609436b4b92bb`.
The direct and rebuilt wheels are byte-identical on that base.
The /53 and /54 cleanup passes verified 73 and 96 protected paths.
They left zero scratch and observed +102,793,216 and +102,789,120
free bytes respectively. The guide register now has 144 scoped rows
and 72 rows without established conformance.

| Review item | Remaining work |
| --- | --- |
| Technical debt | RI coverage is for hard exclusive state membership and an explicitly matched cohort. Additional presets, sampling conventions and weighted memberships require their own admitted contract. |
| Evidence gap | The Q121 owner is qualifying imported-action FX history. It affects the candidacy of foreign opening and prior-history campaign evidence. The local campaign here is a single USD native result, and any affected FX case needs its own rerun after owner integration. |
| Approval | No further decision is needed for this local slice. Phase 4 is already approved. Foreign history inputs, new replay and production use retain their own gates. |
