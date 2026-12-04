"""Retained producer witnesses cannot become zero levels or unavailable facts."""

import json

import numpy as np
import pandas as pd

from quantbt.core.intrabar_reference import IntrabarEventFlag
from quantbt.viz.domain_views import build_domain_view
from tests.q12115.test_domain_views import completed, financial, panel


def test_zero_bracket_sentinels_are_not_certified_zero_prices_while_positioned():
    result = completed()
    result.diagnostics = pd.DataFrame(dict(active_stop=0., active_take_profit=0., average_entry=100.),
                                      index=result.equity.index)
    levels = panel(build_domain_view(result, preset="intrabar"), "levels")
    assert levels.status == "PARTIAL"
    for series in levels.series:
        if series.key in {"active_stop", "active_take_profit"}:
            assert not series.valid.any()
    assert result.diagnostics.active_stop.eq(0.).all()


def test_options_uses_real_timestamped_margin_not_instrument_detail_rows():
    result = completed()
    result.margin = pd.DataFrame(dict(instrument_id=["X"], initial=[99.]))
    timeline = pd.DataFrame(dict(timestamp_ns=result.equity.index.asi8,
        initial_margin=[1., 2., 3., 4.], maintenance_margin=[.5, 1., 1.5, 2.]))
    result.metadata["margin_timeline_report"] = timeline
    margin = panel(build_domain_view(result, preset="options"), "margin")
    assert margin.status == "AVAILABLE"
    for series in margin.series:
        np.testing.assert_array_equal(series.y, timeline[series.key].to_numpy())


def test_intrabar_rejection_flag_is_not_a_reconstructed_order_count():
    result = completed()
    result.diagnostics = pd.DataFrame(dict(event_flags=[0, int(IntrabarEventFlag.REJECTED),
        int(IntrabarEventFlag.REJECTED), 0]), index=result.equity.index)
    result.metadata["rejected_count"] = 3
    view = build_domain_view(result, preset="intrabar")
    rejected = panel(view, "rejections")
    np.testing.assert_array_equal(rejected.series[0].y, [0., 1., 1., 0.])
    assert dict(rejected.facts)["Original rejected_count"] == "3"
    assert rejected.unit == "boolean producer flag"


def test_intrabar_keeps_existing_exposure_cost_and_margin_paths():
    result = completed()
    result.fees = pd.Series([1., 2., 3., 4.], index=result.equity.index)
    result.funding = pd.Series([0., -.1, .2, 0.], index=result.equity.index)
    result.margin = pd.DataFrame(dict(initial_margin=10., maintenance_margin=1.), index=result.equity.index)
    view = build_domain_view(result, preset="intrabar")
    exposure = panel(view, "exposure:ETH")
    np.testing.assert_array_equal(exposure.series[0].y, result.positions.iloc[:, 0].to_numpy())
    for series in panel(view, "costs").series:
        np.testing.assert_array_equal(series.y, getattr(result, series.key).to_numpy())
    assert panel(view, "margin").status == "AVAILABLE"


def test_financial_shortfalls_claims_risk_and_valuation_issues_remain_visible():
    result = financial()
    summary = result.summary()
    summary.update(carry_shortfalls=2, outstanding=[[0, 1, 27]],
        product_pending_claims=[[0, 1, 17]], risk={"status": "INSUFFICIENT_COLLATERAL"})
    result.summary = lambda: summary
    result.native.valuation_issues = ["MissingFx(1)"]
    view = build_domain_view(result, preset="financial")
    carry = dict(panel(view, "financial_detail:carry").facts)
    assert json.loads(carry["carry_shortfalls"]) == 2
    assert json.loads(carry["outstanding"]) == [[0, 1, 27]]
    products = dict(panel(view, "financial_detail:product").facts)
    assert json.loads(products["product_pending_claims"]) == [[0, 1, 17]]
    assert "INSUFFICIENT_COLLATERAL" in dict(panel(view, "financial_detail:risk").facts)["risk"]
    assert json.loads(dict(panel(view, "valuation_issues").facts)["valuation_issues"]) == ["MissingFx(1)"]
    assert panel(view, "twr").status == "UNAVAILABLE"
