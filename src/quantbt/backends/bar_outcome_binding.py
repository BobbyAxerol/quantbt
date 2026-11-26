"""Attach committed bar audit observers to existing execution owners."""
import hashlib

from ..core.bar_outcome_journal import BarOutcomeJournalV1
from ..core.bar_outcome_source import bind_bar_outcome_source
from ..core.outcome_source import OutcomeInvalid
from ..core.position_episodes import near


def initialize_python_capture(owner, *, requested, currency):
    if not requested or owner.chronology is None or not owner.window.is_full:
        return
    from .native_event_outcomes import _market, _policy
    owner._bar_outcome_currency = currency
    policy = _policy(owner, currency)
    owner._bar_outcome_policy = policy
    owner._bar_outcome_market = _market(owner, policy)
    owner._bar_outcome_journal = BarOutcomeJournalV1(owner.symbols, owner.contract_sizes,
        quantity_steps=owner.constraints.qty_step)


def capture_python_funding(owner, bar, total):
    journal = getattr(owner, "_bar_outcome_journal", None)
    if journal is None:
        return
    costs = owner.current_pos * owner._chronology_prices * owner.contract_sizes * owner.market_arrays.funding[bar]
    near(float(costs.sum()), total, "Python funding entitlement total")
    for symbol, (position, cost) in enumerate(zip(owner.current_pos, costs)):
        if position or cost:
            journal.funding(bar=bar, symbol=symbol, position=float(position), cost=float(cost))


def attach_python_result(result, owner):
    journal = getattr(owner, "_bar_outcome_journal", None)
    if journal is None:
        result.metadata["executed_outcome_unavailable_reason"] = "full Python chronological audit facts were not retained"
        return
    from .native_event_outcomes import _market, _policy
    policy = _policy(owner, owner._bar_outcome_currency)
    if policy != owner._bar_outcome_policy or _market(owner, policy) != owner._bar_outcome_market:
        raise OutcomeInvalid("Python bar accounting inputs changed after capture preparation")
    result.metadata.update(native_event_backend_resolved="python", native_account_currency=owner._bar_outcome_currency)
    if owner.liquidation_execution is not None:
        result.metadata['liquidation_execution_v1']=owner.liquidation_execution.to_metadata()
    bind_bar_outcome_source(result, journal=journal, family="event", backend="python",
        currency=owner._bar_outcome_currency, policy=dict(execution_policy=hashlib.sha256(policy.encode()).hexdigest(),
            market=owner._bar_outcome_market, chronology=owner.chronology.to_metadata(),
            quantity_steps=tuple(map(float,owner.constraints.qty_step)),
            basis_arithmetic='stable_incremental_weighted_mean_v1',
            **({'liquidation_execution_v1':owner.liquidation_execution.to_metadata()}
               if owner.liquidation_execution is not None else {})))


def attach_intrabar_result(result, *, engine, tape, account, backend, multiplier):
    facts = engine.metadata.get("committed_bar_facts_v1")
    if facts is None:
        return
    journal = BarOutcomeJournalV1(result.symbols, (multiplier,))
    fills = engine.fills
    if len(facts["fills"]) != len(fills):
        raise OutcomeInvalid("intrabar complete committed fill fact population mismatch")
    cursor = 0
    for bar in range(tape.n_bars):
        funding_cursor = facts["funding_before_fill_count"][bar]
        cost = float(result.funding.iloc[bar])
        funded = False
        while cursor < len(fills) and fills[cursor].bar_index == bar:
            if cursor == funding_cursor:
                journal.funding(bar=bar, symbol=0, position=journal.positions[0], cost=cost)
                funded = True
            fill = fills[cursor]
            before, after, gross = facts["fills"][cursor]
            journal.fill(bar=bar, symbol=0, before=before, quantity=fill.side * fill.qty,
                price=fill.price, fee=fill.fee, reason=fill.reason.value, recorded_gross=gross)
            near(after, journal.positions[0], "intrabar committed after inventory", quantity=True)
            cursor += 1
            if fill.reason.value == "liquidation":
                journal.adjustment(bar=bar, amount=facts["account_adjustments"][bar])
        if not funded and funding_cursor == cursor:
            journal.funding(bar=bar, symbol=0, position=journal.positions[0], cost=cost)
            funded = True
        if cost and not funded:
            raise OutcomeInvalid("intrabar funding lacks its actual fill-order entitlement")
    result.metadata.update(native_account_currency=account.base_currency, report_level="audit")
    bind_bar_outcome_source(result, journal=journal, family="intrabar", backend=backend,
        currency=account.base_currency, policy=dict(execution_contract=engine.metadata["execution_contract"],
            market=tape.signature, multiplier=multiplier))
