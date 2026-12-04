"""Legend movement stays within its old panel; no real Figure allocation."""
from types import SimpleNamespace

import pytest
from matplotlib.transforms import Bbox

from quantbt.viz.domain_geometry import _shift_legend

FIGURES = []


@pytest.mark.parametrize("right,expected", ((680, 10), (699, 1), (710, 0)))
def test_repaired_legend_cannot_gain_new_right_overflow(right, expected):
    moved = []
    transform = object()
    legend = SimpleNamespace(get_window_extent=lambda _:Bbox.from_bounds(80, 30, right-80, 20),
        get_bbox_to_anchor=lambda:Bbox.from_bounds(80, 30, 0, 0),
        set_bbox_to_anchor=lambda anchor, **kwargs:moved.append((anchor, kwargs)))
    axis = SimpleNamespace(get_legend=lambda:legend, bbox=Bbox.from_bounds(80, 50, 620, 400))
    figure = SimpleNamespace(bbox=Bbox.from_bounds(0, 0, 720, 1100), transFigure=transform)
    assert _shift_legend(axis, figure, 10, None) == expected
    assert moved == ([(((80+expected)/720, 30/1100), dict(transform=transform))] if expected else [])
    if expected:
        assert right+expected <= axis.bbox.x1


def test_missing_legend_requires_no_other_figure_operations():
    assert _shift_legend(SimpleNamespace(get_legend=lambda:None), object(), 10, None) == 0
