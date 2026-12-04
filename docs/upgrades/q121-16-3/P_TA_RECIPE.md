# Public P-TA Recipe

**Status:** owner-approved recipe; fixed-pilot evidence is separate from long-study
or market-edge qualification. The parent Q121-16.3 registration binds source, exact data/calendar,
runtime clocks and resource budget before pilots and long studies. This sidecar
does not launch either, and does not activate a release capability.

The owner separately approved IS-only finite nonpositive protection-price
pruning. Attempts remain in the128budget with typed price/reason/time evidence;
there is no clipping or score0, and unrelated/forward failures are not waived.
The deterministic public generator also explicitly opts into the existing
no-RNG full-IS/single-shard reuse contract; logical measurements remain distinct.

Source: [public example](../../../examples/q121_public_ta.py).
Scope: [Q121-16.3](../../../upgrade/implement.md#q121-16-3), following the
[approved public strategy contract](../../../upgrade/implement.md#q121-followup-public-strategies)
and [financial/WFO boundaries](financial_wfo_contract.md). Actual execution uses
the [existing intrabar contract](../../fast_intrabar.md), not a new simulator
or native-currency account. The same existing
[execution-WFO interface](../../meta_selection/EXECUTION_WFO.md) carries its
intents. No callback, archive downloader, private alpha or new core module is used.

## Signal And Parameter Units

Recipe ID: `q121-public-ta-lagged-channel-atr-v1`.

| Field | Definition |
|---|---|
| `channel_bars` | Integer hours/bars: 24 through 240 inclusive, step 12; 19 values. |
| `stop_atr_mult` | Dimensionless ATR multiplier: 1 through 4 inclusive, step 0.25; 13 values. |
| ATR | Simple mean of the latest 14 true ranges, including the completed signal bar. Not Wilder smoothing. |
| Upper/lower channel | Maximum high/minimum low of the preceding `channel_bars`; shifted one bar, excluding the current bar. |
| Entry | `close[t] > upper[t]`: long; `close[t] < lower[t]`: short. Strict inequalities. Otherwise no entry instruction, not an instruction to flatten. |
| SL distance | `d[t] = stop_atr_mult * ATR14[t] / close[t]`, a fraction, not a percent number or a dollar distance. |
| TP distance | `2 * d[t]`; fixed ratio, not an additional searched parameter. |

The finite grid has 247 distinct dictionaries. A 128-attempt TPE fold need not
cover all of them and may contain duplicates; attempts are not unique candidates.
No range, signal threshold or parameter is selected using outcomes in this file.

True range is `max(high-low, abs(high-previous_close), abs(low-previous_close))`.
The first available row uses `high-low`; ATR needs 14 rows. The channel needs its
full preceding window. Until both are ready, entry is zero. No backward fill,
future bar, centered rolling statistic or fitted full-history transform is used.
An overflowed full ATR window or nonfinite SL/TP distance is an error, including
on neutral rows; it is not silently treated as warm-up. Requested invalid
nonpositive SL/TP is an error, not silently clipped or scored zero. The parent
must register any feasibility disposition before a study.

`generate(data, params, index)` is a pure intent generator: it reads OHLC only
through `index[-1]`, computes features on that available prefix, then returns the
exact requested index. It does not read a financial position or manufacture fills.
Only requested rows produce entry instructions and undergo entry-feasibility
checks; an infeasible hypothetical breakout in preload is not an order request.
The shared `strategy(data, params, train_index, test_index, fold)` returns
`WfoExecutionWindow("intrabar", test_index, intent=...)`.

## Clock And Data Rights

Supply a single-symbol, aware UTC, unique, increasing, contiguous hourly OHLC
prefix with finite positive prices and valid high/low bounds. The example rejects
gaps rather than synthesizing candles. P-TA can use the complete admitted
perpetual tape; the sparse/gapped spot tape must not be silently substituted.
Preload supplies features, never a warm-up account or inherited training fills.

Intents are stamped on the **signal bar**, without an additional shift. The
existing engine consumes intent row `t` at `open[t+1]`. The current completed
high/low can enter ATR; the same bar is excluded from the channel being broken.
The original intrabar engine owns gap stops and same-bar SL/TP resolution.

The caller must bind source open/close/availability clocks to this bar calendar
and the WFO cutoff/seal/effective times before admission. An index label alone is
not evidence that its OHLC was available at that wall-clock instant. In
particular, relabeling bar-open to bar-close is not authorization to fill before
selection has sealed. The example does not infer source publication times,
simulate computation readiness, backdate a decision or install a synthetic clock.
The parent's financial-request explicit opening/daily-NAV closing rules do not
silently replace this legacy intrabar bar-clock contract.

## Sizing And Protection

The endpoint explicitly sets `intrabar_sizing_mode="fixed_notional"` and
`alloc_per_trade=2000`. The frame explicitly supplies `entry_size=1` on each
entry, zero otherwise. Thus:

```text
requested notional = 2000 USD * entry_size
contracts = requested notional / (actual entry fill price * contract_size)
```

`entry_size` is **not** 2,000 contracts or a 2,000-dollar input by itself. Entry
signal sign sets direction; the size column is an unsigned multiplier. There is
no repeated increase of exposure while already holding the same side.

At the actual fill, `level_mode="percent_distance"` binds SL/TP to the actual
entry price: long SL/TP are `fill*(1-d)` and `fill*(1+2d)`; short SL/TP are
`fill*(1+d)` and `fill*(1-2d)`. Because `d` uses known signal-close ATR/close,
this is **not** an exact `ATR * multiplier` dollar stop after an opening gap.
It does not recompute ATR from the future fill bar.

| Setting | Explicit recipe |
|---|---|
| Capital / leverage / contract size | 20,000 USD / 1 / 1. |
| Fee / slippage | One-way 0.0004 / 0 bps; reversal pays both actual legs. |
| Funding | Off, with zero rate. Perpetual price source does not imply funding is modeled here. |
| Maintenance ratio | Modeled 0.005; not a tiered exchange liquidation claim. |
| Quantity/tick rules | Explicit zero step/minimum/tick: unconstrained modeled lots and prices, not historical venue rules. |
| Ambiguous OHLC bar | Existing conservative, stop-first policy; not observed tick chronology. |
| TP gap / stop gap | Existing conservative limit-price TP / worse-open stop convention. |
| Trailing / sessions | No trailing intent or session policy. The supported contract phase is `next_bar`, inert without a trailing value; `none` is rejected by the original Python/Numba engines. |
| Terminal | `close_on_last_bar=False` in both endpoint and execution contract. |

Each qualifying breakout close emits an entry instruction. A same-side
instruction while holding is ignored by the existing engine, not pyramided.
An opposite-side instruction closes the existing side and opens the other at
next-open, subject to the original margin/quantity gates. No-breakout bars do
not close a position. SL/TP can close inside a bar. A subsequent qualifying close
can request re-entry on the following open, including a close after a protective
exit; no separate cooldown or transition-only rule is inserted. `exit_long` and
`exit_short` are explicitly false; there is no technical neutral exit.

There is no automatic final flatten or fold-boundary liquidation. Independent
diagnostics start flat. Final WFO stitches intents and executes **one continuous
original intrabar account**, not compounded or concatenated diagnostic equities.
A held position retains its entry-bound protection across parameter changes;
later intent distances do not amend it. An intent on the last bar has no future
bar to fill. Residual positions are marked by the existing result convention,
not represented as a completed trade or cash realization.

## WFO And Optional Meta

`make_endpoint(mode="off" | "shadow" | "active", ...)` configures the original
`QuantBTEndpoint.walk_forward`, with `target_mode="intrabar"` and an explicit
`intrabar_bracket_rust` execution endpoint. It does not fall back to Numba or a
callback. Required native capability must be admitted by the parent.

| Setting | Example configuration |
|---|---|
| Instrument / data | ETHUSDT 1h by default; caller supplies the admitted snapshot. |
| IS / OOS cadence | Rolling fixed 730 days / monthly. Not two calendar years. |
| Initial split label | Explicit aware `2022-01-01T01:00:00Z`; the parent binds its physical time rights. |
| Horizon | Caller-bounded data; no rows are loaded or discarded by the factory. Approved study uses 2020 through April 2024, with 28 monthly OOS origins and the exact final close/calendar sealed separately. |
| Study | Mode 4, `per_fold_causal`, 128 attempts/fold, seed 731, no early stopping. |
| Sampler | `sampler_config=None`, preserving the existing legacy TPE. No enqueued/warm-start dictionary. |
| Native selector | `is_only_robust`, top fraction 0.10, medoid, epsilon 0.15, minimum cluster 3, `is_subperiods=1`. |
| Scoring | Original endpoint; 365 trading days; scalar/prepared-target shortcuts off. This is the legacy intrabar metric family, not the new native-currency daily-NAV family. |
| Meta | Ridge `ridge_origin_sum_v1`, lambda 10, minimum 12 matured origins, predicted-Q floor -0.10; no learner tuning. |
| Retention | `report_level="minimal"` by default; caller can request `"audit"` for selected controls. No per-trial plot or forced audit replay. |

Minimal caller-owned flow, **not** a study command issued by this recipe:

```python
from examples.q121_public_ta import PARAM_RANGES, generate, make_endpoint

# admitted_market and historical_context are supplied and qualified by the caller.
intent = generate(admitted_market, {"channel_bars": 120, "stop_atr_mult": 2.0})
endpoint = make_endpoint("off")
# Launch only after pilot/resource admission:
# result = endpoint.backtest(data=admitted_market, param_ranges=PARAM_RANGES)

shadow = make_endpoint("shadow")
# result = shadow.backtest(data=admitted_market, param_ranges=PARAM_RANGES,
#                          meta_history=historical_context)
```

Off is the native selector without meta. Shadow observes/fits/ranks when eligible
but preserves the native applied selection; active may change it after existing
guards. History is a caller-owned `MetaHistoryContext`, not a reused global
strategy/model/account. Its identity and honest historical replay clock must be
frozen outside this recipe. Calendar folds alone do not establish maturity;
insufficient compatible origins retain the original fallback. No label quota,
observation/RNG order or unsupported mode is changed here.

## Required Parent Qualification

Before using this source in a long study, the parent supplies independent literal
signal/ATR/sizing oracles, prefix/future-mutation controls, full/minimal-versus-audit
accounting and state-boundary tests, then fixed-candidate runtime/resource pilots.
Admission precedes the approved long study; this document is not a PASS receipt.
The focused qualification module is
[`test_public_ta.py`](../../../tests/financial_wfo_q121163/test_public_ta.py).
It covers literal lagged-channel/ATR readiness, strict entry thresholds,
prefix/future mutation, unsigned unit sizing, finite protection, fresh payloads
and endpoint configurations, and tiny original Python-reference accounts for
actual-fill fixed-notional sizing, next-open timing, unchanged held protection
and no terminal flatten. This does not qualify native execution or retention.
Actual candidate-native minimal/audit accounting, state-boundary controls and
fixed-candidate real-data pilots remain parent-owned gates. No optimizer,
network, native build, harness, long financial study or publication is part of
these focused checks. Importing the example normally loads its declared Python
dependencies; it does not automatically create an endpoint or run a study.

Compare protected variants only when clocks, protection, sizing, constraints and
terminal policy match. An unprotected vectorized target may be a useful separate
control, but lacks bracket stops, same-bar ambiguity and their fill timing. It is
**not parity** for this protected strategy, even if its channel signal is equal.
