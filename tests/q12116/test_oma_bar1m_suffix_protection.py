"""Public cash-spot suffix oracles for native actual-fill protection."""

from dataclasses import replace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import MODELED_BAR_PATH_PROTECTION_CAPABILITY
from quantbt.core.order_algorithms import ActualFillBracket, ExecutionAlgorithmBundle, FillProfitTarget
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, commands, fills, reports, task, template
from tests.contracts.test_oma_minute_resolution import bundle
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_oma_bar1m_close_stream import CALLER, actor_bytes, facts, resume_actor
from tests.q12116.test_oma_bar1m_modeled_suffix import (
    PRE_RECEIPT, RECEIPT, ZERO, TimedActor, suffix_market, suffix_request,
)
from tests.q12116.test_oma_bar1m_multi_close import C4, END
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, C3, endpoint


ENTRY = 100
ARRIVAL = C2 - 1


def protection_request(*, enabled=True, activation="first_fill", lots=1, stop_limit_distance=4, deadline=END+10):
    request = suffix_request(ARRIVAL)
    component = request.financial
    bracket = ActualFillBracket(
        activation=activation, anchor="activation_vwap", oco="fill", source="last",
        stop=LevelSpecV1("distance_ticks", 3), stop_rounding=RoundingMode.EXACT,
        stop_limit=LevelSpecV1("distance_ticks", stop_limit_distance),
        take_profits=(FillProfitTarget(
            trigger=LevelSpecV1("distance_ticks", 10), limit=LevelSpecV1("distance_ticks", 10),
            quantity=QuantitySpecV1("share", 1), rounding=RoundingMode.EXACT,
        ),),
    )
    spec = task(bracket, place=template(order_id=ENTRY, price_ticks=95, demand_count=lots),
                locus="native", starts_at=ARRIVAL-1, submit_at=ARRIVAL-1,
                maximum_actions=8, deadline_at=deadline)
    orders = replace(component.order_bundle,
                     algorithm_bundle=ExecutionAlgorithmBundle(tasks=(spec,)) if enabled else None)
    return FinancialExecutionRequestV1(financial=replace(component,
        opening_balances=((0, 0, (20_000, *ZERO[1:])), (0, 1, ZERO)), order_bundle=orders))


def protection_market(path, *, low, volume="2"):
    market = suffix_market(path, volume=volume)
    bars = [source.to_dict() for source in market.execution_minutes.rows]
    bars[0]["payload"]["low"] = low
    return replace(market, execution_minutes=bundle("suffix-protection", (bars,), assets=ASSETS))


def run_protection(path, feedback, *, low, volume="2", enabled=True, activation="first_fill", lots=1):
    orders = () if enabled else ((ARRIVAL, place(ENTRY, 0, price=95, lots=lots).command),)
    actor = TimedActor(*orders)
    request = protection_request(enabled=enabled, activation=activation, lots=lots)
    result = endpoint().simulate(financial_request=request,
        market_inputs=protection_market(path, low=low, volume=volume), strategy=actor, feedback_policy=feedback)
    return result, actor


def fill_prices(result):
    return [(row["side"], row["fill_price_ticks"], row["fill_delta_lots"]) for row in fills(result)]


def assert_fill_custody(result, path, cursors):
    actual_fills = fills(result)
    provenance = result.native.modeled_bar_path_fills_v1()
    assert provenance["evidence_class"] == "modeled_path"
    operations = {row["operation_id"]: row for row in result.financial_audit_page("account.operations", 0)["rows"]}
    for fill, touch, cursor in zip(actual_fills, provenance["rows"], cursors, strict=True):
        assert (fill["economic_at"], fill["available_at"], fill["received_at"]) == (C3, C3, RECEIPT)
        assert (touch["report_id"], touch["source_event_id"], touch["source_sequence"], touch["path"],
                touch["bar_open_at"], touch["bar_close_at"], touch["price_ticks"],
                touch["segment"], touch["distance_ticks"]) == (
            fill["report_id"], 1, 1, path, C2, C3, fill["fill_price_ticks"], *cursor)
        assert operations[touch["operation_id"]]["correlation_id"] == fill["order_id"]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_bracket_profit_requires_a_later_touch_after_actual_entry(feedback):
    completed, actor = run_protection("OHLC", feedback, low="94")
    reversed_path, reversed_actor = run_protection("OLHC", feedback, low="94")
    plain, _ = run_protection("OHLC", feedback, low="94", enabled=False)
    assert completed.metadata["bar1m_close_v1"]["native_protection"] == MODELED_BAR_PATH_PROTECTION_CAPABILITY
    assert "native_protection" not in plain.metadata["bar1m_close_v1"]

    # With the same OHLC facts, the high precedes entry on OHLC. On OLHC
    # the high follows entry and the child starts only after the TP tick.
    assert fill_prices(completed) == fill_prices(plain) == [(1, 95, 1)]
    assert fill_prices(reversed_path) == [(1, 95, 1), (-1, 106, 1)]
    assert_fill_custody(completed, "OHLC", ((1, 15),))
    assert_fill_custody(reversed_path, "OLHC", ((0, 5), (1, 12)))
    assert balances(completed) == balances(plain) == {(0, 0): (19_905, *ZERO[1:]), (0, 1): (1, *ZERO[1:])}
    assert balances(reversed_path) == {(0, 0): (20_011, *ZERO[1:]), (0, 1): ZERO}
    assert [row for row in actor.trace if row[0] < RECEIPT] == [
        row for row in reversed_actor.trace if row[0] < RECEIPT]
    assert any(row[0] == PRE_RECEIPT for row in actor.trace)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path,cursors", (("OHLC", ((1, 15), (1, 19))), ("OLHC", ((0, 5), (0, 9)))))
def test_bracket_stop_child_starts_after_its_trigger_and_uses_shared_cap(feedback, path, cursors):
    result, _ = run_protection(path, feedback, low="90")
    exhausted, _ = run_protection(path, feedback, low="90", volume="1")
    empty, _ = run_protection(path, feedback, low="90", volume="0")

    assert fill_prices(result) == [(1, 95, 1), (-1, 91, 1)]
    assert_fill_custody(result, path, cursors)
    parent, child = fills(result)
    child_trace = result.native.modeled_bar_path_fills_v1()["rows"][1]["protection"]
    assert child_trace["authorization_report_id"] == parent["report_id"]
    assert child_trace["revision_id"] == child["revision_id"]
    assert child_trace["trigger_price_ticks"] == 92
    assert (child_trace["trigger_segment"], child_trace["trigger_distance_ticks"]) == (
        cursors[1][0], cursors[1][1]-1)
    assert child_trace["trigger_event_id"] < child_trace["command_event_id"]
    assert parent["order_id"] == ENTRY and child["order_id"] != ENTRY
    accepted, = [row for row in reports(result) if row["order_id"] == ENTRY and row["report_kind"] == 1]
    assert accepted["economic_at"] < C2
    assert any(row["order_id"] == child["order_id"] and row["reduce_only"] for row in commands(result))
    assert balances(result) == {(0, 0): (19_996, *ZERO[1:]), (0, 1): ZERO}
    assert fill_prices(exhausted) == [(1, 95, 1)]
    assert_fill_custody(exhausted, path, cursors[:1])
    assert fill_prices(empty) == [] and empty.native.modeled_bar_path_fills_v1()["rows"] == []
    assert {row["order_id"] for row in commands(empty)} == {ENTRY}


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_full_fill_activation_ignores_protective_levels_after_partial_entry(feedback):
    result, _ = run_protection("OLHC", feedback, low="90", volume="1", activation="full_fill", lots=2)

    assert fill_prices(result) == [(1, 95, 1)]
    assert_fill_custody(result, "OLHC", ((0, 5),))
    assert {row["order_id"] for row in commands(result)} == {ENTRY}
    campaign, = result.summary()["algorithms"]["tasks"]
    bracket = campaign["contingent_bracket"]
    assert campaign["counts"]["actual_entry_fill_lots"] == 1
    assert bracket["requested_lots"] == 2 and bracket["activated_at"] is None and bracket["resolved"] is None
    assert sum(balances(result)[(0, 0)][:3]) == 19_905
    assert balances(result)[(0, 1)] == (1, *ZERO[1:])


def test_modeled_protection_levels_pin_plan_and_deadline_must_follow_close():
    market = protection_market("OHLC", low="90")
    kwargs = {"feedback_policy": "SEQUENTIAL_FEEDBACK"}
    prior = prepare_bar1m_close(protection_request(), market, **kwargs)
    revised = prepare_bar1m_close(protection_request(stop_limit_distance=5), market, **kwargs)
    assert prior.plan.plan_fingerprint != revised.plan.plan_fingerprint
    with pytest.raises(ValueError, match="expire after the execution end"):
        prepare_bar1m_close(protection_request(deadline=C4), market, **kwargs)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_protection_held_checkpoint_preserves_child_and_unpublished_client_state(feedback):
    request = protection_request()
    market = protection_market("OHLC", low="90")
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    whole, whole_actor = run_protection("OHLC", feedback, low="90")

    actor = TimedActor()
    checkpoints = []
    with Bar1MCloseStreamV1(prepared, horizon=C3-1) as warm:
        for generation, cutoff in enumerate((C3-1, PRE_RECEIPT)):
            if generation:
                warm.append(cutoff, expected_generation=generation-1)
            warm.drain(actor)
            partial = warm.result()
            expected = [(1, 95, 1), (-1, 91, 1)] if generation else []
            assert fill_prices(partial) == expected
            assert actor.trace == [row for row in whole_actor.trace if row[0] <= cutoff]
            if generation:
                assert_fill_custody(partial, "OHLC", ((1, 15), (1, 19)))
                assert actor.trace[-1][0] == PRE_RECEIPT
                assert all(at < RECEIPT for at, _, _ in actor.trace)
            caller = actor_bytes(actor)
            checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=caller)
            assert (checkpoint.progress.generation, checkpoint.progress.horizon) == (generation, cutoff)
            checkpoints.append((checkpoint, caller, warm.state()))

        warm.append(END, expected_generation=1)
        warm.drain(actor)
        result = warm.result(finalize=True)
        assert facts(result) == facts(whole)
        assert result.summary()["algorithms"] == whole.summary()["algorithms"]
        assert result.native.modeled_bar_path_fills_v1() == whole.native.modeled_bar_path_fills_v1()
    assert actor.trace == whole_actor.trace

    for generation, (checkpoint, caller, state) in enumerate(checkpoints):
        packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
        cold, restored = Bar1MCloseStreamV1.restore(
            prepared, packet, expected_sha256=checkpoint.fingerprint, caller_schema=CALLER,
        )
        with cold:
            assert restored == caller and cold.state() == state
            assert cold.continuation_work()["inherited_nonzero_fills"] == generation*2
            assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == 0
            saved = resume_actor(restored)
            actor = TimedActor()
            actor.trace, actor.submitted = saved.trace, saved.submitted
            cold.append(END, expected_generation=generation)
            cold.drain(actor)
            result = cold.result(finalize=True)
            assert facts(result) == facts(whole)
            assert result.summary()["algorithms"] == whole.summary()["algorithms"]
            assert result.native.modeled_bar_path_fills_v1() == whole.native.modeled_bar_path_fills_v1()
            assert cold.continuation_work()["physical_suffix"].original_nonzero_fills == (1-generation)*2
            assert actor.trace == whole_actor.trace


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_established_sale_precedes_new_protection_child_at_same_touch(feedback):
    request = protection_request()
    component = request.financial
    request = replace(request, financial=replace(
        component, opening_balances=((0, 0, (20_000, *ZERO[1:])), (0, 1, (1, *ZERO[1:]))),
    ))
    ordinary = 30
    actor = TimedActor((ARRIVAL, place(ordinary, 0, side=-1, price=106, lots=1).command))
    result = endpoint().simulate(financial_request=request,
        market_inputs=protection_market("OLHC", low="94"), strategy=actor, feedback_policy=feedback)

    # TP triggers at 105 and is eligible at 106. The ordinary sell has been
    # waiting before this minute and consumes the only remaining lot.
    parent, winner = fills(result)
    assert (parent["order_id"], winner["order_id"]) == (ENTRY, ordinary)
    assert fill_prices(result) == [(1, 95, 1), (-1, 106, 1)]
    assert_fill_custody(result, "OLHC", ((0, 5), (1, 12)))
    child, = [row for row in commands(result) if row["reduce_only"]]
    assert child["order_id"] not in (ENTRY, ordinary)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_stop_limit_remains_unfilled_when_its_trigger_is_the_last_eligible_price(feedback):
    market = protection_market("OHLC", low="90")
    bars = [source.to_dict() for source in market.execution_minutes.rows]
    bars[0]["payload"]["close"] = "91"
    market = replace(market, execution_minutes=bundle("suffix-protection", (bars,), assets=ASSETS))

    request = protection_request(stop_limit_distance=3)
    result = endpoint().simulate(financial_request=request, market_inputs=market,
        strategy=TimedActor(), feedback_policy=feedback)

    # Trigger and sell limit are both 92. The suffix next visits 91, then
    # falls to 90 and closes at 91. It cannot reuse the trigger itself.
    assert fill_prices(result) == [(1, 95, 1)]
    assert_fill_custody(result, "OHLC", ((1, 15),))
    child, = [row for row in commands(result) if row["reduce_only"]]
    acceptance, = [row for row in reports(result)
                   if row["order_id"] == child["order_id"] and row["report_kind"] == 1]
    assert (acceptance["economic_at"], acceptance["received_at"]) == (C3, RECEIPT)
    assert sum(balances(result)[(0, 1)][:3]) == 1


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_unfilled_native_entry_remainder_cancels_at_its_registered_deadline(feedback):
    deadline = C4+1
    actor = TimedActor()
    result = endpoint().simulate(
        financial_request=protection_request(activation="full_fill", lots=2, deadline=deadline),
        market_inputs=protection_market("OHLC", low="94", volume="1"),
        strategy=actor, feedback_policy=feedback,
    )
    assert fill_prices(result) == [(1, 95, 1)]
    cancellation, = [row for row in reports(result) if row["economic_at"] == deadline]
    assert cancellation["order_id"] == ENTRY
    assert cancellation["working_count"] == 0
    # Effective at C4+1 with ordinary one-nanosecond feedback, still
    # held by the final source's C4+20 publication.
    assert cancellation["received_at"] == C4+20
    assert balances(result) == {(0, 0): (19_905, *ZERO[1:]), (0, 1): (1, *ZERO[1:])}


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_private_child_expiry_cannot_change_prepublication_budget_result(feedback):
    from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

    base = protection_request(deadline=C4+1).financial
    outcomes = []
    for high in ("105", "104"):
        market = protection_market("OHLC", low="94")
        bars = [source.to_dict() for source in market.execution_minutes.rows]
        bars[1]["payload"].update(high=high, volume="1")
        market = replace(market, execution_minutes=bundle("suffix-protection-expiry", (bars,), assets=ASSETS))
        branch = []
        # The lower bound includes every physically registered event. This
        # sweep crosses the synchronous budget, which also covers pending facts.
        for limit in range(77, 86):
            request = FinancialExecutionRequestV1(financial=replace(
                base, order_bundle=replace(base.order_bundle, maximum_events=limit)))
            prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
            with NativeFinancialStreamSessionV2(prepared.request, feedback_policy=feedback) as owner:
                while (view := owner.advance_orders()) is not None:
                    if view.received_at != C4+19:
                        owner.submit_orders(())
                        continue
                    assert (view.known_balance_count(0, 0, 0), view.known_balance_count(0, 1, 0),
                            view.known_balance_count(0, 1, 1)) == (19_905, 1, 0)
                    try:
                        owner.submit_orders((place(30, 0, price=95, lots=1).command,))
                    except ValueError as error:
                        assert "MODELED_BAR_PATH_SUFFIX_PUBLIC_SUBMISSION_CAPACITY" in str(error)
                        assert getattr(error, "quantbt_financial_partial", None) is None
                        branch.append(False)
                    else:
                        branch.append(True)
                    break
                else:
                    pytest.fail("prepublication timer was suppressed by a private expiry")
        assert set(branch) == {True, False}
        outcomes.append(branch)
    assert outcomes[0] == outcomes[1]


def test_native_protection_refuses_raw_component_even_with_explicit_feedback():
    from _quantbt_native import _quantbt_native as native

    prepared = prepare_bar1m_close(protection_request(), protection_market("OHLC", low="90"),
                                  feedback_policy="SEQUENTIAL_FEEDBACK")
    with pytest.raises(ValueError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        native.NativeFeedbackSessionCore.from_financial_request(
            prepared.request.financial, feedback_policy="SEQUENTIAL_FEEDBACK")
    owner = native.NativeFeedbackSessionCore.from_financial_request(suffix_request().financial)
    owner.close()
