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
        neighbors = []
        outside = label.x0 < -2
        pixels = 2-label.x0 if outside else 0
        shifted_label = label.translated(pixels, 0) if outside else label
        # Only repair intersections rejected after the original canvas shift.
        for other in figure.axes:
            if other is axis or not hasattr(other, "quantbt_source_key"):
                continue
            other_box = other.get_window_extent(renderer)
            if other_box.x1 > axis.get_window_extent(renderer).x0:
                continue
            intersection = shifted_label.intersection(shifted_label, other_box)
            if (intersection is not None and intersection.width > 2 and intersection.height > 2
                    and axis.yaxis.label.get_text()):
                neighbors.append((other.quantbt_source_key, other_box.x1))
        if neighbors:
            pixels = max(pixels, max(right for _key, right in neighbors)+2-label.x0)
            reason = ("Y_UNIT_LABEL_OUTSIDE_CANVAS_AND_OVERLAPS_LEFT_PANEL" if outside
                      else "Y_UNIT_LABEL_OVERLAPS_LEFT_PANEL")
        elif outside:
            reason = "Y_UNIT_LABEL_OUTSIDE_CANVAS"
        else:
            continue
        delta = pixels/figure.bbox.width
        box = axis.get_position()
        if (box.width-delta)*figure.get_figwidth() < .6:
            raise ValueError("unit label exceeds requested canvas; use a larger figsize")
        _shift_legend(axis, figure, delta*figure.bbox.width, renderer)
        axis.set_position((box.x0+delta, box.y0, box.width-delta, box.height))
        change = dict(source_key=axis.quantbt_source_key, original_left_pixels=float(label.x0),
                      shift_pixels=float(delta*figure.bbox.width), reason=reason)
        if neighbors:
            change["neighbor_source_keys"] = tuple(key for key, _right in neighbors)
        changes.append(change)
    if changes:
        figure.canvas.draw()
    figure.quantbt_label_adjustments = tuple(changes)
    return tuple(changes)
