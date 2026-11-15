"""Lazy, headless semantic Matplotlib rendering of immutable domain views."""

from hashlib import sha256
from datetime import datetime, timezone
import os
from pathlib import Path
from tempfile import mkstemp
from textwrap import fill

from .domain_types import DomainView
from .domain_layout import plan_pages, text_width


def _palette(theme):
    if theme not in {"dark", "light"}:
        raise ValueError("theme must be dark or light")
    from .themes import PALETTE

    base = PALETTE[theme]
    return dict(base, primary=base["equity"], comparison="#2fb6ad" if theme == "dark" else "#007f78",
                loss=base["drawdown"], cost="#ff8966" if theme == "dark" else "#b94423",
                pending="#e6b450" if theme == "dark" else "#936400", reference=base["benchmark"])


def _color(series, palette, theme):
    if series.role != "entity":
        return palette[series.role]
    colors = (("#58a6ff", "#2fb6ad", "#e6b450", "#ff8966", "#c39bff", "#e184b8")
              if theme == "dark" else ("#0550ae", "#007f78", "#936400", "#b94423", "#7651a8", "#a53676"))
    index = int.from_bytes(sha256((series.entity or series.label).encode()).digest()[:4], "big") % len(colors)
    return colors[index]


def _utc_label(timestamp):
    seconds, nanos = divmod(int(timestamp), 1_000_000_000)
    stamp = datetime.fromtimestamp(seconds, timezone.utc)
    return stamp.strftime("%Y-%m-%d\n%H:%M:%S UTC") + (f"\n{nanos:09d} ns" if nanos else "")


def _table(ax, tile, palette):
    ax.set_axis_off()
    ax.set_title(fill(tile.title, text_width(ax.figure.get_figwidth() - 1., 10)), loc="left", fontsize=10)
    cells = [[row.key, row.value] for row in tile.facts]
    table = ax.table(cellText=cells, colLabels=("Retained fact", "Recorded value"),
                     colWidths=(.32, .68), bbox=(0, 0, 1, .90), cellLoc="left")
    weights = [1.5] + [row.lines + .7 for row in tile.facts]
    total = sum(weights)
    table.auto_set_font_size(False)
    table.set_fontsize(8)
    for (row, _column), cell in table.get_celld().items():
        cell.set_height(.90 * weights[row] / total)
        cell.set_facecolor(palette["axes_bg"])
        cell.set_edgecolor(palette["border"])
        cell.get_text().set_color(palette["text"])
    ax.quantbt_fact_rows = tile.facts


def _panel(ax, tile, palette, theme, slot):
    import numpy as np
    from matplotlib.ticker import MaxNLocator, PercentFormatter

    panel = tile.panel
    if not panel.series or not any(series.valid.any() for series in panel.series):
        ax.set_axis_off()
        ax.set_title(fill(tile.title, text_width(slot[2] - .3, 10)), loc="left", fontsize=10)
        ax.text(.02, .85, "UNAVAILABLE\n" + fill(panel.reason or "No valid retained observations",
                text_width(slot[2] - 1.)), transform=ax.transAxes, va="top", fontsize=9)
        return
    time_series = panel.series[0].clock == "time"
    all_times = np.unique(np.concatenate([s.x for s in panel.series])) if time_series else None
    origin = int(all_times[0]) if time_series else 0
    relative = time_series and int(all_times[-1]) - origin <= 2**53
    category_ticks = {}
    for index, series in enumerate(panel.series):
        values = np.where(series.valid, series.y, np.nan)
        times = ((series.x - origin) if relative else np.searchsorted(all_times, series.x)) if time_series else series.x
        color, label = _color(series, palette, theme), tile.legend_labels[index]
        if series.kind == "bar":
            ax.bar(times, values, color=color, label=label, hatch="//" if series.projected else None)
        elif series.kind == "scatter":
            ax.scatter(times, values, color=color, label=label, marker="x", s=24)
        else:
            ax.plot(times, values, color=color, label=label, linewidth=1.4,
                    linestyle="--" if series.projected else "-",
                    drawstyle="steps-post" if series.kind == "step" else "default",
                    marker=("o", "s", "^")[index] if len(panel.series) > 1 or series.valid.sum() == 1 else None,
                    markevery=max(1, len(series.x) // 12), markersize=3)
        if series.clock == "category":
            for position, value in zip(series.x, series.labels or tuple(map(str, series.x))):
                category_ticks.setdefault(int(position), value)
    tick_count = max(2, min(4, int((slot[2] - 1.) / 1.25)))
    if time_series:
        if relative and int(all_times[-1]) - origin < 86_400_000_000_000:
            ax.xaxis.set_major_locator(MaxNLocator(nbins=tick_count - 1, integer=True))
            ax.ticklabel_format(axis="x", style="plain", useOffset=False)
        else:
            ticks = np.unique(np.linspace(0, len(all_times) - 1, min(tick_count, len(all_times)), dtype=int))
            positions = all_times[ticks] - origin if relative else ticks
            ax.set_xticks(positions, [_utc_label(all_times[i]) for i in ticks])
    else:
        keys = sorted(category_ticks)
        ticks = np.unique(np.linspace(0, len(keys) - 1, min(tick_count, len(keys)), dtype=int))
        ax.set_xticks([keys[i] for i in ticks], [fill(category_ticks[keys[i]],
            max(10, text_width((slot[2] - 1.) / tick_count))) for i in ticks])
    title = tile.title + (" | PARTIAL" if panel.status == "PARTIAL" else "")
    ax.set_title(fill(title, text_width(slot[2] - .3, 10)), loc="left", fontsize=10)
    ax.set_ylabel(fill(panel.unit, 23), fontsize=9)
    clock_label = (f"UTC nanoseconds from {origin}" if relative else
                   "Ordered observations; exact UTC ns ticks (uneven time spacing)")
    caption = clock_label if time_series else "Retained entities"
    if category_ticks and len(category_ticks) > tick_count:
        caption += "; selected ticks, complete category key on continuation pages"
    caption = fill(caption, text_width(slot[2] - .8))
    ax.set_xlabel(caption + ("\n" + tile.caption if tile.caption else ""), fontsize=8)
    absolute_nav = panel.key in {"equity", "native_history:nav"} or panel.key.endswith((":unit", ":physical"))
    if absolute_nav:
        ax.ticklabel_format(axis="y", style="plain", useOffset=False)
    else:
        ax.axhline(0, color=palette["reference"], linewidth=.6, linestyle=":")
    if "drawdown" in panel.title.lower():
        ax.invert_yaxis()
        if panel.unit == "fraction":
            ax.yaxis.set_major_formatter(PercentFormatter(1.))
    ax.margins(y=.12)
    ax.grid(axis="y", alpha=.22)
    ax.tick_params(labelsize=8)
    left, bottom, width, _height = slot
    legend = ax.legend(loc="lower left", bbox_to_anchor=((left + .65) / ax.figure.get_figwidth(),
        (bottom + .04) / ax.figure.get_figheight()), bbox_transform=ax.figure.transFigure,
        borderaxespad=0, fontsize=8, ncol=1 if len(panel.series) == 1 else 2, frameon=False)
    legend.set_in_layout(False)


def export_figure(figure, path):
    """Atomically publish an explicit PNG/SVG/PDF, refusing any existing target."""
    if path is None:
        return
    path = _export_path(path)
    _publish((path,), (lambda stream: figure.savefig(stream, format=path.suffix[1:].lower(), dpi=150),))
    return path


def _export_path(path):
    path = Path(path)
    if path.suffix.lower() not in {".png", ".svg", ".pdf"}:
        raise ValueError("export requires an explicit .png, .svg, or .pdf path")
    return path


def _publish(paths, writers):
    staged, published = [], []
    for path in paths:
        if os.path.lexists(path):
            raise FileExistsError(f"export destination exists: {path}")
    try:
        for path, write in zip(paths, writers, strict=True):
            descriptor, temporary = mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=path.parent)
            staged.append((Path(temporary), path))
            with os.fdopen(descriptor, "wb") as stream:
                write(stream)
                stream.flush()
                os.fsync(stream.fileno())
        for temporary, path in staged:
            os.link(temporary, path)
            published.append((temporary, path))
    except BaseException:
        # Roll back only links this call published, never a pre-existing/racing file.
        for temporary, path in reversed(published):
            try:
                if os.path.samestat(temporary.stat(), path.stat(follow_symlinks=False)):
                    path.unlink()
            except FileNotFoundError:
                pass
        raise
    finally:
        for temporary, _path in staged:
            temporary.unlink(missing_ok=True)


def export_pages(figures, path):
    """Stage all pages, then publish numbered PNG/SVG siblings or one multipage PDF.

    Each file is atomically linked without overwrite. A numbered set is not an
    atomic filesystem transaction; a failed publication rolls back owned links.
    """
    if path is None:
        return ()
    figures, path = tuple(figures), _export_path(path)
    if not figures:
        raise ValueError("at least one figure required")
    if os.path.lexists(path):
        raise FileExistsError(f"export destination exists: {path}")
    if len(figures) == 1:
        return (export_figure(figures[0], path),)
    if path.suffix.lower() == ".pdf":
        def write_pdf(stream):
            from matplotlib.backends.backend_pdf import PdfPages

            with PdfPages(stream) as pdf:
                for figure in figures:
                    pdf.savefig(figure)
        _publish((path,), (write_pdf,))
        return (path,)
    paths = tuple(path.with_name(f"{path.stem}.page-{i + 1:03d}{path.suffix}") for i in range(len(figures)))
    writers = tuple((lambda stream, figure=figure: figure.savefig(stream,
                     format=path.suffix[1:].lower(), dpi=150)) for figure in figures)
    _publish(paths, writers)
    return paths


def _render_page(page, view, palette, theme, figsize, heading, number, count):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    width, height = figsize
    figure = Figure(figsize=figsize)
    FigureCanvasAgg(figure)
    header = fill(heading, text_width(width - 1., 13))
    footer = fill("; ".join(view.warnings) + (f" | Page {number}/{count}" if count > 1 else ""),
                  text_width(width - .8))
    top = .25 + .22 * len(header.splitlines())
    bottom = .18 + .15 * max(1, len(footer.splitlines()))
    slot_width = (width - .3) / page.columns
    slot_height = (height - top - bottom) / page.rows
    for index in range(page.rows * page.columns):
        row, column = divmod(index, page.columns)
        slot = (.15 + column * slot_width, bottom + (page.rows - row - 1) * slot_height,
                slot_width, slot_height)
        if index >= len(page.tiles):
            figure.add_axes((.05, .05, .01, .01)).set_visible(False)
            continue
        tile = page.tiles[index]
        if tile.facts:
            ax = figure.add_axes((.07, (slot[1] + .15) / height, .86, (slot_height - .55) / height))
            _table(ax, tile, palette)
        else:
            legend_rows = (len(tile.legend_labels) + 1) // 2 if len(tile.legend_labels) > 1 else 1
            legend_lines = max((len(value.splitlines()) for value in tile.legend_labels), default=0)
            legend_height = .10 + legend_rows * (.14 * legend_lines + .05) if tile.legend_labels else 0
            caption_lines = len(tile.caption.splitlines()) + 5
            lower = legend_height + .42 + caption_lines * .14
            title_lines = len(fill(tile.title, text_width(slot_width - .3, 10)).splitlines())
            upper = .15 + .18 * title_lines
            plot_height = slot_height - lower - upper
            if plot_height < .6:
                raise ValueError("panel text exceeds requested canvas; use a larger figsize")
            ax = figure.add_axes(((slot[0] + .65) / width, (slot[1] + lower) / height,
                                  (slot_width - .85) / width, plot_height / height))
            _panel(ax, tile, palette, theme, slot)
        ax.quantbt_source_key = tile.source_key
    figure.suptitle(header, x=.04, y=1 - .08 / height, ha="left", va="top", fontsize=13)
    if footer:
        figure.supxlabel(footer, x=.04, y=.05 / height, ha="left", va="bottom", fontsize=8)
    figure.quantbt_layout = page
    figure.quantbt_view = view
    figure.quantbt_page_number = number
    figure.quantbt_page_count = count
    figure.canvas.draw()
    from .domain_geometry import fit_ylabel_margins
    fit_ylabel_margins(figure)
    return figure


def render_domain_view(view, *, theme="dark", figsize=(14, 9), title=None, export=None):
    """Return first Figure; quantbt_pages retains every page at requested figsize."""
    if not isinstance(view, DomainView):
        raise TypeError("immutable DomainView required")
    view.validate_snapshot()
    if len(figsize) != 2 or any(not isinstance(v, (int, float)) or not 0 < v < float("inf") for v in figsize):
        raise ValueError("positive finite figsize required")
    if title is not None and not isinstance(title, str):
        raise TypeError("title must be text or None")
    if figsize[0] < 6 or figsize[1] < 5:
        raise ValueError("domain pages require figsize at least (6, 5)")
    if export is not None and Path(export).suffix.lower() not in {".png", ".svg", ".pdf"}:
        raise ValueError("export requires an explicit .png, .svg, or .pdf path")
    from matplotlib import rc_context

    palette = _palette(theme)
    with rc_context({"figure.facecolor": palette["bg"], "axes.facecolor": palette["axes_bg"],
                     "text.color": palette["text"], "axes.labelcolor": palette["text"],
                     "axes.edgecolor": palette["border"], "xtick.color": palette["text"],
                     "ytick.color": palette["text"], "font.family": "sans-serif",
                     "axes.titlecolor": palette["text"], "grid.color": palette["grid"],
                     "legend.facecolor": palette["axes_bg"], "legend.edgecolor": palette["border"],
                     "legend.labelcolor": palette["text"]}):
        plans = plan_pages(view, figsize)
        heading = title or f"{view.domain.title()} | {view.preset} | {view.scope}"
        pages = tuple(_render_page(page, view, palette, theme, figsize, heading, i + 1, len(plans))
                      for i, page in enumerate(plans))
        for figure in pages:
            figure.quantbt_pages = pages
        exports = export_pages(pages, export)
        for figure in pages:
            figure.quantbt_export_paths = exports
    return pages[0]


__all__ = ["render_domain_view", "export_figure", "export_pages"]
