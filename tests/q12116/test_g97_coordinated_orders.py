"""Two sibling limits with G97 prices and explicit modeled matching clocks."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.adapters.client_coordinated_oco import ClientCoordinatedOcoV1
from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialCurrency
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import LiquidityExecutionBundle, LiquidityExecutionProfile
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand, OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, commands, reports
from tests.liquidity_q12109.test_public_depth import book_event

from .test_modeled_immediate_match_frontier import _command, _fills
from .test_oma_ordinary_margin import gross
from .test_physical_action_partial_cancel import _order_state


NEAR, FAR, CANCEL, COVER = 10, 20, 30, 40
FAR_PRICE, COVER_PRICE = 112945, 113012
CASH_QUANTUM = "0.00000001"
CANCELLATIONS = tuple(OrderExecutionCommand(command_id=identity, action="cancel", order_id=order)
                      for identity, order in ((CANCEL + 1, NEAR), (CANCEL, FAR)))


def _request(near_price, near_lots, far_lots, scenario, *, horizon=90, close_extra=True):
    first_lots = 20 if scenario == "partial" else near_lots
    far_at = {"same_frame": 10, "no_depth": 14}.get(scenario, 20)
    far_print = 1 if scenario == "no_depth" else far_lots + 1
    events = (
        book_event(1, 1, levels=((1, 112250, 10), (-1, near_price, 1), (-1, FAR_PRICE, 1))),
        book_event(2, 10, kind="trade", trade_id=102, aggressor_side=1,
                   price_ticks=near_price, lots=first_lots + 1, previous=1),
        replace(book_event(3, far_at, kind="trade", trade_id=103, aggressor_side=1,
                           price_ticks=FAR_PRICE, lots=far_print, previous=2), microstep=int(far_at == 10)),
    )
    if scenario == "far_first":
        snapshot, near, far = events
        events = (snapshot, replace(near, price_ticks=far.price_ticks, lots=far.lots),
                  replace(far, price_ticks=near.price_ticks, lots=near.lots))
    # The fixture grants maker eligibility through post-only and a synthetic
    # queue. G97 reports the maker fills of its separate Paper model.
    entries = tuple(replace(row, command=replace(row.command, post_only=True)) for row in (
        _command(NEAR, 2, 0, -1, near_lots, near_price),
        _command(FAR, 3, 0, -1, far_lots, FAR_PRICE),
    ))
    if close_extra:
        entries += (_command(COVER, 70, 0, 1, far_lots, COVER_PRICE, tif="ioc", reduce_only=True),)
        events += (book_event(4, 60, levels=((1, 113010, 10), (-1, COVER_PRICE, far_lots)), previous=3),)
    raw = gross(tuple(row for row in entries if row.received_at <= horizon),
                mark=COVER_PRICE / 100, horizon=horizon, quantum=".01").financial
    bundle = raw.order_bundle
    instrument, = bundle.instruments
    maker_fee, taker_fee = (OrderExecutionFee(currency=1, basis="quote_notional", rate=rate, minimum_count=0)
                            for rate in (".0002", ".0005"))
    instrument = replace(instrument, price_quantum=".01", upper_price_ticks=200000,
                         maker_fees=(maker_fee,), taker_fees=(taker_fee,))
    profile = replace(bundle.profile, submit_latency_ns=0, cancel_latency_ns=3, feedback_latency_ns=2)
    liquidity = LiquidityExecutionBundle(
        profile=LiquidityExecutionProfile(revision=1, model_id=1, fidelity="synthetic",
                                          maximum_age_ns=100, maximum_levels=5),
        events=tuple(row for row in events if row.received_at <= horizon),
    )
    return FinancialExecutionRequestV1(financial=replace(
        raw, currencies=(FinancialCurrency("1"), FinancialCurrency(CASH_QUANTUM)),
        opening_balances=((0, 1, (1_000_000_000_000, 0, 0, 0, 0, 0, 0)),),
        order_bundle=replace(bundle, profile=profile, instruments=(instrument,), liquidity_bundle=liquidity),
    ))


def _endpoint(request, actor, feedback_policy=None):
    return QuantBTEndpoint.event_driven(input_mode="strategy", backend="rust", profile="audit",
                                        accounting_backend="native_currency_v1").simulate(
        financial_request=request, strategy=actor, feedback_policy=feedback_policy)


@pytest.mark.parametrize("near_price,near_lots,far_lots,isolated_pnl", (
    (112666, 65, 88, -1.285636),
    (112674, 47, 63, -0.92039850),
), ids=("standalone", "tier2"))
@pytest.mark.parametrize("feedback_policy", FEEDBACK_POLICIES)
def test_g97_distinguishes_sibling_execution_before_and_after_cancel_effect(
    near_price, near_lots, far_lots, isolated_pnl, feedback_policy,
):
    def run(scenario, *, close=False):
        actor = ClientCoordinatedOcoV1(CANCELLATIONS)
        result = _endpoint(_request(near_price, near_lots, far_lots, scenario, close_extra=close),
                           actor, feedback_policy)
        assert actor.winner_order_id == NEAR
        return result

    after = run("after_effect")
    before = run("same_frame", close=True)
    assert _fills(after) == [(NEAR, 0, 10, -near_lots, str(near_price / 100))]
    assert _fills(before) == [
        (NEAR, 0, 10, -near_lots, str(near_price / 100)),
        (FAR, 0, 10, -far_lots, "1129.45"),
        (COVER, 0, 70, far_lots, "1130.12"),
    ]
    cancellation, = [row for row in reports(after) if row["report_kind"] == 7]
    assert (cancellation["order_id"], cancellation["economic_at"], cancellation["received_at"]) == (FAR, 15, 17)
    refusal, = [row for row in reports(before) if row["command_id"] == CANCEL]
    assert (refusal["reason"], refusal["economic_at"], refusal["received_at"]) == ("ORDER_NOT_WORKING", 15, 17)
    for result in (after, before):
        proposed, = [row for row in commands(result) if row["command_id"] == CANCEL]
        assert proposed["requested_at"] == 12
        assert _order_state(result, FAR)[1] == 0
        assert balances(result)[0, 1][1] == 0
        terminal, = result.financial_audit_page("account.terminal_positions", 0)["rows"]
        assert terminal["lots"] == -near_lots
    fees = before.financial_audit_page("account.fees", 0)["rows"]
    assert [row["count"] for row in fees] == [
        near_price * near_lots * 2, FAR_PRICE * far_lots * 2, COVER_PRICE * far_lots * 5,
    ]
    assert before.nav - after.nav == pytest.approx(isolated_pnl, abs=float(CASH_QUANTUM))


def test_g97_first_received_sibling_can_be_either_order():
    actor = ClientCoordinatedOcoV1(CANCELLATIONS)
    result = _endpoint(_request(112666, 65, 88, "far_first", close_extra=False), actor)
    assert actor.winner_order_id == FAR
    assert _fills(result) == [(FAR, 0, 10, -88, "1129.45")]
    assert [(row["order_id"], row["command_id"]) for row in commands(result) if row["command_kind"] == 1] == [
        (NEAR, CANCEL + 1),
    ]
    with pytest.raises(ValueError, match="checkpoint plan mismatch"):
        ClientCoordinatedOcoV1.restore(tuple(reversed(CANCELLATIONS)), actor.checkpoint())


@pytest.mark.parametrize("scenario,first_lots", (("partial", 20), ("no_depth", 65)))
def test_g97_cold_restore_keeps_pending_cancel_and_only_spends_real_fixture_liquidity(scenario, first_lots):
    root = _request(112666, 65, 88, scenario, horizon=13, close_extra=False)
    suffix = _request(112666, 65, 88, scenario, close_extra=False)

    def drain(owner, actor):
        while (view := owner.advance_orders()) is not None:
            context = FinancialOrderContext(view, 8)
            owner.submit_orders(actor.on_order_event(context))

    actor = ClientCoordinatedOcoV1(CANCELLATIONS)
    with NativeFinancialStreamSessionV2(root) as session:
        drain(session, actor)
        prefix = session.result()
        assert actor.winner_order_id == NEAR
        assert _order_state(prefix, FAR) == (0, 88, "Working", "Cancel")
        assert balances(prefix)[0, 1][1] > 0
        checkpoint = session.checkpoint(caller_schema=actor.caller_schema, caller_state=actor.checkpoint())
    restored, caller = NativeFinancialStreamSessionV2.restore(root, checkpoint,
        expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=actor.caller_schema)
    with restored:
        restored.append(suffix, expected_generation=0)
        drain(restored, ClientCoordinatedOcoV1.restore(CANCELLATIONS, caller))
        result = restored.result(finalize=True)
        assert _fills(result) == [(NEAR, 0, 10, -first_lots, "1126.66")]
        assert _order_state(result, NEAR)[:2] == (first_lots, 65 - first_lots)
        assert _order_state(result, FAR) == (0, 0, "Terminal", "None")
        assert balances(result)[0, 1][1] < balances(prefix)[0, 1][1]
        contiguous = _endpoint(suffix, ClientCoordinatedOcoV1(CANCELLATIONS))
        assert reports(result) == reports(contiguous)
        assert balances(result) == balances(contiguous)
