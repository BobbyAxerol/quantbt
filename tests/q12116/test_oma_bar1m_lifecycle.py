"""Public BAR1M GTC amend/cancel clocks, revision history and native cash."""

from dataclasses import replace
import json

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, commands, fills, orders, reports
from tests.contracts.test_oma_minute_resolution import bundle
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_oma_bar1m_close_stream import CALLER, actor_bytes, facts, resume_actor
from tests.q12116.test_oma_bar1m_modeled_suffix import (
    EARLY, LATE, PRE_RECEIPT, RECEIPT, SECOND, ZERO, TimedActor, suffix_market, suffix_request,
)
from tests.q12116.test_oma_bar1m_multi_close import C4, END
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, C3, endpoint


ORDER = 30
UPDATE = 40
TOUCH = C2 + 16*SECOND
LATENCY = {"place": 1, "cancel": 2, "amend": 3}
CANCELED, AMENDED, REJECTED = 7, 9, 2


def amend(*, total=1, price=108):
    return OrderExecutionCommand(command_id=UPDATE, order_id=ORDER, action="amend", revision_id=2,
                                 price_ticks=price, demand_unit="lots", demand_count=total)


def schedule(update, effective_at, *, limit=108, lots=1):
    entry = place(ORDER, 0, side=-1, price=limit, lots=lots).command
    return ((C2-2, entry), (effective_at-LATENCY[update.action], update))


def lifecycle_request(scheduled, *, base=1):
    seed = suffix_request(*(at+1 for at, _ in scheduled))
    component = seed.financial
    order_bundle = component.order_bundle
    profile = replace(order_bundle.profile, submit_latency_ns=LATENCY["place"],
                      cancel_latency_ns=LATENCY["cancel"], amend_latency_ns=LATENCY["amend"])
    return FinancialExecutionRequestV1(financial=replace(component,
        opening_balances=((0, 0, (20_000, *ZERO[1:])), (0, 1, (base, *ZERO[1:]))),
        order_bundle=replace(order_bundle, profile=profile)))


def lifecycle_market(path="OHLC", *, volume="1", next_open=None):
    market = replace(suffix_market(path, volume=volume), modeled_lifecycle_policy="native_limit_lifecycle_v1")
    if next_open is None:
        return market
    rows = [row.to_dict() for row in market.execution_minutes.rows]
    rows[1]["payload"].update(open=next_open, high=next_open, low=next_open, close=next_open, volume="1")
    return replace(market, execution_minutes=bundle("modeled-lifecycle", (rows,), assets=ASSETS))


class LifecycleActor(TimedActor):
    def __init__(self, scheduled):
        super().__init__(*((at+1, command) for at, command in scheduled))
        self.first_receipt = {}

    def on_order_event(self, context):
        for report in context.observations.received_report_ids.reshape(-1, 6):
            self.first_receipt.setdefault(int(report[0]), context.received_at)
        super().on_order_event(context)

    def caller_bytes(self):
        return json.dumps([actor_bytes(self).decode("utf-8"), sorted(self.first_receipt.items())]).encode("utf-8")

    @classmethod
    def restore(cls, scheduled, caller):
        history, first_receipt = json.loads(caller)
        saved = resume_actor(history.encode("utf-8"))
        actor = cls(scheduled)
        actor.trace, actor.submitted = saved.trace, saved.submitted
        actor.first_receipt = dict(first_receipt)
        return actor


def execute(request, market, scheduled, feedback):
    actor = LifecycleActor(scheduled)
    result = endpoint().simulate(financial_request=request, market_inputs=market, strategy=actor,
                                 feedback_policy=feedback)
    return result, actor


def report_clock(row):
    return row["economic_at"], row["available_at"], row["received_at"]


def fill_rows(result):
    return [(row["revision_id"], row["fill_price_ticks"], row["fill_delta_lots"], *report_clock(row))
            for row in fills(result)]


def observed_update(result, actor, scheduled, kind, *, revision, filled, working, reason=None, close=C3):
    report, = [row for row in reports(result)
               if row["command_id"] == UPDATE and row["report_kind"] in (CANCELED, AMENDED, REJECTED)]
    assert (report["order_id"], report["report_kind"], report["revision_id"]) == (ORDER, kind, revision)
    assert (report["filled_count"], report["working_count"], report["reason"]) == (filled, working, reason)
    assert report_clock(report) == (close, close, close+20)
    assert actor.first_receipt[report["report_id"]] == close+20
    update, = [row for row in commands(result) if row["command_id"] == UPDATE]
    assert update["requested_at"] == scheduled[1][0]
    quote_at_cutoff = next(quote for at, _, quote in actor.trace if at == PRE_RECEIPT)
    assert quote_at_cutoff == 20_000
    return report


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("effective_at,filled", ((EARLY, 0), (TOUCH, 1), (LATE, 1)),
                         ids=("before-touch", "exact-touch", "after-touch"))
def test_cancel_effective_cursor_keeps_already_due_fills(feedback, effective_at, filled):
    cancel = OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=ORDER)
    scheduled = schedule(cancel, effective_at)
    result, actor = execute(lifecycle_request(scheduled), lifecycle_market(), scheduled, feedback)

    response = observed_update(result, actor, scheduled, CANCELED, revision=1, filled=filled, working=0)
    assert fill_rows(result) == ([(1, 108, 1, C3, C3, RECEIPT)] if filled else [])
    assert (response["terminal_unfilled_count"], balances(result)[(0, 1)]) == (
        1-filled, (1-filled, *ZERO[1:]))
    assert balances(result)[(0, 0)] == (20_000+108*filled, *ZERO[1:])
    if filled:
        (fill,) = fills(result)
        assert fill["report_id"] < response["report_id"]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path,effective_at,filled", (
    ("OHLC", EARLY, 1), ("OHLC", LATE, 0), ("OLHC", LATE, 1),
), ids=("ohlc-before-high", "ohlc-after-high", "olhc-before-high"))
def test_amended_limit_uses_only_the_new_revision_suffix(feedback, path, effective_at, filled):
    scheduled = schedule(amend(), effective_at, limit=115)
    result, actor = execute(lifecycle_request(scheduled), lifecycle_market(path), scheduled, feedback)

    revised = observed_update(result, actor, scheduled, AMENDED, revision=2, filled=0, working=1)
    assert fill_rows(result) == ([(2, 108, 1, C3, C3, RECEIPT)] if filled else [])
    assert balances(result)[(0, 1)] == (0, 1-filled, *ZERO[2:])
    assert balances(result)[(0, 0)] == (20_000+108*filled, *ZERO[1:])
    if filled:
        (fill,) = fills(result)
        assert revised["report_id"] < fill["report_id"]


def partial_case(*, accepted=True):
    scheduled = schedule(amend(total=3 if accepted else 1, price=109), LATE, lots=3)
    request = lifecycle_request(scheduled, base=3)
    market = lifecycle_market(volume="2", next_open="109" if accepted else None)
    return scheduled, request, market


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("accepted", (True, False), ids=("accepted-revision-two", "below-filled"))
def test_partial_fill_keeps_its_original_revision_after_amend(feedback, accepted):
    scheduled, request, market = partial_case(accepted=accepted)
    result, actor = execute(request, market, scheduled, feedback)
    observed_update(result, actor, scheduled, AMENDED if accepted else REJECTED,
                    revision=2 if accepted else 1, filled=2, working=1,
                    reason=None if accepted else "AMEND_TOTAL_BELOW_FILLED")

    expected = [(1, 108, 2, C3, C3, RECEIPT)]
    if accepted:
        expected.append((2, 109, 1, C4, C4, C4+20))
    assert fill_rows(result) == expected
    latest, = orders(result)
    assert (latest["revision_id"], latest["price_ticks"]) == ((2, 109) if accepted else (1, 108))
    assert balances(result)[(0, 0)] == ((20_325 if accepted else 20_216), *ZERO[1:])
    assert balances(result)[(0, 1)] == (0, 0 if accepted else 1, *ZERO[2:])

    path_audit = result.native.modeled_bar_path_fills_v1()["rows"]
    operations = {row["operation_id"]: row for row in result.financial_audit_page("account.operations", 0)["rows"]}
    for index, (report, touch) in enumerate(zip(fills(result), path_audit, strict=True)):
        assert (touch["report_id"], touch["source_sequence"], touch["segment"], touch["distance_ticks"]) == (
            report["report_id"], index+1, 0, 0 if index else 8)
        operation = operations[touch["operation_id"]]
        assert (operation["kind"], operation["correlation_id"], operation["economic_at"]) == (
            "SpotFill", ORDER, report["economic_at"])


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff,committed", ((C3-1, 0), (PRE_RECEIPT, 1)),
                         ids=("queued-amend", "amended-with-held-reports"))
def test_amend_checkpoint_preserves_live_revision_and_late_receipt(feedback, cutoff, committed):
    scheduled, request, market = partial_case()
    whole, whole_actor = execute(request, market, scheduled, feedback)
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    actor = LifecycleActor(scheduled)
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        warm.drain(actor)
        assert len(fills(warm.result())) == committed
        assert actor.first_receipt == {
            report: at for report, at in whole_actor.first_receipt.items() if at <= cutoff
        }
        caller = actor.caller_bytes()
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=caller)
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(whole)
        assert actor.caller_bytes() == whole_actor.caller_bytes()

    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, restored = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=checkpoint.fingerprint, caller_schema=CALLER,
    )
    with cold:
        assert restored == caller
        restored_actor = LifecycleActor.restore(scheduled, restored)
        assert (cold.state()["generation"], cold.state()["horizon"]) == (0, cutoff)
        assert cold.continuation_work()["inherited_nonzero_fills"] == committed
        assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == 0
        cold.append(END, expected_generation=0)
        cold.drain(restored_actor)
        result = cold.result(finalize=True)
        assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == 2-committed
    assert restored_actor.caller_bytes() == whole_actor.caller_bytes()
    assert facts(result) == facts(whole)
    assert result.native.modeled_bar_path_fills_v1() == whole.native.modeled_bar_path_fills_v1()


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("total,winner", ((2, ORDER), (4, 31)), ids=("reduce-keeps-rank", "increase-loses-rank"))
def test_amend_priority_preserves_native_lattice_rank(feedback, total, winner):
    older = place(ORDER, 0, side=-1, price=108, lots=3).command
    newer = place(31, 0, side=-1, price=108, lots=1).command
    scheduled = ((C2-4, older), (C2-2, newer),
                 (EARLY-LATENCY["amend"], amend(total=total, price=108)))
    result, _ = execute(lifecycle_request(scheduled, base=5), lifecycle_market(), scheduled, feedback)
    (fill,) = fills(result)
    assert (fill["order_id"], fill["revision_id"], fill["fill_price_ticks"], fill["fill_delta_lots"]) == (
        winner, 2 if winner == ORDER else 1, 108, 1)
    (touch,) = result.native.modeled_bar_path_fills_v1()["rows"]
    assert (touch["segment"], touch["distance_ticks"]) == (0, 8)
    assert balances(result)[(0, 0)] == (20_108, *ZERO[1:])


def test_lifecycle_opt_in_requires_typed_suffix_and_changes_plan_identity():
    market = lifecycle_market()
    request = lifecycle_request(())
    with pytest.raises(ValueError, match="BAR1M_MODELED_LIFECYCLE_POLICY"):
        replace(market, modeled_arrival_policy=None)
    with pytest.raises(ValueError, match="BAR1M_MODELED_LIFECYCLE_POLICY"):
        replace(market, modeled_lifecycle_policy="implicit")
    kwargs = {"feedback_policy": "SEQUENTIAL_FEEDBACK"}
    lifecycle = prepare_bar1m_close(request, market, **kwargs)
    original = prepare_bar1m_close(request, replace(market, modeled_lifecycle_policy=None), **kwargs)
    assert "modeled_bar_path_lifecycle_v1" in lifecycle.request.handshake.required_capabilities
    assert "modeled_bar_path_lifecycle_v1" not in original.request.handshake.required_capabilities
    assert lifecycle.plan.plan_fingerprint != original.plan.plan_fingerprint


def test_lifecycle_native_requires_typed_capability_and_explicit_feedback():
    from _quantbt_native import _quantbt_native as native

    prepared = prepare_bar1m_close(lifecycle_request(()), lifecycle_market(),
                                  feedback_policy="SEQUENTIAL_FEEDBACK")
    with pytest.raises(ValueError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        native.NativeFeedbackSessionCore.from_financial_request(
            prepared.request.financial, feedback_policy="SEQUENTIAL_FEEDBACK")
    with pytest.raises(ValueError, match="explicit .*feedback"):
        native.NativeFeedbackSessionCore.from_financial_request(prepared.request)
    capabilities = tuple(capability for capability in prepared.request.handshake.required_capabilities
                         if capability != "modeled_bar_path_lifecycle_v1")
    with pytest.raises(ValueError, match="MISSING_REQUIRED_CAPABILITY"):
        FinancialExecutionRequestV1(financial=prepared.request.financial,
            handshake=replace(prepared.request.handshake, required_capabilities=capabilities))


def test_lifecycle_and_protection_combination_requires_a_separate_capability():
    from tests.q12116.test_oma_bar1m_suffix_protection import protection_request

    prepared = prepare_bar1m_close(protection_request(), lifecycle_market(), feedback_policy="SEQUENTIAL_FEEDBACK")
    handshake = prepared.request.handshake
    combined = "modeled_bar_path_lifecycle_protection_v1"
    assert combined in handshake.required_capabilities
    assert dict(prepared.provenance)["native_lifecycle_protection"] == combined
    capabilities = tuple(item for item in handshake.required_capabilities if item != combined)
    with pytest.raises(ValueError, match="MISSING_REQUIRED_CAPABILITY.*modeled_bar_path_lifecycle_protection_v1"):
        FinancialExecutionRequestV1(financial=prepared.request.financial,
            handshake=replace(handshake, required_capabilities=capabilities))


def test_legacy_suffix_checkpoint_does_not_restore_under_lifecycle_plan():
    request = lifecycle_request(())
    market = lifecycle_market()
    policy = {"feedback_policy": "SEQUENTIAL_FEEDBACK"}
    lifecycle = prepare_bar1m_close(request, market, **policy)
    legacy = prepare_bar1m_close(request, replace(market, modeled_lifecycle_policy=None), **policy)
    caller = b"legacy-suffix-caller"
    with Bar1MCloseStreamV1(legacy, horizon=PRE_RECEIPT) as stream:
        stream.drain(LifecycleActor(()))
        checkpoint = stream.checkpoint(caller_schema=CALLER, caller_state=caller)
    opts = {"expected_sha256": checkpoint.fingerprint, "caller_schema": CALLER}
    with pytest.raises(ValueError, match="checkpoint seal, plan or caller codec mismatch"):
        Bar1MCloseStreamV1.restore(lifecycle, checkpoint, **opts)
    restored, state = Bar1MCloseStreamV1.restore(legacy, checkpoint, **opts)
    with restored:
        assert state == caller and restored.state()["horizon"] == PRE_RECEIPT
