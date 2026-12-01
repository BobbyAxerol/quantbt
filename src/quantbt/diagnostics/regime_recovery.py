"""Age-conditional and competing-recovery summaries of retained producer facts."""

from collections import Counter
from math import fsum

from quantbt.mode5.diagnostics.identity import canonical
from quantbt.mode5.dossier.records import Record

from .apf.contracts import integer, number, text
from .apf.errors import EvidenceError, ResourceLimit
from .contracts import require_diagnostic_access
from .regime_catalog import require_regime_catalog_sources


SCHEMA = "quantbt.ri.recovery_cohort.v1"
_DEFINITION = {"account", "currency", "axis", "clock", "state", "current_episode", "published_ns",
               "minimum_survivors", "remaining_horizon_ns", "followup_ns", "grid_ns", "cash_target", "price_target",
               "price_direction"}
_EPISODE = {"id", "state", "clock", "onset_ns", "start_ns", "end_ns", "available_ns", "boundary", "source"}
_CAMPAIGN = {"id", "origin_ns", "available_ns", "source", "marks", "terminal"}
_MARK = {"id", "time_ns", "available_ns", "price", "net_cash"}


def _fields(row, keys):
    if type(row) is not dict or row.keys() != keys:
        raise EvidenceError("unexpected recovery cohort evidence fields")


def _times(observed, available, witness):
    return witness.start_ns <= integer(observed) <= witness.end_ns and observed <= integer(available) <= witness.ready_ns


def _episodes(rows, plan, witness):
    episodes = {}
    for row in rows:
        _fields(row, _EPISODE)
        key = text(row["id"], "episode identity")
        text(row["source"], "episode source")
        text(row["state"], "state")
        if (key in episodes or row["clock"] != plan["clock"] or row["boundary"] not in ("OBSERVED_END", "RIGHT_CENSORED")
                or not witness.start_ns <= integer(row["start_ns"]) < integer(row["end_ns"])
                or not _times(row["end_ns"], row["available_ns"], witness)):
            raise EvidenceError("episode identity, boundary or clock does not match the registered cohort")
        onset = row["onset_ns"]
        if onset is not None and integer(onset) != row["start_ns"]:
            raise EvidenceError("known onset must bind the episode's first observed boundary")
        episodes[key] = row
    ordered = sorted(episodes.values(), key=lambda row: row["start_ns"])
    if any(left["end_ns"] > right["start_ns"] for left, right in zip(ordered, ordered[1:])):
        raise EvidenceError("one registered axis cannot have overlapping episodes")
    return episodes


def _age(episodes, plan, cutoff):
    current = episodes.get(plan["current_episode"])
    if (current is None or current["state"] != plan["state"] or current["available_ns"] > cutoff
            or current["boundary"] != "RIGHT_CENSORED"):
        return dict(status="CURRENT_AGE_UNAVAILABLE", age_ns=None)
    has_onset = current["onset_ns"] is not None
    lower_age = current["end_ns"] - current["start_ns"]
    base = dict(current=current, age_ns=lower_age if has_onset else None, observed_age_lower_bound_ns=lower_age)
    if not has_onset:
        return dict(base, status="UNKNOWN_ONSET")
    reference = [row for row in episodes.values() if row["state"] == plan["state"] and row["id"] != current["id"]
                 and row["end_ns"] <= current["start_ns"] and row["available_ns"] <= current["start_ns"]]
    unknown = [row["id"] for row in reference if row["onset_ns"] is None]
    survivors = [(row, row["end_ns"] - row["onset_ns"] - lower_age)
                 for row in reference if row["onset_ns"] is not None and row["end_ns"] - row["onset_ns"] > lower_age]
    covered = len(survivors)
    complete = [remaining for row, remaining in survivors if row["boundary"] == "OBSERVED_END"]
    base.update(reference_episodes=len(reference), survivors=[row["id"] for row, _ in survivors],
                unknown_reference_onsets=unknown, complete_survivors=len(complete),
                censored_survivors=covered-len(complete), horizon_ns=plan["remaining_horizon_ns"])
    if covered < plan["minimum_survivors"]:
        return dict(base, status="EMPTY_SURVIVOR_SET" if covered == 0 else "SPARSE_SURVIVOR_SET",
                    probability_bounds=None, mean_remaining_ns=None)
    above = sum(remaining > plan["remaining_horizon_ns"] for _, remaining in survivors)
    unresolved = sum(row["boundary"] == "RIGHT_CENSORED" and remaining <= plan["remaining_horizon_ns"]
                     for row, remaining in survivors)
    return dict(base, status="DESCRIPTIVE_CONDITIONAL_BOUNDS", probability_bounds=[above/covered, (above+unresolved)/covered],
                mean_remaining_ns=fsum(complete)/covered if len(complete) == covered else None)


def _campaign(row, plan, witness):
    text(row["id"], "campaign identity")
    text(row["source"], "campaign source")
    start = integer(row["origin_ns"])
    if not _times(start, row["available_ns"], witness):
        raise EvidenceError("campaign origin or mark roster is unavailable")
    prior, observed_ids = start - 1, set()
    for mark in row["marks"]:
        _fields(mark, _MARK)
        mid = text(mark["id"], "mark identity")
        time = integer(mark["time_ns"])
        if mid in observed_ids or time <= prior or time < start or (time - start) % plan["grid_ns"] or not _times(
                time, mark["available_ns"], witness):
            raise EvidenceError("campaign marks must bind the ordered registered observation grid")
        observed_ids.add(mid)
        prior = time
        number(mark["price"], "price mark", nullable=True)
        number(mark["net_cash"], "net cash mark", nullable=True)
    end = row["terminal"]
    if end is not None:
        _fields(end, {"id", "time_ns", "available_ns", "kind", "source"})
        text(end["id"], "terminal event")
        text(end["source"], "terminal source")
        if (start > integer(end["time_ns"]) or not _times(end["time_ns"], end["available_ns"], witness)
                or end["kind"] not in ("COMPETING_STOP", "OTHER_TERMINAL")):
            raise EvidenceError("invalid competing recovery event")


def _crossing(marks, *, start, stop, step, target, field, direction, terminal):
    when = start
    observed = []
    for mark in marks:
        if terminal is not None and terminal["time_ns"] <= when:
            return dict(status=terminal["kind"], source=terminal["source"], terminal_id=terminal["id"],
                        terminal_ns=terminal["time_ns"])
        if mark["time_ns"] != when or mark[field] is None:
            return dict(status="MISSING_MARK", missing_at_ns=when)
        observed.append(mark["id"])
        crossed = mark[field] >= target if direction == "AT_OR_ABOVE" else mark[field] <= target
        if crossed:
            return dict(status="RECOVERED", time_ns=when, duration_ns=when-start,
                        mark_id=mark["id"], inspected_mark_ids=observed)
        when += step
    if terminal is not None and terminal["time_ns"] <= min(stop, when):
        return dict(status=terminal["kind"], source=terminal["source"], terminal_id=terminal["id"],
                    terminal_ns=terminal["time_ns"])
    if when <= stop:
        return dict(status="MISSING_MARK", missing_at_ns=when)
    return dict(status="FOLLOWUP_OBSERVED", inspected_mark_ids=observed)


def _recover(campaign, plan, witness, cutoff):
    start = campaign["origin_ns"]
    horizon = start + plan["followup_ns"]
    stop = min(horizon, witness.end_ns, cutoff)
    known = [r for r in campaign["marks"] if r["time_ns"] <= stop and r["available_ns"] <= cutoff]
    terminal = campaign["terminal"]
    if terminal is not None and terminal["available_ns"] > cutoff:
        terminal = None
    completeness = ("UNRECOVERED_AT_HORIZON" if stop == horizon else
                    "PENDING" if cutoff < min(witness.end_ns, horizon) else "RIGHT_CENSORED")
    outcomes = {}
    for field in ("price", "net_cash"):
        record = _crossing(known, start=start, stop=stop, step=plan["grid_ns"],
                           target=plan["price_target" if field == "price" else "cash_target"],
                           field=field, direction=plan["price_direction"] if field == "price" else "AT_OR_ABOVE",
                           terminal=terminal if field == "net_cash" else None)
        if record["status"] == "FOLLOWUP_OBSERVED":
            record["status"] = completeness
        outcomes[field] = record
    return dict(campaign_id=campaign["id"], origin_ns=start, horizon_ns=horizon, source=campaign["source"],
                terminal=terminal, price_reference=outcomes["price"], net_cash=outcomes["net_cash"],
                excursions=dict(status="UNAVAILABLE", reason="CONTINUOUS_CAMPAIGN_MARK_AUTHORITY_REQUIRED"))


def read_recovery_cohort(*, catalog, evidence_ref, access, as_known_ns, budget):
    require_diagnostic_access(access)
    witness, = require_regime_catalog_sources(catalog, access, evidence_ref)
    cutoff = integer(as_known_ns, "recovery cutoff")
    if not witness.start_ns <= cutoff <= access.cutoff_ns:
        raise EvidenceError("recovery cutoff exceeds the current grant or predates observation")
    sizes = [row["bytes"] for row in catalog.manifest.data["sources"]]
    if max(sizes) > budget.max_artifact_bytes or sum(sizes) > budget.max_total_bytes:
        raise ResourceLimit("recovery cohort byte budget exceeded")
    catalog.verify_current()
    data = catalog.require_ref(evidence_ref)
    _fields(data, {"schema", "definition", "episodes", "campaigns"})
    if data["schema"] != SCHEMA:
        raise EvidenceError("unsupported recovery cohort profile")
    plan, episodes, campaigns = (data[name] for name in ("definition", "episodes", "campaigns"))
    _fields(plan, _DEFINITION)
    for field in ("account", "currency", "axis", "state", "current_episode"):
        text(plan[field], field)
    step = integer(plan["grid_ns"], "recovery cadence", minimum=1)
    follow = integer(plan["followup_ns"], "followup", minimum=1)
    integer(plan["minimum_survivors"], "minimum survivors", minimum=1)
    integer(plan["remaining_horizon_ns"], "remaining horizon", minimum=0)
    number(plan["cash_target"], "cash target")
    number(plan["price_target"], "price target")
    if (integer(plan["published_ns"]) > witness.start_ns or follow % step
            or plan["clock"] not in ("RAW_ONSET", "CONFIRMED")
            or plan["price_direction"] not in ("AT_OR_ABOVE", "AT_OR_BELOW")):
        raise EvidenceError("recovery registration, clock or grid is inconsistent")
    if type(episodes) is not list or type(campaigns) is not list:
        raise EvidenceError("explicit episode and campaign rosters required")
    count = len(episodes) + len(campaigns)
    if count > budget.max_rows:
        raise ResourceLimit("recovery cohort row budget exceeded")
    for campaign in campaigns:
        _fields(campaign, _CAMPAIGN)
        marks = campaign["marks"]
        if type(marks) is not list:
            raise EvidenceError("campaign origin or mark roster is unavailable")
        count += len(marks)
        if count > budget.max_rows:
            raise ResourceLimit("recovery observation row budget exceeded")

    episode_roster = _episodes(episodes, plan, witness)
    rows, identities = [], set()
    for campaign in campaigns:
        _campaign(campaign, plan, witness)
        key = campaign["id"]
        if key in identities:
            raise EvidenceError("duplicate registered recovery campaign")
        identities.add(key)
        if campaign["available_ns"] <= cutoff:
            rows.append(_recover(campaign, plan, witness, cutoff))
    states = Counter(row["net_cash"]["status"] for row in rows)
    recovered = states["RECOVERED"]
    unresolved = sum(states[name] for name in ("PENDING", "RIGHT_CENSORED", "MISSING_MARK"))
    payload = canonical(dict(schema="quantbt.ri.recovery_cohort_report.v1", cutoff_ns=cutoff, definition=plan,
        source_ref=evidence_ref, source_witness_id=witness.identity, reference=_age(episode_roster, plan, cutoff),
        campaigns=rows, net_cash_counts=dict(states), recovery_fraction_bounds=[
            recovered/len(rows), (recovered+unresolved)/len(rows)] if rows else None,
        interpretation=dict(status="ABSTAINED", reason="DESCRIPTIVE_COHORT_WITHOUT_POLICY_COMPARATOR")))
    if len(payload.encode("utf-8")) > budget.max_total_bytes:
        raise ResourceLimit("recovery cohort report byte budget exceeded")
    return Record(payload)
