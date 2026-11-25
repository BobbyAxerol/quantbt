# Choosing an OHLCV execution model

Use the chronological constructors for a new ordered-bar experiment. They
select the existing account owners with explicit path assumptions and audit
retention. They do not infer ticks or order-book liquidity from candles.

```python
from quantbt import QuantBTEndpoint, ChronologicalOHLCV1

# The data index labels bar closes. Supply actual UTC openings independently;
# never infer a constant interval across gaps without a declared data contract.
chronology = ChronologicalOHLCV1(opening_ns=tuple(opening_ns), path="OLHC")
event = QuantBTEndpoint.event_driven_chronological(
    chronology=chronology, input_mode="orders", backend="python",
    initial_capital=20_000,
)
result = event.simulate(data=bars, order_commands=commands, symbols=["SYNTH"])

bracket = QuantBTEndpoint.intrabar_bracket_chronological(
    path="OLHC", backend="rust", initial_capital=20_000,
)
result = bracket.backtest(data=bars, signal_col="entry_signal", symbols=["SYNTH"])
```

`OHLC` and `OLHC` are alternative modeled paths, not observations. They can
produce different stop/TP and liquidation outcomes. Compare declared scenarios
when sequence uncertainty matters. Event chronology currently uses last-price
risk, gross-cross/net inventory and full eligible quantity, not venue mark tiers
or an available-volume/queue model. Funding remains at its declared boundary.

The bracket constructor uses post-entry-fee initial-margin admission and checks
maintenance/protection in path order. It does not force a terminal exit by
default; request `close_on_last_bar=True` only when that is your experiment.
Reference/Numba/Rust remain separate explicitly selected backends. Multi-TP and
net-outcome reporting require the selected backend's actual capabilities.
The event constructor defaults to Python; Rust is an explicit capability-gated
choice, not a speed promise. Existing legacy constructors/contract IDs retain
their historical financial conventions.

Audit retention now supplies automatic closed-position net reporting on the
qualified Python event, reference/Numba bracket and Rust routes. For example:

```python
from quantbt import ChronologicalOHLCV1, QuantBTEndpoint

event = QuantBTEndpoint.event_driven_chronological(
    chronology=ChronologicalOHLCV1(opening_ns=opening_times, path="OLHC"),
    input_mode="orders", backend="rust", initial_capital=20_000,
)
bracket = QuantBTEndpoint.intrabar_bracket_chronological(
    path="OLHC", backend="rust", initial_capital=20_000,
)
```

`opening_times` is the immutable tuple of actual UTC nanosecond bar opens;
event data timestamps are closes. Choose the scenario rather than assuming
OLHC was the observed market path. Python chronological event and reference/Numba
bracket sources bind actual committed fill/fee/funding facts to every retained
account mark. Missing, truncated or unsupported facts remain unavailable.
The [accounting guide](outcome_accounting.md) describes scope, carry-in,
correction and explicit asynchronous action authority.

`closed_outcomes_v1` reports profitable completed **net position episodes**,
not profitable bars, fill count or TP count. Partial exits with a runner remain
open. Synchronous campaign metrics require the recorded action roster; pending
settlement/repayment is not completion. Missing source/cost/scope authority is
unavailable; zero closed support means undefined win rate. A path alone cannot
supply this authority: audit facts and successful reconciliation are required.

See the [current matrix](upgrades/q121-16/OHLCV_EXECUTION_MATRIX.md),
[execution clocks](contracts/v1_1_execution_clock.md),
[intrabar assumptions](fast_intrabar.md) and
[candidate migration](upgrades/q121-16/migration.md).
