"""Measured options-label goldens; three retained synthetic render Figures."""
from textwrap import fill
from types import SimpleNamespace

import numpy as np
import pytest
from matplotlib.transforms import Bbox

from quantbt.viz.domain_geometry import fit_ylabel_margins
from quantbt.viz.domain_layout import plan_pages
from quantbt.viz.domain_renderer import render_domain_view
from quantbt.viz.domain_types import DomainPanel, DomainSeries, DomainView
from tools.q121_runtime.visual166_inputs import view_digest
from tools.q121_runtime.visual166_oracle import validate_coverage, validate_page


FIGURES = []
MEASURED_LEFT = 691.597222222
GOLDENS = (
    ("option:BTC-O0000.TEST:bid_price", "BTC-O0000.TEST quoted bid_price (producer convention)", "fill:BTC-O0003.TEST:price", 154.5),
    ("option:BTC-O0000.TEST:mark_price", "BTC-O0000.TEST quoted mark_price (producer convention)", "option:BTC-O0000.TEST:ask_price", 154.625),
    ("option:BTC-O0002.TEST:bid_price", "BTC-O0002.TEST quoted bid_price (producer convention)", "option:BTC-O0001.TEST:mark_price", 154.5),
    ("option:BTC-O0002.TEST:mark_price", "BTC-O0002.TEST quoted mark_price (producer convention)", "option:BTC-O0002.TEST:ask_price", 154.625),
)


class MeasuredAxis:
    def __init__(self, key, plot, label, unit="unit"):
        self.quantbt_source_key = key
        self.axison = True
        self.plot, self.label_box, self.unit = plot, label, unit
        self.moves = []
        self.legend = None
        self.yaxis = SimpleNamespace(label=SimpleNamespace(
            get_window_extent=lambda renderer: self.label_box, get_text=lambda: self.unit))

    def get_window_extent(self, renderer):
        return self.plot

    @property
    def bbox(self):
        return self.plot

    def get_position(self):
        return Bbox.from_bounds(self.plot.x0/1440, self.plot.y0/1000,
                                self.plot.width/1440, self.plot.height/1000)

    def set_position(self, bounds):
        left, bottom, width, height = bounds
        shift = left*1440-self.plot.x0
        self.plot = Bbox.from_bounds(left*1440, bottom*1000, width*1440, height*1000)
        self.label_box = self.label_box.translated(shift, 0)
        self.moves.append(bounds)

    def get_legend(self):
        return self.legend


def measured_pair(key="owner", unit="full unit", neighbor="neighbor", height=154.5):
    left = MeasuredAxis(neighbor, Bbox.from_extents(80, 100, 700, 400), Bbox.from_bounds(20, 150, 20, 30))
    owner = MeasuredAxis(key, Bbox.from_extents(815, 100, 1385, 400),
                         Bbox.from_bounds(MEASURED_LEFT, 150, 43, height), unit)
    draws = []
    figure = SimpleNamespace(axes=[left, owner], bbox=Bbox.from_bounds(0, 0, 1440, 1000),
                             get_figwidth=lambda: 14.4, transFigure=object(),
                             canvas=SimpleNamespace(get_renderer=lambda: None, draw=lambda: draws.append(True)))
    return figure, left, owner, draws


@pytest.mark.parametrize("key,unit,neighbor,height", GOLDENS)
def test_four_actual_measured_label_intersections_are_repaired(key, unit, neighbor, height):
    figure, left, owner, draws = measured_pair(key, unit, neighbor, height)
    original, label = owner.plot.frozen(), owner.label_box.frozen()
    intersection = label.intersection(label, left.plot)
    assert intersection.width == pytest.approx(8.402777778, abs=1e-9, rel=0)
    assert intersection.width > 2 and intersection.height > 2
    changes = fit_ylabel_margins(figure)
    assert len(changes) == 1 and draws == [True]
    assert changes[0]["reason"] == "Y_UNIT_LABEL_OVERLAPS_LEFT_PANEL"
    assert changes[0]["source_key"] == key and changes[0]["neighbor_source_keys"] == (neighbor,)
    assert changes[0]["shift_pixels"] == pytest.approx(10.402777778, abs=1e-9, rel=0)
    assert owner.label_box.x0 == pytest.approx(702, abs=1e-9, rel=0)
    np.testing.assert_allclose((owner.plot.x1, owner.plot.y0, owner.plot.y1),
                               (original.x1, original.y0, original.y1), rtol=0, atol=1e-9)
    assert owner.unit == unit and owner.label_box.width == label.width
    assert owner.label_box.height == label.height and not left.moves
    assert figure.quantbt_label_adjustments == changes
    assert fit_ylabel_margins(figure) == () and draws == [True]


def test_old_single_axis_inside_noop_needs_no_new_geometry_methods():
    def forbidden(*args):
        raise AssertionError("old no-op changed")
    axis = SimpleNamespace(quantbt_source_key="old", axison=True,
        yaxis=SimpleNamespace(label=SimpleNamespace(get_window_extent=lambda _: Bbox.from_bounds(-2, 10, 20, 30))),
        set_position=forbidden)
    figure = SimpleNamespace(axes=[axis], canvas=SimpleNamespace(get_renderer=lambda: None, draw=forbidden))
    assert fit_ylabel_margins(figure) == ()


@pytest.mark.parametrize("case", ("nonoverlap", "different_row", "width_two", "height_two", "unretained", "empty_label"))
def test_existing_geometry_pass_is_exact_noop(case):
    figure, left, owner, draws = measured_pair()
    if case == "nonoverlap":
        left.plot = Bbox.from_extents(80, 100, 680, 400)
    elif case == "different_row":
        left.plot = Bbox.from_extents(80, 500, 700, 800)
    elif case == "width_two":
        left.plot = Bbox.from_extents(80, 100, MEASURED_LEFT+2, 400)
    elif case == "height_two":
        left.plot = Bbox.from_extents(80, owner.label_box.y1-2, 700, 400)
    elif case == "unretained":
        del left.quantbt_source_key
    elif case == "empty_label":
        owner.unit = ""
    before = owner.plot.bounds, left.plot.bounds, owner.label_box.bounds
    intersection = owner.label_box.intersection(owner.label_box, left.plot)
    oracle_rejects = (hasattr(left, "quantbt_source_key") and bool(owner.unit)
        and intersection is not None and intersection.width > 2 and intersection.height > 2)
    assert not oracle_rejects
    assert fit_ylabel_margins(figure) == ()
    assert (owner.plot.bounds, left.plot.bounds, owner.label_box.bounds) == before
    assert not owner.moves and not left.moves and not draws


def test_neighbor_must_be_wholly_left_of_owner_plot():
    figure, left, owner, draws = measured_pair()
    left.plot = Bbox.from_extents(80, 100, 900, 400)
    assert fit_ylabel_margins(figure) == () and not owner.moves and not draws


@pytest.mark.parametrize("horizontal", (-5., 0., .5, 2., 2.001, 8.402777778))
@pytest.mark.parametrize("vertical", (-5., 0., .5, 2., 2.001, 100.))
def test_bounded_grid_new_trigger_is_subset_of_old_oracle_rejection(horizontal, vertical):
    figure, left, owner, draws = measured_pair()
    left.plot = Bbox.from_extents(80, owner.label_box.y1-vertical,
                                  owner.label_box.x0+horizontal, owner.label_box.y1+200)
    before = owner.plot.bounds, owner.label_box.bounds, left.plot.bounds
    intersection = owner.label_box.intersection(owner.label_box, left.plot)
    old_oracle_rejects = (intersection is not None
                          and intersection.width > 2 and intersection.height > 2)
    changes = fit_ylabel_margins(figure)
    assert bool(changes) == old_oracle_rejects
    if not old_oracle_rejects:
        assert (owner.plot.bounds, owner.label_box.bounds, left.plot.bounds) == before
        assert not owner.moves and not left.moves and not draws
        assert figure.quantbt_label_adjustments == ()
    else:
        assert len(changes) == 1 and draws == [True]


@pytest.mark.parametrize("outside", (False, True))
def test_both_paths_refuse_less_than_point_six_inches_before_mutation(outside):
    figure, left, owner, draws = measured_pair()
    owner.plot = Bbox.from_bounds(815, 100, 60, 300)
    if outside:
        owner.label_box = Bbox.from_bounds(-1000, 150, 43, 154.5)
    with pytest.raises(ValueError, match="larger figsize"):
        fit_ylabel_margins(figure)
    assert not owner.moves and not left.moves and not draws


@pytest.mark.parametrize("width", (43., 80.))
def test_original_outside_canvas_shift_and_reason_are_unchanged(width):
    figure, left, owner, draws = measured_pair()
    owner.label_box = Bbox.from_bounds(-10, 150, width, 154.5)
    original = owner.plot.frozen()
    assert fit_ylabel_margins(figure) == (dict(source_key="owner", original_left_pixels=-10.,
        shift_pixels=12., reason="Y_UNIT_LABEL_OUTSIDE_CANVAS"),)
    assert owner.label_box.x0 == pytest.approx(2, abs=1e-9, rel=0)
    assert owner.plot.x1 == pytest.approx(original.x1, abs=1e-9, rel=0)
    assert draws == [True] and not left.moves


@pytest.mark.parametrize("width", (900., 89.))
def test_outside_canvas_plus_neighbor_overlap_refuses_before_any_mutation(width):
    figure, left, owner, draws = measured_pair()
    owner.label_box = Bbox.from_bounds(-10, 150, width, 154.5)
    before = owner.plot.bounds, owner.label_box.bounds, left.plot.bounds
    after_old_shift = owner.label_box.translated(12, 0)
    intersection = after_old_shift.intersection(after_old_shift, left.plot)
    assert intersection.width > 2 and intersection.height > 2
    if width == 89:
        assert owner.label_box.intersection(owner.label_box, left.plot) is None
    with pytest.raises(ValueError, match="larger figsize"):
        fit_ylabel_margins(figure)
    assert (owner.plot.bounds, owner.label_box.bounds, left.plot.bounds) == before
    assert not owner.moves and not left.moves and not draws


def test_existing_legend_shift_is_bounded_by_available_right_space():
    figure, left, owner, draws = measured_pair()
    anchors = []
    owner.legend = SimpleNamespace(get_window_extent=lambda _: Bbox.from_extents(1300, 50, 1382, 70),
        get_bbox_to_anchor=lambda: Bbox.from_bounds(1300, 50, 0, 0),
        set_bbox_to_anchor=lambda anchor, transform: anchors.append((anchor, transform)))
    fit_ylabel_margins(figure)
    assert len(anchors) == 1 and anchors[0][1] is figure.transFigure
    assert anchors[0][0] == (1303/1440, 50/1000)
    assert draws == [True] and not left.moves


def test_synthetic_desktop_and_mobile_keep_view_data_units_and_geometry(monkeypatch):
    import quantbt.viz.domain_geometry as geometry

    panels = []
    times = np.array([1767225600000000000, 1767226500000000000, 1767227400000000000], dtype=np.int64)
    for index, (key, unit, _neighbor, _height) in enumerate(GOLDENS):
        series = DomainSeries(key, "Observed quote", times, np.array([20000., 20001., 20002.])+index, unit)
        panels.append(DomainPanel(key, "Observed option quote", unit, (series,)))
    view = DomainView("options", "options", "auto", tuple(panels))
    before = view_digest(view)
    snapshots = []
    original_fit = geometry.fit_ylabel_margins

    def capture_fit(figure):
        # Retain even a render that later fails repair or validation.
        FIGURES.append(figure)
        snapshots.append((figure, {axis.quantbt_source_key: axis.get_window_extent().frozen()
                                   for axis in figure.axes if hasattr(axis, "quantbt_source_key")}))
        return original_fit(figure)

    monkeypatch.setattr(geometry, "fit_ylabel_margins", capture_fit)
    for size, expected in (((14.4, 10), 1), ((7.2, 11), 2)):
        pages = plan_pages(view, size)
        first = render_domain_view(view, theme="light", figsize=size)
        figures = first.quantbt_pages
        FIGURES.extend(figure for figure in figures if not any(saved is figure for saved in FIGURES))
        assert len(figures) == expected and len(pages) == expected
        assert [(figure.quantbt_layout.columns, figure.quantbt_layout.rows,
                 tuple(tile.source_key for tile in figure.quantbt_layout.tiles)) for figure in figures] == [
                    (page.columns, page.rows, tuple(tile.source_key for tile in page.tiles)) for page in pages]
        neighbor_repairs = [change for figure in figures for change in figure.quantbt_label_adjustments
                            if change["reason"] == "Y_UNIT_LABEL_OVERLAPS_LEFT_PANEL"]
        assert bool(neighbor_repairs) == (expected == 1)
        validate_coverage(figures, view)
        for figure in figures:
            assert figure in FIGURES and figure.quantbt_view is view
            validate_page(figure, source_view=view)
            renderer = figure.canvas.get_renderer()
            boxes = next(boxes for saved, boxes in snapshots if saved is figure)
            for axis, tile in zip((a for a in figure.axes if hasattr(a, "quantbt_source_key")),
                                   figure.quantbt_layout.tiles, strict=True):
                old, new = boxes[axis.quantbt_source_key], axis.get_window_extent(renderer)
                np.testing.assert_allclose((new.x1, new.y0, new.y1), (old.x1, old.y0, old.y1), rtol=0, atol=1e-7)
                assert new.width >= 60 and axis.get_ylabel() == fill(tile.panel.unit, 23)
                line = next(line for line in axis.lines if line.get_label() == tile.legend_labels[0])
                np.testing.assert_array_equal(line.get_ydata(), tile.panel.series[0].y)
    assert view_digest(view) == before
    assert len(FIGURES) == 3 and len({id(figure) for figure in FIGURES}) == 3
