"""Conservative event/output admission from inputs, not execution outcomes."""
from collections import Counter
from itertools import groupby

from .view import ReferenceView


def bound(rows, book, fx, slots):
    total = 3 * len(book) + len(fx) + len(slots) * (8 * 512 + 32) + 128
    density = Counter(row.at for row in rows)
    max_density = 3 * max(density.values(), default=0) + 8
    probes = sorted((slot for slot in slots if slot["disposition"] == "COMMAND_PREPARED_NOT_RUN"),
                    key=lambda slot: (slot["arrival_at"], slot["probe_id"]))
    view, cursor, records = ReferenceView(), 0, []
    for arrival, group in groupby(probes, key=lambda slot: slot["arrival_at"]):
        while cursor < len(rows) and rows[cursor].at <= arrival:
            view.apply(rows[cursor]); cursor += 1
        estimate = 3 * density[arrival] + 8
        for slot in group:
            prices = sorted(p for side, p in view.levels if side == -1)[:400]
            levels = sum(p <= slot["price_ticks"] and view.levels[-1, p][1] is not None
                         and 0 <= arrival - view.levels[-1, p][1] <= view.age for p in prices)
            estimate += 8 * levels + 32
            records.append(dict(slot=slot["slot"], arrival_at=arrival, accessible_price_upper_bound=levels))
        max_density = max(max_density, estimate)
    # Eight scheduler/report/account actions per price is intentionally generous.
    return dict(scheduler_event_upper_bound=total, scheduler_timestamp_upper_bound=max_density,
                arrival_depth_bounds=records, capacity_status="PASS_INPUT_BOUND" if (
                    total <= 100_000 and max_density <= 1024) else "HELD_EVENT_CAPACITY")
