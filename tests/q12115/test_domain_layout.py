"""Source-authored paging/export/geometry contracts; runtime qualification is separate."""

from dataclasses import replace

import numpy as np
import pytest

from quantbt.viz.domain_layout import plan_pages
from quantbt.viz.domain_renderer import export_pages, render_domain_view
from quantbt.viz.domain_types import DomainPanel, DomainSeries, DomainView


def plotted(count=12):
    panels = []
    for index in range(count):
        series = DomainSeries(str(index), "Actual accepted", np.array([10, 100], dtype=np.int64),
            np.array([index, -index], dtype=float), "USD", role="entity", entity=str(index))
        panels.append(DomainPanel(str(index), "Instrument " + str(index) + " with a long retained name",
                                  "USD", (series,)))
    return DomainView("portfolio", "portfolio", "full", tuple(panels))


def test_positive_equity_is_not_flattened_by_a_forced_zero_axis():
    from quantbt.viz.domain_renderer import _utc_label

    series = DomainSeries("equity", "Actual equity", np.array([10, 20]), np.array([20_000., 20_100.]), "USD")
    view = DomainView("account", "account", "full", (DomainPanel("equity", "Equity", "USD", (series,)),))
    figure = render_domain_view(view)
    assert figure.axes[0].get_ylim()[0] > 19_000.
    np.testing.assert_array_equal(figure.axes[0].lines[0].get_ydata(), series.y)
    assert "000000000 ns" not in _utc_label(1_735_689_600_000_000_000)
    assert "000000017 ns" in _utc_label(1_735_689_600_000_000_017)


@pytest.mark.parametrize("figsize", ((8, 6), (14, 9)))
@pytest.mark.parametrize("theme", ("dark", "light"))
def test_many_panels_paginate_preserving_every_artist_and_canvas(figsize, theme):
    view = plotted()
    first = render_domain_view(view, theme=theme, figsize=figsize)
    assert isinstance(first.quantbt_pages, tuple) and len(first.quantbt_pages) > 1
    seen = []
    for figure in first.quantbt_pages:
        np.testing.assert_array_equal(figure.get_size_inches(), figsize)
        assert figure.quantbt_pages is first.quantbt_pages
        assert np.asarray(figure.canvas.buffer_rgba()).std() > 10
        for axis in figure.axes:
            if hasattr(axis, "quantbt_source_key") and axis.lines:
                seen.append(axis.quantbt_source_key)
                source = next(p for p in view.panels if p.key == axis.quantbt_source_key)
                np.testing.assert_array_equal(axis.lines[0].get_ydata(), source.series[0].y)
                assert axis.get_window_extent().height > 35
    assert seen == [p.key for p in view.panels]


@pytest.mark.parametrize("count", (2, 3))
def test_small_default_figures_keep_original_artist_order_on_first_page(count):
    first = render_domain_view(plotted(count))
    assert len(first.quantbt_pages) == 1
    for index in range(count):
        np.testing.assert_array_equal(first.axes[index].lines[0].get_xdata(), [0, 90])
        np.testing.assert_array_equal(first.axes[index].lines[0].get_ydata(), [index, -index])


@pytest.mark.parametrize("figsize", ((8, 6), (14, 9)))
def test_long_tables_split_by_line_budget_with_lossless_fragments(figsize):
    value = "  " + repr({"long_parameter_" + str(i): i for i in range(100)}) + "\nend\t  "
    facts = tuple(("Fold " + str(i), value) for i in range(5))
    table = DomainPanel("selection", "Original selected parameters", "producer evidence", facts=facts)
    view = DomainView("wfo", "wfo", "auto", (table,))
    plans = plan_pages(view, figsize)
    assert len(plans) > 1
    for index, (key, original) in enumerate(facts):
        rows = [row for page in plans for tile in page.tiles for row in tile.facts if row.index == index]
        assert "".join(row.key_fragment for row in rows) == key
        assert "".join(row.value_fragment for row in rows) == original
    first = render_domain_view(view, figsize=figsize)
    for figure in first.quantbt_pages:
        renderer = figure.canvas.get_renderer()
        for axis in figure.axes:
            for artist in axis.tables:
                for cell in artist.get_celld().values():
                    text = cell.get_text().get_window_extent(renderer)
                    bounds = cell.get_window_extent(renderer)
                    assert text.height <= bounds.height + 2
                    assert text.width <= bounds.width + 2


def test_many_series_split_display_groups_without_dropping_observations():
    base = plotted(1).panels[0]
    series = tuple(replace(base.series[0], key=str(i), label="Series " + str(i),
                           y=np.array([i, i + 1.])) for i in range(11))
    view = DomainView("portfolio", "portfolio", "full", (replace(base, series=series),))
    plans = plan_pages(view, (8, 6))
    retained = [s for page in plans for tile in page.tiles for s in tile.panel.series]
    assert [s.key for s in retained] == [s.key for s in series]
    for left, right in zip(retained, series, strict=True):
        np.testing.assert_array_equal(left.y, right.y)


@pytest.mark.parametrize("figsize", ((8, 6), (14, 9)))
def test_category_ticks_are_bounded_but_bars_and_complete_key_are_retained(figsize):
    labels = tuple("Fold " + str(i) + " with a long original identifier" for i in range(30))
    series = DomainSeries("folds", "Producer metric", np.arange(30, dtype=np.int64), np.arange(30.),
                          "objective", kind="bar", clock="category", labels=labels)
    view = DomainView("wfo", "wfo", "auto", (DomainPanel("folds", "Forward metric", "objective", (series,)),))
    first = render_domain_view(view, figsize=figsize)
    axis = first.axes[0]
    assert len(axis.patches) == 30 and len(axis.get_xticks()) <= 4
    for index, patch in enumerate(axis.patches):
        assert patch.get_height() == index
    fragments = [row.value_fragment for page in first.quantbt_pages
                 for tile in page.quantbt_layout.tiles for row in tile.facts if row.index >= 0]
    assert "".join(fragments) == "".join(labels)


def test_long_span_ticks_show_utc_dates_with_explicit_ordered_spacing():
    original = plotted(1)
    times = np.array([1_000_000_000_000_000_010, 1_700_000_000_000_000_010,
                      1_700_000_000_000_000_011], dtype=np.int64)
    series = replace(original.panels[0].series[0], x=times, y=np.array([1., 2., 3.]), valid=None)
    view = replace(original, panels=(replace(original.panels[0], series=(series,)),))
    figure = render_domain_view(view)
    np.testing.assert_array_equal(figure.axes[0].lines[0].get_xdata(), [0, 1, 2])
    labels = " ".join(t.get_text() for t in figure.axes[0].get_xticklabels())
    assert "2001-09-09" in labels and "2023-11-14" in labels and "UTC" in labels
    assert "uneven time spacing" in " ".join(figure.axes[0].get_xlabel().split())


def test_theme_colors_do_not_inherit_ambient_legacy_legend_or_grid():
    import matplotlib as mpl
    from matplotlib.colors import to_rgba

    with mpl.rc_context({"legend.facecolor": "white", "legend.labelcolor": "black", "grid.color": "red"}):
        first = render_domain_view(plotted(1), theme="dark")
        legend = first.axes[0].get_legend()
        assert to_rgba(legend.get_texts()[0].get_color()) == to_rgba("#c9d1d9")
        assert to_rgba(first.axes[0].get_ygridlines()[0].get_color()) == to_rgba("#21262d")
        assert mpl.rcParams["legend.facecolor"] == "white"


@pytest.mark.parametrize("extension", ("png", "svg"))
def test_numbered_page_exports_preserve_size_and_refuse_any_collision(tmp_path, extension):
    first = render_domain_view(plotted(9), figsize=(8, 6))
    path = tmp_path / ("report." + extension)
    outputs = export_pages(first.quantbt_pages, path)
    assert len(outputs) == len(first.quantbt_pages)
    assert outputs[0].name == "report.page-001." + extension
    assert all(p.stat().st_size > 100 for p in outputs) and not path.exists()
    before = [p.read_bytes() for p in outputs]
    with pytest.raises(FileExistsError):
        export_pages(first.quantbt_pages, path)
    assert [p.read_bytes() for p in outputs] == before
    assert sorted(tmp_path.iterdir()) == sorted(outputs)


def test_pdf_exports_all_pages_into_one_atomic_file(tmp_path):
    first = render_domain_view(plotted(9), figsize=(8, 6))
    outputs = export_pages(first.quantbt_pages, tmp_path / "report.pdf")
    assert len(outputs) == 1 and outputs[0].read_bytes().startswith(b"%PDF")
    assert len(first.quantbt_pages) > 1


def test_late_page_render_failure_publishes_no_files(tmp_path, monkeypatch):
    first = render_domain_view(plotted(5), figsize=(8, 6))
    def fail(stream, **options):
        stream.write(b"partial")
        raise RuntimeError("late page failure")
    monkeypatch.setattr(first.quantbt_pages[-1], "savefig", fail)
    with pytest.raises(RuntimeError, match="late page failure"):
        export_pages(first.quantbt_pages, tmp_path / "report.png")
    assert list(tmp_path.iterdir()) == []


def test_publication_race_does_not_overwrite_and_rolls_back_owned_links(tmp_path, monkeypatch):
    import quantbt.viz.domain_renderer as module

    first = render_domain_view(plotted(5), figsize=(8, 6))
    original, attempts = module.os.link, []
    def race(source, destination):
        attempts.append(destination)
        if len(attempts) == 2:
            destination.write_bytes(b"concurrent-owner")
        return original(source, destination)
    monkeypatch.setattr(module.os, "link", race)
    with pytest.raises(FileExistsError):
        export_pages(first.quantbt_pages, tmp_path / "report.png")
    assert [p.name for p in tmp_path.iterdir()] == ["report.page-002.png"]
    assert (tmp_path / "report.page-002.png").read_bytes() == b"concurrent-owner"
