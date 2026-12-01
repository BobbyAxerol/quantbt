"""Observed transition windows over the existing native mechanism and APF account."""

from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from math import fsum, isclose, ulp

from quantbt.metrics.reporting.drawdown import scan_ordered_mark_depth
from quantbt.mode5.dossier.records import Record, require_text

from .apf.errors import ResourceLimit
from .regime_mechanism_evidence import _clock, _keys, _money


_PLAN = "quantbt.ri.native_close_transition_plan.v1"


@dataclass(frozen=True, slots=True)
class NativeTransition:
    transition_id: str
    prior_label: str
    next_label: str
    state_revision: str
    raw_onset_ns: int
    first_known_ns: int
    confirmation_ns: int
    anchor_ns: int

    def __post_init__(self):
        for text in (self.transition_id, self.prior_label, self.next_label, self.state_revision):
            require_text(text)
        for time in (self.raw_onset_ns, self.first_known_ns, self.confirmation_ns, self.anchor_ns):
            _clock(time)
        if (self.prior_label == self.next_label or "UNKNOWN" in (self.prior_label, self.next_label)
                or not self.raw_onset_ns <= self.first_known_ns <= self.confirmation_ns <= self.anchor_ns):
            raise ValueError("distinct states and an ordered causal transition clock required")


def register_native_transitions(events, *, account_key, scope_id, axis_id, published_ns, lookback_ns, followup_ns):
    """Freeze an outcome-blind native close transition and recovery roster."""
    for name in (scope_id, axis_id):
        require_text(name)
    _keys(account_key, ("source_namespace", "producer_id", "run_id", "revision"))
    for key in account_key.values():
        require_text(key)
    for value in (published_ns, lookback_ns, followup_ns):
        _clock(value)
    if (type(events) is not tuple or not events or any(type(row) is not NativeTransition for row in events)
            or len({row.transition_id for row in events}) != len(events)
            or list(events) != sorted(events, key=lambda row: (row.anchor_ns, row.transition_id))
            or published_ns >= min(row.anchor_ns for row in events) - lookback_ns
            or lookback_ns <= 0 or followup_ns <= 0):
        raise ValueError("ordered distinct transition roster published before the first lookback required")
    return Record.of(dict(schema=_PLAN, account_key=account_key, scope_id=scope_id, axis_id=axis_id,
        role="development", published_ns=published_ns, lookback_ns=lookback_ns, followup_ns=followup_ns,
        overlap_rule="EARLIEST_NONOVERLAPPING_FULL_WINDOWS", recovery_target="PRIOR_ACCOUNT_HIGH_WATER_MARK",
        competing_rule="NATIVE_EXIT_OF_EXPOSURE_OPEN_AT_ANCHOR", events=[asdict(row) for row in events]))


def _close_fills(evidence, tables, witness, times, budget):
    fills = evidence["native"].get("transition_fills")
    if type(fills) is not list or not all(tables[key] is not None for key in ("costs", "exposure", "fills", "attempts", "gross")):
        raise ValueError("original native close fill, cost and exposure facts required")
    if len(fills) > budget.max_rows:
        raise ResourceLimit("native transition fill census exceeds the row budget")
    marks = set(times[1:])
    booked = {row["id"]: row for row in tables["costs"] if row["kind"] == "FEE"}
    attempts = {row["id"]: row for row in tables["attempts"]}
    participation = {row["id"]: row for row in tables["fills"]}
    grouped = defaultdict(list)
    position = 0.
    previous = (times[0], -1)
    seen = set()
    for row in fills:
        _keys(row, ("id", "order_id", "decision_ns", "time_ns", "available_ns", "sequence", "fee", "fee_id",
                    "position_before", "position_after", "terminal_exit"))
        require_text(row["order_id"])
        decision, time, available, sequence = (_clock(row[key]) for key in
                                                ("decision_ns", "time_ns", "available_ns", "sequence"))
        if available > witness.ready_ns:
            raise PermissionError("native close fill facts are unavailable at the evidence cutoff")
        if (time not in marks or decision != time or time > available or (time, sequence) <= previous
                or row["id"] != f"native-fill-{sequence}" or row["id"] in seen
                or type(row["terminal_exit"]) is not bool):
            raise ValueError("native close fill differs from its modeled account or lifecycle clock")
        seen.add(row["id"])
        previous = time, sequence
        for key in ("fee", "position_before", "position_after"):
            _money(row[key])
        before, after = row["position_before"], row["position_after"]
        if not isclose(position, before, rel_tol=0, abs_tol=4 * ulp(position)) or before == after:
            raise ValueError("native transition fills do not preserve the original position chain")
        position = after
        source = participation.get(row["id"])
        if source is not None and (source["time_ns"] != time or source["attempt_id"] != row["order_id"]):
            raise ValueError("native transition fill differs from its admitted opportunity fill")
        if source is None and row["order_id"] in attempts:
            raise ValueError("native transition fill lacks its admitted opportunity receipt")
        if row["terminal_exit"] and (before == 0. or after != 0. or source is not None):
            raise ValueError("native competing exit requires an original lifecycle-only close")
        fee, fee_id = row["fee"], row["fee_id"]
        if fee_id is None:
            if fee:
                raise ValueError("native close fee requires its booked posting identity")
        elif fee_id not in booked or booked[fee_id]["time_ns"] != time:
            raise ValueError("native close fill refers to a different fee booking clock")
        else:
            grouped[fee_id].append(fee)
    if (set(participation) - seen or grouped.keys() != booked.keys()
            or any(not isclose(fsum(grouped[key]), -row["amount"], rel_tol=0, abs_tol=4 * ulp(row["amount"]))
                   for key, row in booked.items())):
        raise ValueError("native transition fill fees differ from the recognized posting roster")

    by_time = {row["time_ns"]: row["position_after"] for row in fills}
    exposure = {row["start_ns"]: row for row in tables["exposure"]}
    position = 0.
    for time, stop in zip(times, times[1:]):
        position = by_time.get(time, position)
        interval = exposure.get(time)
        if interval is None or (interval["end_ns"], interval["active"]) != (stop, position != 0.):
            raise ValueError("native transition exposure differs from the original close positions")
    return fills, exposure


def _window(lo, hi, *, expected, times, marks, costs, exposure, step):
    observed = (times[hi] - times[lo]) // step
    rows = costs[lo:hi]
    required = marks[lo:hi+1]
    nav = [row["unit_nav"] for row in required]
    covered = len(rows) == observed and all(row["status"] == "RECONCILED" for row in rows)
    continuous = (observed > 0 and all(value is not None for value in nav)
                  and all(row["simple_net_return"] is not None for row in required[1:]))
    return dict(
        start_ns=times[lo], observed_end_ns=times[hi], expected_intervals=expected,
        observed_intervals=observed, reconciled_intervals=sum(row["status"] == "RECONCILED" for row in rows),
        coverage="COMPLETE" if observed == expected and covered and continuous else "OBSERVED_ONLY",
        actual_open_ns=sum(step for time in times[lo:hi] if exposure[time]["active"]),
        net_simple_return=nav[-1] / nav[0] - 1 if continuous and nav[0] > 0 else None,
        observed_drawdown=scan_ordered_mark_depth(times[lo:hi+1], nav) if continuous and nav[0] > 0 else None,
        recognized={name: fsum(row[name] for row in rows)
                    for name in ("gross_before_fee_carry", "fee", "carry", "net_pnl")} if rows and covered else None,
        fee_ids=[key for row in rows for key in row["fee_ids"]],
        carry_ids=[key for row in rows for key in row["carry_ids"]],
    )


def _recovery(index, stop, *, peak, times, marks, terminal, horizon):
    nav = marks[index]["unit_nav"]
    if peak is None or nav is None:
        return dict(disposition="MISSING_ACCOUNT_MARK", recovery_ns=None, terminal_fill_id=None)
    if nav >= peak:
        return dict(disposition="NOT_UNDERWATER_AT_ANCHOR", recovery_ns=None, terminal_fill_id=None)
    for mark in marks[index+1:stop+1]:
        time = mark["period_end_ns"]
        if terminal is not None and terminal["time_ns"] <= time:
            return dict(disposition="COMPETING_NATIVE_EXIT", recovery_ns=None, terminal_fill_id=terminal["id"],
                        terminal_ns=terminal["time_ns"])
        if mark["unit_nav"] is None or mark["simple_net_return"] is None:
            return dict(disposition="MISSING_ACCOUNT_MARK", recovery_ns=None, terminal_fill_id=None)
        if mark["unit_nav"] >= peak:
            return dict(disposition="RECOVERED", recovery_ns=time, terminal_fill_id=None,
                        duration_ns=time-times[index])
    disposition = "UNRECOVERED_AT_HORIZON" if times[stop] == horizon else "RIGHT_CENSORED"
    return dict(disposition=disposition, recovery_ns=None, terminal_fill_id=None,
                observed_followup_ns=times[stop]-times[index])


def describe_native_transitions(plan, *, transition_witness, evidence, evidence_witness, mechanism,
                                context, periods, marks, attribution, frequency_ns, account_key, budget,
                                plan_ref, mechanism_ref):
    fields = ("schema", "account_key", "scope_id", "axis_id", "role", "published_ns", "lookback_ns",
              "followup_ns", "overlap_rule", "recovery_target", "competing_rule", "events")
    _keys(plan, fields)
    if type(plan["events"]) is not list or len(plan["events"]) > budget.max_rows:
        raise ResourceLimit("native transition roster exceeds the row budget")
    events = tuple(NativeTransition(**row) for row in plan["events"])
    key = plan["account_key"]
    lead, follow, step = plan["lookback_ns"], plan["followup_ns"], frequency_ns
    expected = register_native_transitions(events, account_key=key,
        scope_id=context.scope_id, axis_id=context.axis_id, published_ns=plan["published_ns"],
        lookback_ns=lead, followup_ns=follow)
    if plan != expected.data or key != account_key or step is None or lead % step or follow % step:
        raise ValueError("native transition plan differs from the registered account, grid or regime")
    if (transition_witness.role != plan["role"] or transition_witness.ready_ns != plan["published_ns"]
            or evidence_witness.role != plan["role"]):
        raise PermissionError("native transition registration must be authorized at its original publication")
    times = [row["period_end_ns"] for row in marks]
    fills, exposure = _close_fills(evidence, mechanism, evidence_witness, times, budget)
    fills_by_time = defaultdict(list)
    for row in fills:
        fills_by_time[row["time_ns"]].append(row)
    time_index = {time: i for i, time in enumerate(times)}
    publications = {context.witness(row).manifest_id: row for row in context.observations}
    prior_peaks = []
    peak = 0.
    for mark in marks:
        prior_peaks.append(peak)
        nav = mark["unit_nav"]
        peak = max(peak, nav) if peak is not None and nav is not None else None

    occupied_until = times[0]
    results = []
    for event in events:
        anchor = event.anchor_ns
        row = dict(asdict(event), target_equity_index=None, pre=None, post=None, fills=[], recovery_ns=None)
        i = time_index.get(anchor)
        before, horizon = anchor - lead, anchor + follow
        if i is None or i == len(periods) or before not in time_index:
            results.append(dict(row, disposition="MISSING_ANCHOR_OR_LOOKBACK"))
            continue
        if before < occupied_until:
            results.append(dict(row, disposition="OVERLAP_EXCLUDED"))
            continue
        occupied_until = horizon
        period = periods[i]
        publication = publications.get(period["state_ref"])
        if (publication is None or (periods[i-1]["label"], period["label"]) != (event.prior_label, event.next_label)
                or (publication.revision, publication.known_ns, publication.available_ns) !=
                   (event.state_revision, event.first_known_ns, event.confirmation_ns)
                or publication.delivery_key >= (anchor, period["start_sequence"])):
            results.append(dict(row, disposition="STATE_NOT_CONFIRMED_AT_BOUNDARY"))
            continue
        lo, hi = time_index[before], bisect_right(times, horizon) - 1
        linked = [fill for time in times[i+1:hi+1] for fill in fills_by_time[time]]
        terminal = next((fill for fill in linked if fill["terminal_exit"]), None) if exposure[anchor]["active"] else None
        peak = prior_peaks[i]
        row.update(target_equity_index=peak, state_ref=period["state_ref"], fills=linked,
                   pre=_window(lo, i, expected=lead//step, times=times, marks=marks,
                               costs=attribution["periods"], exposure=exposure, step=step),
                   post=_window(i, hi, expected=follow//step, times=times, marks=marks,
                                costs=attribution["periods"], exposure=exposure, step=step))
        row.update(_recovery(i, hi, peak=peak, times=times, marks=marks, terminal=terminal, horizon=horizon))
        results.append(row)
    counts = Counter(row["disposition"] for row in results)
    accounted = sum(counts[key] for key in ("RECOVERED", "COMPETING_NATIVE_EXIT", "UNRECOVERED_AT_HORIZON",
                                          "RIGHT_CENSORED", "MISSING_ACCOUNT_MARK"))
    evidence_links = dict(registration=plan_ref, owner_facts=mechanism_ref)
    return dict(schema="quantbt.ri.native_close_transitions.v1", status="OBSERVED" if accounted else "UNAVAILABLE",
        evidence=evidence_links, currency=attribution["currency"], clock="CANONICAL_CLOSE_WITH_NATIVE_FILL_SEQUENCE",
        period_membership="(opening, closing]", overlap_rule=plan["overlap_rule"],
        competing_rule=plan["competing_rule"], recovery_target=plan["recovery_target"],
        registered_transitions=len(results), eligible_recovery_roster=accounted, coverage=dict(counts),
        recovery_fraction_bounds=([counts["RECOVERED"]/accounted,
            (counts["RECOVERED"]+counts["RIGHT_CENSORED"]+counts["MISSING_ACCOUNT_MARK"])/accounted]
            if accounted else None),
        interpretation=dict(status="ABSTAINED", reason="NO_REGISTERED_COUNTERFACTUAL", evidence=evidence_links),
        events=results)
