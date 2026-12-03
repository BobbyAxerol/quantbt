"""Public BAR1M ordinary revisions and protection on one native ledger."""

from dataclasses import replace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from quantbt.planning.bar1m import prepare_bar1m_close

from .test_oma_bar1m_close_stream import CALLER, facts
from .test_oma_bar1m_lifecycle import (
    AMENDED, CANCELED, LATENCY, ORDER, REJECTED, UPDATE, LifecycleActor, amend, balances,
    execute, fills, lifecycle_request, report_clock, reports,
)
from .test_oma_bar1m_modeled_suffix import EARLY, PRE_RECEIPT, RECEIPT, SECOND, ZERO
from .test_oma_bar1m_multi_close import END
from .test_oma_bar1m_public_close import C2, C3, endpoint
from .test_oma_bar1m_suffix_protection import ENTRY, cor12_market, cor12_request
from tests.liquidity_q12109.test_public_depth import place


def combined_case(update, effective, *, entry_price, side=-1, lots=2, cash=20_000, base=2):
    entry = place(ORDER, 0, side=side, price=entry_price, lots=lots).command
    scheduled = ((C2-2, entry), (effective-LATENCY[update.action], update))
    financial = lifecycle_request(scheduled, base=base).financial
    orders = replace(financial.order_bundle, algorithm_bundle=cor12_request().financial.order_bundle.algorithm_bundle)
    request = FinancialExecutionRequestV1(financial=replace(financial, order_bundle=orders,
        opening_balances=((0, 0, (cash, *ZERO[1:])), (0, 1, (base, *ZERO[1:])))))
    volume = "22" if side == -1 else "21"
    market = replace(cor12_market(volume=volume), modeled_lifecycle_policy="native_limit_lifecycle_v1")
    return scheduled, request, market


def amendment_report(outcome, actor):
    report, = [row for row in reports(outcome)
               if row["command_id"] == UPDATE and row["report_kind"] in (AMENDED, CANCELED, REJECTED)]
    assert report_clock(report) == (C3, C3, RECEIPT)
    assert actor.first_receipt[report["report_id"]] == RECEIPT
    return report


def fill_economics(outcome):
    return [(row["side"], row["fill_price_ticks"], row["fill_delta_lots"], row["revision_id"])
            for row in fills(outcome)]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("action,effective,entry_price,revision", (
    ("amend", EARLY, 115, 2),
    ("cancel", EARLY, 108, None),
    ("cancel", C2+19*SECOND, 108, 1),
), ids=("amend-before-touch", "cancel-before-touch", "cancel-after-touch"))
def test_ordinary_mutations_share_the_path_and_ledger_with_native_protection(
    feedback, action, effective, entry_price, revision,
):
    update = (amend(total=2, price=108) if action == "amend" else
              OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=ORDER))
    scheduled, request, market = combined_case(update, effective, entry_price=entry_price)
    outcome, actor = execute(request, market, scheduled, feedback)
    report = amendment_report(outcome, actor)
    assert report["report_kind"] == (AMENDED if action == "amend" else CANCELED)
    external = [] if revision is None else [(-1, 108, 2, revision)]
    assert fill_economics(outcome) == [(1, 95, 10, 1), (-1, 106, 4, 1), *external, (-1, 91, 6, 1)]
    assert balances(outcome)[0, 0] == (20_020 + (216 if external else 0), *ZERO[1:])
    assert balances(outcome)[0, 1] == (0 if external else 2, *ZERO[1:])
    detail = outcome.native.modeled_bar_path_fills_v1()["rows"]
    assert [row["price_ticks"] for row in detail] == [row[1] for row in fill_economics(outcome)]
    assert [row["price_ticks"] for row in detail if row.get("protection") is not None] == [106, 91]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("after_profit", (False, True))
def test_amend_reserve_uses_committed_cash_at_its_path_cursor(feedback, after_profit):
    # The resting buy and the bracket parent use all opening quote. TP
    # proceeds exist at the exchange only after the first protective fill.
    effective = C2+18*SECOND if after_profit else EARLY
    scheduled, request, market = combined_case(amend(price=94), effective,
        entry_price=90, side=1, lots=1, cash=1_040, base=0)
    outcome, actor = execute(request, market, scheduled, feedback)
    report = amendment_report(outcome, actor)
    assert (report["report_kind"], report["reason"], report["revision_id"]) == (
        (AMENDED, None, 2) if after_profit else (REJECTED, "INSUFFICIENT_NATIVE_CURRENCY", 1))
    external, = [row for row in fills(outcome) if row["order_id"] == ORDER]
    assert (external["fill_price_ticks"], external["revision_id"]) == ((94, 2) if after_profit else (90, 1))
    assert balances(outcome)[0, 0] == (966 if after_profit else 970, *ZERO[1:])
    assert balances(outcome)[0, 1] == (1, *ZERO[1:])
    assert {row[2] for row in actor.trace if row[0] == PRE_RECEIPT} == {0}


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff, inherited", ((C3-1, 0), (PRE_RECEIPT, 4)))
def test_combined_checkpoint_keeps_pending_revision_and_protection(feedback, cutoff, inherited):
    scheduled, request, market = combined_case(amend(total=2), EARLY, entry_price=115)
    expected, expected_actor = execute(request, market, scheduled, feedback)
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    actor = LifecycleActor(scheduled)
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as stream:
        stream.drain(actor)
        caller = actor.caller_bytes()
        checkpoint = stream.checkpoint(caller_schema=CALLER, caller_state=caller)
        stream.append(END, expected_generation=0)
        stream.drain(actor)
        assert facts(stream.result(finalize=True)) == facts(expected)
    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    restored, state = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=checkpoint.fingerprint, caller_schema=CALLER,
    )
    with restored:
        assert state == caller
        actor = LifecycleActor.restore(scheduled, state)
        restored.append(END, expected_generation=0)
        restored.drain(actor)
        outcome = restored.result(finalize=True)
        work = restored.continuation_work()
        assert work["inherited_nonzero_fills"] == inherited
        assert work["physical_suffix"].original_nonzero_fills == 4-inherited
        assert facts(outcome) == facts(expected)
        assert outcome.native.modeled_bar_path_fills_v1() == expected.native.modeled_bar_path_fills_v1()
        assert actor.caller_bytes() == expected_actor.caller_bytes()


def test_combined_bar_path_refuses_unqualified_margin_before_callback():
    from .test_oma_joint_funding_risk import joint_request

    actor = LifecycleActor(())
    market = replace(cor12_market(), modeled_lifecycle_policy="native_limit_lifecycle_v1")
    with pytest.raises(ValueError, match="UNSUPPORTED_BAR1M_SCOPE"):
        endpoint().simulate(financial_request=joint_request(12, funded=True, depth=4),
                            market_inputs=market, strategy=actor, feedback_policy="SEQUENTIAL_FEEDBACK")
    assert not actor.trace


@pytest.mark.parametrize("target", (ENTRY, ENTRY+8), ids=("parent", "reserved-child"))
@pytest.mark.parametrize("action,error", (
    ("cancel", "external command overlaps algorithm namespace"),
    ("amend", "external algorithm child amendment unsupported"),
))
def test_combined_lifecycle_cannot_mutate_protection_owned_ids(target, action, error):
    update = (replace(amend(total=2), order_id=target) if action == "amend" else
              OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=target))
    scheduled, request, market = combined_case(update, EARLY, entry_price=115)
    with pytest.raises((ValueError, RuntimeError), match=error):
        execute(request, market, scheduled, "SEQUENTIAL_FEEDBACK")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("after_trigger", (False, True), ids=("revised-order-first", "protective-child-first"))
def test_same_price_revision_and_protected_child_follow_native_priority(feedback, after_trigger):
    # On 95 -> 110, the target triggers at 105 before either order touches
    # 106. Repricing on either side of that trigger changes queue priority.
    effective = C2 + 14*SECOND if after_trigger else EARLY
    scheduled, request, market = combined_case(amend(total=2, price=106), effective, entry_price=115)
    outcome, actor = execute(request, market, scheduled, feedback)
    assert amendment_report(outcome, actor)["report_kind"] == AMENDED
    at_price = [row for row in fills(outcome) if row["fill_price_ticks"] == 106]
    assert [row["order_id"] == ORDER for row in at_price] == ([False, True] if after_trigger else [True, False])
    assert [row["fill_delta_lots"] for row in at_price] == ([4, 2] if after_trigger else [2, 4])
