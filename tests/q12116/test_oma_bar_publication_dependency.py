"""Private modeled bar effects gate dependent receipts across order symbols."""

from dataclasses import replace
from hashlib import sha256
import json

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_business import OrderBusinessResponse, OrderBusinessResponsePlan
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.algorithms_q12110.test_q12110_public import balances, commands, reports, rows
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_oma_minute_feedback import MINUTE, minute_request


POLICIES = ("SEQUENTIAL_FEEDBACK", "SEALED_BATCH_FEEDBACK")
TIMERS = (MINUTE - 1, MINUTE + 2, MINUTE + 19)
SUBMIT = TIMERS[1]
ROOT_CUTOFF = TIMERS[-1]
PUBLICATION = MINUTE + 20
CALLER_SCHEMA = "quantbt.oma.private-bar-publication-test.v1"


def request_for(volume, *, cross_symbol=False, cutoff=None, admitted=None):
    """Reuse the fixed close tape; symbol 1 shares resources and has no tape."""
    if admitted is None:
        raw = audited(minute_request(volume))
    else:
        raw = admitted.financial
        assert raw.order_bundle.liquidity_bundle.events[0].lots == volume
    orders = raw.order_bundle
    profile = replace(orders.profile, feedback_latency_ns=1)
    market = orders.liquidity_bundle
    horizon = raw.as_of if cutoff is None else cutoff
    events = tuple(event for event in market.events if event.available_at <= horizon)
    decisions = tuple(at for at in orders.decision_times if at <= horizon)
    if cross_symbol:
        orders = replace(orders, instruments=(*orders.instruments, replace(orders.instruments[0], symbol=1)))
        raw = replace(raw, accounts=(0, 1), opening_balances=(
            *raw.opening_balances, (1, 1, (5, 0, 0, 0, 0, 0, 0))))
    return FinancialExecutionRequestV1(financial=replace(raw, as_of=horizon, carry_bundle=CarryBundle(()),
        order_bundle=replace(orders, profile=profile, decision_times=decisions,
                             liquidity_bundle=replace(market, events=events))))


class Actor:
    def __init__(self, cross_symbol, *, restored=None):
        self.cross_symbol = cross_symbol
        self.trace = [] if restored is None else restored["trace"]
        self.submitted = False if restored is None else restored["submitted"]

    def on_order_event(self, context):
        at = int(context.received_at)
        observations = context.observations
        report_ids = observations.received_report_ids.reshape(-1, 6)
        report_codes = observations.received_report_codes.reshape(-1, 2)
        ids_and_kinds = [[int(row[1]), int(code[0])] for row, code in zip(report_ids, report_codes, strict=True)]
        known = [[context.known_balance_count(account, 1, bucket) for bucket in range(3)]
                 for account in ((0, 1) if self.cross_symbol else (0,))]
        self.trace.append({"at": at, "reports": ids_and_kinds, "known_base": known,
                           "known_book": observations.known_liquidity_values.tolist()})
        if at == SUBMIT and not self.submitted:
            sell = place(20, 0, side=-1, price=100, lots=5).command
            if self.cross_symbol:
                sell = replace(sell, symbol=1)
                independent = replace(sell, command_id=30, order_id=30, task_id=30, account=1)
                assert context.submit(independent) is None
            assert context.submit(sell) is None
            self.submitted = True

    def caller_state(self):
        return json.dumps({"trace": self.trace, "submitted": self.submitted}, sort_keys=True).encode("ascii")


def snapshot(result):
    def audit(table):
        return result.financial_audit_page(table, 0)["rows"]

    resolved = reports(result)
    report_rows = [[row["order_id"], row["report_kind"], row["economic_at"], row["available_at"],
                    row["received_at"], row["reason"]] for row in resolved]
    report_keys = [[report["order_id"], report["report_kind"], key["account"], key["symbol"]]
                   for report, key in zip(resolved, rows(result.native.order_execution, "report_keys",
                                                         "report_keys_valid"), strict=True)]
    command_rows = [[row["order_id"], row["requested_at"], row["demand_count"]] for row in commands(result)]
    spot_rows = [(row["account"], row["economic_at"], row["available_at"], row["base_count"])
                 for row in audit("account.operations") if row["kind"] == "SpotFill"]
    return {"reports": report_rows, "report_keys": report_keys, "commands": command_rows,
            "spot": [list(row) for row in spot_rows],
            "cash": {str(key): list(value) for key, value in balances(result).items()},
            "cash_postings": audit("account.cash_postings")}


def run_public(value, actor, policy):
    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", backend="rust", profile="audit",
                                            accounting_backend="native_currency_v1")
    result = endpoint.simulate(financial_request=value, strategy=actor, feedback_policy=policy)
    return snapshot(result)


def reply(facts, order_id):
    matched = [row for row in facts["reports"] if row[0] == order_id and row[1] in (1, 2)]
    assert len(matched) == 1, (order_id, facts["reports"])
    return matched[0]


def expect(actual, expected):
    assert actual == expected, {"actual": actual, "expected": expected}


def check_variant(facts, trace, *, volume, cross_symbol, policy):
    on_time = volume != 0
    wanted_code = 1 if on_time else 2
    reason = None if on_time else "INSUFFICIENT_NATIVE_CURRENCY"
    expect(reply(facts, 20), [20, wanted_code, SUBMIT, SUBMIT, PUBLICATION, reason])
    expect([row for row in facts["commands"] if row[0] == 20], [[20, SUBMIT, 5]])
    expect([row for row in facts["report_keys"] if row[:2] == [20, wanted_code]],
           [[20, wanted_code, 0, int(cross_symbol)]])
    assert set(TIMERS) <= {entry["at"] for entry in trace}
    prior = [entry for entry in trace if entry["at"] < PUBLICATION]
    assert all(entry["known_base"][0] == [0, 0, 0] and
               not any(order_id == 20 for order_id, _ in entry["reports"]) for entry in prior)
    published = [entry for entry in trace if entry["at"] == PUBLICATION]
    if on_time:
        assert published[-1]["known_base"][0] == [5, 5, 0]
        if policy == "SEQUENTIAL_FEEDBACK":
            assert [10, 3] in published[0]["reports"] and [20, 1] not in published[0]["reports"]
            assert published[0]["known_base"][0] == [10, 0, 0]
            assert [20, 1] in published[-1]["reports"]
        else:
            assert len(published) == 1 and [10, 3] in published[0]["reports"] and [20, 1] in published[0]["reports"]
    else:
        assert len(published) == 1 and [20, 2] in published[0]["reports"]
        assert published[0]["known_base"][0] == [0, 0, 0]
    if cross_symbol:
        expect(reply(facts, 30), [30, 1, SUBMIT, SUBMIT, SUBMIT + 1, None])
        expect([row for row in facts["commands"] if row[0] == 30], [[30, SUBMIT, 5]])
        expect([row for row in facts["report_keys"] if row[:2] == [30, 1]], [[30, 1, 1, 1]])
        assert any(entry["at"] == SUBMIT + 1 and [30, 1] in entry["reports"]
                   and entry["known_base"][1] == [0, 5, 0] for entry in prior)
        assert facts["spot"] == ([[0, MINUTE, MINUTE, 10]] if on_time
                                  else [[0, 2 * MINUTE, 2 * MINUTE, 5]])
        assert facts["cash"]["(1, 1)"][:3] == [0, 5, 0]
        assert facts["cash"]["(0, 1)"][:3] == ([5, 5, 0] if on_time else [5, 0, 0])
        expect(facts["cash"]["(0, 0)"][:3], [19000, 0, 0] if on_time else [19000, 500, 0])
    else:
        assert facts["spot"] == ([[0, MINUTE, MINUTE, 10], [0, 2 * MINUTE, 2 * MINUTE, -5]] if on_time
                                  else [[0, 2 * MINUTE, 2 * MINUTE, 5]])
        assert facts["cash"]["(0, 1)"][:3] == [5, 0, 0]
        # A five-lot partial buy leaves 5 x 100 quote in the working reserve.
        expect(facts["cash"]["(0, 0)"][:3], [19500, 0, 0] if on_time else [19000, 500, 0])


def check_prefix(left, right):
    assert [entry for entry in left if entry["at"] < PUBLICATION] == [
        entry for entry in right if entry["at"] < PUBLICATION]


def drain(owner, actor):
    for _ in range(32):
        view = owner.advance_orders()
        if view is None:
            return
        context = FinancialOrderContext(view, 8)
        actor.on_order_event(context)
        owner.submit_orders(context._finished_commands(None))
    raise AssertionError("unexpected number of actor frontiers")


def checkpoint_prefix(owner, actor, *, volume):
    drain(owner, actor)
    assert actor.submitted and max(entry["at"] for entry in actor.trace) == ROOT_CUTOFF
    assert all(not any(order == 20 for order, _ in entry["reports"]) for entry in actor.trace)
    captured = snapshot(owner.result())
    expect(captured["spot"], [[0, MINUTE, MINUTE, 10]] if volume else [])
    expect(reply(captured, 20)[4], PUBLICATION)
    return owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=actor.caller_state()), captured


def replay_suffix(owner, actor, full):
    owner.append(full, expected_generation=0)
    drain(owner, actor)
    return snapshot(owner.result(finalize=True))


@pytest.mark.parametrize("policy", POLICIES)
@pytest.mark.parametrize("cross_symbol", (False, True), ids=("same-symbol", "shared-base-cross-symbol"))
def test_pending_private_bar_gates_dependent_outcomes_only(policy, cross_symbol):
    variants = []
    for volume in (100, 0):
        actor = Actor(cross_symbol)
        facts = run_public(request_for(volume, cross_symbol=cross_symbol), actor, policy)
        check_variant(facts, actor.trace, volume=volume, cross_symbol=cross_symbol, policy=policy)
        variants.append(actor.trace)
    check_prefix(*variants)


@pytest.mark.parametrize("policy", POLICIES)
def test_a_refused_duplicate_place_does_not_wait_for_the_other_orders_bar(policy):
    class DuplicateActor(Actor):
        def on_order_event(self, context):
            submit_duplicate = int(context.received_at) == SUBMIT and not self.submitted
            super().on_order_event(context)
            if submit_duplicate:
                other = place(40, 0, side=-1, price=100, lots=5).command
                context.submit(replace(other, order_id=10, account=1, symbol=1))

    prefixes = []
    for volume in (100, 0):
        actor = DuplicateActor(True)
        facts = run_public(request_for(volume, cross_symbol=True), actor, policy)
        rejected = [row for row in facts["reports"] if row[:2] == [10, 2]]
        # The refusal is about the new request. It reveals nothing of the order that owns the ID.
        expect(rejected, [[10, 2, SUBMIT, SUBMIT, SUBMIT + 1, "ORDER_ID_ALREADY_USED"]])
        prefixes.append(actor.trace)
    check_prefix(*prefixes)


@pytest.mark.parametrize("policy", POLICIES)
def test_declared_cancel_receipt_waits_for_hidden_fill_details(policy):
    effect = SUBMIT + 2
    declared = OrderBusinessResponse(
        event_id=901, source_id=60901, source_sequence=0,
        economic_at=SUBMIT + 1, effective_at=effect, available_at=effect,
        received_at=SUBMIT + 3, command_id=20, order_id=10, revision_id=1,
        outcome="cancel_rejected",
    )
    cancel = place(20, SUBMIT, action="cancel", order_id=10)
    prefixes = []
    for volume in (100, 0):
        value = request_for(volume)
        financial = value.financial
        orders = financial.order_bundle
        initial, = orders.scheduled_commands
        entry = replace(initial, command=replace(initial.command, demand_count=15))
        configured = replace(
            orders, scheduled_commands=(entry, cancel),
            business_response_plan=OrderBusinessResponsePlan(
                responses=(declared,), capture_frontiers=False,
            ),
        )
        with_cancel = FinancialExecutionRequestV1(financial=replace(financial, order_bundle=configured))
        actor = Actor(False)
        actor.submitted = True
        facts = run_public(with_cancel, actor, policy)
        expect([row for row in facts["reports"] if row[:2] == [10, 2]], [
            [10, 2, effect, effect, PUBLICATION, "DECLARED_MODELED_CANCEL_REJECTED"],
        ])
        views = [row for row in actor.trace if row["at"] == PUBLICATION]
        assert [10, 2] in views[-1]["reports"]
        if policy == "SEQUENTIAL_FEEDBACK" and volume:
            assert [10, 3] in views[0]["reports"] and [10, 2] not in views[0]["reports"]
        else:
            assert len(views) == 1
        prefixes.append(actor.trace)
    check_prefix(*prefixes)


@pytest.mark.parametrize("policy", POLICIES)
@pytest.mark.parametrize("volume", (100, 0))
def test_private_bar_response_survives_warm_append_and_checkpoint(policy, volume):
    options = {"feedback_policy": policy}
    root = request_for(volume, cross_symbol=True, cutoff=ROOT_CUTOFF)
    full = request_for(volume, cross_symbol=True)
    actor = Actor(True)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        packet, _ = checkpoint_prefix(owner, actor, volume=volume)
        warm = replay_suffix(owner, actor, full)
    restored, caller = NativeFinancialStreamSessionV2.restore(root, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA, **options)
    cold_actor = Actor(True, restored=json.loads(caller))
    with restored:
        cold = replay_suffix(restored, cold_actor, full)
    assert warm == cold and actor.trace == cold_actor.trace
    check_variant(cold, cold_actor.trace, volume=volume, cross_symbol=True, policy=policy)
