"""Join native campaign membership to validated episodes, never replay fills."""
from dataclasses import dataclass, replace

import numpy as np

from ..metrics.report_contracts import ReportingContractV1
from ..metrics.reporting.ledger_inputs import ActionRoster, LedgerObservations
from .intrabar_action_source import IntrabarActionSourceV1, InvalidIntrabarActionSourceV1, PROFILE, terminal_identity
from .intrabar_outcome_source import IntrabarOutcomeSourceV1
from .intrabar_outcomes import validate_intrabar_outcome_binding
from .outcome_source import OutcomeInvalid, OutcomeUnavailable
from .position_episodes import near


@dataclass(frozen=True, slots=True)
class ProducedActionsV1:
    ledger: LedgerObservations
    contract: ReportingContractV1
    source: IntrabarActionSourceV1


def produce_intrabar_actions(result, produced):
    parent = produced.source
    if type(parent) is not IntrabarOutcomeSourceV1:
        raise OutcomeUnavailable("native campaign action authority is not supported by this owner")
    metadata = result.metadata
    if metadata.get("executed_outcome_source_v1") != parent:
        raise OutcomeInvalid("native action input uses a stale or foreign outcome source")
    validate_intrabar_outcome_binding(result, parent)
    failure = metadata.get("intrabar_action_invalid_v1")
    if failure is not None:
        if (type(failure) is not InvalidIntrabarActionSourceV1 or failure.parent_result_identity != parent.result_identity
                or failure.request_fingerprint != parent.request_fingerprint or failure.terminal_fingerprint != parent.terminal_fingerprint):
            raise OutcomeInvalid("native action failure witness belongs to a different source")
        error = OutcomeInvalid(failure.reason)
        error.action_source_failure = failure.to_metadata()
        raise error
    source = metadata.get("intrabar_action_source_v1")
    if source is None:
        raise OutcomeUnavailable("native campaign action membership was not retained or supported")
    if type(source) is not IntrabarActionSourceV1:
        raise OutcomeInvalid("typed native campaign action source required")
    if (source.parent_result_identity != parent.result_identity or source.request_fingerprint != parent.request_fingerprint
            or source.terminal_fingerprint != parent.terminal_fingerprint):
        raise OutcomeInvalid("native action membership belongs to a different executed account")
    if source.invalid:
        raise OutcomeInvalid("native campaign action membership is invalid")
    if source.dropped_rows:
        raise OutcomeUnavailable("native campaign action membership is truncated")
    if (source.event_count != parent.event_count or source.retained_rows != parent.retained_rows
            or metadata.get("multi_tp_policy_id") != "intrabar_multi_tp_v1"
            or metadata.get("multi_tp_execution_profile") != PROFILE
            or metadata.get("multi_tp_target_count") != source.target_count
            or terminal_identity(metadata.get("multi_tp_terminal"), source.target_count) != source.terminal_state_identity):
        raise OutcomeInvalid("native action membership scope, policy or terminal state mismatch")
    if (produced.ledger.coverage.result_identity != parent.result_identity or produced.contract.unit != "closed_trade"
            or produced.contract.scope != "full" or produced.contract.matching != "position_episode"
            or produced.contract.currency != parent.currency or produced.contract.baseline_time_ns != parent.opening_ns
            or produced.contract.scope_end_ns != parent.closing_ns
            or produced.contract.ledger_scope != "closed_in_scope_lifetime"
            or produced.contract.slippage_basis != "included_in_fill_price"):
        raise OutcomeInvalid("native campaign actions require validated full position episodes")
    fills = metadata["fills_report"]
    if not {"campaign_id", "target_index"} <= set(fills.columns):
        raise OutcomeInvalid("native campaign fill membership columns required")
    campaign = fills["campaign_id"].to_numpy()
    target = fills["target_index"].to_numpy()
    if (campaign.dtype != np.dtype("uint64") or target.dtype != np.dtype("int16")
            or (target < -1).any() or (target >= source.target_count).any()):
        raise OutcomeInvalid("native campaign/target fill identities require exact integer units")
    active = None
    members = {}
    for integer, amount, identity in zip(parent.integer_rows(), parent.financial_rows(), source.action_ids()):
        sequence, bar, kind, fill_index = map(int, integer)
        before, after, gross, fee, funding, _adjustment = map(float, amount)
        action = int(identity)
        if kind == 0:
            if action == 0 or action != int(campaign[fill_index]):
                raise OutcomeInvalid("native action membership differs from actual fill campaign")
            if before == 0:
                if active is not None or action in members or after == 0 or int(target[fill_index]) != -1:
                    raise OutcomeInvalid("native campaign must open once from flat inventory")
                active = action
                members[action] = dict(episode=parent.result_identity + ":" + parent.symbols[0] + ":" + str(sequence),
                    closed=None, side="long" if after > 0 else "short", gross=0., fee=0., funding=0.)
            elif (active != action or (after != 0 and (before > 0) != (after > 0)) or abs(after) >= abs(before)):
                raise OutcomeInvalid("native campaign exits cannot change owner, reverse or add entry inventory")
            member = members[action]
            member["gross"] += gross
            member["fee"] += fee
            if after == 0:
                member["closed"] = (sequence, bar)
                active = None
        elif kind == 1:
            if before == 0:
                if action != 0:
                    raise OutcomeInvalid("flat native funding cannot name a campaign")
            elif active is None or action != active:
                raise OutcomeInvalid("native funding belongs to its actual open campaign")
            else:
                members[action]["funding"] += funding
        elif kind == 2:
            if action != 0 or active is not None:
                raise OutcomeInvalid("non-trading account adjustment cannot be an action return")
        else:
            raise OutcomeInvalid("unsupported native action fact kind")
    if (active is None) != (parent.terminal_position == 0):
        raise OutcomeInvalid("native action closure differs from terminal inventory")
    terminal = metadata.get("multi_tp_terminal")
    if active is not None and (terminal is None or terminal["active"] is not True):
        raise OutcomeInvalid("open native campaign lacks its active terminal witness")
    if active is None and terminal is not None and terminal["active"]:
        raise OutcomeInvalid("flat native campaign cannot retain active obligations")
    records = {row.trade_id: row for row in produced.ledger.records}
    if set(records) != {member["episode"] for member in members.values()}:
        raise OutcomeInvalid("native campaign roster must cover every validated episode exactly once")
    rows, rosters = [], []
    calendar = result.equity.index.as_unit("ns").asi8
    for action, member in members.items():
        row = records[member["episode"]]
        closed = member["closed"]
        if row.currency != parent.currency or row.symbol != parent.symbols[0] or row.side != member["side"] or row.opened_at_ns is not None:
            raise OutcomeInvalid("native action episode units, side or modeled opening clock mismatch")
        if ((closed is None) != (row.closed_at_ns is None)
                or (closed is not None and (row.close_sequence != closed[0] or row.closed_at_ns != int(calendar[closed[1]])))):
            raise OutcomeInvalid("native action closure clock differs from its validated episode")
        for field, expected in (("gross_pnl", member["gross"]), ("allocated_fee", member["fee"]),
                ("allocated_funding_cost", member["funding"]), ("net_pnl", member["gross"] - member["fee"] - member["funding"])):
            value = getattr(row, field)
            if type(value) not in (float, int):
                raise OutcomeInvalid("native action requires complete numeric " + field)
            near(value, expected, "native action once-only " + field)
        name = source.result_identity + ":" + str(action)
        rows.append(replace(row, action_id=name))
        rosters.append(ActionRoster(action_id=name, outcome_ids=(row.trade_id,), shared_net_adjustment=0.,
            allocation_witness=source.schema + ":" + source.result_identity + ":native-costs-once"))
    ledger = LedgerObservations(records=tuple(rows), coverage=replace(produced.ledger.coverage,
        profile="native-intrabar-campaign-actions-v1"), matching=produced.ledger.matching,
        valuation_time_ns=produced.ledger.valuation_time_ns, rosters=tuple(rosters))
    contract = replace(produced.contract, unit="closed_action", grouping="authoritative_action_id")
    return ProducedActionsV1(ledger, contract, source)
