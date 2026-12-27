# Reporting V1

Reporting observes a **completed result**. It does not rerun execution, change
account state, allocate guessed trades or alter WFO/meta scoring. The optional
`reporting=` keyword is available on endpoint/result `full_report()`,
`show_metrics()` and `quick_plot()`. Existing call signatures and legacy numeric
keys are retained. Completed `full_report()` adds `closed_outcomes_v1`; default
metrics text includes its clearly named net closed-position section. This does
not change `tearsheet()` or any optimizer/scientific metric formula.

## Automatic Closed-Position Outcomes

The admitted native FillReplay V2, Rust intrabar and Rust chronological V4
memory-**audit** routes supply
immutable executed account facts. Completed endpoint/result `full_report()` reduces those facts
through the shared Reporting V1 ledger reducer into `closed_outcomes_v1`.
`show_metrics()` displays closed count, net win count/rate, net PnL, net profit
factor and expected net payoff, with units, support and validity. This is a
position episode, not an individual fill, order or strategy campaign.

An episode runs from flat to flat per symbol. Scale-ins and partial exits stay
together; a reversal closes one episode and starts another. Actual native
realized PnL is authority, not a price-based rematching algorithm. Recorded
fees and signed funding are allocated once; a reversal's single fee is split
by actual closed/opened quantity. Embedded slippage is not charged twice.
Open episodes remain open and do not enter closed win rate. Breakevens stay in
the closed denominator; zero closed episodes has undefined win rate, not 0%.

For example, one closed position earning 1 gross with ten recorded fees of
0.1 and no funding breaks even. It contributes one closed episode and zero
wins. Splitting the entry across fills at the same total recorded cost must
preserve that classification. The episode reducer sums each component before
computing net PnL and apportions reversal fees using both actual quantities.
The default threshold is zero. An explicit currency tolerance classifies
both boundaries as breakeven. This cannot recover precision lost upstream.

For linear FillReplay V2, buying one contract at 100 and nine at 101
then selling ten at 101 earns exactly 1 gross at unit multiplier.
Total fees of 1 produce a breakeven. The native book carries the remainder
of the entry notional through marks and partial exits. Recomputing PnL
from the displayed average of 100.9 can turn this example into a loss.
Use the recorded realized amounts and keep the original trace when
reproducing an older result. A report alone cannot repair an earlier
native posting. Replay the same fills with a compatible native build.

The V4 and V5 chronological routes round each partial exit so that a running
total ends at the right cash. Closed trades now add them in the same way.
Buying four lots at 100 and one at 101, then selling one at 101 and four at
100, is one breakeven. Earlier builds could show `-2.8e-17`
and count a loss, or a win for a Short. Account cash was always right. Build
the report again from the saved result; a replay is not needed.

Use `closed_trade.win_rate` for closed episodes, `closed_action.win_rate` for
completed actions with an authoritative roster and `period.win_rate` for
positive return periods. The ratios are fractions, so a value of 0.25
displays as 25%. The separate `period.nonzero_win_rate` excludes zero
returns. Long and short state hit rates describe account bars.

The automatic group requires the exact full result, source identity, calendar,
complete required source facts and terminal account reconciliation. Scoped clones cannot reuse
the full population implicitly. Compact/score output and other routes without
an admitted source return N/A, not a manufactured empty complete ledger.
Generic event results outside the admitted Rust V4 scope remain unqualified.
Closed actions need their separate authoritative roster and remain unavailable.
Formatting never replays an account or constructs missing ledger evidence.

```python
report = bt.full_report()  # after an admitted native audit run
group = report["closed_outcomes_v1"]
bt.show_metrics()

from quantbt.endpoint import format_metrics_report
old_text = format_metrics_report(report, display_version="legacy_v1")
```

`legacy_v1` reproduces the old formatter text explicitly. Default text labels
the compatibility metrics as state/period populations, never closed trades.
Explicit `ReportingRequest(...)` behavior is unchanged and still requires its
own declared population, scope and evidence. See the
[executed-outcome qualification](../upgrades/q121-16/EXECUTED_OUTCOMES_REPORTING_REPORT.md)
for actual native controls and remaining route limitations.

Rust intrabar's versioned native capability is
`native_intrabar_executed_outcomes_v1`. It records actual accepted quantities,
owner realized deltas, fee/funding order and any zero-equity liquidation
adjustment. TP1--TP4 plus a runner are **one position episode**, not five wins.
The default report separately reconciles opening equity, all-episode realized
net, open unrealized, non-trading account adjustment and terminal equity. A
model liquidation adjustment is not silently added to trading PnL or funding;
it can be positive or negative under the existing zero-equity convention.
This is simulated native authority, not venue-calibrated liquidation.

The journal has its own bounded audit retention; it does not displace existing
fill/ambiguity rows. Any missing/truncated necessary detail returns N/A. Native
score/compact allocate no journal. On older wheels without its capability,
automatic closed outcomes remain unavailable rather than reconstructed from
bars. Facts are immutable through result copy/pickle. Recorded holding bars
remain available, but exact elapsed holding time is N/A because OHLC bar labels
do not supply precise opening/fill instants. These controls apply to completed
full-scope results, not implicit cross-fold campaign attribution. See the
[intrabar outcome qualification](../upgrades/q121-16/INTRABAR_OUTCOMES_REPORT.md).

Rust chronological event support uses `native_event_executed_outcomes_v1` on
the unpublished local0.4.4 candidate. Native producer/template and full-calendar
identity, accepted fills, account paths and liquidation witnesses must agree.
One optional audit journal retains at most16,384 rows; score/compact do not
allocate it. Its non-fill liquidation convention is reconciled as account
economics, not fabricated into an executed closing trade: the whole automatic
trade report is unavailable rather than a selected winning subset. Twelve
original public controls qualify the bounded behavior; they do not establish
venue fidelity, broad WFO or performance. See the
[native event public qualification](../upgrades/q121-16/EVENT_OUTCOMES_NATIVE_REPORT.md).

Five additional [callback/prepared controls](../upgrades/q121-16/EVENT_OUTCOMES_CALLBACK_REPORT.md)
qualify explicit Rust legacy-Python V4 callbacks and the existing prepared
runner on that exact wheel. They check complete native facts and official
net reports against the saved static baselines without rerunning them.
Audit/score money, actual inventory feedback, funding and future-prefix
isolation pass in the bounded fixtures. This does not establish numeric-V4/IR,
cross-fold episode attribution, arbitrary strategy causality or performance.

WFO's default `auto` report uses its OOS/test view. If that view is a proper
subset of the executed account, the full native witness cannot automatically
certify its closed-trade population: closed outcomes remain N/A, not zero.
Use `full_report(scope="full")["closed_outcomes_v1"]` for admitted full-account
episodes. This does not make retrospective Mode5 data independent OOS or turn
fold IS/OOS scores into trade outcomes. See the actual saved-account
[scope qualification](../upgrades/q121-16/WFO_OUTCOME_SCOPE_REPORT.md).

## Native-Currency Financial Results

Audited V2 financial results have a separate before/after execution binding.
Their `summary()` and endpoint `full_report()` / JSON `show_metrics()` add the
same `closed_outcomes_v1` group lazily. Legacy financial V1/score reports retain
their existing keys and do not read an audit or hash the request for this group.
The first source profile is static recorded fills, flat opening positions and
one native settlement/reporting currency with Linear instruments. Net episode
PnL comes from native realized-count deltas and signed fees, not candles or
requested order quantities. Currency names are declared native IDs such as
`currency:0`, with their actual quantum, not an inferred USD/stablecoin peg.

The additional ordinary-order profile uses original committed fills and fully
reconciled Reserve/Release facts, flat opening inventory and discharged endpoint
reservation obligations in that same native currency. Available-to-Reserved
transfers are not PnL or trades. Fill/position/fee links, original financial root
IDs, batch counters and actual clock frontiers are validated; receipt metadata
does not advance client knowledge. It uses the same episode/reducer contract,
not a second account or matching model. See the
[order source scope](../upgrades/q121-16/FINANCIAL_ORDER_OUTCOME_SOURCE_REPORT.md).

Closed count, win rate, net PnL, PF and expectancy use the existing reducer.
Multiple partial exits are not multiple wins. Open residual realized net is
reported separately; missing unrealized value, holding bars, denominators and
action-completion authority stay unavailable. Raw NAV and account status remain
separate from these native-currency cash/episode checks; no account-return panel
is inferred from terminal NAV. Adverse cash and diagnostic flags are not removed
to improve the reported population.

The lazy source factory defaults to4096 total page reads over two complete
fact-identity passes/200000 population rows/32MiB raw JSON per snapshot. Owner /
generation alone is not enough: full retained content is checked again before
reduction, without executing the account. The second snapshot is transient.
`quantbt.core.financial_outcome_source.build_financial_outcome_source`
accepts explicit positive `maximum_pages`, `maximum_rows`, `maximum_bytes` for a
bounded caller-controlled report query. Exceeding a limit makes the closed group
unavailable with its reason; the original native audit remains pageable. No
financial horizon reduction, audit truncation or replay is performed. Unsupported
broader funding/correction/carry-in/product/currency/action and unqualified order /
algorithm/reservation tuples remain explicit.
A bare audit profile or a newly paired request/old result is not a complete
source. Source tests and archived-count checks are not current public/installed
qualification; see the
[registered source scope](../upgrades/q121-16/FINANCIAL_OUTCOME_REPORT_SOURCE_ADMISSION.md)
and [current public-control admission](../upgrades/q121-16/FINANCIAL_OUTCOME_PUBLIC_CONTROLS_ADMISSION.md).

The unpublished candidate's funded extension composes that original execution
binding with complete native entitlement/payment pages and a readonly carry
chronology. It follows the same report factory, typed producer registry and
ledger reducer. Episode net is native realized gross minus recorded fees plus
signed funding paid by the result's as-of horizon; allocated funding cost is the
negative of that credit. Payment after close remains assigned to the episode
entitled at the economic boundary, not the position held when cash arrives.
Funding precedes an equal-time fill. Open residuals remain open; unpaid or
unattributable funding does not become zero cost or a complete population.

Combined page/trace row and JSON limits apply to both fact-reading passes.
Report metadata retains identities/counts without duplicating the full trace;
the original complete native facts remain accessible. Funding payment vintages
are as-of values, not a claim of per-correction-event lineage, FX NAV, fill
restatement or economic action completion. Explicit zero-lot opening rows and
prior realized baselines are preserved without counting old PnL as new profit.
This extension is undergoing separate
[bound-source qualification](../upgrades/q121-16/FINANCIAL_FUNDED_SOURCE_INTEGRATION_ADMISSION.md);
source/getter-double proofs do not certify a current public or installed funded
run. Legacy V1/score and the qualified non-funding profiles keep their contracts.

The unpublished `corrected_static_linear_position_episode_v1` source profile
adds same-quantity PositionFill revisions on the flat-opening/common-currency
static Linear route. It joins the original target and replacement revision,
attributes native realized-count deltas and fee differences exactly once, and
preserves the original physical episode IDs/times and raw as-observed pages.
`native_correction_attribution` in report reconciliation identifies the known
revision and each allocated delta; corrections do not add fills or trades.
This is current-known explanatory attribution, not a rewritten causal run.
Quantity-changing/void revisions, corrected reversal fills, obligation-bearing
profiles and unrepresentable derived count offsets remain unavailable, never
fabricated zero costs or invalid-account claims. See the
[source/cold contract](../upgrades/q121-16/FINANCIAL_CORRECTION_SOURCE_ADMISSION.md).
Synthetic shared-report and saved-packet proofs are distinct from current live
owner and installed-artifact qualification.

## Account Report

```python
from quantbt import ReportingContractV1, ReportingRequest, ReportingCache

# Use the recorded execution clock, not an inferred prior candle.
index = result.equity.index
contract = ReportingContractV1(
    scope="full", unit="account_period", currency="USDT",
    baseline_equity=result.initial_capital,
    baseline_time_ns=int(index[0].value), scope_end_ns=int(index[-1].value),
    sampling="observed_bar", annual_periods=365 * 24, equity_clock="bar_close",
)
request = ReportingRequest(
    account=contract, result_identity="my-completed-run",
    partial_mask=(False,) * len(index),
    return_witness="complete recorded hourly bars in this run",
    retain_episodes=True,
)
report = bt.full_report(reporting=request)   # or result.full_report(...)
bt.show_metrics(reporting=request)
fig = bt.quick_plot(reporting=request, theme="light")
episodes = report["groups"]["account_period"]["drawdown_episodes"]
```

Declare the true frequency: hourly uses `365 * 24`, daily uses `365`, not an
automatic assumption from `trading_days`. `observed_daily_utc` selects the last
recorded mark per UTC day without filling missing days. Its partial mask has
one flag per selected daily observation, not one per original bar. Without a
return/partial-period witness, equity metrics remain available but period metrics
are N/A. Producer-supplied explicit returns can be reduced through the typed
`AccountObservations` API; the convenience equity adapter cannot invent that
witness. Naive DatetimeIndex requires `naive_timezone="UTC"` explicitly.
Second/millisecond/microsecond indices normalize to UTC nanoseconds without
changing the completed result. Missing `NaT` clocks fail closed.

The full baseline is the starting equity at the declared instant, before initial
costs. For a middle/OOS slice, declare `scope="scoped"`, **scope-entry equity**
and the exact start/end timestamps. Do not reuse original capital or manufacture
a prior candle. `scope="auto"` in an opt-in call defers to the explicit contract,
not the legacy automatic OOS mask. `scope="oos"` alongside `reporting=` is
rejected. Disjoint reset accounts require separate reports with their own
baselines; use `reduce_independent_segments` for the typed API. Never concatenate
reset-flat W3 equity and advertise continuous CAGR. External-flow adjustments
remain unsupported and fail closed.

## Populations And Coverage

`report["groups"]` separates `account_period`, `execution`, `closed_trade` and
`closed_action`. Each metric has its own namespaced ID, contract identity, unit,
sample count, validity, source/profile/coverage and unavailable reason. JSON has
no Infinity/NaN; no-loss ratios have `status="no_loss"` and a null numeric value.
Formatting does not change numeric values or contract hashes.

Account returns are not closed trades. A fill is not a closed action. An action
can combine simultaneous opposite-side legs; all recorded obligations must close.
No action ID is manufactured from a timestamp or position transition.

Closed populations need immutable `LedgerObservations`, complete recorded
`RecordedOutcome` net/gross cost attribution, matching policy and, for actions,
an `ActionRoster` with shared cost adjustment exactly once. Supply them through
`ReportingRequest(ledger=..., ledger_contracts=(trade_contract, action_contract), ...)`.
Contracts must share the account scope/baseline/currency, and coverage identities
must refer to the same completed result. Use `trades_from_completed()` only when
you can explicitly witness completeness, cost basis and close event sequences.
`result.trades=[]` does not prove a complete empty ledger.

Open-population PnL needs a complete roster valued exactly at the report end,
even if all retained outcomes look closed. Without that witness it is N/A,
not a certified zero. For an unfinished action, `open_realized_net_pnl`
includes the realized PnL of **all its members**, including closed legs, plus
its recorded shared adjustment once. `open_unrealized_pnl` includes only
still-open legs. These controls never change closed-action win/loss counts;
trade-level and action-level PnL must not be summed together. Average holding
bars retain fractional values in formatted reports.

`ExecutionObservations` accepts exact recorded aggregate counters/costs and
retained fee/funding/exposure/margin paths. `execution_from_native()` reads V2
counters without reinterpreting native scientific ratios. Scope mismatches,
truncated ledgers and absent attribution produce metric-specific N/A. Do not
convert audit row counts into full counters or charge embedded slippage twice.

| Completed surface | Account coverage | Closed populations |
|---|---|---|
| Legacy vectorized, pct-equity, portfolio, basket/package | Retained equity | Explicit recorded attribution required |
| Intrabar, command/event, numeric W3 segment | Retained recorded equity | Explicit recorded attribution required |
| Admitted FillReplay V2 audit | Exact retained native account and full calendar | Automatic `closed_outcomes_v1`, flat-to-flat position episodes; no inferred actions |
| Admitted Rust intrabar audit | Native journal and full calendar, single or multi-TP | Automatic position episodes and separate account-adjustment reconciliation; no precise intrabar holding clock or inferred actions |
| Admitted Rust chronological V4 memory audit | Native facts, exact producer/calendar and full result | Automatic net position episodes; non-fill liquidation reconciles money but leaves whole trade report unavailable |
| Audited native-currency V2, declared static/ordinary-order profile | Bound complete native counts; not an inferred FX NAV/return panel | Lazy position episodes from realized counts/fees; flat opening/single currency and reconciled costs/resources required; no inferred actions |
| Options/Nautilus-compatible result with equity | Recorded equity only; no new domain certification | Do not reinterpret package/settlement tables implicitly |
| Native V2 compact/audit | Explicit native index; truncated detail disclosed | Never infer completeness from profile name |
| Scalar/native V2 score | N/A if paths omitted; no rerun | N/A unless separate authoritative ledger supplied |

Software reporting coverage is not new exchange/expiry/accounting certification.
Cash settlement, risk/MFE/MAE/percentage denominators are not guessed.

## Drawdown And Methodology

Drawdown uses the declared baseline and observed equity; initial-bar fees are
included. Episode rows distinguish `recovered=True` and open/right-censored.
Open `recovery_time_ns` is null; `end_time_ns` is the observation end. Elapsed
nanoseconds are formatted as hours and fractional days without a one-day floor.
The deepest episode, longest episode, longest recovered and current underwater
are distinct. Plots show observed equity/drawdown only, not unseen intrabar extrema.

The [contract/dictionary](REPORTING_CONTRACT_V1.md) defines variance, MAR,
Sortino, win/loss/breakeven, PF and expectancy denominators. QuantStats 0.0.81
comparisons apply only when conventions match: inclusive daily underwater duration
is not peak-to-recovery elapsed duration; neither should be renamed to match the
other. TradingView-style closed-trade statistics require an executed, matched,
net-PnL population. Legacy `Number of Trades`, PF and period-win aliases remain
unchanged for compatibility, **not** automatically certified closed-action metrics.
See [legacy inventory](INVENTORY.md) for every existing key.

## Retention And Migration

### ACC-01 Addendum

The [ACC-01 migration guide](../portfolio_review/ACC01_CONFIGURATION_AND_MIGRATION.md#reporting-and-snapshot-migration)
links the source controls for bankruptcy, immutable headers and overflow.
For `[100, 0, 0]`, an explicit period request preserves total return -1,
drawdown 1 and final equity 0; returns requiring a nonpositive prior-equity
denominator are `undefined` with null values and a reason. Counts/provenance
remain, and independently witnessed ledger/execution groups survive. Missing
witnesses remain `unavailable`. Low-level return derivation still raises typed
`UndefinedPeriodReturn`; malformed scope, clock and identity errors still fail.

Snapshots validate ndarray dtype/shape/strides/storage headers before reduction
and cache access; changed headers raise rather than returning a stale identity.
Construct a new snapshot to change observations. Warm typed cache hits check
headers without rescanning content; public mutable-result snapshot/hash costs
remain as described below. Copy/pickle reconstruction revalidates identities.

Finite ledger inputs whose aggregates overflow produce metric-level `invalid`
values and JSON nulls with `numeric_issues` provenance. Unaffected population
counts, costs and representable statistics remain; an overflowed denominator
does not manufacture a zero ratio. These are completed-result reporting fixes,
not external accounting or full-package qualification.

### Existing Retention Contract

Python is the reporting reducer default. `backend="numba"` is explicit and has
first-call compilation/import RSS costs; it is not automatically faster for small
ledgers. Rust native metric V2 is preserved, not claimed as a Reporting V1 reducer.
No optional matplotlib/QuantStats import is added to ordinary backtest/report calls.

Cache ownership is explicit:

```python
from dataclasses import replace
with ReportingCache(max_entries=4, max_bytes=4 * 1024**2) as cache:
    cached_request = replace(request, cache=cache)
    first = result.full_report(reporting=cached_request)
    second = result.full_report(reporting=cached_request)
```

The cache retains bounded reduction results, not markets/accounts/trials. The
public call still snapshots/hashes mutable completed input and serializes output
on cache hits; direct reducer hits are a different workload. `release(identity)`,
`clear()` and `close()` provide explicit disposal. Requested episode detail can
exceed the byte cap and bypass cache, never silently disappear.

The immutable request prepares its boolean partial mask once (one extra byte
per observed return). Reuse a request for repeated reports rather than rebuild
it each call. Completed mutable equity is still freshly snapshotted and SHA256
hashed on every public call, including cache hits; object identity/length alone
never permits reuse. Only contiguous arrays with an immutable `bytes` owner
can share snapshot storage. Read-only views of writable arrays/memoryviews are
copied, so later source changes cannot corrupt a report or its cached identity.
Reports and plots use the same local snapshot within a plot call; that snapshot
is not retained by the reduction cache. No output detail or validity test is
omitted to obtain the measured gain. Request preparation, reducer, warm full
report and cache-hit costs are measured separately, including request+report.

Typed account/return/execution snapshots and retained episode buffers preserve
readonly byte storage through `copy`, `deepcopy` and pickle round trips. Copy
reconstruction gives each snapshot its own ndarray shape/dtype header. Unpickling
revalidates through the constructors and recomputes derived input identities,
including historical dataclass state, rather than trusting a saved hash.
To change an observation, construct a new snapshot (for example with
`dataclasses.replace`); its content identity changes and the cache misses.
Never unpickle untrusted input: this storage guarantee does not make Python
pickle a safe interchange format. Reports' JSON metadata is the portable format.

Migration is opt-in. Keep scientific/WFO calls without `reporting=`. Don't replace
their objective/selection dictionary with the grouped report. Full runnable public
synthetic example: [reporting_metrics_v1.py](../../examples/reporting_metrics_v1.py).
Local certification does not authorize CI, publication or qualify other Python/OS
matrices. See [MET-03 report](MET03_REPORT.md) for source/artifact/cost evidence.
