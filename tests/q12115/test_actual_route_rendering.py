"""Real public results feed the shared renderer without another execution."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quantbt import ExecutionContract, IntrabarIntentTape, QuantBTEndpoint
from quantbt.viz.domain_views import build_domain_view
from tools.q121_runtime.public15_worker import canonical


def actual_result(route, monkeypatch):
    from tests.families_q12112.support import run
    from tests.families_q12112.funding_calendar import calendar_expiry, carry_round_trip
    from tests.families_q12112.receipt_options import receipt_request

    if route in {"funding", "calendar", "receipt"}:
        request, family = {
            "funding": (lambda: carry_round_trip(financed=True), "spot_perp_cash_carry"),
            "calendar": (lambda: calendar_expiry(roll=True, as_of=44), "calendar_spread"),
            "receipt": (lambda: receipt_request("share", pilot=True), "receipt_debt_hedge"),
        }[route]
        return run(request(), family=family), "financial"
    if route == "options":
        from tools.q121_runtime import public15_cases as cases
        monkeypatch.setitem(cases.ROSTER, "options", (32, "tiny real options render control"))
        case = cases.make_case("options")
        return case.call(), "options"
    if route == "intrabar":
        from tests.test_phase69_rust_intrabar_authority import _frame
        data = _frame([{}, {"high": 110., "low": 94.}, {}])
        intent = IntrabarIntentTape.from_arrays(entry_side=[1, 0, 0], entry_size=[1., 0., 0.],
            stop_value=[.05, np.nan, np.nan], take_profit_value=[.08, np.nan, np.nan])
        endpoint = QuantBTEndpoint.intrabar_bracket_rust(initial_capital=10_000., leverage=3.,
            fee_rate=.0004, use_funding=False, report_level="audit",
            execution_contract=ExecutionContract.intrabar_bracket(close_on_last_bar=True))
        return endpoint.backtest(data=data, intent=intent, symbols=["BTC"]), "intrabar"
    index = pd.date_range("2025-01-01", periods=8, freq="h", tz="UTC")
    close = np.asarray([100., 101., 102., 99., 100., 103., 102., 101.])
    data = pd.DataFrame(dict(open=close, high=close+1., low=close-1., close=close, volume=100.), index=index)
    if route in {"generic", "commands", "reactive"}:
        from quantbt import OrderCommand, OrderSide, OrderType, StrategyContextRequirements

        def order(bar):
            return OrderCommand(timestamp=index[bar], symbol="BTC", qty=1.,
                side=OrderSide.BUY if bar == 0 else OrderSide.SELL,
                order_type=OrderType.MARKET, order_id=f"render-{bar}", reduce_only=bar != 0)

        class Generic:
            def on_bar_close(self, context):
                return (order(context.bar_index),) if context.bar_index in {0, 4} else ()

        class Numeric:
            quantbt_reactive_numeric_v1 = True
            quantbt_requirements = StrategyContextRequirements(market=("close",), account=("equity",),
                positions=("qty",), fills="none", events="none", active_orders="none", context_mode="numeric")

            def on_bar_close(self, context, out):
                if context.bar_index == 0:
                    out.market(0, OrderSide.BUY, 1.)
                elif context.bar_index == 4:
                    out.market(0, OrderSide.SELL, context.position_qty(0), reduce_only=True)

        common = dict(initial_capital=20_000., leverage=3., fee_rate=.0004, use_funding=False,
                      execution_contract="event_lifecycle_v2_next_bar_close")
        if route == "reactive":
            endpoint = QuantBTEndpoint.native_event_strategy(native_backend="rust",
                reactive_kernel_mode="single_pass", reactive_runtime="numeric_every_bar_v1",
                report_level="audit", **common)
            return endpoint.backtest(data=data, strategy=Numeric(), symbols=["BTC"]), "reactive"
        endpoint = QuantBTEndpoint.event_driven(input_mode="orders" if route == "commands" else "strategy",
            backend="rust", profile="audit", **common)
        # Static tape timestamps are activation bars; bar zero is initial state.
        kwargs = {"order_commands": [replace(order(0), timestamp=index[1]),
                                     replace(order(4), timestamp=index[5])]} if route == "commands" else {"strategy": Generic()}
        return endpoint.backtest(data=data, symbols=["BTC"], **kwargs), "event"
    if route.startswith("wfo_mode"):
        from tools.q121_runtime.public15_cases import make_case
        return make_case(route).call(), "wfo"
    if route == "portfolio":
        positions = pd.DataFrame(dict(BTC=[0., 1., 1., 0., 0., 0., 0., 0.],
                                      ETH=[0., -1., -1., 0., 0., 0., 0., 0.]), index=index)
        endpoint = QuantBTEndpoint.portfolio(portfolio_mode="longshort", hedge_type="target_units",
            initial_capital=20_000., leverage=3., fee_rate=.0004, use_funding=False)
        return endpoint.backtest(data={"BTC": data, "ETH": data}, positions=positions), "portfolio"
    endpoint = QuantBTEndpoint.pct_equity(initial_capital=20_000., leverage=3., alloc_per_trade=.1,
        fee=.0008, fee_rate=.0004, use_funding=False, target_runtime="rust")
    signal = pd.Series([0., 1., 1., -1., -1., 0., 0., 0.], index=index)
    return endpoint.backtest(data=data, signal=signal, symbols=["BTC"]), "target"


@pytest.mark.parametrize("route", ("pct", "portfolio", "intrabar", "options", "funding", "calendar", "receipt",
                                   "generic", "commands", "reactive", "wfo_mode1", "wfo_mode4", "wfo_mode5"))
def test_actual_public_route_to_canonical_artists(route, monkeypatch):
    import matplotlib.pyplot as plt

    result, preset = actual_result(route, monkeypatch)
    view = build_domain_view(result, preset=preset)
    if hasattr(result, "equity"):
        before = result.equity.copy(deep=True)
        observed = result.positions.select_dtypes(include=[np.number]).to_numpy()
        if route == "intrabar":
            # An entry and protective exit can both fill inside one bar while
            # every retained bar-end position is flat.
            assert not result.metadata["fills_report"].empty
        else:
            assert np.any(np.isfinite(observed) & (observed != 0.))
    else:
        before = result.native.balance_counts.copy()
        assert result.native.order_execution.original_fill_count > 0
    if hasattr(type(result), "full_report"):
        monkeypatch.setattr(type(result), "full_report", lambda *a, **k: pytest.fail("drawing must not reduce metrics"))
    try:
        for theme in ("light", "dark"):
            first = result.quick_plot(view="canonical", preset=preset, theme=theme, figsize=(14, 9))
            keys = []
            for figure in first.quantbt_pages:
                figure.canvas.draw()
                assert canonical(figure.quantbt_view) == canonical(view)
                keys.extend(axis.quantbt_source_key for axis in figure.axes if axis.get_visible())
                pixels = np.asarray(figure.canvas.buffer_rgba())
                assert pixels.std() > 1.
            assert {panel.key for panel in view.panels} <= set(keys)
            plt.close("all")
    finally:
        plt.close("all")
    if hasattr(result, "equity"):
        pd.testing.assert_series_equal(before, result.equity, check_exact=True)
    else:
        np.testing.assert_array_equal(before, result.native.balance_counts)


def test_actual_public_apf_result_to_canonical_artists(monkeypatch):
    import matplotlib.pyplot as plt
    from quantbt.diagnostics.apf import QuantBTDiagnostics
    from pathlib import Path
    import runpy

    request = runpy.run_path(str(Path(__file__).resolve().parents[2] /
                                "docs/upgrades/q121-14/public_example.py"))["request"]
    service, options, _, _, _ = request(rows=384)
    result = service.apf(**options)
    before = result.to_json()
    view = build_domain_view(result, preset="apf")
    monkeypatch.setattr(QuantBTDiagnostics, "apf", lambda *a, **k: pytest.fail("drawing repeated analysis"))
    try:
        for theme in ("light", "dark"):
            first = result.plot(view="canonical", theme=theme, figsize=(14, 9))
            for figure in first.quantbt_pages:
                figure.canvas.draw()
                assert canonical(figure.quantbt_view) == canonical(view)
                assert np.asarray(figure.canvas.buffer_rgba()).std() > 1.
            plt.close("all")
    finally:
        plt.close("all")
        service.clear()
    assert result.to_json() == before


def test_actual_diagnostics_first_mode5_decision_to_canonical_artists(tmp_path, monkeypatch):
    from pathlib import Path
    import time
    import matplotlib.pyplot as plt
    from quantbt.diagnostics import AccessPolicy, AccessWitness, ResearchDecisionReport
    from quantbt.mode5 import DecisionReport

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "mode5"))
    from public_fixtures import public_setup

    endpoint, frame, ranges, _ = public_setup(tmp_path, trials=8, two_windows=True)
    result = endpoint.backtest(data=frame, param_ranges=ranges)
    wf = result.metadata["walk_forward"]
    metadata = wf["mode5_diagnostics_first"]
    assert metadata["status"] == "SELECTED_REPLAY_VERIFIED"
    decision = DecisionReport.read(metadata, selected_params=wf["best_trial"]["params"])
    start, stop = int(frame.index[0].value), int(frame.index[-1].value) + 3_600_000_000_000
    ready = time.time_ns()
    access = AccessPolicy("renderer-mode5", ("synthetic",), ("mode5-render",), ready, "diagnostic")
    witness = AccessWitness("mode5-render", "synthetic", start, stop, ready)
    report = ResearchDecisionReport.mode5(decision, access=access, witness=witness, source_ref="synthetic-mode5-run")
    before = report.to_json(private=True, detail=True)
    monkeypatch.setattr(QuantBTEndpoint, "backtest", lambda *a, **k: pytest.fail("drawing repeated calibration"))
    try:
        for theme in ("light", "dark"):
            first = report.plot(access=access, theme=theme, figsize=(14, 9))
            keys = []
            for figure in first.quantbt_pages:
                figure.canvas.draw()
                keys.extend(axis.quantbt_source_key for axis in figure.axes if axis.get_visible())
                assert np.asarray(figure.canvas.buffer_rgba()).std() > 1.
            assert "utility" in keys and "independent_oos" in keys
            plt.close("all")
    finally:
        plt.close("all")
    assert report.to_json(private=True, detail=True) == before
