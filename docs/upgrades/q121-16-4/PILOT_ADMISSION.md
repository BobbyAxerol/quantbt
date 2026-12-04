# Q121-16.4 Initial Financial Pilot Admission

Status: OWNER_APPROVED_FINITE_PILOT_EXECUTED_ACCOUNTING_PASS.

Current outcome:[sixteen-session report](PILOT_REPORT.md). The original grant
below and machine budget are unchanged. Full long campaigns remain separately
unadmitted; this status is not whole16.4PASS.

On 9 November 2026 the owner approves this finite pilot and its accounting gate,
and separately accepts keeping unsupported option/receipt targets BLOCKED while
continuing the families with adequate sources. That disposition is not full
guide PASS or authorization to implement physical option delivery. All budget,
recipe, date, fee, risk and credit constraints below remain unchanged.

Read [source readback](COLLECTION_READBACK_REPORT.md) and the
[full prospective protocol](CAMPAIGN_PROTOCOL.md). This is the first finite
pilot tranche, not another data allowance or a complete family acceptance.
It leaves option lifecycle and real receipt-history blockers separate.

## Recommended Initial Scope

Use three fixed public recipes: funding, spot/perp basis and financed carry,
on the retained ETHUSDT spot/perp/funding pack. The exact existing source review
is SHA-256 `d3e23e4f0a7a8135fe1c4e3980ca92d6b664aa390191f0d2bced821b5bf9ad78`;
the [existing-input preflight](EXISTING_ETH_PREFLIGHT.md) is reused. No network,
optimizer, WFO rerun, new ML fit or search is needed.

Pilot one fixed weekly interval: Monday 3 January 2022 decision at 00:00 UTC
plus one nanosecond; first order activation at 01:00 UTC. Close on 10 January
at 01:00 UTC, after the ordinary funding-before-fill phase at equal timestamps.
Opening before this interval is flat with 20,000 USDT net capital. The financial
horizon ends after the explicit exits and their feedback, not at an implicit
flatten event. Only past source records enter the decision.

Funding direction uses the sign of the mean of the last three available rates;
zero mean means no entry. Basis uses only the previous completed spot/perp close;
nonpositive basis means no entry. Inactivity is retained, not a reason to choose
another week. Three fixed cases run even if a recipe has no qualifying signal.
The financed control uses the same basis rule, not a forced profitable trade.

## Exact Modeled Terms

- Financial quote/cash/risk numeraire is USDT, never USD or USDC. Retain original
  source decimals through typed native input; price quantum 0.01 USDT, ETH lot
  quantum 0.0001, minimum one lot. A source price not on that grid must reject
  before execution; do not silently clip it.
- Maximum entry notional is 2,000 USDT; floor quantity to the declared lot grid.
  One-way fee is 0.0004 in USDT. A distinct fixed fee-stress case uses 0.0008.
  No slippage is imposed in the base modeled control. These are research rules,
  not a historically observed Binance fee/grid/matching profile.
- Native risk is declared generic gross risk, IM 100% and MM 5%, no isolated
  account, same-symbol hedge inventory, tiered venue liquidation or extra leverage.
  Preflight risk observations must come from already committed/available prices;
  reject missing or stale frames rather than refreshing their timestamps.
- Executable opportunities are a synthetic finite profile, not observed BBO:
  at each registered permitted action, a valid source open may supply at most
  2,000 USDT equivalent per instrument/side, quantized down to lots. Its use is
  explicit modeled execution at that time, not visibility of candle high/low,
  close or completed volume. Limit orders receive only the actual matched lots.
- Basis enters spot first and hedges actual received exposure. Exit releases
  spot first and reduces only the corresponding actual hedge; pending, rejected
  or partial legs keep residuals. No independent desired target is called filled.
- Financed carry declares one 1,000 USDT loan, finite 5,000 USDT principal
  capacity and simple 5% Actual/365 accrual without compounding. Borrowing is not
  income. Repay from actual cash after exits; retain any debt/interest shortage.
  The loan may leave unused cash when the fixed 2,000 budget is already funded;
  report that financing drag rather than claiming incremental leverage benefit.
- Funding source `calc_time` is exact, including millisecond offsets. For this
  Binance hybrid, entitlement/payment availability is explicitly modeled at
  that boundary, matching 16.3; no Deribit continuous-rate convention is applied.
  Bar decision availability is no earlier than regular close plus one ms.
- Gaps are retained. Missing action prices prohibit that action; missing valid
  mark/FX invalidates NAV and stops the financial certificate. Terminal holdings,
  orders, debt and claims remain visible; no silent fill-forward or zero payoff.

## Required Pilot Evidence

Use the exact qualified 16.3 native-v5 wheel, verified before staging; no Rust
rebuild or site-packages replacement. Compare each exact supplied request and
policy through the applicable family facade and generic event facade. Three
independent scenarios plus generic comparisons are six runs; fee-stress and
literal adverse controls are separately counted. Maximum 18 native executions
in this initial tranche; no automatic retry on a new divergence.

Recompute every retained checkpoint's currency cash, spot holdings, derivative
P&L, fees, funding, principal/accrued debt and terminal NAV independently from
actual fills/postings. Reconcile within the declared currency quantum and
float-valued view tolerance; do not only compare two facades using the same
kernel. Literal controls retain exact expected amounts and no widening based
on observed output. A mismatch blocks extension to the long campaign.

Retain decision/source cutoffs, requested/accepted/fill lots, pending/partial/
rejection status, first divergence, complete terminal obligations and input/
request/source/native hashes. A flat week is valid software evidence but does
not satisfy the 30-fill/20-campaign long-run support requirement.

## Budget And Next Decision

One financial worker and one numeric thread. Each pilot command has a 120-second
cap; initial aggregate cap is 15 minutes, RSS <=2 GiB, scratch <=4 GiB and retained
lane <=64 MiB. Forecast at most 256 MiB incremental scratch/output including
exact-wheel staging; require that peak plus 5 GiB free and >=512 MiB RAM available.
Do not transfer 16.3's 128-MiB retention exception into this phase.

Only registered inactive pytest/native-import staging may be cleaned after
host PID/FD/maps checks and protected source/raw/artifact/receipt readback.
Every failed receipt remains retained. No environment or unrelated service is
removed. Actual pilot cost/output is measured before proposing the full two-year
family queue. No CI, push, release, profile/default promotion or next phase.
