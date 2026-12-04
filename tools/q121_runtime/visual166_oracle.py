"""Inspect real Matplotlib artists against exact immutable page tiles."""
import numpy as np

from .visual166_geometry import contains, validate_geometry, visible


def source_tile(tile, view):
    panel = next((p for p in view.panels if p.key == tile.source_key), None)
    if panel is None or (tile.panel.key, tile.panel.title, tile.panel.unit, tile.panel.status,
            tile.panel.reason, tile.panel.facts) != (panel.key, panel.title, panel.unit, panel.status, panel.reason, panel.facts):
        raise ValueError("rendered tile differs from frozen source panel")
    for series in tile.panel.series:
        original = next((s for s in panel.series if s.key == series.key), None)
        if original is None:
            raise ValueError("rendered series missing from frozen source")
        names = ("label", "unit", "role", "kind", "clock", "labels", "projected", "entity")
        if any(getattr(series, n) != getattr(original, n) for n in names):
            raise ValueError("rendered series metadata changed")
        for n in ("x", "y", "valid"):
            np.testing.assert_array_equal(getattr(series, n), getattr(original, n))
    return panel


def numeric_artists(axis, panel):
    time = panel.series[0].clock == "time"
    all_times = np.unique(np.concatenate([s.x for s in panel.series])) if time else None
    origin = int(all_times[0]) if time else 0
    relative = time and int(all_times[-1])-origin <= 2**53
    lines = [a for a in axis.lines if a.get_transform() is axis.transData]
    references = [a for a in axis.lines if a.get_transform() is not axis.transData]
    absolute = panel.key in {"equity", "native_history:nav"} or panel.key.endswith((":unit", ":physical"))
    if len(references) != (0 if absolute else 1):
        raise ValueError("reference/data artist count mismatch")
    for line in references:
        visible(line, axis)
        if line.get_linewidth() <= 0:
            raise ValueError("reference stroke hidden")
        if line.get_transform() is not axis.get_yaxis_transform():
            raise ValueError("zero reference transform mismatch")
        np.testing.assert_array_equal(line.get_xdata(), [0, 1])
        np.testing.assert_array_equal(line.get_ydata(), [0, 0])
    bars = [c for c in axis.containers if hasattr(c, "patches")]
    expected = (sum(s.kind in {"line", "step"} for s in panel.series),
                sum(s.kind == "bar" for s in panel.series), sum(s.kind == "scatter" for s in panel.series))
    if expected != (len(lines), len(bars), len(axis.collections)):
        raise ValueError("missing/extra numeric artist types")
    li = bi = ci = values = 0
    for series in panel.series:
        x = series.x-origin if relative else np.searchsorted(all_times, series.x) if time else series.x
        y = np.where(series.valid, series.y, np.nan)
        if series.kind == "bar":
            patches = bars[bi].patches; bi += 1
            for patch in patches:
                visible(patch)
                clipping(patch, axis)
                if patch.get_data_transform() is not axis.transData or patch.get_y() != 0 or not patch.get_width() > 0:
                    raise ValueError("bar baseline/width/data transform changed")
                if patch.get_facecolor()[3] <= 0 or np.linalg.norm(np.asarray(patch.get_facecolor()[:3])-axis.get_facecolor()[:3]) < .01:
                    raise ValueError("bar is transparent")
            np.testing.assert_array_equal([p.get_x()+p.get_width()/2 for p in patches], x)
            np.testing.assert_array_equal([p.get_height() for p in patches], y)
        elif series.kind == "scatter":
            collection = axis.collections[ci]; ci += 1
            visible(collection)
            clipping(collection, axis)
            if collection.get_offset_transform() is not axis.transData:
                raise ValueError("scatter offset transform changed")
            colors = np.r_[collection.get_facecolors(), collection.get_edgecolors()]
            if not len(colors) or not np.any(colors[:, 3] > 0):
                raise ValueError("scatter is transparent")
            if not len(collection.get_sizes()) or not np.all(collection.get_sizes() > 0):
                raise ValueError("scatter marker size is not visible")
            offsets = collection.get_offsets()
            mask = np.ma.getmaskarray(offsets).any(axis=1)
            np.testing.assert_array_equal(mask, ~series.valid)
            np.testing.assert_array_equal(np.asarray(offsets)[series.valid, 0], x[series.valid])
            np.testing.assert_array_equal(np.asarray(offsets)[series.valid, 1], y[series.valid])
        else:
            line = lines[li]; li += 1
            visible(line, axis)
            clipping(line, axis)
            if line.get_linewidth() <= 0 or line.get_linestyle() != ("--" if series.projected else "-"):
                raise ValueError("line stroke semantics are not visible")
            np.testing.assert_array_equal(line.get_xdata(), x)
            np.testing.assert_array_equal(line.get_ydata(), y)
            if line.get_drawstyle() != ("steps-post" if series.kind == "step" else "default"):
                raise ValueError("line/step semantics changed")
        values += len(y)
        lo, hi = sorted(axis.get_ylim())
        if np.any(y[series.valid] < lo) or np.any(y[series.valid] > hi):
            raise ValueError("retained values clipped outside y range")
        lo, hi = sorted(axis.get_xlim())
        if np.any(x[series.valid] < lo) or np.any(x[series.valid] > hi):
            raise ValueError("retained observations clipped outside x range")
    if (li, bi, ci) != (len(lines), len(bars), len(axis.collections)):
        raise ValueError("unexpected extra numeric artists")
    return values


def clipping(artist, axis):
    box = artist.get_clip_box()
    if not artist.get_clip_on() or artist.get_clip_path() is not None or box is None:
        raise ValueError("data clipping contract changed")
    np.testing.assert_allclose(box.bounds, axis.bbox.bounds, rtol=0, atol=1e-7)


def validate_page(figure, *, source_view=None):
    figure.canvas.draw()
    renderer = figure.canvas.get_renderer()
    axes = [a for a in figure.axes if hasattr(a, "quantbt_source_key")]
    tiles = figure.quantbt_layout.tiles
    if len(axes) != len(tiles):
        raise ValueError("missing or extra page tiles")
    values, facts, unavailable = 0, 0, 0
    for axis, tile in zip(axes, tiles, strict=True):
        source_tile(tile, source_view or figure.quantbt_view)
        if axis.quantbt_source_key != tile.source_key:
            raise ValueError("page tile/source order mismatch")
        title = tile.title+(" | PARTIAL" if not tile.facts and tile.panel.series
            and any(s.valid.any() for s in tile.panel.series) and tile.panel.status == "PARTIAL" else "")
        if "".join(axis.get_title(loc="left").split()) != "".join(title.split()):
            raise ValueError("retained title differs")
        if tile.facts:
            if (axis.quantbt_fact_rows != tile.facts or len(axis.tables) != 1
                    or axis.lines or axis.collections or axis.containers):
                raise ValueError("table fragment provenance mismatch")
            cells = axis.tables[0].get_celld()
            if (cells[0, 0].get_text().get_text(), cells[0, 1].get_text().get_text()) != ("Retained fact", "Recorded value"):
                raise ValueError("table column meanings changed")
            for index, row in enumerate(tile.facts, 1):
                for column, text in enumerate((row.key, row.value)):
                    if cells[index, column].get_text().get_text() != text:
                        raise ValueError("table text differs from retained fragment")
            for cell in cells.values():
                visible(cell.get_text(), cell)
                text, box = cell.get_text().get_window_extent(renderer), cell.get_window_extent(renderer)
                contains(box, text, "table text outside its cell")
            facts += len(tile.facts)
        elif tile.panel.series and any(s.valid.any() for s in tile.panel.series):
            if not axis.axison:
                raise ValueError("retained numeric axis is disabled")
            values += numeric_artists(axis, tile.panel)
            visible(axis._left_title)
            visible(axis.xaxis.label)
            visible(axis.yaxis.label)
            from textwrap import fill
            if axis.get_ylabel() != fill(tile.panel.unit, 23):
                raise ValueError("numeric artist unit label differs")
            if tile.caption and not axis.get_xlabel().endswith("\n"+tile.caption):
                raise ValueError("retained caption facts missing")
            legend = axis.get_legend()
            if legend is None or tuple(t.get_text() for t in legend.get_texts()) != tile.legend_labels:
                raise ValueError("retained legend labels/order differ")
        else:
            markers = [t for t in axis.texts if "UNAVAILABLE" in t.get_text()]
            if axis.lines or axis.collections or axis.containers or len(markers) != 1:
                raise ValueError("missing facts replaced with numeric artists")
            visible(markers[0], axis)
            expected = "UNAVAILABLE"+(tile.panel.reason or "No valid retained observations")
            if "".join(markers[0].get_text().split()) != "".join(expected.split()):
                raise ValueError("unavailable disclosure differs from retained reason")
            unavailable += 1
        box = axis.get_window_extent(renderer)
        if box.x0 < -2 or box.y0 < -2 or box.x1 > figure.bbox.width+2 or box.y1 > figure.bbox.height+2:
            raise ValueError("axis outside canvas")
    pixels = np.asarray(figure.canvas.buffer_rgba())
    if pixels[:, :, :3].std() < 5:
        raise ValueError("blank rendered canvas")
    geometry = validate_geometry(figure)
    return dict(numeric_values=values, fact_fragments=facts, unavailable_tiles=unavailable,
                width=int(pixels.shape[1]), height=int(pixels.shape[0]), geometry=geometry)


def _category_facts(panel):
    values = {}
    for series in panel.series:
        if series.clock == "category":
            for position, label in zip(series.x, series.labels or tuple(map(str, series.x))):
                values[series.key, int(position)] = label
    return tuple((f"{key} [{position}]", value) for (key, position), value in values.items())


def _reconstruct(rows, unit):
    by_index = {}
    for row in rows:
        by_index.setdefault(row.index, []).append(row)
    indexes = sorted(i for i in by_index if i >= 0)
    if indexes != list(range(len(indexes))):
        raise ValueError("missing retained fact indexes")
    def pair(index):
        group = by_index.get(index, ())
        return ("".join(r.key_fragment for r in group), "".join(r.value_fragment for r in group))
    if pair(-1) != ("Units", unit):
        raise ValueError("table units missing from full fragments")
    return tuple(pair(i) for i in indexes)


def validate_coverage(figures, view):
    seen, groups, inline, category_needed, panels = {}, {}, set(), set(), set()
    for figure in figures:
        axes = [a for a in figure.axes if hasattr(a, "quantbt_source_key")]
        for axis, tile in zip(axes, figure.quantbt_layout.tiles, strict=True):
            source_tile(tile, view)
            panels.add(tile.source_key)
            if tile.facts:
                for row in tile.facts:
                    table_groups = groups.setdefault(tile.source_key, [])
                    if row.index == -1 and row.key_fragment == "Units":
                        table_groups.append([])
                    if not table_groups:
                        raise ValueError("table lacks its structural Units starter")
                    table_groups[-1].append(row)
            else:
                for s in tile.panel.series:
                    seen.setdefault((tile.source_key, s.key), 0)
                    seen[tile.source_key, s.key] += 1
                    if s.clock == "category":
                        displayed = {int(x):"".join(t.get_text().split())
                                     for x, t in zip(axis.get_xticks(), axis.get_xticklabels(), strict=True)}
                        if any(displayed.get(int(x)) != "".join(label.split()) for x, label in zip(
                                s.x, s.labels or tuple(map(str, s.x)))):
                            category_needed.add(tile.source_key)
                caption = "; ".join(f"{k}: {v}" for k, v in tile.panel.facts)
                if caption and "".join(caption.split()) == "".join(tile.caption.split()):
                    inline.add(tile.source_key)
    for panel in view.panels:
        if panel.key not in panels:
            raise ValueError("missing original panel including unavailable disclosure")
        if panel.series:
            if any(seen.get((panel.key, s.key)) != 1 for s in panel.series):
                raise ValueError("missing/duplicated original series in page coverage")
        expected = {}
        if panel.facts:
            expected["metadata"] = panel.facts
        categories = _category_facts(panel)
        if categories:
            expected["categories"] = categories
        if not panel.series and len(panel.reason) > 180:
            expected["reason"] = (("Status", panel.status), ("Reason", panel.reason))
        matched = set()
        for rows in groups.get(panel.key, ()):
            actual = _reconstruct(rows, panel.unit)
            roles = [k for k, values in expected.items() if values == actual and k not in matched]
            if not roles:
                raise ValueError("table group differs from canonical metadata/category facts")
            matched.add(roles[0])
        if panel.facts and panel.key not in inline and "metadata" not in matched:
            raise ValueError("full retained metadata facts missing")
        if panel.key in category_needed and "categories" not in matched:
            raise ValueError("complete category key table missing")
        if "reason" in expected and "reason" not in matched:
            raise ValueError("long unavailable reason missing")
    view.validate_snapshot()
