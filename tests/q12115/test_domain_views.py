"""Synthetic retained-result tests: no engine, native extension or private inputs."""

from copy import deepcopy
from dataclasses import FrozenInstanceError
from pathlib import Path
import pickle
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.core.results import BacktestResultV2, OptionBacktestResult
from quantbt.core.types import BacktestResult
from quantbt.diagnostics.apf.results import APFResult
from quantbt.mode5.dossier.records import Record
from quantbt.viz.domain_renderer import export_figure, render_domain_view
from quantbt.viz.domain_types import DomainPanel, DomainSeries, DomainView
from quantbt.viz.domain_views import build_domain_view


def completed(values=(90., -50., np.nan, 80.), cls=BacktestResultV2):
    index = pd.DatetimeIndex(pd.to_datetime(np.arange(len(values)) * 30 + 10, unit="ns", utc=True))
    options = dict(equity=pd.Series(values, index=index, dtype=float),
        returns=pd.Series(np.nan, index=index, dtype=float),
        positions=pd.DataFrame({"Position_ETH": np.ones(len(index))}, index=index),
        closes=pd.DataFrame({"Close_ETH": np.full(len(index), 100.)}, index=index),
        symbols=["ETH"], initial_capital=100., leverage=1., metadata={"reporting_numeraire": "USD"})
    result = cls(**options)
    result.full_report = lambda *a, **kw: pytest.fail("domain views must not call full_report")
    return result


def panel(view, key):
    return next(p for p in view.panels if p.key == key)


@pytest.mark.parametrize("cls", (BacktestResult, BacktestResultV2))
def test_account_preserves_marks_gaps_first_fee_and_negative_equity(cls):
    result = completed(cls=cls)
    before = result.equity.copy(deep=True)
    view = build_domain_view(result)
    np.testing.assert_array_equal(panel(view, "equity").series[0].y, [90., -50., np.nan, 80.])
    np.testing.assert_allclose(panel(view, "drawdown").series[0].y, [.1, 1.5, np.nan, .2], equal_nan=True)
    assert dict(panel(view, "drawdown").facts)["Maximum observed depth"] == "1.5"
    pd.testing.assert_series_equal(result.equity, before)


@pytest.mark.parametrize("clone", (deepcopy, lambda v: pickle.loads(pickle.dumps(v))))
def test_nested_arrays_are_bytes_backed_immutable_after_roundtrip(clone):
    result = completed()
    view = build_domain_view(result)
    result.equity.iloc[0] = 999.
    restored = clone(view)
    assert restored.panels[0].series[0].y[0] == 90.
    for p in restored.panels:
        for series in p.series:
            for array in (series.x, series.y, series.valid):
                assert not array.flags.writeable
                with pytest.raises(ValueError):
                    array.setflags(write=True)
    with pytest.raises(FrozenInstanceError):
        restored.scope = "oos"
    restored.validate_snapshot()


def test_header_mutation_is_detected_before_render():
    view = build_domain_view(completed())
    view.panels[0].series[0].y.shape = (2, 2)
    with pytest.raises(ValueError, match="header changed"):
        render_domain_view(view)


@pytest.mark.parametrize("values,status", (((), "UNAVAILABLE"), ((np.nan,), "UNAVAILABLE"), ((90.,), "AVAILABLE")))
def test_empty_all_missing_and_single_mark_are_not_fake_zero_paths(values, status):
    view = build_domain_view(completed(values))
    assert panel(view, "equity").status == status
    assert panel(view, "drawdown").status == status


def test_portfolio_actual_and_target_are_retained_not_reconstructed():
    result = completed((100., 99.))
    result.metadata["target_units_report"] = pd.DataFrame({"ETH": [3., 2.]}, index=result.equity.index)
    result.metadata["symbol_pnl_report"] = pd.DataFrame(dict(timestamp=result.equity.index,
        symbol=["ETH", "ETH"], position_units=[1., 1.], close=[100., 100.], total_pnl=[12., -7.]))
    view = build_domain_view(result, preset="portfolio")
    actual, desired = panel(view, "exposure:ETH").series
    np.testing.assert_array_equal(actual.y, [1., 1.])
    np.testing.assert_array_equal(desired.y, [3., 2.])
    assert desired.projected
    np.testing.assert_array_equal(panel(view, "portfolio_pnl:ETH").series[0].y, [12., -7.])
    assert not result.metadata["symbol_pnl_report"].empty


def test_legacy_requested_weights_never_become_actual_quantity():
    result = completed((100.,), cls=BacktestResult)
    result.metadata["legacy_requested_positions_report"] = pd.DataFrame({"Position_ETH": [.25]}, index=result.equity.index)
    view = build_domain_view(result, preset="target")
    assert len(panel(view, "exposure:ETH").series) == 1
    assert panel(view, "desired").status == "UNAVAILABLE"


def test_missing_execution_detail_is_explicit_and_never_inferred():
    view = build_domain_view(completed((100.,)), preset="event")
    assert panel(view, "fills").status == "UNAVAILABLE"
    assert not panel(view, "fills").series


def test_wfo_is_unavailable_and_keeps_retrospective_claims_without_relabeling():
    result = completed((100., 90.))
    result.metadata["walk_forward"] = dict(optimization_mode="mode_5_full_robust",
        causality_claim="retrospective_global_calibration", full_sample_used_for_selection=True,
        data_role="development", report_scope="oos")
    for scope in ("auto", "full", "oos"):
        view = build_domain_view(result, scope=scope)
        assert all(p.status == "UNAVAILABLE" for p in view.panels)
        assert dict(view.metadata)["data_role"] == "development"
        assert dict(view.metadata)["causality_claim"] == "retrospective_global_calibration"
        assert dict(view.metadata)["optimization_mode"] == "mode_5_full_robust"


def test_option_marks_and_greeks_are_projected_verbatim_in_separate_units():
    result = completed((100., 95.), cls=OptionBacktestResult)
    result.greeks_report = pd.DataFrame(dict(timestamp_ns=[10, 40], instrument_id=["call", "call"],
                                            delta=[.2, -.4], gamma=[.01, .03]))
    result.marks_report = pd.DataFrame(dict(timestamp_ns=[10, 40], instrument_id=["call", "call"], mark_price=[2., 1.]))
    view = build_domain_view(result, preset="options")
    np.testing.assert_array_equal(panel(view, "option:call:delta").series[0].y, [.2, -.4])
    assert panel(view, "option:call:delta").unit != panel(view, "option:call:gamma").unit
    assert panel(view, "settlements").status == "UNAVAILABLE"


def financial(*, count=23, qualified=False):
    metadata = dict(financial_contract="native_currency_v1", valuation_asof_ns=100,
        reporting_numeraire="currency:0", currency_units=((0, ".01", "nearest"),),
        instrument_units=((0, 0, ".1", "1", "spot", "positive"),), retention="compact")
    if qualified:
        metadata["unit_mapping_status"] = "QUALIFIED_EFFECTIVE_ASOF"
    native = SimpleNamespace(balance_keys=np.array([0, 0, 0, 1], dtype=np.uint32),
        balance_counts=np.array([count, 0, 0, 0, 0, 0, 0, 7, 0, 0, 0, 0, 0, 0], dtype=np.int64),
        position_keys=np.array([0, 0], dtype=np.uint32), position_lots=np.array([3], dtype=np.int64))
    summary = dict(nav=-5., financial_status="VALUED", lifecycle_status="OUTSTANDING_OR_CENSORED",
        performance_status="UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL",
        packages=dict(detail_status="OMITTED_BY_RETENTION", packages=[dict(package_id=1, target_units=10,
            actual_matched_units=3, quantity_complete=False, lifecycle_complete=False)]))
    return SimpleNamespace(native=native, metadata=metadata, summary=lambda: summary,
                           full_report=lambda: pytest.fail("no full_report"))


def test_native_terminal_facts_are_not_a_nav_history_and_units_stay_partitioned():
    view = build_domain_view(financial(), preset="financial")
    assert dict(panel(view, "financial").facts)["nav"] == "-5.0"
    assert panel(view, "financial").series == ()
    assert panel(view, "twr").status == "UNAVAILABLE"
    assert panel(view, "balance:0:0").unit == "currency[0] raw native counts"
    assert panel(view, "balance:0:1").unit == "currency[1] raw native counts"
    assert panel(view, "position:0:0").unit == "instrument[0] raw native lots"
    assert dict(panel(view, "package:1").facts)["actual_matched_units"] == "3"


def test_large_native_integer_does_not_pass_through_lossy_float_artist():
    view = build_domain_view(financial(count=2**53 + 1))
    balance = panel(view, "balance:0:0")
    assert balance.series == ()
    assert dict(balance.facts)["available"] == str(2**53 + 1)


def test_exact_effective_unit_mapping_is_explicit_not_assumed():
    view = build_domain_view(financial(qualified=True))
    assert dict(panel(view, "balance:0:0").facts)["available"] == "0.23"
    np.testing.assert_array_equal(panel(view, "position:0:0").series[0].y, [.3])


def apf_result(*, gap=False):
    path = [dict(time_ns=10, unit_nav=1., investment_drawdown=0., segment_id=0),
            dict(time_ns=100, unit_nav=-.5, investment_drawdown=1.5, segment_id=0)]
    source = dict(status="PARTIAL" if gap else "SUPPORTED_RETURN", unit_path=path,
        physical_path=[dict(time_ns=10, physical_equity=100.), dict(time_ns=100, physical_equity=50.)],
        invalidity=[dict(time_ns=40, reasons=["VALUATION_MISSING"])] if gap else [])
    manifest = dict(key=dict(run_id="synthetic", revision="r1"), stage="research", evidence_role="development")
    return APFResult(Record.of(dict(schema="quantbt.apf_result.v1", plan=dict(reporting_currency="USD"),
        plan_id="synthetic-plan", series=[dict(manifest=manifest, panel=source)])))


def test_apf_uses_canonical_unit_nav_and_physical_funds_separately():
    view = build_domain_view(apf_result(), preset="apf")
    np.testing.assert_array_equal(panel(view, "0:unit").series[0].y, [1., -.5])
    np.testing.assert_array_equal(panel(view, "0:dd").series[0].y, [0., 1.5])
    np.testing.assert_array_equal(panel(view, "0:physical").series[0].y, [100., 50.])
    assert panel(view, "research").status == "UNAVAILABLE"


def test_apf_invalidity_break_is_not_interpolated_or_zeroed():
    view = build_domain_view(apf_result(gap=True), preset="apf")
    series = panel(view, "0:unit").series[0]
    np.testing.assert_array_equal(series.x, [10, 40, 100])
    np.testing.assert_allclose(series.y, [1., np.nan, -.5], equal_nan=True)


@pytest.mark.parametrize("theme", ("dark", "light"))
def test_artists_preserve_values_nanoseconds_and_unclipped_extrema(theme):
    view = build_domain_view(completed())
    figure = render_domain_view(view, theme=theme, figsize=(14, 9))
    equity, drawdown = figure.axes[:2]
    np.testing.assert_array_equal(equity.lines[0].get_xdata(), [0, 30, 60, 90])
    np.testing.assert_allclose(equity.lines[0].get_ydata(), [90., -50., np.nan, 80.], equal_nan=True)
    np.testing.assert_allclose(drawdown.lines[0].get_ydata(), [.1, 1.5, np.nan, .2], equal_nan=True)
    assert equity.get_xlabel().startswith("UTC nanoseconds from 10\nBaseline: 100.0")
    assert min(equity.get_ylim()) < -50 and max(drawdown.get_ylim()) > 1.5
    assert np.asarray(figure.canvas.buffer_rgba()).std() > 10
    np.testing.assert_array_equal(figure.get_size_inches(), [14., 9.])


def test_long_clock_uses_disclosed_ordered_axis_instead_of_collapsing_ns():
    series = DomainSeries("long", "Long horizon", np.array([10, 2**60, 2**60 + 1], dtype=np.int64),
                          np.array([1., 2., 3.]), "USD")
    view = DomainView("account", "account", "full", (DomainPanel("p", "Long path", "USD", (series,)),))
    figure = render_domain_view(view)
    np.testing.assert_array_equal(figure.axes[0].lines[0].get_xdata(), [0, 1, 2])
    assert "uneven time spacing" in " ".join(figure.axes[0].get_xlabel().split())


@pytest.mark.parametrize("theme", ("dark", "light"))
def test_apf_artist_arrays_are_retained_canonical_values(theme):
    view = build_domain_view(apf_result(), preset="apf")
    figure = render_domain_view(view, theme=theme)
    np.testing.assert_array_equal(figure.axes[0].lines[0].get_ydata(), [1., -.5])
    np.testing.assert_array_equal(figure.axes[1].lines[0].get_ydata(), [0., 1.5])
    np.testing.assert_array_equal(figure.axes[2].lines[0].get_ydata(), [100., 50.])
    assert "development" in figure.axes[0].get_xlabel()


def test_many_long_entity_labels_remain_in_typed_panels_without_aggregation():
    result = completed((100., 90.))
    labels = ["instrument_" + str(i) + "_with_a_long_declared_name" for i in range(12)]
    result.positions = pd.DataFrame({"Position_" + name: [i, i + 1] for i, name in enumerate(labels)},
                                    index=result.equity.index)
    view = build_domain_view(result, preset="portfolio")
    for i, name in enumerate(labels):
        np.testing.assert_array_equal(panel(view, "exposure:" + name).series[0].y, [i, i + 1])


@pytest.mark.parametrize("extension", ("png", "svg", "pdf"))
def test_atomic_export_refuses_overwrite_and_cleans_sibling_temp(tmp_path, extension):
    figure = render_domain_view(build_domain_view(completed((90.,))))
    destination = tmp_path / ("domain." + extension)
    assert export_figure(figure, destination) == destination
    contents = destination.read_bytes()
    assert len(contents) > 100
    with pytest.raises(FileExistsError):
        export_figure(figure, destination)
    assert destination.read_bytes() == contents
    assert list(tmp_path.iterdir()) == [destination]


def test_export_failure_never_publishes_partial_destination(tmp_path, monkeypatch):
    figure = render_domain_view(build_domain_view(completed((90.,))))
    def fail(stream, **options):
        stream.write(b"partial-image")
        raise RuntimeError("synthetic export failure")
    monkeypatch.setattr(figure, "savefig", fail)
    with pytest.raises(RuntimeError, match="synthetic export failure"):
        export_figure(figure, tmp_path / "failed.png")
    assert list(tmp_path.iterdir()) == []


def test_atomic_publication_occurs_only_after_complete_render(tmp_path, monkeypatch):
    import quantbt.viz.domain_renderer as renderer
    figure = render_domain_view(build_domain_view(completed((90.,))))
    original, observed = renderer.os.link, []
    def publish(source, destination):
        assert not Path(destination).exists()
        assert Path(source).read_bytes().startswith(b"\x89PNG")
        observed.append(True)
        return original(source, destination)
    monkeypatch.setattr(renderer.os, "link", publish)
    export_figure(figure, tmp_path / "complete.png")
    assert observed == [True]


def test_export_never_follows_or_replaces_an_existing_destination_symlink(tmp_path):
    original = tmp_path / "original.png"
    original.write_bytes(b"preserved")
    destination = tmp_path / "link.png"
    destination.symlink_to(original)
    figure = render_domain_view(build_domain_view(completed((90.,))))
    with pytest.raises(FileExistsError):
        export_figure(figure, destination)
    assert destination.is_symlink() and original.read_bytes() == b"preserved"
    assert len(list(tmp_path.iterdir())) == 2


def test_unavailable_panel_renders_reason_without_fake_artists():
    view = build_domain_view(completed((100.,)), preset="event")
    figure = render_domain_view(view)
    axis = next(axis for page in figure.quantbt_pages for axis in page.axes
                if getattr(axis, "quantbt_source_key", None) == "fills")
    assert not axis.lines and not axis.collections
    assert any("UNAVAILABLE" in text.get_text() for text in axis.texts)


def test_incompatible_units_and_bad_preset_are_rejected():
    first = DomainSeries("one", "one", np.array([10]), np.array([1.]), "USD")
    second = DomainSeries("two", "two", np.array([10]), np.array([2.]), "ETH")
    with pytest.raises(ValueError, match="unlike units"):
        DomainPanel("mixed", "Mixed", "USD", (first, second))
    with pytest.raises(ValueError, match="unknown domain preset"):
        build_domain_view(completed(), preset="invented")
    with pytest.raises(ValueError, match="completed result required"):
        build_domain_view(None)
    for preset in ("apf", "wfo"):
        with pytest.raises(TypeError, match="terminal financial snapshot"):
            build_domain_view(financial(), preset=preset)


def test_module_level_imports_do_not_load_matplotlib():
    import ast
    root = Path(__file__).resolve().parents[2] / "src" / "quantbt" / "viz"
    for source in root.glob("domain_*.py"):
        tree = ast.parse(source.read_text())
        for statement in tree.body:
            if isinstance(statement, ast.Import):
                assert all(not alias.name.startswith("matplotlib") for alias in statement.names)
            if isinstance(statement, ast.ImportFrom):
                assert not (statement.module or "").startswith("matplotlib")
