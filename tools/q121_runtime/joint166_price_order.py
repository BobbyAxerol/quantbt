"""Source price vintages ordered by explicit committed-event witnesses at ties."""
from collections import Counter

import numpy as np

KINDS = frozenset(("fx", "mark", "ta_bar_open_v1", "ta_bar_range_v1"))


def source_prices(request, native=None, *, read_array):
    from .joint166_accounting import AccountingMismatch, UnsupportedAccounting
    events = () if request.carry_bundle is None else request.carry_bundle.events
    selected = [e for e in events if e.available_at <= request.as_of and e.kind in KINDS]
    selected.sort(key=lambda e:e.available_at)
    counts = Counter((e.available_at, 0 if e.kind == "fx" else 1,
        e.payload[0] if e.kind in ("fx", "mark") else 1) for e in selected)
    if not any(value > 1 for value in counts.values()):
        return selected
    history = None if native is None else native.observation_history
    if (history is None or history.schema_version != 1 or history.complete is not True
            or request.observation_plan is None or not request.observation_plan.capture_events):
        raise UnsupportedAccounting("same-clock source prices require complete committed event history")
    clocks = read_array(history, "clocks", 4)
    identities = read_array(history, "identities", 3, "<u8")
    kinds = read_array(history, "kinds", dtype="u1")
    if not (len(clocks) == len(identities) == len(kinds)
            and np.all(clocks[1:, 0] >= clocks[:-1, 0])):
        raise AccountingMismatch("price dispatch history alignment/order")
    sources, ordered, seen = {e.event_id:e for e in selected}, [], set()
    if len(sources) != len(selected):
        raise AccountingMismatch("duplicate source price event identity")
    for kind, identity, clock in zip(kinds, identities, clocks, strict=True):
        event = sources.get(int(identity[0]))
        if int(kind) != 1 or event is None:
            continue
        received = event.available_at if event.received_at is None else event.received_at
        if (event.event_id in seen or tuple(map(int, identity[1:])) != (event.source_id, event.source_sequence)
                or tuple(map(int, clock[1:])) != (event.economic_at, event.available_at, received)
                or not received <= int(clock[0]) <= request.as_of):
            raise AccountingMismatch("source price dispatch identity/clock")
        seen.add(event.event_id)
        ordered.append(event)
    if seen != set(sources):
        raise AccountingMismatch("missing committed source price dispatch")
    return ordered
