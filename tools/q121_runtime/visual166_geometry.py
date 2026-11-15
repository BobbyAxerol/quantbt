"""Visibility and on-canvas geometry checks for retained chart content."""
import numpy as np


def visible(artist, axis=None):
    from matplotlib.colors import to_rgba
    if not artist.get_visible() or artist.get_alpha() == 0:
        raise ValueError("retained artist is hidden")
    if hasattr(artist, "get_color"):
        color = to_rgba(artist.get_color(), artist.get_alpha())
        if color[3] <= 0 or axis is not None and np.linalg.norm(np.asarray(color[:3])-axis.get_facecolor()[:3]) < .01:
            raise ValueError("retained artist is transparent or background-colored")


def contains(outer, inner, reason):
    if (inner.x0 < outer.x0-2 or inner.y0 < outer.y0-2 or inner.x1 > outer.x1+2 or inner.y1 > outer.y1+2):
        raise ValueError(reason)


def validate_geometry(figure):
    renderer = figure.canvas.get_renderer()
    text_blocks = []
    for text in figure.texts:
        if text.get_text():
            visible(text)
            contains(figure.bbox, text.get_window_extent(renderer), "figure text outside canvas")
            text_blocks.append((None, text.get_window_extent(renderer)))
    axes = [a for a in figure.axes if hasattr(a, "quantbt_source_key")]
    for axis in axes:
        if not axis.get_visible():
            raise ValueError("retained axis is hidden")
        contains(figure.bbox, axis.get_window_extent(renderer), "axis outside canvas")
        texts = [axis._left_title, axis.title, *axis.texts]
        if axis.axison:
            texts += [axis.xaxis.label, axis.yaxis.label, axis.xaxis.get_offset_text(),
                      axis.yaxis.get_offset_text(), *axis.get_xticklabels(), *axis.get_yticklabels()]
        for text in texts:
            if not text.get_text():
                continue
            visible(text)
            box = text.get_window_extent(renderer)
            contains(figure.bbox, box, "axis text outside canvas")
            text_blocks.append((axis, box))
        legend = axis.get_legend()
        if legend is not None:
            visible(legend)
            contains(figure.bbox, legend.get_window_extent(renderer), "legend outside canvas")
            for text in legend.get_texts():
                visible(text)
                contains(legend.get_window_extent(renderer), text.get_window_extent(renderer), "legend text outside legend")
            xlabel = axis.xaxis.label
            if xlabel.get_text() and legend.get_window_extent(renderer).overlaps(xlabel.get_window_extent(renderer)):
                raise ValueError("legend overlaps axis caption")
    for owner, box in text_blocks:
        for axis in axes:
            if axis is not owner:
                other = axis.get_window_extent(renderer)
                intersection = box.intersection(box, other)
                if intersection is not None and intersection.width > 2 and intersection.height > 2:
                    raise ValueError("retained text overlaps another panel")
