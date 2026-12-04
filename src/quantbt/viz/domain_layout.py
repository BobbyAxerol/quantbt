"""Bounded display pagination, without changing retained domain observations."""

from dataclasses import dataclass, replace
from textwrap import TextWrapper, fill


@dataclass(frozen=True)
class FactRow:
    index: int
    key: str
    value: str
    key_fragment: str
    value_fragment: str
    lines: int


@dataclass(frozen=True)
class LayoutTile:
    panel: object
    source_key: str
    title: str
    caption: str = ""
    legend_labels: tuple = ()
    facts: tuple[FactRow, ...] = ()
    full_width: bool = False


@dataclass(frozen=True)
class LayoutPage:
    tiles: tuple[LayoutTile, ...]
    columns: int
    rows: int


def text_width(inches, points=8):
    return max(10, int(inches * 72 / (points * 1.05)))


def raw_lines(text, width):
    """Wrapped pieces rejoin exactly, including whitespace and existing newlines."""
    wrapper = TextWrapper(width=width, expand_tabs=False, replace_whitespace=False,
                          drop_whitespace=False, break_long_words=True, break_on_hyphens=False)
    pieces = []
    for line in str(text).splitlines(keepends=True) or [""]:
        suffix = "\r\n" if line.endswith("\r\n") else line[-1:] if line.endswith(("\n", "\r")) else ""
        body = line[:-len(suffix)] if suffix else line
        wrapped = wrapper.wrap(body) or [""]
        wrapped[-1] += suffix
        pieces.extend(wrapped)
    return tuple(pieces)


def _display(parts):
    # Keep raw fragments lossless; tabs are display whitespace, not font glyphs.
    return "\n".join(part.rstrip("\r\n").replace("\t", " ") for part in parts)


def _tables(panel, facts, figsize, source_key, title):
    width, height = figsize
    key_width = text_width((width - 1.) * .32)
    value_width = text_width((width - 1.) * .68)
    budget = max(4, int((height - 2.) / .22))
    chunk_lines = max(1, min(8, budget - 2))
    rows = []
    for index, (key, value) in enumerate((("Units", panel.unit),) + tuple(facts)):
        keys, values = raw_lines(key, key_width), raw_lines(value, value_width)
        for start in range(0, max(len(keys), len(values)), chunk_lines):
            left, right = keys[start:start + chunk_lines], values[start:start + chunk_lines]
            rows.append(FactRow(index - 1, _display(left) or "(continued)", _display(right),
                                "".join(left), "".join(right), max(len(left), len(right), 1)))
    groups, current, used = [], [], 0
    for row in rows:
        cost = row.lines + 1
        if current and used + cost > budget:
            groups.append(tuple(current))
            current, used = [], 0
        current.append(row)
        used += cost
    if current:
        groups.append(tuple(current))
    return tuple(LayoutTile(panel, source_key,
        title + (f" | part {index + 1}/{len(groups)}" if len(groups) > 1 else ""),
        facts=group, full_width=True) for index, group in enumerate(groups))


def plan_pages(view, figsize):
    """Keep all series/facts; split display groups and tables, never numerical data."""
    width, height = figsize
    columns = 2 if width >= 7.5 else 1
    rows = 2 if height >= 8 else 1
    slot_width = width / columns - .4
    legend_width = text_width(slot_width - 1.)
    caption_width = text_width(slot_width - .6)
    primary, details = [], []
    for panel in view.panels:
        if not panel.series and panel.facts:
            primary.extend(_tables(panel, panel.facts, figsize, panel.key, panel.title))
            continue
        if not panel.series and len(panel.reason) > 180:
            primary.extend(_tables(panel, (("Status", panel.status), ("Reason", panel.reason)),
                                   figsize, panel.key, panel.title))
            continue
        facts_text = "; ".join(f"{key}: {value}" for key, value in panel.facts)
        caption = fill(facts_text, caption_width)
        if len(caption.splitlines()) > 3:
            details.extend(_tables(panel, panel.facts, figsize, panel.key, panel.title + " | facts"))
            caption = fill("Full retained facts on continuation pages", caption_width)
        groups = [panel.series[i:i + 3] for i in range(0, len(panel.series), 3)] or [()]
        for index, series in enumerate(groups):
            title = panel.title + (f" | series {index + 1}/{len(groups)}" if len(groups) > 1 else "")
            labels = tuple(fill(s.label, legend_width) for s in series)
            if any(len(label.splitlines()) > 3 for label in labels):
                for s in series:
                    primary.append(LayoutTile(replace(panel, series=(s,)), panel.key, title, caption,
                                              (fill(s.label, text_width(width - 1.5)),), full_width=True))
            else:
                primary.append(LayoutTile(replace(panel, series=series) if series else panel,
                                          panel.key, title, caption, labels))
        categories = {}
        tick_limit = max(2, min(4, int((width / columns - 1.15) / 1.25)))
        for series in panel.series:
            if series.clock == "category" and len(series.x) > tick_limit:
                for position, label in zip(series.x, series.labels or tuple(map(str, series.x))):
                    categories[(series.key, int(position))] = label
        if categories:
            details.extend(_tables(panel, tuple((f"{key} [{position}]", value)
                for (key, position), value in categories.items()), figsize, panel.key,
                panel.title + " | complete category key"))
    pages, current = [], []
    capacity = columns * rows
    for tile in primary + details:
        if tile.full_width:
            if current:
                pages.append(LayoutPage(tuple(current), columns, (len(current) + columns - 1) // columns))
                current = []
            pages.append(LayoutPage((tile,), 1, 1))
        else:
            current.append(tile)
            if len(current) == capacity:
                pages.append(LayoutPage(tuple(current), columns, rows))
                current = []
    if current:
        pages.append(LayoutPage(tuple(current), columns, (len(current) + columns - 1) // columns))
    return tuple(pages)
