"""Actual APF service -> canonical snapshot -> artists, not hand-built report mocks."""

import numpy as np
import pytest

from quantbt.diagnostics.apf import EvidenceBundle
from quantbt.viz.domain_views import build_domain_view

from .test_independent_support import (
    YEAR, event, evidence, flow_metadata, metric, panel_of, result_for,
)


def data_axis(figure, key):
    matches = [axis for page in figure.quantbt_pages for axis in page.axes
               if getattr(axis, "quantbt_source_key", None) == key and axis.lines]
    assert len(matches) == 1, key
    return matches[0]


def snapshot_series(view, key):
    return next(panel for panel in view.panels if panel.key == key).series[0]


def assert_artist(figure, key, expected_x, expected_y):
    axis = data_axis(figure, key)
    artist = axis.lines[0]
    np.testing.assert_array_equal(artist.get_xdata(), expected_x)
    np.testing.assert_allclose(artist.get_ydata(), expected_y, rtol=0, atol=2e-14, equal_nan=True)
    return axis


@pytest.mark.parametrize("theme", ("light", "dark"))
def test_offsetting_flow_extrema_reach_public_artists_without_financial_recomputation(
    monkeypatch, tmp_path, theme,
):
    pytest.importorskip("matplotlib")
    flows = [
        event(YEAR // 2, 20., 100., 120., event_id="deposit", sequence=1),
        event(YEAR // 2, 20., 240., 220., event_id="withdrawal", sequence=2,
              source="account", target="investor", kind="WITHDRAWAL"),
    ]
    bundle = evidence((100., 220.), meta=flow_metadata(), cashflows=flows)
    result = result_for(bundle)
    before, source_before = result.to_json(), bundle.record.payload
    panel = panel_of(result)
    assert metric(panel, "total_return") == 1
    assert metric(panel, "investment_max_drawdown") == 0
    assert metric(panel, "physical_funds_max_drawdown") == pytest.approx(1 / 12)

    import quantbt.diagnostics.apf.normalization as normalization
    import quantbt.metrics.reporting.flow_units as flow_units

    def forbidden(*args, **kwargs):
        pytest.fail("canonical rendering re-entered financial normalization")

    monkeypatch.setattr(normalization, "normalize", forbidden)
    monkeypatch.setattr(flow_units, "exact_interval", forbidden)
    monkeypatch.setattr(flow_units, "reduce_unit_path", forbidden)
    figure = result.plot(view="canonical", theme=theme, export=tmp_path / "flows.png")
    try:
        # A full year exceeds exact float nanosecond spacing: disclosed ordered x-axis.
        x = [0, 1, 1, 1, 1, 2]
        unit = assert_artist(figure, "0:unit", x, [1., 1., 1., 2., 2., 2.])
        assert_artist(figure, "0:dd", x, [0., 0., 0., 0., 0., 0.])
        physical = assert_artist(figure, "0:physical", x, [100., 100., 120., 240., 220., 220.])
        assert "uneven time spacing" in " ".join(unit.get_xlabel().split())
        assert physical.get_title(loc="left") == "independent | Physical funds (not TWR)"
        assert max(physical.get_ylim()) > 240
        for key, field, path in (("0:unit", "unit_nav", "unit_path"),
                                 ("0:dd", "investment_drawdown", "unit_path"),
                                 ("0:physical", "physical_equity", "physical_path")):
            series = snapshot_series(figure.quantbt_view, key)
            np.testing.assert_array_equal(series.y, [row[field] for row in panel[path]])
        from matplotlib.image import imread

        assert figure.quantbt_export_paths
        for path in figure.quantbt_export_paths:
            pixels = imread(path)
            assert pixels.shape[0] > 100 and pixels.shape[1] > 100
            assert pixels[..., :3].std() > .03
        assert result.to_json() == before
        assert bundle.record.payload == source_before
    finally:
        for page in figure.quantbt_pages:
            page.clear()


def test_negative_equity_is_a_plotted_crossing_not_a_missing_log_gap():
    pytest.importorskip("matplotlib")
    result = result_for(evidence((100., 160., -40.), times=(0, YEAR // 2, YEAR)))
    panel = panel_of(result)
    assert panel["rows"][-1]["log_reason"] == "NONPOSITIVE_GROSS_RETURN"
    figure = result.plot(view="canonical", theme="light")
    try:
        unit = assert_artist(figure, "0:unit", [0, 1, 2], [1., 1.6, -.4])
        drawdown = assert_artist(figure, "0:dd", [0, 1, 2], [0., 0., 1.25])
        assert_artist(figure, "0:physical", [0, 1, 2], [100., 160., -40.])
        assert min(unit.get_ylim()) < -.4
        assert max(drawdown.get_ylim()) > 1.25
        assert drawdown.yaxis_inverted()
        assert metric(panel, "investment_max_drawdown") == 1.25
    finally:
        for page in figure.quantbt_pages:
            page.clear()


def test_missing_mark_and_new_segment_cannot_be_joined_by_the_canonical_artist():
    pytest.importorskip("matplotlib")
    times = (0, YEAR // 4, YEAR // 2, 3 * YEAR // 4, YEAR)
    bundle = evidence((100., 90., None, 100., 110.), times=times)
    data = bundle.record.data
    data["manifest"].pop("table_digest")
    data["tables"]["economic_path"][2]["status"] = "MISSING"
    for row in data["tables"]["economic_path"][-2:]:
        row["segment_id"] = "new-scope"
    result = result_for(EvidenceBundle.from_frames(data["manifest"], **data["tables"]))
    panel = panel_of(result)
    assert metric(panel, "total_return") is None
    assert "EXPLICIT_SEGMENT_BOUNDARY_NO_STITCHING" in panel["reasons"]
    view = build_domain_view(result, preset="apf")
    series = snapshot_series(view, "0:unit")
    np.testing.assert_array_equal(series.x, [times[0], times[1], times[2],
                                           times[3], times[3], times[3], times[4]])
    np.testing.assert_allclose(series.y, [1., .9, np.nan, np.nan, np.nan, 1., 1.1],
                               rtol=0, atol=2e-14, equal_nan=True)
    figure = result.plot(view="canonical", theme="light")
    try:
        assert_artist(figure, "0:unit", [0, 1, 2, 3, 3, 3, 4], series.y)
        assert_artist(figure, "0:physical", [0, 1, 2, 3, 3, 4],
                      [100., 90., np.nan, np.nan, 100., 110.])
        assert not snapshot_series(figure.quantbt_view, "0:unit").valid[2:5].any()
    finally:
        for page in figure.quantbt_pages:
            page.clear()


def test_unknown_flow_history_has_physical_artists_but_no_invented_unit_track_record():
    pytest.importorskip("matplotlib")
    result = result_for(evidence((100., 120.), flow_contract="UNKNOWN"))
    panel = panel_of(result)
    assert "FLOW_HISTORY_UNKNOWN" in panel["reasons"]
    assert metric(panel, "total_return") is None
    figure = result.plot(view="canonical", theme="light")
    try:
        for key in ("0:unit", "0:dd"):
            axes = [axis for page in figure.quantbt_pages for axis in page.axes
                    if getattr(axis, "quantbt_source_key", None) == key]
            assert axes and all(not axis.lines for axis in axes)
            assert any("UNAVAILABLE" in text.get_text() for axis in axes for text in axis.texts)
        assert_artist(figure, "0:physical", [0, 0, 1, 1], [np.nan, 100., np.nan, 120.])
    finally:
        for page in figure.quantbt_pages:
            page.clear()
