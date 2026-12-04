"""Independent causal tapes through QuantBT's native conditional order owner."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.adapters.conditional_trigger import ConditionalTriggerBindingV1, TriggerObservationRuleV1
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import AlgorithmTrailing, TrailingDistance
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.algorithms_q12110.test_q12110_public import (
    assert_finances, commands, endpoint, fills, observation, opportunity, protection, reports, request, run, task, template,
)
from tests.orders_q12108.test_public_financial_orders import endpoint as feedback_endpoint

from .test_modeled_immediate_match_frontier import _command, _quote
from .test_oma_ordinary_margin import gross
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance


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


def test_trailing_high_water_and_pending_owner_survive_cold_restore():
    policy = AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5))
    spec = task(policy, place=template(style="market", price_ticks=None), locus="native")
    seen = (observation(1, 4, 100), observation(2, 5, 110))
    entry = opportunity(1, 3, 5)
    prefix = replace(request(spec, opportunities=(entry,), observations=seen), as_of=5, carry_bundle=CarryBundle(()))
    request_prefix = FinancialExecutionRequestV1(financial=audited(prefix))
    later = request(spec, opportunities=(entry, opportunity(2, 8, 5, side=-1, price=104)),
                    observations=(*seen, observation(3, 7, 105)))
    full = FinancialExecutionRequestV1(financial=audited(replace(later, carry_bundle=CarryBundle(()))))

    with NativeFinancialStreamSessionV2(full) as owner:
        _advance(owner)
        one_shot = owner.result(finalize=True)
    with NativeFinancialStreamSessionV2(request_prefix) as owner:
        _advance(owner)
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    owner, caller = NativeFinancialStreamSessionV2.restore(request_prefix, checkpoint,
        expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=CALLER_SCHEMA)
    with owner:
        assert caller == CALLER_BYTES
        assert owner.continuation_work()["inherited_nonzero_fills"] == 1
        owner.append(full, expected_generation=0)
        _advance(owner)
        resumed = owner.result(finalize=True)
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 1
    assert fills(resumed) == fills(one_shot)
    close, = fills(resumed, side=-1)
    assert (close["economic_at"], close["fill_price_ticks"], close["fill_delta_lots"]) == (8, 104, 5)
    assert_finances(resumed, quote=20020, base=0)


def test_trailing_deadline_survives_cold_restore_without_an_executable_child():
    policy = AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5))
    spec = task(policy, place=template(style="market", price_ticks=None), locus="native", deadline_at=6)
    entry = opportunity(1, 3, 5)
    seen = (observation(1, 4, 100), observation(2, 5, 110))
    prefix = request(spec, opportunities=(entry,), observations=seen)
    later = request(spec, opportunities=(entry, opportunity(2, 8, 5, side=-1, price=104)),
                    observations=(*seen, observation(3, 7, 105)))
    root = FinancialExecutionRequestV1(financial=audited(replace(prefix, as_of=5, carry_bundle=CarryBundle(()))))
    full = FinancialExecutionRequestV1(financial=audited(replace(later, carry_bundle=CarryBundle(()))))
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    owner, caller = NativeFinancialStreamSessionV2.restore(root, checkpoint,
        expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=CALLER_SCHEMA)
    with owner:
        assert caller == CALLER_BYTES
        owner.append(full, expected_generation=0)
        _advance(owner)
        resumed = owner.result(finalize=True)
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 0
    one_shot = run(later)
    assert commands(resumed) == commands(one_shot)
    assert fills(resumed) == fills(one_shot)
    assert fills(resumed, side=-1) == []
    assert_finances(resumed, quote=19500, base=5)


class RecordClientFillKnowledge:
    def __init__(self):
        self.fills = []
        self.seen = set()

    def on_order_event(self, context):
        ids = context.observations.received_report_ids.reshape(-1, 6)
        codes = context.observations.received_report_codes.reshape(-1, 2)
        for record, code in zip(ids, codes, strict=True):
            report_id, order_id = map(int, record[:2])
            if int(code[0]) == 3 and report_id not in self.seen:
                self.seen.add(report_id)
                self.fills.append((order_id, context.received_at, context.known_position_count(0, 0)))


def test_sequential_callbacks_keep_each_received_fill_snapshot_and_invariant_prefix():
    commands = (_command(10, 1, 0, 1, 10, 100),
                _command(20, 6, 0, -1, 4, 100, reduce_only=True),
                _command(30, 11, 0, -1, 6, 100, reduce_only=True))
    quotes = (_quote(1, 5, 1, 10, 100), _quote(2, 10, -1, 4, 100), _quote(3, 15, -1, 6, 100))
    original = RecordClientFillKnowledge()
    result = feedback_endpoint().simulate(financial_request=gross(commands, quotes), strategy=original)
    assert original.fills == [(10, 8, 10), (20, 13, 6), (30, 18, 0)]
    assert result.native.order_execution.original_fill_count == 3
    assert result.native.position_lots.tolist() == [0]

    modified = RecordClientFillKnowledge()
    worse_quote = (*quotes[:-1], replace(quotes[-1], price_ticks=99))
    control = feedback_endpoint().simulate(financial_request=gross(commands, worse_quote), strategy=modified)
    assert modified.fills == original.fills[:2]
    assert control.native.order_execution.original_fill_count == 2
    assert control.native.position_lots.tolist() == [6]
