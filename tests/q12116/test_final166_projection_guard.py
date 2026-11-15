"""Exact call-chain/data guard, no Figure or financial execution."""
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from tools.q121_runtime.final166_projection_guard import projection_guard


def result():
    return SimpleNamespace(equity=pd.Series([99.,101.,98.],index=pd.date_range("2025-01-01",periods=3,freq="h",tz="UTC")),
                           initial_capital=100.,metadata={})


def run(guard,call):
    sys.setprofile(guard)
    try: return call()
    finally: sys.setprofile(None)


def test_exact_account_projection_is_allowed_and_keeps_result_values():
    from quantbt.viz.domain_account import account_panels
    public = result(); before = public.equity.copy(deep=True); denied = []
    guard,permitted = projection_guard(public,denied)
    panels = run(guard,lambda:account_panels(public))
    assert [p.key for p in panels] == ["equity","drawdown"]
    assert len(permitted) == 1 and not denied
    pd.testing.assert_series_equal(public.equity,before,check_exact=True)


@pytest.mark.parametrize("fault",("marks","clock","opening"))
def test_same_caller_with_changed_source_values_is_still_blocked(fault):
    from quantbt.viz.domain_account import account_panels
    public = result(); denied = []; guard,permitted = projection_guard(public,denied)
    if fault == "marks": public.equity.iloc[-1] += 1.
    elif fault == "clock": public.equity.index = public.equity.index+pd.Timedelta("1h")
    else: public.initial_capital += 1.
    with pytest.raises(ValueError,match="drawing cannot"):
        run(guard,lambda:account_panels(public))
    assert denied == ["scan_ordered_mark_depth"] and not permitted


def test_identical_marks_from_wrong_caller_are_not_authorized():
    from quantbt.metrics.reporting.drawdown import scan_ordered_mark_depth
    public = result(); denied = []; guard,permitted = projection_guard(public,denied)
    with pytest.raises(ValueError,match="drawing cannot"):
        run(guard,lambda:scan_ordered_mark_depth(np.r_[public.equity.index.asi8[0],public.equity.index.asi8],
                                               np.r_[100.,public.equity.to_numpy()]))
    assert denied == ["scan_ordered_mark_depth"] and not permitted


def test_other_financial_function_names_keep_original_guard():
    namespace = {"__name__":"quantbt.test_guard_fixture"}
    exec("def full_report():\n return 1\n",namespace)
    denied = []; guard,permitted = projection_guard(result(),denied)
    with pytest.raises(ValueError,match="drawing cannot"): run(guard,namespace["full_report"])
    assert denied == ["full_report"] and not permitted
