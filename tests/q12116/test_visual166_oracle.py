"""Synthetic artist controls; never execute an account or optimizer."""
from dataclasses import replace

import numpy as np
import pytest

from quantbt.viz.domain_layout import plan_pages
from quantbt.viz.domain_renderer import render_domain_view
from quantbt.viz.domain_types import DomainPanel, DomainSeries, DomainView
from tools.q121_runtime.visual166_inputs import batches, view_digest
from tools.q121_runtime.visual166_oracle import validate_coverage, validate_page

FIGURES = []


def render(view, size=(8, 6)):
    count = len(plan_pages(view, size))
    if len(FIGURES)+count > 16:
        raise ValueError("source-only synthetic Figure budget exceeded")
    first = render_domain_view(view, theme="light", figsize=size)
    FIGURES.extend(first.quantbt_pages)
    return first


def view(kind="line", clock="time"):
    x = np.array([10, 11, 12]) if clock == "category" else np.array([10, 10+2**54, 11+2**54])
    series = DomainSeries("a", "Recorded quantity", x, np.array([1., np.nan, -2.]), "native lots",
        kind=kind, clock=clock, labels=("a", "b", "c") if clock == "category" else ())
    return DomainView("test", "test", "full", (DomainPanel("qty", "Quantity", "native lots", (series,),
        status="PARTIAL", reason="retained invalid mask", facts=(("Source", "synthetic"),)),))


@pytest.mark.parametrize("kind", ("line", "step", "scatter", "bar"))
@pytest.mark.parametrize("clock", ("time", "category"))
def test_all_artist_kinds_keep_original_values_clocks_and_masks(kind, clock):
    source = view(kind, clock); before = view_digest(source)
    first = render(source)
    rows = [validate_page(p) for p in first.quantbt_pages]
    assert sum(r["numeric_values"] for r in rows) == 3
    validate_coverage(first.quantbt_pages, source)
    if clock == "category":
        with pytest.raises(ValueError, match="category"):
            validate_coverage(first.quantbt_pages[:-1], source)
    axis = first.axes[0]
    artist = axis.lines[0] if kind in {"line", "step"} else axis.collections[0] if kind == "scatter" else axis.containers[0].patches[0]
    artist.set_visible(False)
    with pytest.raises(ValueError, match="hidden"): validate_page(first, source_view=source)
    artist.set_visible(True)
    if kind == "bar":
        artist.set_y(7)
        with pytest.raises(ValueError, match="baseline"): validate_page(first, source_view=source)
        artist.set_y(0)
    if kind == "scatter":
        artist.set_offset_transform(axis.transAxes)
        with pytest.raises(ValueError, match="offset transform"): validate_page(first, source_view=source)
        artist.set_offset_transform(axis.transData)
    tile = first.quantbt_layout.tiles[0]
    first.quantbt_layout = replace(first.quantbt_layout, tiles=(replace(tile, caption=""),))
    with pytest.raises(ValueError, match="metadata facts missing"):
        validate_coverage(first.quantbt_pages, source)
    first.quantbt_layout = replace(first.quantbt_layout, tiles=(tile,))
    validate_page(first, source_view=source)
    assert view_digest(source) == before


def test_corrupt_line_and_reference_are_not_accepted():
    source = view(); first = render(source); axis = first.axes[0]
    line = axis.lines[0]; old = line.get_ydata().copy()
    line.set_ydata([0., 0., 0.])
    with pytest.raises(AssertionError): validate_page(first)
    line.set_ydata(old)
    reference = axis.lines[-1]; reference.set_ydata([1, 1])
    with pytest.raises(AssertionError): validate_page(first)
    reference.set_ydata([0, 0])
    extra = axis.plot([0, 1], [0, 1])[0]
    with pytest.raises(ValueError, match="artist types"): validate_page(first)
    extra.remove(); validate_page(first)
    tile = first.quantbt_layout.tiles[0]
    forged = replace(tile.panel.series[0], y=np.array([0., np.nan, 0.]))
    first.quantbt_layout = replace(first.quantbt_layout, tiles=(replace(tile, panel=replace(tile.panel, series=(forged,))),))
    line.set_ydata([0., np.nan, 0.])
    with pytest.raises(AssertionError): validate_page(first, source_view=source)
    first.quantbt_layout = replace(first.quantbt_layout, tiles=(tile,)); line.set_ydata(old)
    heading = first.texts[0]; old_position = heading.get_position()
    heading.set_position((0, 5))
    with pytest.raises(ValueError, match="outside canvas"): validate_page(first, source_view=source)
    heading.set_position(old_position)
    validate_page(first, source_view=source)


def test_table_fragments_labels_and_all_units_are_lossless():
    facts = (("Long parameter name", repr({"parameter_"+str(i):i for i in range(20)})),)
    source = DomainView("test", "test", "full", (DomainPanel("selection", "Original params", "producer units", facts=facts),))
    first = render(source, (7.2, 11))
    for page in first.quantbt_pages: validate_page(page)
    validate_coverage(first.quantbt_pages, source)
    table = first.axes[0].tables[0]; cell = table.get_celld()[1, 1]; before = cell.get_text().get_text()
    cell.get_text().set_text("spoofed unit")
    with pytest.raises(ValueError, match="table text"): validate_page(first)
    cell.get_text().set_text(before)


def test_split_series_coverage_detects_omission_or_duplication():
    base = view().panels[0]
    series = tuple(replace(base.series[0], key=str(i), label="Series "+str(i)) for i in range(4))
    source = DomainView("test", "test", "full", (replace(base, series=series),))
    first = render(source)
    validate_coverage(first.quantbt_pages, source)
    with pytest.raises(ValueError, match="duplicated"):
        validate_coverage(first.quantbt_pages+first.quantbt_pages, source)


def test_unavailable_does_not_become_zero_curve():
    source = DomainView("test", "test", "full", (DomainPanel("rq", "R/Q", "Sharpe", status="UNAVAILABLE",
        reason="No authorized matched native/meta evidence"),))
    first = render(source)
    assert validate_page(first)["unavailable_tiles"] == 1
    validate_coverage(first.quantbt_pages, source)
    with pytest.raises(ValueError, match="missing original panel"):
        validate_coverage((), source)


def test_whole_request_batching_is_stable_and_bounded():
    jobs = [dict(id=str(i), pages=n) for i, n in enumerate((11, 11, 4, 3, 1, 1))]
    assert batches(jobs) == [["0", "1"], ["2", "3", "4", "5"]]
    with pytest.raises(ValueError, match="whole logical"):
        batches([dict(id="large", pages=25)])
    with pytest.raises(ValueError, match="positive"):
        batches(jobs, maximum=0)
