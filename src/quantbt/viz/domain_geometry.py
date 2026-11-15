"""Repair measured unit-label clipping without changing data or page layout."""


def _shift_legend(axis, figure, pixels, renderer):
    legend = axis.get_legend()
    if legend is None:
        return 0
    pixels = min(pixels, max(0, axis.bbox.x1-legend.get_window_extent(renderer).x1))
    if pixels:
        anchor = legend.get_bbox_to_anchor()
        legend.set_bbox_to_anchor(((anchor.x0+pixels)/figure.bbox.width,
                                   anchor.y0/figure.bbox.height), transform=figure.transFigure)
    return pixels


def fit_ylabel_margins(figure):
    renderer = figure.canvas.get_renderer()
    changes = []
    for axis in figure.axes:
        if not hasattr(axis, "quantbt_source_key") or not axis.axison:
            continue
        label = axis.yaxis.label.get_window_extent(renderer)
        if label.x0 >= -2:
            continue
        delta = (2-label.x0)/figure.bbox.width
        box = axis.get_position()
        if (box.width-delta)*figure.get_figwidth() < .6:
            raise ValueError("unit label exceeds requested canvas; use a larger figsize")
        _shift_legend(axis, figure, delta*figure.bbox.width, renderer)
        axis.set_position((box.x0+delta, box.y0, box.width-delta, box.height))
        changes.append(dict(source_key=axis.quantbt_source_key, original_left_pixels=float(label.x0),
                            shift_pixels=float(delta*figure.bbox.width), reason="Y_UNIT_LABEL_OUTSIDE_CANVAS"))
    if changes:
        figure.canvas.draw()
    figure.quantbt_label_adjustments = tuple(changes)
    return tuple(changes)
