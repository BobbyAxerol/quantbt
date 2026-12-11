"""Exercise target supersession after an actual partial fill on a shared account."""

import numpy as np
import pandas as pd
import pytest

from quantbt import AccountConfig, ChronologicalOHLCV1, CloseIngressOHLCV1, QuantBTEndpoint
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.owned_protection import OwnedProtectionV2
from quantbt.core.portfolio_conditional import PortfolioConditionalV1


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("clock,ingress", ((ChronologicalOHLCV1, "OPEN"), (CloseIngressOHLCV1, "CLOSE")),
                         ids=("v4", "v5"))
def test_supersession_retires_only_the_old_entry_leaves_and_keeps_actual_protection(backend, clock, ingress):
    closed = pd.date_range("2026-01-01", periods=6, freq="min", tz="UTC").as_unit("ns")
    opened = tuple(map(int, (closed - pd.Timedelta(minutes=1)).asi8))
    flat = (100., 100., 100., 100.)
    touches_bid = (100., 100., 94.75, 100.)
    bars = {
        "A": (flat, flat, touches_bid, flat, (100., 104.75, 100., 100.), (100., 106., 94.75, 100.)),
        "B": (flat, flat, flat, flat, touches_bid, flat),
    }
    data = {symbol: pd.DataFrame(rows, index=closed, columns=["open", "high", "low", "close"]).assign(volume=100.)
            for symbol, rows in bars.items()}
    targets = pd.DataFrame({"A": [2., 2., 0., 0., 0., 0.], "B": [1.] * len(closed)}, index=closed)
    # The two entry bids stand at 95. A's first touch can fill only one lot.
    capacity = CandleFillCapacityV1(((0., 0.),) + ((1., 1.),) * (len(closed) - 1))
    spec = PortfolioConditionalV1(
        clock(opened, "OHLC", fill_capacity=capacity),
        OwnedProtectionV2(.10, .10, adopt_inventory=True, allow_reversal=True),
        limit_offset_pct=.05,
    )
    result = QuantBTEndpoint.portfolio(
        backend="native_event", native_backend=backend, portfolio_execution=spec,
        account=AccountConfig(1000., leverage=2.), fee_rate=.001, slippage_bps=0.,
        qty_step=1., use_funding=False, report_level="audit",
    ).simulate(data=data, positions=targets, symbols=["A", "B"])

    assert result.metadata["native_event_backend_resolved"] == backend
    assert result.metadata["candle_fill_capacity_v1"]["consumed_total_per_symbol"] == (2., 1.)
    assert not result.liquidated
    entry_a, protected_exit, entry_b = result.fills
    assert [(f.timestamp, f.symbol, f.signed_qty, f.metadata["phase"]) for f in result.fills] == [
        (closed[2], "A", 1., "PATH"), (closed[4], "A", -1., "PATH"), (closed[4], "B", 1., "PATH"),
    ]
    assert [entry_a.price, protected_exit.price, entry_b.price] == pytest.approx([95., 104.5, 95.])
    assert [entry_a.fee, protected_exit.fee, entry_b.fee] == pytest.approx([.095, .1045, .095])
    assert entry_a.order_id == "portfolio-target-0-A"
    assert protected_exit.metadata["parent_order_id"] == entry_a.order_id
    assert protected_exit.metadata["owned_protection_role"] == "tp"
    assert entry_b.order_id == "portfolio-target-0-B"

    lifecycle = result.metadata["chronology_lifecycle_v1"]
    canceled_a = lifecycle.query("order_id == 'portfolio-target-0-A' and event_name == 'cancel'")
    assert canceled_a["timestamp"].tolist() == [closed[3]]
    assert canceled_a["phase"].tolist() == [ingress]
    assert canceled_a["lifecycle_order_status"].tolist() == ["CANCELED"]
    outcomes = result.metadata["chronological_command_outcomes_v1"].set_index("order_id")
    assert tuple(outcomes.loc[entry_a.order_id, ["fill_qty", "cancelled_qty", "working_qty"]]) == (1., 1., 0.)
    assert tuple(outcomes.loc[entry_b.order_id, ["fill_qty", "cancelled_qty", "working_qty"]]) == (1., 0., 0.)
    assert outcomes.loc["portfolio-target-2-A", "fill_qty"] == 0.

    # The new flat target's 105 limit is only touched after the original TP
    # has already flattened A. Neither stale A order may open fresh inventory.
    assert result.positions.to_numpy().tolist() == [[0., 0.], [0., 0.], [1., 0.], [1., 0.], [0., 1.], [0., 1.]]
    np.testing.assert_allclose(result.equity, [1000., 1000., 1004.905, 1004.905, 1014.2055, 1014.2055],
                               rtol=0., atol=1e-9)
    inventory = result.metadata["strategy_inventory_v1"]
    assert {(row["strategy_id"], row["symbol"]): row["quantity"] for row in inventory["rows"]} == {
        ("portfolio", "A"): 0., ("portfolio", "B"): 1.,
    }
    assert inventory["total_net_pnl"] == pytest.approx(14.2055)
