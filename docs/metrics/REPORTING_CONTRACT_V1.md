# Reporting Contract V1

Definitions accepted through MET-02 approval; reducers completed in MET-02.
MET-03 adds opt-in cold report methods under separate owner approval. The
[schema](../../src/quantbt/metrics/report_contracts.py) never changes a scorer
or native execution contract. Read [public usage](PUBLIC_REPORTING.md), the
[phase guide](../../upgrade/implement.md#metrics-met-03) and [inventory](INVENTORY.md).

## Identity And Boundary

`quantbt.reporting.v1` is separate from legacy `full_report()`, native
`MetricContractV2` and the QMS scientific contract. Stable `reporting.*` metric
IDs, contract SHA256, result identity, producer, profile, currency/unit,
coverage and sample count accompany every value. Policy changes change the
hash. All nested policy/coverage objects are immutable; JSON round trips
preserve every field and reject unknown/version-mismatched fields.

No constructor/backtest/result shape or existing key/default is changed here.
MET-02 implements additive read-only reducers; MET-03 integrates opt-in
reporting. Neither may change an
optimizer's scientific contract just by replacing a report dictionary.

## Baseline And Samples

- Full scope uses recorded account starting equity and its real instant, not
  the first retained post-cost mark. Baseline may share that timestamp: a
  first-mark fee is a return/DD observation, not an invented earlier bar.
- Scoped baseline is account equity at scope entry before included mutations.
  Example: original capital 100, scope entry 120, final 132 means scope return
  10%, not 32%. Opening trade history and carried account state stay intact.
- Equity timestamps normalize to UTC epoch nanoseconds, strictly increasing
  after the declared producer's consolidation. Naive timestamps require an
  explicit upstream timezone. Reject unordered/duplicate/non-finite input;
  the oracle never silently sorts, drops NaNs, clips or fills calendar gaps.
- Positive baseline is required; later zero/negative equity is valid raw data.
  Total return is `final / baseline - 1`, including bankruptcy. Fractional
  CAGR is undefined when terminal growth is nonpositive, not `abs(growth)`.
- External cashflows are unsupported by V1: even a recorded deposit amount
  cannot identify TWR without pre/post-flow valuation. Reject flow-adjusted
  claims rather than subtracting a deposit and calling the result TWR.
- Sampling is explicitly `observed_bar`, `observed_daily_utc`, or
  `explicit_period_returns`; annual periods are declared, not guessed.
  Daily reduction uses observed UTC day-end marks and a recorded boundary
  mark for the first included return. Missing days are not synthetic zeros.
  Label gap-spanning returns and partial first/last intervals. `include_disclosed`
  and `exclude_disclosed` are different policy identities; no distribution
  statistic compares unmatched samples. A daily path cannot certify intraday DD.
- Disjoint OOS windows default to reject for one CAGR/DD path. With
  `independent_segments`, each segment has its own recorded baseline/high-water
  mark and result identity; do not annualize a concatenation or count gaps as
  simulated exposure. A genuinely continuous account retains gap observations.

## Account-Period Dictionary

All ratios/returns below are numeric fractions; percentages are display-only.
Periods include recorded zero returns in the population unless explicitly
declared otherwise. RF, MAR and Omega threshold are **per-period simple rates**.
Annual RF must first be converted using an explicit convention outside this
schema; it is not silently divided by 365.

The table uses the exact implemented suffix after `reporting.`. Sortino has
one `period.sortino` ID; its all/negative-observation convention is carried in
the contract, not separate aliases.

| Metric ID suffix (`reporting.*`) | Definition / undefined policy |
|---|---|
| `account.total_return` | `E_end / E_baseline - 1`; no external flows |
| `account.cagr_elapsed` | `expm1(log(E_end/E_baseline) / elapsed_years)`, years = exact elapsed UTC days / declared year days (proposed 365.25); less than declared minimum days (proposed 1) is insufficient, not Total Return |
| `period.cagr_period_count` | growth raised to `annual_periods / actual_return_count` minus 1; separately labeled, QS-comparable only with the identical boundary returns |
| `period.sharpe` | mean `(r-RF)` / sample SD `(r-RF, ddof)` times sqrt(annual periods); insufficient N or zero SD is undefined |
| `period.sortino` (`all_observations`) | mean `(r-MAR)` / sqrt(sum(min(r-MAR,0)^2) / N), annualized; no downside + positive excess is `no_loss`, zero/negative numerator with zero denominator is undefined |
| `period.sortino` (`negative_observations`) | same numerator, denominator N_negative; explicitly selected convention, not legacy's nonzero-MAR numerator bug |
| `period.omega` | sum positive `(r-threshold)` / absolute sum negative `(r-threshold)`; no losses and positive gains is `no_loss`, all zero is undefined |
| `period.profit_factor` | same ratio at zero threshold; not closed-trade PF |
| `period.avg_win` / `period.avg_loss` | conditional mean positive/negative r; absent bucket unavailable |
| `period.win_rate` / `period.nonzero_win_rate` | N_positive / N including zeros; QS-comparable nonzero variant excludes zeros |
| `period.mean_arithmetic` / `period.mean_geometric` | mean r / compounded growth^(1/N)-1; geometric unavailable for any r <= -1 |
| `account.calmar` | declared CAGR / max observed DD; undefined for zero DD or unavailable CAGR |
| `drawdown.ulcer_index` | sqrt(mean(D^2)) across all observed equity marks, fraction units |

No exponent clamp or manufactured finite ratio. Overflow is an explicit
invalid/non-finite result, not silent clipping. Short-sample policies and
undefined statuses are independent of legacy/native compatibility zeros.

## Drawdown Episodes

`H_t=max(baseline,E_s through t)`, `D_t=1-E_t/H_t`. Positive baseline makes
H positive; negative equity may produce DD above 100%. Use the actual
`bar_close`, `daily_close` or `recorded_event` clock, never claim unseen extrema.
Episode fields: peak/start-underwater/trough/end timestamps and values,
recovery timestamp (nullable), recovered/open state, deepest depth, observed
underwater mark/day counts, inclusive underwater calendar days, and exact
elapsed nanoseconds. Session counts require a supplied trading calendar.

Repeated equal highs use the **latest** peak time. Equal-depth troughs use the
earliest trough. Episode ordering, deepest/longest ties use earliest episode
start. Recovery equals/exceeds H, with optional explicit relative tolerance
(proposed 0). Tolerance affects episode classification only, not equity/DD/costs.
Elapsed duration is peak -> recovery; open is peak -> final observation and
right-censored. Inclusive underwater days are first -> last underwater UTC
date plus 1, not peak -> recovery. Two underwater observations separated by
three missing days remain two observations, not two elapsed days.

`max_depth`, `deepest_duration`, `longest_duration`, `longest_recovered_duration`,
`current_open_duration`, `episode_count`, `mean_episode_depth`,
`mean_underwater_observation_depth`, `mean_recovered_duration` are separate
fields. Mean episode depth includes open episode troughs; recovered-duration
mean excludes open episodes. No episode means depth/count/duration-zero is
valid, but a mean over an empty recovered population is unavailable.

## Closed Trades And Actions

Accepted executed ledger is authority, not signals, targets or snapshots.
Declare existing matching: position episode / average cost / recorded lot.
Do not choose a new matching or cost-allocation algorithm in reporting.
Partial exits, scale-in/out, reversals, rejection and forced closure require
existing completed identities/cost allocation; insufficient inputs yield N/A.

The versioned `native_fill_replay_v2` executed-outcome producer admits actual
audit-account before/after positions, realized PnL, cash, fees and signed funding.
Its immutable source binds the full trace, result paths, native counters,
terminal totals, currency and horizon. It records flat-to-flat position episodes;
partial exits accumulate, reversals split the actual fee pro rata closed/opened
quantity, and open residuals remain open. It does not infer strategy actions or
reconstruct account economics from candles. Completed `full_report()` adds
`closed_outcomes_v1` through these existing reducers. Other/unretained producers
remain unavailable; an audit profile name alone is not a completeness witness.

For `PositionEpisodesV1`, split the recorded reversal fee in proportion
to actual closed and opened quantities. Convert each share independently
to binary64, as for two separate postings. Sum the recorded postings
within each component, then compute net from the reported gross, fee and
signed funding amounts. Keeping an unrounded share until the final
subtraction can yield a different result at a breakeven boundary.
The FillReplay reader preserves the subtraction residual between
consecutive cumulative realized fields within each fill. This does
not infer missing digits in either native field. Native financial
lot and currency-count accounting has its own allocation rules.

New multi-symbol linear FillReplay V2 audits bind the contract sizes
in symbol order to the outcome source identity. At exact quantity
closure the reader reconciles the signed value of that symbol's fills
to the recorded gross, splitting a reversal at zero. This prevents a
peer realization between two partial exits from changing a breakeven
into a win or a loss. The reconciliation tolerance never classifies a
win. Preserve the recorded sizes through export and restore. Historical
archives without them retain the original identity and delta-based
readback. A fractional lot normalized to flat without exact quantity
closure also retains the delta-based calculation.

See [public reporting and text migration](PUBLIC_REPORTING.md#automatic-closed-position-outcomes).

The additional cold native-currency financial reporting bridge is opt-in through
the audited V2 request, not the legacy V1/score path. Its exact before-execution
request witness and committed owner/header must agree with complete operation,
fee, position and cash facts. The first profile is static, flat-opening,
single-native-currency linear position episodes. Native realized counts and
signed fees are reconciled exactly before conversion to report amounts. Partial
exits remain open; reversal fees use rational closed/opened-lot allocation.
Independent slippage and open unrealized are unavailable when not recorded;
actual fill-price slippage is not subtracted a second time. The observed opening
Available balance supplies only the closed-ledger native-currency baseline,
not a claim of FX NAV or a canonical account return panel.

The ordinary-order profile additionally joins original native fill operations,
Reserve/Release resources and explicit order/report-to-financial-root links.
It requires flat opening Linear inventory, the same single native currency and
discharged opening/terminal reservation obligations. Available and Reserved
postings reconcile per operation and at the endpoint; transfers between those
buckets are not economics. Native batch generation is not operation count.
Actual global/actor clocks are checked without treating future receipt metadata
as current knowledge. This produces position episodes, not completed economic
actions. Unsupported resource consumption or other cost authority stays
unavailable; no shadow buying-power or matching engine is introduced.

Financial reports construct this source lazily and use the same ledger reducer.
Default source budgets are4096 total page reads over two complete fact-identity
passes/200000 population rows/32MiB raw JSON per snapshot; explicit core
factory limits may be supplied. Budget excess or unqualified cost/lifetime/
currency profiles are unavailable, never a truncated winning subset or an
account replay. Correction restatement, funding entitlement-time allocation,
carry-in and action completion require their own authority. An original native
audit packet cannot retroactively gain a before-execution witness. Current
actual-public/installed qualification remains separate from source tests; see
the [source admission](../upgrades/q121-16/FINANCIAL_OUTCOME_REPORT_SOURCE_ADMISSION.md).

The unpublished funded-source extension uses the same RecordedOutcome and
ReportingContractV1, not another estimator. Native final paid funding counts
are assigned through complete entitlement-time chronology and original fills.
`net_pnl = realized_gross - signed_fees + signed_paid_funding`, while
`allocated_funding_cost = -signed_paid_funding`. The original static/order
profile never admits monetary carry merely because metadata requests it.
A distinct typed source and funded cash-conservation projection are required.

Both snapshots retain and compare the same original owner/header, complete
pages and readonly int64 trace. Combined page/trace limits are explicit; missing
or unpaid rights are unavailable, known contradictions invalid. Full native
cash includes all signed paid-funding effects and discharged reservation
transfers, while reporting still cannot infer FX NAV, unrealized/risk bases or
action completion. Existing zero-lot opening realized baselines are excluded
from current lifetime PnL. Final native payment revisions do not certify missing
per-correction-event targets or general fill-restatement effects. See the
[funded integration contract](../upgrades/q121-16/FINANCIAL_FUNDED_SOURCE_INTEGRATION_ADMISSION.md)
for qualification boundaries; no actual native/installed claim follows from
source doubles alone. Legacy contracts and non-funding identities are retained.

Same-quantity static PositionFill corrections have a separate versioned
attribution lens, `quantbt.financial.same_quantity_corrections.v1`. It consumes
the original committed position/cash/fee journals, retains their knowledge time,
and allocates each native correction delta to the original episode. It never
recomputes PnL from price, creates another fill or silently changes the original
snapshot. Net and effective fees reconcile to current native cash; the original
closing clock remains the physical exit, not the later correction publication.
Reports retain explicit `known_as_of` and correction lineage. Quantity-changing
or void corrections and corrected reversal fills require broader native
split-effect/boundary authority; missing evidence remains unavailable. This
does not change the V1 estimator, optimizer objective or action-completion gate.

The additional `native_intrabar_v1` producer uses the same episode accumulator
over a versioned native audit journal. The native owner supplies actual realized
fill deltas, signed funding and explicit zero-equity account adjustments. Net
trade PnL excludes non-trading adjustments; reconcile them separately with open
unrealized and terminal equity. Immutable source/fill/path/horizon identity and
full native counts are mandatory. Truncated journals or necessary fills are
unavailable. Bar labels and recorded event sequence order the full population;
exact opening instants are not supplied, so elapsed holding time remains N/A
while recorded holding bars may be reduced. No venue/strategy-action/whole-WFO
attribution is inferred by this adapter.

An action is an authoritative action/campaign/package ID. All its obligations
must be closed/settled; unrelated open account positions do not block closure.
Opposite-side legs aggregate net PnL **before** action win/loss classification.
Timestamp/symbol equality alone is not an action ID. Existing bounded roll/
pre-expiry flatten retains recorded IDs; do not invent hold-through-expiry or
chain unrelated roll packages into one campaign.

### Explicit Asynchronous Completion

Legacy `ActionRoster` means a complete synchronous roster: all member outcomes
closing is its closure rule. Do not use it for a partial asynchronous snapshot.
For orders, settlements, debt or claims that can outlive the known position
outcomes, use `ActionRosterV2` with immutable `ActionCompletionV1` from
`quantbt.metrics.reporting.action_lifecycle`.

The completion witness binds action/source/request/result identities, the exact
ledger observation cutoff, availability, membership completeness and explicit
pending obligation IDs. `status="open"` remains open even when every known leg
is closed or inventory is flat. Its realized member PnL and recorded shared
adjustment appear only in `open_realized_net_pnl`, not closed wins. Unsealed
membership makes the entire action population unavailable, not an empty complete
population. The leg/trade report remains a distinct population.

`status="closed"` requires a complete roster, no pending obligations and a
terminal economic timestamp/sequence with a completion witness already available
at the observation cutoff. All member outcomes must be closed by that boundary.
Action scope, holding duration and streak ordering use this terminal boundary,
which can be later than the last leg close because settlement is still pending.
The full witness is retained in provenance only with `retain_population=True`;
the normal report includes its schema, counts and observation cutoff. Input
identity always includes the entire immutable witness.

Example: two closed legs net +117/-80 and shared cost -5 have +32 realized PnL.
While a debt repayment is pending, closed-action count is 0 and open-action count
is 1. Without a separate whole-action valuation, unrealized PnL remains N/A;
flat legs do not prove a zero debt/claim mark. A finite `open_unrealized_pnl`
with `valuation_witness` supplies the whole-action amount, not an extra amount
to add to per-leg unrealized values. After an authoritative repayment/completion witness, the same recorded
allocation contributes one closed action with +32; do not deduct those costs
again. Future costs cannot be predicted or silently inserted by this reducer.

Typed caller-supplied provenance is not a signature, automatic native action
production or proof of complete economics. A native/package adapter must first
join authoritative membership, realized/cost facts and terminal obligations.
Current native-currency snapshots/package execution status alone do not supply
that authority. Missing automatic route support continues to report N/A.

The internal financial audit foundation preserves original committed operation
payloads (including revisions and signed fees), full before/after realized
position postings and opening/terminal state without replay. Its `Complete`
capture means complete retained committed facts, not a successful original run,
a full requested horizon or economic action completion. A separately captured
package membership view retains actor and physical clocks independently. These
foundations must be joined through an explicit public capture/source bridge
before automatic financial action metrics become available; default score and
legacy package adaptation do not silently enable this capture.

For complete closed outcomes `x_i` in one currency, G=sum positive x,
L=absolute sum negative x, N=closed_count:

| Metric (`reporting.closed_trade.*` / `reporting.closed_action.*`) | Definition |
|---|---|
| `closed_count/win_count/loss_count/breakeven_count` | closed population only; win/loss compare explicit currency tolerance (proposed 0); breakeven remains in N |
| `win_rate` | win_count/N, including breakeven |
| `avg_profit/avg_loss` | G/N_win, signed -L/N_loss; absent bucket unavailable |
| `avg_pnl/expected_payoff` | (G-L)/N, same population; not a return-per-bar expectancy |
| `profit_factor/payoff_ratio` | G/L / avg_profit divided by absolute avg_loss |
| `largest_win/loss/median_pnl` | population net currency PnL, signed losses; absent bucket unavailable |
| `top_profit_concentration` | largest positive outcome / G, only G>0 |
| `max_win/loss_streak` | close timestamp then authoritative event sequence; breakeven breaks both streaks |
| `holding_time/bars` | recorded opening/closing boundaries and coverage; no inferred bar count from elapsed duration |

Tolerance classifies outcomes only: sums/averages keep all exact net PnL; tiny
residuals are not erased. With nonzero tolerance, bucket sums for conditional
averages use those classified buckets; expose total net PnL separately.
N=0 has valid zero count but unavailable sample statistics. G>0,L=0 is
`no_loss` (presentation may show infinity); G=L=0 is undefined. No nonstandard
NaN/Infinity JSON: `value:null`, explicit status/reason and population count.

Net ledger already includes recorded costs: do not subtract them again.
Gross ledger may become net only with complete authoritative, allocated fee/
funding/cost data; funding credits retain sign. Slippage embedded in fill
prices is not subtracted twice. Separately recorded slippage costs are a
different policy. Cross-currency outcomes cannot be added without recorded
conversions and timestamps. Trade percentages need recorded entry gross
notional/risk/margin; never divide hedged PnL by near-zero net notional.
MFE/MAE require a sufficient synchronized mark path, R requires initial risk.

Scoped ledger policies are distinct: `closed_in_scope_lifetime` includes the
whole PnL of a carried trade closed inside the scope; `in_scope_attribution`
requires recorded boundary valuation/cost attribution. Closed lifetime PnL
does not generally equal scope equity change. Open PnL, costs and cashflows
reconcile only under a matched valuation boundary; no report-induced close.

## Coverage And Review

`complete` with zero rows means an actually empty ledger; `omitted`,
`truncated` (retained/dropped counts) and `unsupported` need explicit reasons.
Dataclass fields defaulting to empty do **not** certify completeness. Scope
filtering of rows must be independently verified. No ledger inference/replay.

For closed-trade/action reporting, the ledger's authoritative
`valuation_time_ns` must be present and reach at least `scope_end_ns`, even
when there are no closed rows or every retained row predates the end. A
`complete` label with an unknown or earlier valuation horizon is insufficient:
closed populations return `UNAVAILABLE`. This guard does not manufacture a
later valuation or change the account observations. See the
[account repair](../portfolio_review/REPAIR_REPORT.md) for regression controls.

Owner review before MET-02: approve these report-only defaults/definitions,
optional convention choices, source/capability limitations, separate namespace
and no scientific migration. Public API wiring is deferred to MET-03; its
exact additive syntax needs review, not silent replacement of `full_report()`.
No performance result, economic claim or release qualification is asserted.
