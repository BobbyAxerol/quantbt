# Fast Intrabar Bracket And Fill Replay

Read [conditional execution and portfolio boundaries](conditional_execution.md)
before treating an intrabar signal as a limit entry or portfolio protection.
The bracket family enters at the eligible open. TP/SL order depends on its
declared policy/path; accounting or net-episode win rate cannot establish
observed intrabar chronology.

For a new declared-path experiment, use
[`QuantBTEndpoint.intrabar_bracket_chronological`](ohlcv_execution.md).
It requires OHLC/OLHC, uses post-fee entry admission and ordered maintenance,
and defaults to audit without forced terminal close. The historical examples
below preserve their original factory/default reproduction contract.

For drawdown, compare the sampling clock to the execution clock. See
[the short position example and TWAP limits](conditional_execution.md#minute-risk-and-scheduled-entries).

### First mark and maintenance

For new chronological bracket entries and native multi-TP, the proposed
fill must pass initial margin and survive the Open mark after fees and
execution slippage. An account at or below maintenance on that first
mark rejects the entry before posting its fee. A previously accepted
position can still liquidate on a later price move, opening gap or
funding debit. A reversal's closing fill remains committed even if
the new exposure fails admission.

For example, 0.3 units at 100 with multiplier 1 and a modeled 12.5%
maintenance ratio require 3.75 maintenance. With leverage 10 and no
costs, exactly 3.75 rejects the new entry. A representable balance
strictly above 3.75 survives a flat price path. This synthetic boundary
deliberately makes maintenance more restrictive than initial margin.
When comparing older runs, check rejected entries as well as liquidation
counts. An older build could admit and immediately liquidate this entry.

Optional meta-enabled WFO uses the existing financial endpoint through
`QuantBTEndpoint.walk_forward(execution_endpoint=financial, target_mode="intrabar", ...)`.
The [stable typed call and fold-account contract](meta_selection/EXECUTION_WFO.md)
and [E06 qualification](meta_selection/QMSE06_REPORT.md) cover bounded intent/
session, Mode 4/per_fold_causal, original raw measurements and exact accounting.
Core/native 1.1.2/0.4.3 are locally prepared, not published by that certificate.
Meta stays opt-in; this does not alter standalone execution or certify a
strategy's market edge.

Phase 31 adds a strict single-symbol intrabar route for alphas that previously
mixed signal generation and exit-price simulation in notebook code.

The goal is not to make OHLC bars pretend to be tick data. The goal is to make
the exact assumptions explicit, deterministic, fast, and auditable.

## Fast Kernel

```python
from quantbt import QuantBTEndpoint

bt = QuantBTEndpoint.intrabar_bracket(
    initial_capital=20_000,
    leverage=5,
    fee_rate=0.0002,      # one-way
    slippage_bps=1.0,
    tick_size=0.01,
    use_funding=False,
    close_on_last_bar=True,
    report_level="audit",
)

result = bt.backtest(
    data=df,
    signal_col="entry_signal",
    symbols=["ETHUSDT"],
    intent_cols={
        "stop_value": "sl_pct",
        "take_profit_value": "tp_pct",
        "trailing_value": "trail_pct",
        "exit_long": "exit_long",
        "exit_short": "exit_short",
    },
)

fills = bt.fills_report
result.show_metrics()
```

## Required Data

`data` must be a strict single-symbol OHLCV frame:

```text
DatetimeIndex or timestamp column
open
high
low
close
volume optional
```

Strict means no silent sorting, deduplication, or high/low fallback. The engine
should not “repair” an execution-sensitive tape because that can hide data
leakage and timestamp mistakes.

## Intent Columns

The minimal signal is a signed entry size:

```text
+1.0 -> open long one unit on next bar open
-1.0 -> open short one unit on next bar open
 0.0 -> no new entry
```

Optional intent columns:

```text
stop_value
take_profit_value
trailing_value
exit_long
exit_short
```

`level_mode="percent_distance"` is the default. Under this mode `0.02` means a
2 percent distance from entry price. `price_distance` and `absolute_price` are
available when the strategy emits price distances or absolute levels.

For single-target chronological brackets, use `NaN` for an absent
trailing update. A zero or negative distance also skips the update.
Validate positive distances in the strategy if protection is mandatory.
For a long with Close 105, a price-distance update of 2 sets a stop at
103 for the following bar when no prior stop is active. An update of
−1 leaves that position without a new stop. This setting cannot model
a trailing stop that continuously follows intrabar highs and lows.

With `qty_step=0` the single-target route permits fractional quantities.
For example, a requested 1.5 units stays 1.5 with no other constraints
and rounds down to 1 with `qty_step=1`. Supply the instrument's actual
lot grid for venue simulations. Native multi-TP requires positive
quantity and price steps.

Legacy `technical_exit` is still accepted for compatibility and maps to both
long and short exits. New alphas should emit `exit_long` and `exit_short`, so an
exit signal cannot accidentally close the wrong side.

Sizing options:

```text
units
fixed_notional
pct_equity
risk_per_trade
```

After sizing, the same shared quantity constraints used by the event and
portfolio backends are applied: `qty_step`/`lot_size`/`slot_size`, `min_qty`,
and `min_notional`. If `tick_size` is provided, entry, stop, take-profit, and
trailing prices are quantized conservatively to the exchange tick.
Protective comparisons treat binary encodings within two floating-point
steps and one hundred-millionth of a declared tick as the same touch.
This preserves inclusive trigger semantics at decimal tick boundaries.
For example, on a 0.001 grid a stored chronological TP at 68123.002
cannot be hit by 68123.001. The price-grid conversion uses integer
decimal factors when representable, including for percentage and
distance offsets. The legacy TP exit retains its historical second
rounding. Use the chronological bracket for new path-sensitive tests.
[Lot and margin examples](ohlcv_execution.md#decimal-lots-and-exact-touches).

### Fixed-Notional Units And Zero-Fill Diagnostics

`entry_size` is a **multiplier**, not currency, in `fixed_notional` mode:

```text
notional = alloc_per_trade * abs(entry_size)
quantity = notional / (actual_entry_fill_price * contract_size)
```

For a $2,000 order, set `alloc_per_trade=2000` on the endpoint and
`entry_size=1` on each entry intent. Alternatively use `alloc_per_trade=1`
and a currency-valued `entry_size=2000`; do not mix the two conventions.
The legacy allocation default is $100,000: `entry_size=2000` without an
explicit allocation requests $200,000,000, not $2,000. Margin rejection then
correctly produces no fills. Sizing semantics remain identical in the Python
oracle, Numba, Rust and prepared runners.

Stamp intent on the **signal close bar**; the engine executes it at the next
open. Do not shift it again. Explicit event command tapes instead contain the
effective execution timestamp. Optional arrays such as `stop_value` must cover
the full tape: use `np.full(len(side), 0.013)`, not a bare scalar.

Inspect `result.metadata["fill_count"]`, `rejected_count`, `sizing` and the
audit `fills_report`. Legacy `num_trades` counts position transitions including
the initial position row; a flat single-symbol run can report 1. It is not an
executed fill or completed-trade counter. This compatibility metric is not
redefined by the diagnostic. A stop/TP can flatten a position while the alpha's
side remains unchanged; a transition-only adapter will not re-enter until the
next side transition. That is the adapter's declared behavior, not a lost fill.

Run the public BTC/ETH/SOL-like 92-day reproduction without private alpha code:

```bash
python -m examples.intrabar_bracket_diagnostic --days 92
```

## Execution Semantics

The engine uses this timing:

```text
entry signal known at close[t]
entry fills at open[t + 1]
stop and TP evaluated inside bar t + 1 using high/low
technical exit fills at open[t + 1]
trailing stop updates after the bar close
reversal = close old position + open new position
```

Same-bar stop/TP ambiguity is resolved conservatively by default. For a long,
if both stop and take-profit are touched in the same OHLC bar, the stop wins.
For a short, the same conservative loss-first rule applies.

Gap stops fill at the open when the open is worse than the trigger. Take-profit
uses limit-style behavior by default.

The candidate adds the opt-in contract
`ExecutionContract.intrabar_bracket_chronological(same_bar_policy=...)` to the
existing reference, compiled Numba (scalar/session) and explicit Rust routes. An explicit `OHLC_PATH` or
`OLHC_PATH` is mandatory. It uses post-entry-fee admission, checks genuine
opening maintenance before ordinary exits, rechecks after funding, and orders
maintenance/SL/TP by first passage along the declared path (risk first at ties).
Risk is evaluated up to the first protective price on each segment. For
example, one long unit bought at 100 with 19 cash, no fees and 10% maintenance
has equity 9 at 90, exactly equal to maintenance. A stop at 90 loses that
tie to liquidation even if the price later reaches 79. Earlier builds could
report a stop instead on the longer segment. Rerun threshold-sensitive
studies with the corrected core and native pair and a fresh Numba cache.
[Resolution and maintenance tests](../tests/q12116/test_resolution_chronology.py)
cover both sides and the next representable cash amount above the tie.

For a declared lot grid, the chronological route values the committed
lot count for entry fees, initial margin, funding, price changes and exits.
For example, three lots of 0.1 at 100 have notional 30. At leverage 32
and a fee rate of 1/32, cash 1.875 exactly covers the fee and initial
margin. Equality at maintenance still triggers liquidation when enabled.
For market prices the reconciliation window is at most two upward ULPs
of the grid level and at most 1e-8 of a tick. Outside that window buys
round up and sells round down. See the [boundary tests](../tests/q12116/test_intrabar_economic_frontiers.py).
Valuations use binary64 if the decimal factors exceed the reconstruction
limits. Prices, rates, changes and account balances retain binary64 precision.

Chronological intrabar runs carry forward the rounding remainder of
equity postings. For example, 2,048 fees of 1/16,384 cost 0.125 in
total even if each subtraction alone would leave the reported NAV
unchanged. Position sizing and admission use the updated account.
Re-run long studies near admission thresholds with a fresh Numba
cache and matching core and native builds. See the
[long-run Decimal checks](../tests/q12116/test_long_ledger_decimal.py).

The Rust route requires `native_intrabar_ordered_risk_v1` schema1 and rejects
older wheels before execute. Numba executes this single-TP contract with actual
nopython kernels; multi-TP remains explicitly unsupported there. The legacy
`intrabar_bracket_v1` default remains unchanged for
reproduction; agreement with it is not proof of chronological margin correctness.
This is a modeled last-price gross-cross/netting convention, not exchange
liquidation or observed tick order. Current qualification is recorded in the
[P0 report](upgrades/q121-16/INTRABAR_ORDERED_RISK_REPORT.md) and
[compiled continuation](upgrades/q121-16/INTRABAR_NUMBA_CHRONOLOGY_REPORT.md):
matched account/retention/prepared controls and full cold readbacks are qualified locally. That does not certify
whole WFO or the final installed core artifact pair.

The reference endpoint preserves the oracle's `result.liquidated` and
`result.liquidation_bar` on the common result surface, including `False/-1`
when liquidation did not occur. These agree with its metadata and actual fill
trace; projecting them does not rerun execution or change the liquidation model.

Explicit `ohlc_path` and `olhc_path` start at the open. If exactly one carried
protection is crossed there, including equality, it wins before later high/low
touches. Stops still use worse-open pricing and declared slippage/tick rules;
TP still uses the declared conservative limit or open-improvement gap policy.
If neither or both protections cross at the open, the existing named H/L
priority applies. Conservative/stop-first/TP-first defaults are unchanged.
The ambiguity flag continues to record whole-bar dual touches, even when an
explicit named path resolves their order. This is a modeled path, not observed
tick chronology or an OKX venue guarantee. The candidate correction changes
explicit named-path gap outcomes; affected native/compiled/installed paths
require fresh qualification before release. See the
[source admission](upgrades/q121-16/INTRABAR_NAMED_OPEN_SOURCE_ADMISSION.md).

## Report Levels

| Level | Best use | Fill ledger |
|---|---|---|
| `minimal` | optimizer and WFO loops | no |
| `standard` | notebooks and normal services | no |
| `audit` | migration/certification/debugging | yes |

`audit` on the Numba route runs a deterministic second pass. The first pass
computes accounting; the second pass materializes sparse fill arrays sized
exactly to the observed fill count. The audit path asserts accounting parity
with the first pass.

## Explicit Rust Intrabar Authority

The optional `intrabar_bracket_rust()` endpoint runs the frozen bounded
single-symbol OHLC contract in one typed Python-to-Rust call. It is an explicit
route, not an `auto` promotion and not a replacement for the Numba path.

```python
bt = QuantBTEndpoint.intrabar_bracket_rust(
    initial_capital=20_000,
    leverage=5,
    fee_rate=0.0002,
    slippage_bps=1.0,
    use_funding=True,
    report_level="audit",
)
result = bt.backtest(data=df, signal_col="entry_signal", symbols=["ETHUSDT"])
```

It owns entry timing, bracket resolution, gap behavior, trailing state,
technical exits, optional session rules, EOD flattening, funding, margin,
liquidation, and a bounded SoA audit buffer. The normal result/report helpers
work after the cold-path adapter creates `BacktestResultV2`. In audit mode,
`fills_report` includes `ambiguity_flag` and `same_bar_policy_id`.

The public endpoint accepts `minimal`, `standard`, and `audit`. A native scalar
`score` request exists for controlled prepared/batch infrastructure but does
not create a report object and is intentionally not exposed as a public result
level. Conservative, stop-first, TP-first, OHLC-path, and OLHC-path ambiguity
policies are supported. `reject_ambiguous` and `lower_timeframe_required` fail
closed; use the Python reference for the former or provide a smaller tape for
the latter. The exact contract is
[`contracts/intrabar_contract_v1.json`](../contracts/intrabar_contract_v1.json).

## Python Oracle

```python
ref = QuantBTEndpoint.intrabar_bracket_reference(
    initial_capital=20_000,
    leverage=5,
    fee_rate=0.0002,
    slippage_bps=1.0,
)
ref_result = ref.backtest(data=df, signal_col="entry_signal")
```

Use the reference route to inspect behavior when migrating an alpha. Use the
Numba route for real sweeps after parity tests pass.

## Session-Aware Reference Mode

Phase 31H adds optional session execution state to the Python reference route.
It is for intraday alphas whose order eligibility depends on the trading
session, while the strategy still emits compact entry/exit intent.

```python
from quantbt import (
    EntryPositionPolicy,
    IntrabarSessionTape,
    ProtectiveExitReentryPolicy,
    QuantBTEndpoint,
    SessionExecutionPolicy,
)

session_policy = SessionExecutionPolicy(
    entry_position_policy=EntryPositionPolicy.FLAT_ONLY,
    max_long_entries_per_session=3,
    max_short_entries_per_session=1,
    protective_exit_reentry_policy=ProtectiveExitReentryPolicy.SUPPRESS_SIGNAL_BAR,
)

session_tape = IntrabarSessionTape.from_index(
    df.index,
    timezone="Asia/Ho_Chi_Minh",
    session_key="local_date",
    entry_windows=(("08:45", "11:30"), ("13:00", "14:20")),
    force_flat_time="14:20",
)

bt = QuantBTEndpoint.intrabar_bracket_reference(
    initial_capital=20_000,
    leverage=5,
    fee_rate=0.0002,
    slippage_bps=1.0,
    session_policy=session_policy,
)

result = bt.backtest(
    data=df,
    signal_col="entry_signal",
    session_tape=session_tape,
    intent_cols={
        "stop_value": "sl_pct",
        "take_profit_value": "tp_pct",
        "exit_long": "exit_long",
        "exit_short": "exit_short",
    },
)
```

When `session_policy=None`, existing intrabar reference and fast-kernel behavior
is unchanged. When a session policy is supplied, `session_tape` is required.

Certified Phase 31H primitives:

```text
session reset
time-window entry blocking
EOD force-flat at open
flat-only / no implicit reversal
per-session long/short entry quotas
stale signal cancellation across session boundaries
protective-exit re-entry suppression
```

Phase 31I adds a separate fast Numba session kernel. The existing non-session
kernel remains unchanged; QuantBT dispatches once before execution:

```text
no session policy -> intrabar_bracket_v1
session policy    -> intrabar_session_bracket_v1
```

Use `intrabar_bracket_reference(...)` as the readable oracle for new session
semantics, then use `intrabar_bracket(...)` for Numba sweeps or
`intrabar_bracket_rust(...)` for the explicit whole-tape Rust route after
parity checks pass.
Prepared runners also include `session_policy` and `session_tape_signature` in
their frozen profile metadata to avoid cache reuse across different session
contracts.

## Prepared Runner

```python
runner = bt.prepare_intrabar(data=df, symbols=["ETHUSDT"])
result = runner.run(intent, report_level="minimal")
audit = runner.run(intent, report_level="audit")
```

The prepared runner caches strict OHLCV arrays, timestamps, funding arrays,
quantity constraints, validation certificate, data signature, and frozen profile
metadata. Use this in WFO/Optuna loops where market tape is fixed and only the
intent changes.

The candidate uses `quantbt.intrabar.prepared_financial.v2` for Python prepared
profile identity. The complete execution contract and preparation config are
bound, not just market/account fields. Changing financial config, active funding
values/index, configured clocks or runner-owned contract/session policy requires
fresh preparation and fails before execution. Old serialized/unbound handles
also require fresh preparation. `profile_metadata` is an inspection projection;
editing it or a previous result cannot change the authoritative binding. Output
retention overrides remain allowed. Native request IDs are not changed by this
Python profile version. Active Series funding-config validation hashes the full
Series, so its per-run cost must be budgeted rather than called constant-time.

With `QuantBTEndpoint.intrabar_bracket_rust(...)`, the same runner additionally
owns one validated native market handle and its UTC timestamp index. Each new
intent is still normalized, shape-checked, and lowered to a fresh authoritative
Rust request fingerprint, but QuantBT does not repeat the Python content digest
or retain a cache entry for that one-shot candidate. Normal `.backtest(...)`
keeps its content-addressed validation behavior. `minimal` and `standard` keep
the ordinary result paths; `audit` adds only the bounded fill/ambiguity ledger.
The prepared handle remains valid if its cache releases unrelated references,
so a runner has a clear immutable-market lifetime rather than relying on a
global cache. See the matched [Phase 77 benchmark](../benchmarks/native_event/results/phase77_native_performance_closure.md).

Funding events must align exactly to a market bar timestamp for
`POSITION_AT_EVENT` certification. Mid-bar funding events are rejected rather
than approximated from the end-of-bar position.

Timestamp semantics must also be explicit. The default
`bar_timestamp_semantics="close"` means each OHLC timestamp labels the bar
close, so funding is applied after intrabar execution on the remaining close
position. For common crypto feeds whose OHLC timestamp labels the bar open,
pass `bar_timestamp_semantics="open"`; funding is then applied after open-gap
marking and before pending orders at `open[t]`.

## Fill Replay

```python
bt = QuantBTEndpoint.fill_replay(initial_capital=20_000, leverage=5)
result = bt.backtest(data=df, fill_replay=fills_df, symbols=["ETHUSDT"])
```

`fills_df` must contain:

```text
bar_index
side
qty
price
sequence optional
fee optional
```

The default FillReplay V1 path is Level 1 certification: accounting is tested,
but fill generation is still owned by the alpha or external system that
produced the tape. For an explicit Rust-owned linear gross-cross account with
multi-symbol funding, margin, liquidation, and canonical V2 trace evidence,
request `accounting_backend="rust_v2"` and follow [Linear Accounting And
FillReplay V2](contracts/v1_1_linear_accounting_fill_replay_v2.md).

## What This Does Not Claim

- It is not tick or L2 order-book simulation.
- It is not a multi-symbol cross-margin intrabar engine.
- It is not the DCA/grid state machine.
- It does not claim portfolio, arbitrage, grid, DCA, options, or shared
  cross-margin intrabar correctness.
- It does not make a look-ahead alpha valid.

For those cases, use native event or Nautilus package validation.
