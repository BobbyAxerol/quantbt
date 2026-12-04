"""Previously unnamed preset identities on retained facts, without rendering."""
from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from quantbt.viz.domain_views import build_domain_view
from tests.q12115.test_domain_views import completed, panel


@pytest.mark.parametrize("preset", ("arbitrage", "replay"))
def test_retained_fill_projection_does_not_invent_orders_or_positions(preset):
    result = completed((100., 98.))
    result.metadata["fills_report"] = pd.DataFrame(dict(timestamp_ns=[10, 40],
        symbol=["ETH", "ETH"], qty=[3., -2.], price=[100., 99.]))
    result.metadata["spread_report"] = pd.DataFrame(dict(timestamp_ns=[10, 40], basis=[-2., 3.]))
    result.metadata["leg_pnl_report"] = pd.DataFrame(dict(timestamp_ns=[10, 40],
        symbol=["ETH", "ETH"], total_pnl=[-1., 2.]))
    before = deepcopy(result.metadata)
    view = build_domain_view(result, preset=preset)
    np.testing.assert_array_equal(panel(view, "fill:ETH:qty").series[0].y, [3., -2.])
    if preset == "arbitrage":
        np.testing.assert_array_equal(panel(view, "spread:basis").series[0].y, [-2., 3.])
        np.testing.assert_array_equal(panel(view, "pnl:ETH").series[0].y, [-1., 2.])
    for key in before:
        if isinstance(before[key], pd.DataFrame):
            pd.testing.assert_frame_equal(before[key], result.metadata[key])


@pytest.mark.parametrize("preset", ("arbitrage", "replay"))
def test_unretained_preset_detail_stays_unavailable(preset):
    view = build_domain_view(completed((100.,)), preset=preset)
    assert panel(view, "fills").status == "UNAVAILABLE"
    if preset == "arbitrage":
        assert panel(view, "arbitrage").status == "UNAVAILABLE"


def test_populated_wfo_keeps_metrics_units_order_and_undefined_rq():
    result = completed((100., 98.))
    result.metadata["walk_forward"] = dict(fold_selection_table=pd.DataFrame(dict(
        fold_id=[2, 1], selected_trial_id=[7, 3], selected_params=[{"a": 2}, {"a": 1}],
        candidate_is_metric=[2., 1.], candidate_oos_metric=[-.3, .4],
        candidate_decay=[2.3, .6])))
    view = build_domain_view(result, preset="wfo")
    np.testing.assert_array_equal(panel(view, "candidate_is_metric").series[0].y, [1., 2.])
    np.testing.assert_array_equal(panel(view, "candidate_oos_metric").series[0].y, [.4, -.3])
    np.testing.assert_array_equal(panel(view, "candidate_decay").series[0].y, [.6, 2.3])
    assert panel(view, "rq").status == "UNAVAILABLE"
    assert panel(view, "scope_account").status == "UNAVAILABLE"
