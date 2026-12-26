"""AG-R025: Independent audit of Nautilus margin observation (incl. Codex REVIEW_FAIL / Claude REJECTED fixes).

Independent hand calculations (ETHUSDT-PERP.BINANCE and SOLUSDT-PERP.BINANCE, taker 0.04% = 0.0004,
maker 0.02% = 0.0002, capital 1000, leverage 10, maintenance 5%, use_funding=False):

1. Single-symbol long/short (signal, orders, bracket, dca):
   - Short 50 @ 100, fee 2.00 -> P=114: eq 298.00 > MM 285.00 (no breach); P=115: eq 248.00 <= MM 287.50 (breach).
   - Long 50 @ 100, fee 2.00 -> intrabar wick low=60, close=100: unobserved at close, no warning.
   - Exact grid tick: 50 long @ 100, fee 2.00 -> P=84.25: eq 210.50 <= MM 210.625 (breach); P=84.26: eq 211.00 > 210.65 (ok).
   - Exact IM equality control: eq == gross / leverage is NOT a shortfall (<); eq < gross / leverage IS a shortfall.
   - Exact MM equality control: eq == gross * maintenance_ratio IS a breach (<=).
2. Reversal (units * before < 0 with |units| < |before|):
   - Long 60 -> short -40 triggers initial_margin_shortfall_at on the reversal bar even though |40| < |60|.
3. Growth below 1e-12:
   - observe_margin with units 1.0 -> 1.0 + 1e-13 (no fixed 1e-12 floor) MUST detect growth.
4. Contract multiplier (0.1 and 10.0):
   - gross = |units * mark * multiplier|; 10 units @ 100 with equity 100 at 10x:
     * multiplier 0.1 -> gross 100, IM 10, MM 5 -> safe!
     * multiplier 10.0 -> gross 10000, IM 1000, MM 500 -> BOTH shortfall and breach!
5. Missing / NaN marks and equity:
   - NaN mark while holding a position MUST populate unobserved_mark_at and emit a warning (never silent/safe).
   - NaN mark when flat (units == 0) MUST NOT populate unobserved_mark_at or warn.
6. Multi-symbol portfolio / basket / arbitrage (bypass_risk=False):
   - portfolio MM-only breach: initial_margin_admission == 'portfolio_market_targets', reject_on_insufficient_margin True,
     warning says maintenance liquidation is NOT enforced and does NOT claim initial margin is unenforced,
     and does NOT contain the overstated phrase 'would not occur'.
   - basket & arbitrage (basis, stat_arb_pair) run portfolio_close_admission and refuse oversized orders.
7. Support matrix matches actual admission behavior across all 7 generic Nautilus routes.
"""
from __future__ import annotations

from types import SimpleNamespace
import warnings

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    ArbExecutionPolicy,
    ArbitrageLeg,
    BasisArbitrageSpec,
    BasketLegSpec,
    BasketSpec,
    BracketOrderSpec,
    DcaGridSpec,
    HedgePolicy,
    HedgePolicyKind,
    OrderIntent,
    OrderSide,
    OrderType,
    PackageExecutionKind,
    QuantBTEndpoint,
    SizingPolicy,
    SizingPolicyKind,
    StatArbPairSpec,
    TimeInForce,
)

pytest.importorskip("nautilus_trader")

ETH = "ETHUSDT-PERP.BINANCE"
SOL = "SOLUSDT-PERP.BINANCE"
HOURS = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h", tz="UTC")
ACCOUNT = dict(initial_capital=1_000.0, leverage=10.0, maintenance_ratio=0.05, use_funding=False)


def _bars(rows):
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=HOURS).assign(volume=1e6)


def _flat_bars(price):
    return _bars([(price,) * 4] * len(HOURS))


def _warn_capture(fn):
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        result = fn()
    margin_warnings = [
        w for w in seen
        if ("nautilus" in str(w.message).lower() and ("margin" in str(w.message).lower() or "liquidation" in str(w.message).lower()))
    ]
    return result, margin_warnings


def _synthetic_result(units, closes, equity, symbols=("X",)):
    idx = pd.date_range("2026-02-01T06:00Z", periods=len(equity), freq="h", tz="UTC")
    pos_df = pd.DataFrame({f"Position_{s}": u for s, u in zip(symbols, units, strict=True)}, index=idx, dtype=float)
    cls_df = pd.DataFrame({f"Close_{s}": c for s, c in zip(symbols, closes, strict=True)}, index=idx, dtype=float)
    eq_s = pd.Series(equity, index=idx, dtype=float)
    return SimpleNamespace(symbols=list(symbols), positions=pos_df, closes=cls_df, equity=eq_s)


def _run_single(route, units, side, closes, lows=None, capital=1_000.0):
    rows = []
    for i, c in enumerate(closes):
        lo = lows[i] if lows is not None else min(c, closes[max(i - 1, 0)])
        hi = max(c, closes[max(i - 1, 0)])
        rows.append((closes[max(i - 1, 0)], hi, lo, c))
    data = _bars(rows)
    acct = dict(initial_capital=capital, leverage=10.0, maintenance_ratio=0.05, use_funding=False)
    sign = 1.0 if side == OrderSide.BUY else -1.0
    if route == "signal":
        return _warn_capture(lambda: QuantBTEndpoint.nautilus_validation(
            alloc_per_trade=units * 100.0, **acct
        ).simulate(data=data, symbols=[ETH], signal=pd.Series([0.0, sign, sign, sign, sign], index=HOURS)))
    if route == "orders":
        intent = OrderIntent(
            timestamp=HOURS[1], symbol=ETH, side=side, order_type=OrderType.MARKET,
            qty=units, tif=TimeInForce.IOC, tag="r025",
        )
        return _warn_capture(lambda: QuantBTEndpoint.orders(backend="nautilus", **acct).simulate(
            data=data, symbols=[ETH], orders=[intent]
        ))
    if route == "bracket":
        tp, sl = (200.0, 10.0) if side == OrderSide.BUY else (10.0, 200.0)
        spec = BracketOrderSpec(symbol=ETH, entry_timestamp=HOURS[1], side=side, qty=units,
                                take_profit_price=tp, stop_loss_price=sl)
        return _warn_capture(lambda: QuantBTEndpoint.nautilus_bracket_orders(spec=spec, **acct).simulate(data=data))
    spec = DcaGridSpec(symbol=ETH, entry_timestamp=HOURS[1], side=side, base_qty=units,
                       take_profit_price=200.0 if side == OrderSide.BUY else 10.0,
                       stop_loss_price=10.0 if side == OrderSide.BUY else 200.0)
    return _warn_capture(lambda: QuantBTEndpoint.nautilus_dca_grid(spec=spec, **acct).simulate(data=data))


# --------------------------------------------------------------------------- Unit tests on observe_margin / warn_unenforced
@pytest.mark.parametrize("mult,shortfall,breach", [
    (0.1, False, False),   # gross = 100, IM = 10, MM = 5 vs equity = 100 -> safe
    (10.0, True, True),    # gross = 10000, IM = 1000, MM = 500 vs equity = 100 -> both triggered
])
def test_r025_observer_multiplies_gross_by_contract_multiplier(mult, shortfall, breach):
    from quantbt.adapters.nautilus.margin_observation import observe_margin

    res = _synthetic_result([[0.0, 10.0, 10.0]], [[100.0, 100.0, 100.0]], [100.0, 100.0, 100.0])
    obs = observe_margin(res, leverage=10.0, maintenance_ratio=0.05, admission=False, multiplier=mult)
    assert obs["multipliers"] == {"X": mult}
    assert bool(obs["initial_margin_shortfall_at"]) is shortfall
    assert bool(obs["maintenance_breach_at"]) is breach


def test_r025_observer_reports_nan_mark_when_held_and_ignores_nan_when_flat():
    from quantbt.adapters.nautilus.margin_observation import observe_margin, warn_unenforced

    # Held at bar 1 with NaN mark -> MUST be unobserved and warn!
    held_nan = _synthetic_result([[0.0, 10.0, 0.0]], [[100.0, np.nan, np.nan]], [1000.0, 1000.0, 1000.0])
    obs_held = observe_margin(held_nan, leverage=10.0, maintenance_ratio=0.05, admission=False)
    assert obs_held["unobserved_mark_at"] == [str(held_nan.equity.index[1])]
    assert obs_held["initial_margin_shortfall_at"] == []
    assert obs_held["maintenance_breach_at"] == []
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        warn_unenforced(obs_held, stacklevel=1)
    assert len(seen) == 1
    assert "unobserved" in str(seen[0].message).lower()
    assert "would not occur" not in str(seen[0].message).lower()

    # Flat at bar 2 with NaN mark -> safe, no unobserved, no warning!
    flat_nan = _synthetic_result([[0.0, 10.0, 0.0]], [[100.0, 100.0, np.nan]], [1000.0, 1000.0, 1000.0])
    obs_flat = observe_margin(flat_nan, leverage=10.0, maintenance_ratio=0.05, admission=False)
    assert obs_flat["unobserved_mark_at"] == []
    with warnings.catch_warnings(record=True) as seen_flat:
        warnings.simplefilter("always")
        warn_unenforced(obs_flat, stacklevel=1)
    assert not seen_flat

    # Zero and negative marks while held MUST be unobserved and warn; when flat, ignored.
    bad_price = _synthetic_result([[1.0, 1.0, 0.0, 0.0]], [[0.0, -5.0, 0.0, -5.0]], [1000.0] * 4)
    obs_bp = observe_margin(bad_price, leverage=10.0, maintenance_ratio=0.05, admission=False)
    assert obs_bp["unobserved_mark_at"] == [str(bad_price.equity.index[0]), str(bad_price.equity.index[1])]
    assert obs_bp["initial_margin_shortfall_at"] == []
    assert obs_bp["maintenance_breach_at"] == []
    with warnings.catch_warnings(record=True) as seen_bp:
        warnings.simplefilter("always")
        warn_unenforced(obs_bp, stacklevel=1)
    assert len(seen_bp) == 1 and "finite positive mark" in str(seen_bp[0].message).lower()


def test_r025_observer_rejects_misaligned_closes_index():
    from quantbt.adapters.nautilus.margin_observation import observe_margin
    from quantbt.endpoint import _observe_nautilus_margin

    # Synthetic 1 lot, equity 10.5, MM 10%, marks 100/110 with reversed closes index.
    res = _synthetic_result([[1.0, 1.0]], [[100.0, 110.0]], [10.5, 10.5])
    res.closes = res.closes.iloc[::-1]
    with pytest.raises(ValueError, match="aligned equity, closes, and positions indices"):
        observe_margin(res, leverage=10.0, maintenance_ratio=0.1, admission=False)

    res.metadata = {}
    payload = {"backend": "nautilus", "execution": {"reject_on_insufficient_margin": True}}
    cfg = SimpleNamespace(account=SimpleNamespace(leverage=10.0, maintenance_ratio=0.1), contract_size=1.0)
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        _observe_nautilus_margin(res, cfg, payload)
    assert res.metadata["nautilus_margin_observation_v1"]["status"] == "observation_error"
    assert payload["execution"]["reject_on_insufficient_margin"] is False
    assert any("aligned" in str(w.message) for w in seen)

    # Identical duplicate or non-monotonic index labels across all three tables MUST also fail closed.
    for bad_idx in (
        pd.DatetimeIndex([HOURS[0], HOURS[0]]),
        pd.DatetimeIndex([HOURS[1], HOURS[0]]),
    ):
        bad_res = SimpleNamespace(
            symbols=["X"],
            positions=pd.DataFrame({"Position_X": [1.0, 1.0]}, index=bad_idx),
            closes=pd.DataFrame({"Close_X": [100.0, 110.0]}, index=bad_idx),
            equity=pd.Series([10.5, 10.5], index=bad_idx),
        )
        with pytest.raises(ValueError, match="unique monotonically increasing"):
            observe_margin(bad_res, leverage=10.0, maintenance_ratio=0.1, admission=False)


def test_r025_observer_detects_growth_below_1e_minus_12():
    from quantbt.adapters.nautilus.margin_observation import observe_margin

    # Equity 99 < gross/10 = 100.00000000001 on bar 2 where position grew by 1e-13 (< 1e-12!).
    res = _synthetic_result([[0.0, 1.0, 1.0 + 1e-13]], [[1000.0, 1000.0, 1000.0]], [99.0, 101.0, 99.0])
    obs = observe_margin(res, leverage=10.0, maintenance_ratio=0.05, admission=False)
    assert obs["initial_margin_shortfall_at"] == [str(res.equity.index[2])]


def test_r025_observer_exact_im_and_mm_equality_boundaries():
    from quantbt.adapters.nautilus.margin_observation import observe_margin

    # 10 @ 100 -> gross 1000, lev 10 -> IM 100, MM 5% -> 50.
    # IM is strict (<): eq 100.0 is NOT a shortfall; 99.99 IS.
    # MM is non-strict (<=): eq 50.0 IS a breach; 50.01 is NOT.
    res = _synthetic_result(
        [[0.0, 10.0, 10.0, 10.0, 10.0]],
        [[100.0] * 5],
        [100.0, 100.0, 99.99, 50.01, 50.0],
    )
    obs = observe_margin(res, leverage=10.0, maintenance_ratio=0.05, admission=False)
    assert obs["initial_margin_shortfall_at"] == []
    assert obs["maintenance_breach_at"] == [str(res.equity.index[4])]

    res2 = _synthetic_result([[0.0, 10.0]], [[100.0, 100.0]], [100.0, 99.99])
    obs2 = observe_margin(res2, leverage=10.0, maintenance_ratio=0.05, admission=False)
    assert obs2["initial_margin_shortfall_at"] == [str(res2.equity.index[1])]

    # Decimal exact check with float-hostile values (0.1 multiplier, leverage=3).
    # gross = 30 * 10 * 0.1 = 30.0 -> IM = 10.0 exact; equity_d * 3 == 30.0 -> NOT a shortfall.
    res3 = _synthetic_result([[0.0, 30.0]], [[10.0, 10.0]], [10.0, 10.0])
    obs3 = observe_margin(res3, leverage=3.0, maintenance_ratio=0.1, admission=False, multiplier={"X": 0.1})
    assert obs3["initial_margin_shortfall_at"] == []
    # Mapping missing held symbol or containing None MUST raise ValueError (never silently default to 1.0).
    with pytest.raises(ValueError, match="missing contract multiplier"):
        observe_margin(res3, leverage=3.0, maintenance_ratio=0.1, admission=False, multiplier={"OTHER": 0.5})
    with pytest.raises(ValueError, match="missing contract multiplier"):
        observe_margin(res3, leverage=3.0, maintenance_ratio=0.1, admission=False, multiplier={"X": None})

    # size_increments float drift check: i*0.1 -> i*0.1 + j*0.1 (including i=3, j=1: 0.30000000000000004 -> 0.4).
    for i in range(1, 20):
        for j in range(1, 6):
            res_step = _synthetic_result(
                [[0.0, i * 0.1, i * 0.1 + j * 0.1]],
                [[1000.0, 1000.0, 1000.0]],
                [1000.0, 1000.0, 1.0],
            )
            obs_step = observe_margin(res_step, leverage=10.0, maintenance_ratio=0.05, admission=False, size_increments=0.1)
            assert obs_step["initial_margin_shortfall_at"] == [str(res_step.equity.index[2])], (i, j, obs_step)


def test_r025_ignored_non_unit_contract_size_warns_without_masking_breach():
    # Generic Nautilus routes run native multiplier 1.0 and ignore config.contract_size.
    # contract_size=0.1 MUST NOT mask the -1002 breach on the 50-unit ETH position!
    data = _bars([(100, 100, 100, 100), (100, 100, 100, 100), (100, 100, 60, 60), (60,) * 4, (60,) * 4])
    for cs in (0.1, 1.0, 10.0):
        r, w = _warn_capture(lambda: QuantBTEndpoint.orders(
            backend="nautilus", contract_size=cs, **ACCOUNT
        ).simulate(
            data=data,
            symbols=[ETH],
            orders=[OrderIntent(timestamp=HOURS[1], symbol=ETH, side=OrderSide.BUY,
                                order_type=OrderType.MARKET, qty=50.0, tif=TimeInForce.IOC, tag="cs")],
        ))
        assert float(r.equity.iloc[-1]) == pytest.approx(-1_002.0, abs=1e-6)
        obs = r.metadata["nautilus_margin_observation_v1"]
        assert obs["multipliers"] == {ETH: 1.0}
        assert obs["maintenance_breach_at"] == [str(t) for t in HOURS[2:]]
        assert len(w) == 1
        if cs != 1.0:
            assert obs["ignored_contract_size"] == cs
            assert "contract_size" in str(w[0].message)
        else:
            assert "ignored_contract_size" not in obs


def test_r025_observer_exception_cannot_break_completed_result(monkeypatch):
    from quantbt.adapters.nautilus import margin_observation
    from quantbt.endpoint import _observe_nautilus_margin

    def boom(*args, **kwargs):
        raise RuntimeError("injected observer bug")

    monkeypatch.setattr(margin_observation, "observe_margin", boom)
    res = _synthetic_result([[0.0, 10.0]], [[100.0, 100.0]], [1000.0, 999.6])
    res.metadata = {}
    payload = {"backend": "nautilus", "execution": {"reject_on_insufficient_margin": True}}
    cfg = SimpleNamespace(account=SimpleNamespace(leverage=10.0, maintenance_ratio=0.05), contract_size=1.0)
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        _observe_nautilus_margin(res, cfg, payload)
    assert res.metadata["nautilus_margin_observation_v1"]["status"] == "observation_error"
    assert payload["execution"]["reject_on_insufficient_margin"] is False
    assert float(res.equity.iloc[-1]) == 999.6
    assert any("injected observer bug" in str(w.message) for w in seen)


def test_r025_warning_as_error_is_not_swallowed_into_observation_error():
    from quantbt.endpoint import _observe_nautilus_margin

    res = _synthetic_result([[0.0, 50.0]], [[100.0, 60.0]], [1000.0, -1002.0])
    res.metadata = {}
    payload = {"backend": "nautilus", "execution": {"reject_on_insufficient_margin": True}}
    cfg = SimpleNamespace(account=SimpleNamespace(leverage=10.0, maintenance_ratio=0.05), contract_size=1.0)
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        with pytest.raises(UserWarning, match="does not enforce initial margin"):
            _observe_nautilus_margin(res, cfg, payload)
    assert res.metadata["nautilus_margin_observation_v1"].get("status") != "observation_error"
    assert payload["execution"]["reject_on_insufficient_margin"] is False
    assert len(res.metadata["nautilus_margin_observation_v1"]["maintenance_breach_at"]) == 1


def test_r025_native_candle_execution_is_skipped_without_altering_metadata():
    from quantbt.endpoint import _observe_nautilus_margin

    res = _synthetic_result([[0.0, 50.0]], [[100.0, 60.0]], [1000.0, -1002.0])
    res.metadata = {}
    payload = {"backend": "nautilus", "native_candle_execution": "v1", "execution": {"reject_on_insufficient_margin": True}}
    cfg = SimpleNamespace(account=SimpleNamespace(leverage=10.0, maintenance_ratio=0.05), contract_size=1.0)
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        _observe_nautilus_margin(res, cfg, payload)
    assert "nautilus_margin_observation_v1" not in res.metadata
    assert payload["execution"]["reject_on_insufficient_margin"] is True
    assert not seen


# --------------------------------------------------------------------------- End-to-end Nautilus route audits
@pytest.mark.parametrize("route", ["signal", "orders", "bracket", "dca"])
def test_r025_single_route_short_maintenance_boundary(route):
    r_ok, w_ok = _run_single(route, 50.0, OrderSide.SELL, [100.0, 100.0, 114.0, 114.0, 114.0])
    assert float(r_ok.equity.iloc[-1]) == pytest.approx(298.0, abs=1e-6)
    assert r_ok.metadata["nautilus_margin_observation_v1"]["maintenance_breach_at"] == []
    assert r_ok.metadata["nautilus_margin_observation_v1"]["initial_margin_admission"] == "not_enforced"
    assert r_ok.metadata["run_config"]["execution"]["reject_on_insufficient_margin"] is False
    assert not w_ok

    r_bad, w_bad = _run_single(route, 50.0, OrderSide.SELL, [100.0, 100.0, 115.0, 115.0, 115.0])
    assert float(r_bad.equity.iloc[-1]) == pytest.approx(248.0, abs=1e-6)
    assert not r_bad.liquidated
    assert r_bad.metadata["nautilus_margin_observation_v1"]["maintenance_breach_at"] == [str(t) for t in HOURS[2:]]
    assert len(w_bad) == 1
    msg = str(w_bad[0].message)
    assert w_bad[0].category is UserWarning
    assert w_bad[0].filename == __file__
    assert "does not enforce initial margin or maintenance liquidation" in msg
    assert "would not occur" not in msg.lower()
    assert "does not prove admission rejection" in msg.lower()


@pytest.mark.parametrize("route", ["signal", "orders"])
def test_r025_intrabar_wick_only_is_explicitly_unobserved_at_close(route):
    r, w = _run_single(route, 50.0, OrderSide.BUY, [100.0] * 5, lows=[100.0, 100.0, 60.0, 100.0, 100.0])
    obs = r.metadata["nautilus_margin_observation_v1"]
    assert obs["basis"] == "bar_close"
    assert obs["intrabar_breaches_observed"] is False
    assert obs["maintenance_breach_at"] == []
    assert obs["initial_margin_shortfall_at"] == []
    assert obs["unobserved_mark_at"] == []
    assert not w


def test_r025_exact_maintenance_grid_tick_and_reversal():
    r_breach, w_breach = _run_single("orders", 50.0, OrderSide.BUY, [100.0, 100.0, 84.25, 84.25, 84.25])
    assert float(r_breach.equity.iloc[-1]) == pytest.approx(210.5, abs=1e-6)
    assert r_breach.metadata["nautilus_margin_observation_v1"]["maintenance_breach_at"] == [str(t) for t in HOURS[2:]]
    assert len(w_breach) == 1
    assert "intrabar" in str(w_breach[0].message).lower()

    r_ok, w_ok = _run_single("orders", 50.0, OrderSide.BUY, [100.0, 100.0, 84.26, 84.26, 84.26])
    assert float(r_ok.equity.iloc[-1]) == pytest.approx(211.0, abs=1e-6)
    assert r_ok.metadata["nautilus_margin_observation_v1"]["maintenance_breach_at"] == []
    assert not w_ok

    # Reversal with smaller absolute size: long 60 -> short -40 (|40| < |60|, sign flips).
    orders = [
        OrderIntent(timestamp=HOURS[1], symbol=ETH, side=OrderSide.BUY, order_type=OrderType.MARKET, qty=60.0, tif=TimeInForce.IOC, tag="open"),
        OrderIntent(timestamp=HOURS[2], symbol=ETH, side=OrderSide.SELL, order_type=OrderType.MARKET, qty=100.0, tif=TimeInForce.IOC, tag="flip"),
    ]
    r_flip, w_flip = _warn_capture(lambda: QuantBTEndpoint.orders(
        backend="nautilus", initial_capital=400.0, leverage=10.0, maintenance_ratio=0.05, use_funding=False
    ).simulate(data=_flat_bars(100.0), symbols=[ETH], orders=orders))
    assert r_flip.metadata["nautilus_margin_observation_v1"]["initial_margin_shortfall_at"] == [str(HOURS[1]), str(HOURS[2])]
    assert len(w_flip) == 1
    assert "would not occur" not in str(w_flip[0].message).lower()


def _run_portfolio_targets(drop_price):
    data = {
        ETH: _bars([(100, 100, 100, 100), (100, 100, 100, 100), (100, 100, drop_price, drop_price),
                    (drop_price,) * 4, (drop_price,) * 4]),
        SOL: _flat_bars(50.0),
    }
    pos = pd.DataFrame({ETH: [0.0, 50.0, 50.0, 50.0, 50.0], SOL: [0.0, -20.0, -20.0, -20.0, -20.0]}, index=HOURS)
    return _warn_capture(lambda: QuantBTEndpoint.portfolio(
        backend="nautilus", sizing="target_units", **ACCOUNT
    ).simulate(data=data, symbols=[ETH, SOL], positions=pos))


def test_r025_portfolio_mm_only_breach_warning_is_accurate():
    r_ok, w_ok = _run_portfolio_targets(100.0)
    assert float(r_ok.equity.iloc[-1]) == pytest.approx(997.6, abs=1e-6)
    assert r_ok.metadata["nautilus_margin_observation_v1"]["initial_margin_admission"] == "portfolio_market_targets"
    assert r_ok.metadata["run_config"]["execution"]["reject_on_insufficient_margin"] is True
    assert not w_ok

    r_bad, w_bad = _run_portfolio_targets(82.0)
    assert float(r_bad.equity.iloc[-1]) == pytest.approx(97.6, abs=1e-6)
    assert not r_bad.liquidated
    obs = r_bad.metadata["nautilus_margin_observation_v1"]
    assert obs["initial_margin_admission"] == "portfolio_market_targets"
    assert obs["initial_margin_shortfall_at"] == []
    assert obs["maintenance_breach_at"] == [str(t) for t in HOURS[2:]]
    assert r_bad.metadata["run_config"]["execution"]["reject_on_insufficient_margin"] is True
    assert len(w_bad) == 1
    assert w_bad[0].filename == __file__
    msg = str(w_bad[0].message)
    assert "does not enforce initial margin" not in msg.lower()
    assert "would not occur" not in msg.lower()
    assert "runs portfolio_close_admission for initial margin" in msg
    assert "does not enforce maintenance liquidation" in msg
    assert "intrabar" in msg.lower()


def test_r025_basket_and_arbitrage_use_portfolio_close_admission():
    data = {ETH: _flat_bars(100.0), SOL: _flat_bars(50.0)}
    sig = pd.Series([0.0, 1.0, 1.0, 1.0, 1.0], index=HOURS)

    basket = BasketSpec(basket_id="r025", legs=(BasketLegSpec(ETH, 1.0), BasketLegSpec(SOL, -1.0)),
                        gross_notional=15_000.0, freeze_hedge=True)
    rb, wb = _warn_capture(lambda: QuantBTEndpoint.basket(basket=basket, backend="nautilus", **ACCOUNT).simulate(
        data=data, signal=sig, symbols=[ETH, SOL]))
    assert not rb.positions.to_numpy().any()
    assert float(rb.equity.iloc[-1]) == pytest.approx(1_000.0, abs=1e-6)
    assert "portfolio_close_admission" in rb.metadata
    assert rb.metadata["nautilus_margin_observation_v1"]["initial_margin_admission"] == "portfolio_market_targets"
    assert rb.metadata["run_config"]["execution"]["reject_on_insufficient_margin"] is True
    assert not wb

    basis = BasisArbitrageSpec(
        arb_id="r025-b",
        legs=(ArbitrageLeg(ETH, 1.0), ArbitrageLeg(SOL, -1.0)),
        hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL, freeze_on_entry=True),
        sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_BASE_QTY, base_qty=100.0),
        execution_policy=ArbExecutionPolicy(kind=PackageExecutionKind.BEST_EFFORT),
    )
    ra, wa = _warn_capture(lambda: QuantBTEndpoint.arbitrage(
        "basis", basis, backend="nautilus", **ACCOUNT
    ).simulate(data=data, signal=sig))
    assert not ra.positions.to_numpy().any()
    assert float(ra.equity.iloc[-1]) == pytest.approx(1_000.0, abs=1e-6)
    assert "portfolio_close_admission" in ra.metadata
    assert ra.metadata["nautilus_margin_observation_v1"]["initial_margin_admission"] == "portfolio_market_targets"
    assert ra.metadata["run_config"]["execution"]["reject_on_insufficient_margin"] is True
    assert not wa

    stat = StatArbPairSpec(
        arb_id="r025-s",
        legs=(ArbitrageLeg(ETH, 1.0), ArbitrageLeg(SOL, -1.0)),
        hedge_policy=HedgePolicy(HedgePolicyKind.DELTA_NEUTRAL, freeze_on_entry=True),
        sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=15_000.0),
        execution_policy=ArbExecutionPolicy(kind=PackageExecutionKind.BEST_EFFORT),
    )
    rs, ws = _warn_capture(lambda: QuantBTEndpoint.arbitrage(
        "stat_arb_pair", stat, backend="nautilus", **ACCOUNT
    ).simulate(data=data, signal=sig))
    assert not rs.positions.to_numpy().any()
    assert float(rs.equity.iloc[-1]) == pytest.approx(1_000.0, abs=1e-6)
    assert "portfolio_close_admission" in rs.metadata
    assert rs.metadata["nautilus_margin_observation_v1"]["initial_margin_admission"] == "portfolio_market_targets"
    assert rs.metadata["run_config"]["execution"]["reject_on_insufficient_margin"] is True
    assert not ws


def test_r025_support_matrix_matches_actual_admission_behavior():
    matrix = QuantBTEndpoint.nautilus_support_matrix()
    for key in ("signal_series", "explicit_orders", "dca_grid", "bracket_oco"):
        assert "initial margin and liquidation are reported, not enforced" in matrix[key]["notes"]
    for key in ("multi_symbol_portfolio", "basket_pair", "arbitrage_package_orders"):
        notes = matrix[key]["notes"].lower()
        assert "initial margin and liquidation are reported, not enforced" not in notes
        assert "maintenance liquidation is not enforced" in notes
        assert "portfolio_close_admission" in notes or "own admission" in notes


@pytest.mark.parametrize("prec", [6, 28, 50])
def test_margin_uses_exact_threshold_independent_of_callers_context(prec):
    from decimal import Inexact, localcontext
    from quantbt.adapters.nautilus.margin_observation import observe_margin

    result = _synthetic_result(
        [[10.001, -10.001, 10.001]],
        [[100000, 99999.999999, 100000]],
        [100009.99999, 100010, 100010],
    )
    with localcontext() as ctx:
        ctx.prec = prec
        ctx.traps[Inexact] = True
        obs = observe_margin(result, leverage=10, maintenance_ratio=0.1, admission=False)
    times = list(map(str, result.equity.index))
    assert obs["initial_margin_shortfall_at"] == [times[0]]
    assert obs["maintenance_breach_at"] == [times[0], times[2]]
