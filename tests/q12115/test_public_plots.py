"""Public additive plotting never starts execution or silently changes scope."""

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.results import BacktestResultV2
from quantbt.core.types import BacktestResult
from quantbt.viz.domain_views import build_domain_view
from tests.q12115.test_domain_views import completed, panel


@pytest.mark.parametrize("method", ("quick_plot", "tearsheet"))
@pytest.mark.parametrize("cls", (BacktestResult, BacktestResultV2))
def test_endpoint_and_result_share_artists_without_execution(tmp_path, monkeypatch, method, cls):
    result = completed((100., 90., 110.), cls=cls)
    endpoint = QuantBTEndpoint.pct_equity()
    endpoint._result = result
    monkeypatch.setattr(endpoint, "_require_result", lambda: result)
    monkeypatch.setattr(endpoint, "backtest", lambda **kw: pytest.fail("render must not backtest"))
    options = dict(view="canonical", preset="portfolio", theme="light", figsize=(8, 6))
    first = getattr(endpoint, method)(**options)
    second = getattr(result, method)(**options, export=tmp_path / f"{method}.png")
    first.canvas.draw()
    for a, b in zip(first.axes, second.axes, strict=True):
        for left, right in zip(a.lines, b.lines, strict=True):
            np.testing.assert_array_equal(left.get_ydata(), right.get_ydata())
    assert len(first.quantbt_pages) == len(second.quantbt_export_paths)
    assert all(path.stat().st_size > 1000 for path in second.quantbt_export_paths)


def test_result_requires_explicit_compatible_view_and_completed_data():
    result = completed((100.,))
    with pytest.raises(ValueError, match="view"):
        result.quick_plot(view="unknown")
    with pytest.raises(ValueError, match="reporting"):
        result.quick_plot(view="canonical", reporting=object())
    endpoint = QuantBTEndpoint.pct_equity()
    with pytest.raises(RuntimeError):
        endpoint.quick_plot(view="canonical")


def test_package_and_view_projection_do_not_import_optional_plotting_stack():
    import os
    from pathlib import Path
    import subprocess
    import sys
    import quantbt

    source = str(Path(quantbt.__file__).resolve().parents[1])
    code = (f"import sys; sys.path.insert(0,{source!r}); import quantbt; "
            "import quantbt.viz; import quantbt.viz.domain_views; "
            "assert not any(n == 'matplotlib' or n.startswith('matplotlib.') "
            "or n == 'seaborn' for n in sys.modules)")
    subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True,
                   env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))


def test_wfo_original_selection_and_params_remain_verbatim_without_new_rq():
    result = completed((100., 90.))
    source = pd.DataFrame([dict(fold_id=3, selected_trial_id=12, selected_params={"x": 7},
        candidate_is_metric=2.5, candidate_oos_metric=-.25, candidate_decay=2.75,
        causality_claim="strict_fold_local_retraining")])
    result.metadata["walk_forward"] = dict(fold_selection_table=source,
        optimization_mode="mode_4_is_only_robust", causality_claim="strict_fold_local_retraining")
    original = source.copy(deep=True)
    view = build_domain_view(result, preset="wfo")
    np.testing.assert_array_equal(panel(view, "candidate_oos_metric").series[0].y, [-.25])
    assert "'x': 7" in dict(panel(view, "selection").facts)["Fold 3"]
    assert panel(view, "rq").status == "UNAVAILABLE"
    assert panel(view, "scope_account").status == "UNAVAILABLE"
    pd.testing.assert_frame_equal(source, original)


def test_actual_typed_fills_are_available_without_optional_report_table():
    from quantbt.core.orders import Fill, OrderSide

    result = completed((100., 99.))
    result.fills = (Fill(timestamp=result.equity.index[1], symbol="ETH", side=OrderSide.BUY,
                         qty=2., price=101., fee=.1),)
    view = build_domain_view(result, preset="event")
    np.testing.assert_array_equal(panel(view, "fill:ETH:qty").series[0].y, [2.])
    np.testing.assert_array_equal(panel(view, "fill:ETH:price").series[0].y, [101.])


def test_intrabar_inactive_zero_sentinel_is_not_an_active_zero_price():
    result = completed((100., 99.))
    result.positions.iloc[:, 0] = [0., 1.]
    result.diagnostics = pd.DataFrame(dict(active_stop=[0., 95.], active_take_profit=[0., 110.],
                                        average_entry=[0., 100.]), index=result.equity.index)
    original = result.diagnostics.copy(deep=True)
    view = build_domain_view(result, preset="intrabar")
    for series in panel(view, "levels").series:
        assert np.isnan(series.y[0])
        assert series.y[1] > 0.
    pd.testing.assert_frame_equal(result.diagnostics, original)


def test_legacy_analyzers_do_not_autorun_for_canonical_requests():
    from quantbt.backtester import BacktestEngine
    from quantbt.portfolio import MultiSymbolPortfolio

    for cls in (BacktestEngine, MultiSymbolPortfolio):
        instance = object.__new__(cls)
        instance._result = None
        with pytest.raises(RuntimeError, match="completed result"):
            instance.analyze(view="canonical")
        with pytest.raises(RuntimeError, match="completed result"):
            instance.tearsheet(view="canonical")


def test_authorized_research_view_projects_existing_reducer_and_denies_changed_rights():
    from dataclasses import replace
    from examples.completed_research_reporting import example_result
    from quantbt.diagnostics import ResearchDecisionReport
    from quantbt.viz.domain_research import build_research_view

    result, access, cohorts = example_result(count=2)
    report = ResearchDecisionReport.from_result(result, access=access,
        source_ref="synthetic", role="synthetic", cohorts=cohorts)
    original = report.to_json(private=True, detail=True)
    view = build_research_view(report, access=access)
    assert all("private" not in label for p in view.panels for s in p.series for label in s.labels)
    rows = report.to_dict(private=True, detail=True)["payload"]["rows"]
    values = [(r["policies"]["applied"]["effect"] or {}).get("Q") for r in rows]
    expected = np.asarray([np.nan if v is None else v for v in values])
    np.testing.assert_allclose(panel(view, "Q").series[2].y, expected, equal_nan=True)
    with pytest.raises(PermissionError):
        build_research_view(report, access=replace(access, cutoff_ns=access.cutoff_ns - 1))
    assert report.to_json(private=True, detail=True) == original


def test_mode5_typed_utility_and_default_public_labels(monkeypatch):
    from pathlib import Path
    from quantbt.diagnostics import AccessPolicy, AccessWitness, ResearchDecisionReport
    from quantbt.mode5 import DecisionReport
    from quantbt.viz.domain_research import build_research_view

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "mode5"))
    from tests.mode5.test_decision_report import SECRET, runtime_metadata

    metadata, params = runtime_metadata()
    original = DecisionReport.read(metadata, selected_params=params)
    witness = AccessWitness("mode5-source", "synthetic", 0, 10**19, 10**19)
    access = AccessPolicy("mode5-rights", ("synthetic",), ("mode5-source",), 10**19, "diagnostic")
    report = ResearchDecisionReport.mode5(original, access=access, witness=witness, source_ref="private-source")
    view = build_research_view(report, access=access)
    assert SECRET not in repr(view) and "private-source" not in repr(view)
    assert panel(view, "utility").unit == "decimal_return"
    assert panel(view, "independent_oos").status == "UNAVAILABLE"
    chosen = report.to_dict(private=True)["summary"]["environments"]
    np.testing.assert_allclose(panel(view, "utility").series[0].y,
        [r["utility"]["value"] for r in chosen])
    with pytest.raises(ValueError, match="booleans"):
        build_research_view(report, access=access, private="yes")
