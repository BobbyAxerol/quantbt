"""Select recorded actions by their declared synchronous or async authority."""

from dataclasses import dataclass

from .action_lifecycle import ActionRosterV2
from .amounts import sum_amounts


@dataclass
class ActionPopulation:
    population: list
    selected_rows: list
    shared_adjustment: float
    open_action_ids: set
    reason: str | None


def collect_actions(observations, contract, recorded_net):
    records = {row.trade_id: row for row in observations.records}
    rosters = {roster.action_id: roster for roster in observations.rosters}
    result = ActionPopulation([], [], 0., set(), None)
    if records and (not rosters or any(row.action_id not in rosters for row in records.values())):
        result.reason = "complete authoritative action roster missing"
        return result
    represented = set()
    adjustments = []
    for roster in observations.rosters:
        members = [records.get(name) for name in roster.outcome_ids]
        if any(row is None or row.action_id != roster.action_id for row in members):
            result.reason = "action roster contains missing or inconsistent obligations"
            break
        represented.update(roster.outcome_ids)
        if type(roster) is ActionRosterV2:
            completion = roster.completion
            if not completion.membership_complete:
                result.reason = "asynchronous action membership is not complete at the observation cutoff"
                break
            closed = completion.status == "closed"
            timestamp, sequence = completion.terminal_at_ns, completion.terminal_sequence
        else:
            closed = all(row.closed_at_ns is not None for row in members)
            final = max(members, key=lambda row: (row.closed_at_ns, row.close_sequence)) if closed else None
            timestamp, sequence = (final.closed_at_ns, final.close_sequence) if closed else (None, None)
        if not closed:
            result.open_action_ids.add(roster.action_id)
        elif contract.baseline_time_ns <= timestamp <= contract.scope_end_ns:
            try:
                amounts = [recorded_net(row, contract.slippage_basis) for row in members]
                amounts.append(roster.shared_net_adjustment)
                value = sum_amounts(amounts)
            except LookupError as error:
                result.reason = str(error)
                break
            result.population.append((timestamp, sequence, value, members))
            result.selected_rows.extend(members)
            adjustments.append(roster.shared_net_adjustment)
    if represented != set(records) and not result.reason:
        result.reason = "authoritative roster does not cover the entire declared outcome population"
    if not result.reason:
        boundaries = [(row[0], row[1]) for row in result.population]
        if len(boundaries) != len(set(boundaries)):
            result.reason = "action completion needs a unique timestamp/sequence tie-break"
        result.shared_adjustment = sum_amounts(adjustments)
    return result


def open_action_unrealized(observations, open_action_ids):
    by_action = {}
    for row in observations.records:
        if row.closed_at_ns is None:
            by_action.setdefault(row.action_id, []).append(row.open_unrealized_pnl)
    amounts = []
    for roster in observations.rosters:
        if roster.action_id not in open_action_ids:
            continue
        if type(roster) is ActionRosterV2:
            value = roster.completion.open_unrealized_pnl
            if value is None:
                return None
            amounts.append(value)
        else:
            values = by_action.get(roster.action_id, ())
            if any(value is None for value in values):
                return None
            amounts.extend(values)
    return sum_amounts(amounts)
