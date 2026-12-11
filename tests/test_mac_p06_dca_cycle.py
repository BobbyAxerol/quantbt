"""Installed P06-01 fixture for public Python V4 DCA cycle retirement."""

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, DcaGridSpec, OrderSide, QuantBTEndpoint


SYMBOL = "BTCUSDT-PERP.BINANCE"
PACKAGE = "mac-p06-dca-cycle"
INDEX = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
OPENING = tuple(map(int, (INDEX - pd.Timedelta(hours=1)).as_unit("ns").asi8))
ENTRY_BAR = 2


def _bars(entry_close):
    return pd.DataFrame(
        {
            "open": [100., 100., 100., 100., 100.],
            "high": [100., 100., 104., 100., 100.],
            "low": [100., 100., 98., 98., 98.],
            "close": [100., 100., entry_close, 100., 100.],
            "volume": [1000.] * len(INDEX),
        },
        index=INDEX,
    )


@pytest.mark.parametrize(
    "path, expected_fills, realized_pnl",
    (
        ("OHLC", [(1., 100.), (-1., 103.)], 3.),
        ("OLHC", [(1., 100.), (1., 99.), (-2., 103.)], 7.),
    ),
)
def test_public_python_v4_dca_cycle_never_reopens_after_actual_flat(
    path, expected_fills, realized_pnl,
):
    capital = 1000.
    endpoint = QuantBTEndpoint.native_event_dca_grid(
        spec=DcaGridSpec(
            symbol=SYMBOL,
            entry_timestamp=INDEX[ENTRY_BAR],
            side=OrderSide.BUY,
            package_id=PACKAGE,
            cycle_policy="cancel_pending_on_exit_v1",
            entry_price=100.,
            base_qty=1.,
            safety_order_count=1,
            safety_qty=1.,
            step_pct=.01,
            take_profit_price=103.,
            stop_loss_price=95.,
        ),
        execution_contract=ChronologicalOHLCV1(OPENING, path),
        native_backend="python",
        initial_capital=capital,
        use_funding=False,
        fee_rate=0.,
        report_level="audit",
    )

    # Reuse the endpoint and package ID. Entry-bar Close is only known after
    # matching these path points and cannot change the declared ladder.
    for entry_close in (100., 102.):
        result = endpoint.simulate(data=_bars(entry_close))
        assert [(fill.signed_qty, fill.price) for fill in result.fills] == expected_fills
        assert [fill.timestamp for fill in result.fills] == [INDEX[ENTRY_BAR]] * len(expected_fills)
        assert result.equity.tolist() == [capital, capital, *([capital + realized_pnl] * 3)]
        assert result.positions.iloc[:, 0].tolist() == [0.] * len(INDEX)
        assert result.fees.sum() == 0.
        assert not result.liquidated
        assert result.metadata["package_metadata"]["reference_price_source"] == "explicit_predeclared"
        assert result.metadata["fill_group_lifecycle_v1"]["closed_groups"] == [(SYMBOL, PACKAGE)]

        if path == "OHLC":
            # The resting 99 order must be canceled by the 103 exit before
            # this bar's low 98 or either following low has a chance to fill it.
            orders = result.metadata["command_report"]
            safety = orders.loc[(orders["side"] == OrderSide.BUY.value) & orders["parent_order_id"].notna()]
            safety_order_id, = safety["order_id"]
            assert safety["lifecycle_order_status"].tolist() == ["CANCELED"]
            assert safety["fill_qty"].tolist() == [0.]
            events = result.metadata["order_events"]
            canceled = events.loc[
                (events["target_order_id"] == safety_order_id) & (events["event_name"] == "cancel")
            ]
            assert canceled["timestamp"].tolist() == [INDEX[ENTRY_BAR]]
