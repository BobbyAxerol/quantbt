"""New +1ms signal rights; historical +1ns source receipts stay untouched."""
from bisect import bisect_right
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from types import MappingProxyType

from .campaign164_facts import START, STOP, HOUR

DAY, WEEK, OFFSET = 24*HOUR, 7*24*HOUR, 1_000_000


@dataclass(frozen=True)
class WeeklySlot:
    identifier: int
    decision: int
    entry: int
    exit: int


def calendar(start=START, stop=STOP):
    if type(start) is not int or type(stop) is not int or start % DAY or stop % DAY or not start < stop:
        raise ValueError("explicit UTC midnight half-open calendar required")
    slots = []
    for at in range(start, stop, DAY):
        if datetime.fromtimestamp(at//1_000_000_000, timezone.utc).weekday() != 0:
            continue
        entry, exit_at = at+HOUR, at+HOUR+WEEK
        if exit_at < stop:
            slots.append(WeeklySlot(len(slots)+1, at+OFFSET, entry, exit_at))
    if not slots:
        raise ValueError("no complete registered weekly slot")
    return tuple(slots)


class SourceIndex:
    """Immutable source lookup prepared once; signal hashes include prefix only."""
    def __init__(self, facts):
        for rows in (facts.spot, facts.perpetual):
            times = tuple(t for t, _, _ in rows)
            if len(times)>100_000 or any(type(t) is not int for t in times) or any(b<=a for a,b in zip(times,times[1:])):
                raise ValueError("unique chronological source bars required")
        self.rows = tuple(MappingProxyType({t: (opening, close) for t, opening, close in rows})
            for rows in (facts.spot, facts.perpetual))
        self.funding = tuple(facts.funding)
        self.funding_times = tuple(t for t, _ in self.funding)
        if any(b <= a for a, b in zip(self.funding_times, self.funding_times[1:])):
            raise ValueError("unique chronological source funding required")

    def view(self, decision):
        if type(decision) is not int or decision % HOUR != OFFSET:
            raise ValueError("new decision must use hourly boundary plus one ms")
        prior = decision//HOUR*HOUR-HOUR
        available = prior+HOUR+OFFSET
        if available > decision or any(prior not in rows for rows in self.rows):
            raise ValueError("exact eligible completed source candle required")
        cursor = bisect_right(self.funding_times, decision)
        rates = self.funding[max(0, cursor-3):cursor]
        if len(rates) != 3:
            raise ValueError("three eligible funding source records required")
        view = dict(cutoff=decision, close_signal_available_at=available,
            prior_open=prior, spot_close=self.rows[0][prior][1], perp_close=self.rows[1][prior][1], rates=rates)
        digest = hashlib.sha256(json.dumps(view, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return view, digest
