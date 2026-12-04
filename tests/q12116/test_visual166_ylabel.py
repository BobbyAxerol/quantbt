"""Measured unit-label repair; no account execution or hidden unit shortening."""
from types import SimpleNamespace

import numpy as np
import pytest
from matplotlib.transforms import Bbox

from quantbt.viz.domain_geometry import fit_ylabel_margins
from quantbt.viz.domain_renderer import render_domain_view
from quantbt.viz.domain_types import DomainPanel, DomainSeries, DomainView
from tools.q121_runtime.visual166_inputs import view_digest
from tools.q121_runtime.visual166_oracle import validate_page, validate_coverage

FIGURES = []


def test_previously_inside_label_is_exact_noop():
    def forbidden(*args):
        raise AssertionError("a qualified axis was changed")
    label = SimpleNamespace(get_window_extent=lambda _:Bbox.from_bounds(-2, 10, 20, 30))
    axis = SimpleNamespace(quantbt_source_key="unchanged", axison=True, yaxis=SimpleNamespace(label=label),
                           set_position=forbidden)
    figure = SimpleNamespace(axes=[axis], canvas=SimpleNamespace(get_renderer=lambda:None, draw=forbidden))
    assert fit_ylabel_margins(figure) == ()


def test_label_repair_refuses_to_destroy_plot_width():
    label = SimpleNamespace(get_window_extent=lambda _:Bbox.from_bounds(-1000, 10, 20, 30))
    axis = SimpleNamespace(quantbt_source_key="too-wide", axison=True, yaxis=SimpleNamespace(label=label),
                           get_position=lambda:Bbox.from_bounds(.1, .2, .8, .6))
    figure = SimpleNamespace(axes=[axis], bbox=Bbox.from_bounds(0, 0, 720, 1100), get_figwidth=lambda:7.2,
                             canvas=SimpleNamespace(get_renderer=lambda:None))
    with pytest.raises(ValueError, match="larger figsize"):
        fit_ylabel_margins(figure)


def test_actual_mobile_currency_bucket_unit_is_not_clipped_or_rewritten():
    names = ("available", "reserved", "locked", "principal", "interest", "receivable", "payable")
    unit = "currency[0] raw native counts"
    series = DomainSeries("balance", "Account 0 / currency 0", np.arange(7),
        np.array([100700., 0, 0, 0, 0, 0, 0]), unit, clock="category", kind="bar", labels=names)
    view = DomainView("financial", "financial", "auto", (
        DomainPanel("twr", "Investment return / drawdown", "fraction", status="UNAVAILABLE", reason="No canonical returns"),
        DomainPanel("balance:0:0", "Account 0 / currency 0", unit, (series,))))
    before = view_digest(view)
    first = render_domain_view(view, theme="light", figsize=(7.2, 11))
    FIGURES.extend(first.quantbt_pages)
    assert len(FIGURES) == 2
    repairs = [row for page in FIGURES for row in page.quantbt_label_adjustments]
    assert len(repairs) == 1 and repairs[0]["source_key"] == "balance:0:0"
    assert repairs[0]["original_left_pixels"] < -2 and repairs[0]["shift_pixels"] > 0
    for page in FIGURES:
        validate_page(page, source_view=view)
    validate_coverage(FIGURES, view)
    assert view_digest(view) == before
