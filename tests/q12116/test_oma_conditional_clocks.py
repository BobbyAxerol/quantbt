"""Independent causal tapes through QuantBT's native conditional order owner."""
from dataclasses import replace

import pytest

from quantbt.adapters.conditional_trigger import ConditionalTriggerBindingV1, TriggerObservationRuleV1
from quantbt.contracts._shared import ContractError
from tests.algorithms_q12110.test_q12110_public import (
    assert_finances, commands, endpoint, fills, observation, opportunity, protection, reports, request, run, task, template,
)


def bound(value, rules):
    return ConditionalTriggerBindingV1(algorithm_bundle=value.order_bundle.algorithm_bundle, source_rules=rules)


def rule(source, maximum_age_ns=6):
    return TriggerObservationRuleV1(symbol=0, source=source, source_id=700, maximum_age_ns=maximum_age_ns)


@pytest.mark.parametrize("locus,submitted,accepted_at,filled_at", [("native", 5, 5, 8), ("client", 10, 12, 13)])
def test_conditional_stop_uses_its_actor_clock_and_accepted_limit(locus, submitted, accepted_at, filled_at):
    spec = task(protection(source="mark", limit=94),
                place=template(style="market", price_ticks=None), locus=locus)
    trigger = replace(observation(2, 5, 90, source="mark", received_at=10), economic_at=4)
    orders = (
        opportunity(1, 4, 5),
        opportunity(2, 4, 5, side=-1, price=94),
        opportunity(3, 7, 5, side=-1, price=90),
        opportunity(4, 8, 5, side=-1, price=94),
        opportunity(5, 11, 5, side=-1, price=94),
        opportunity(6, 12, 5, side=-1, price=90),
        opportunity(7, 13, 5, side=-1, price=94),
    )
    value = request(spec, opportunities=orders,
        observations=(observation(1, 4, 90, source="last"), trigger),
        submit_latency=2, feedback_latency=3)
    binding = bound(value, (rule("mark"), rule("last")))
    result = endpoint().simulate(financial_request=value, venue_binding=binding)
    assert result.metadata["conditional_trigger_binding_v1"]["fingerprint"] == binding.to_metadata()["fingerprint"]
    assert fills(result) == fills(run(value))
    child, = [row for row in commands(result) if row["command_kind"] == 0 and row["side"] == -1]
    assert (child["requested_at"], child["price_ticks"]) == (submitted, 94)
    accepted, = [row for row in reports(result) if row["report_kind"] == 1 and row["order_id"] == child["order_id"]]
    assert (accepted["economic_at"], accepted["available_at"], accepted["received_at"]) == (
        accepted_at, accepted_at, accepted_at + 3)
    close, = fills(result, side=-1)
    assert (close["economic_at"], close["available_at"], close["received_at"],
            close["fill_price_ticks"], close["fill_delta_lots"]) == (filled_at, filled_at, filled_at + 3, 94, 5)
    assert_finances(result, quote=19970, base=0)


@pytest.mark.parametrize("wrong_source", ["last", "index"])
def test_missing_selected_mark_cannot_borrow_a_different_trigger_source(wrong_source):
    spec = task(protection(source="mark", limit=94),
                place=template(style="market", price_ticks=None), locus="native")
    result = run(request(spec, opportunities=(opportunity(1, 4, 5),
        opportunity(2, 8, 5, side=-1, price=94)),
        observations=(observation(1, 5, 90, source=wrong_source),), submit_latency=2))
    assert fills(result, side=-1) == []
    assert not [row for row in commands(result) if row["command_kind"] == 0 and row["side"] == -1]
    assert_finances(result, quote=19500, base=5)


def test_age_is_checked_at_the_trigger_consumers_clock():
    mark = replace(observation(1, 5, 90, source="mark", received_at=10), economic_at=4)
    arms = [request(task(protection(source="mark"), locus=locus), observations=(mark,))
            for locus in ("native", "client")]
    assert bound(arms[0], (rule("mark", 1),)).to_metadata()["observation_count"] == 1
    with pytest.raises(ContractError, match="TRIGGER_SOURCE_STALE.*client.*10"):
        bound(arms[1], (rule("mark", 5),))
    assert bound(arms[1], (rule("mark", 6),)).to_metadata()["observation_count"] == 1


def test_unbound_roles_and_foreign_source_ids_fail_closed():
    mark = observation(1, 5, 90, source="mark")
    spec = task(protection(source="mark"), locus="native")
    value = request(spec, observations=(mark,))
    with pytest.raises(ContractError, match="TRIGGER_SOURCE_UNBOUND"):
        bound(value, (rule("last"),))
    with pytest.raises(ContractError, match="TRIGGER_SOURCE_UNBOUND"):
        bound(value, (replace(rule("mark"), source_id=701),))
    with pytest.raises(ContractError, match="TRIGGER_SOURCE_DUPLICATE"):
        bound(value, (rule("mark"), rule("mark")))


def test_changed_tape_is_rejected_before_the_native_owner(monkeypatch):
    mark = observation(1, 5, 90, source="mark")
    spec = task(protection(source="mark"), locus="native")
    before = request(spec, observations=(mark,))
    after = request(spec, observations=(replace(mark, price_ticks=91),))
    binding = bound(before, (rule("mark"),))
    from quantbt.backends import financial_order_adapter

    def forbidden(*args, **kwargs):
        pytest.fail("unbound conditional observations reached native financial execution")

    monkeypatch.setattr(financial_order_adapter, "run_financial_replay", forbidden)
    with pytest.raises(ContractError, match="TRIGGER_TAPE_MISMATCH"):
        endpoint().simulate(financial_request=after, venue_binding=binding)
