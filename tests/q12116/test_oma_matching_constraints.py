"""Literal OMA matching cases through the existing native account owner."""
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
from types import SimpleNamespace

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.order_algorithms import AlgorithmBbo, AlgorithmTrailing, TrailingDistance
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import SyntheticDepthStpBundleV1, SyntheticStpAccountV1
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.algorithms_q12110.test_q12110_public import (
    balances, book, commands, observation, opportunity, reference, reports,
    request as algorithm_request, task, template,
)
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run

from .test_physical_action_partial_cancel import _order_state
from .test_physical_action_durable_receipts import _advance


def three_level_book(commands):
    book = book_event(1, 1, levels=((-1, 100, 2), (-1, 101, 3), (-1, 103, 4)))
    value = request((book,), commands, feedback_latency=3)
    binding, = value.order_bundle.instruments
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=1)
    bundle = replace(value.order_bundle, instruments=(replace(binding, taker_fees=(fee,)),))
    return replace(value, order_bundle=bundle)


def assert_five_eligible_lots(result, order, matched_at):
    assert fills(result) == [(order, 100, 2), (order, 101, 3)]
    fills_seen = [row for row in reports(result) if row["report_kind"] == 3]
    assert Fraction(sum(row["fill_price_ticks"] * row["fill_delta_lots"] for row in fills_seen), 5) == Fraction(503, 5)
    assert [(row["economic_at"], row["received_at"], row["liquidity_role"]) for row in fills_seen] == [
        (matched_at, matched_at + 3, 1), (matched_at, matched_at + 3, 1)]
    output = result.native.order_execution
    assert output.report_fee_counts.tolist() == [1, 1]
    assert dict(zip(output.liquidity.counter_names, output.liquidity.counters, strict=True))["lots_consumed"] == 5
    terminal = balances(result)
    assert sum(terminal[(0, 0)][:3]) == 19495
    assert terminal[(0, 1)][0] == 5


@pytest.mark.parametrize("tif,working,lifecycle", [("gtc", 1, "PartiallyFilled"), ("ioc", 0, "Terminal")])
def test_limit_six_walks_only_five_eligible_lots_and_accounts_for_working_remainder(tif, working, lifecycle):
    result = run(three_level_book((place(10, 2, lots=6, price=101, tif=tif),)))
    assert_five_eligible_lots(result, 10, 2)
    assert _order_state(result, 10) == (5, working, lifecycle, "None")
    if tif == "ioc":
        assert balances(result)[(0, 0)][:2] == (19495, 0)


@pytest.mark.parametrize("tif,post_only,reason", [
    ("fok", False, "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"), ("gtc", True, "POST_ONLY_WOULD_TAKE"),
])
def test_unexecutable_order_leaves_book_and_cash_for_the_exact_later_fok(tif, post_only, reason):
    first = place(10, 2, lots=6, price=101, tif=tif, post_only=post_only)
    stopped = run(three_level_book((first,)))
    assert fills(stopped) == []
    assert balances(stopped)[(0, 0)][:2] == (20000, 0)
    output = stopped.native.order_execution
    assert output.report_fee_counts.tolist() == []
    assert dict(zip(output.liquidity.counter_names, output.liquidity.counters, strict=True))["lots_consumed"] == 0
    assert reason in output.report_reasons

    followup = place(11, 4, lots=5, price=101, tif="fok")
    actual = run(three_level_book((first, followup)))
    assert_five_eligible_lots(actual, 11, 4)
    assert _order_state(actual, 10) == (0, 0, "Terminal", "None")
    assert _order_state(actual, 11) == (5, 0, "Terminal", "None")


@pytest.mark.parametrize("level", (1, 5))
def test_l1_shape_does_not_supply_a_fifth_observed_price_level(level):
    raw = algorithm_request(task(AlgorithmBbo(reference=reference(level=level))), books=(book(1, 1),))
    liquidity = raw.order_bundle.liquidity_bundle
    liquidity = replace(liquidity, profile=replace(liquidity.profile, fidelity="observed_l1", maximum_levels=1))
    result = run(replace(raw, order_bundle=replace(raw.order_bundle, liquidity_bundle=liquidity)))
    assert result.metadata["economic_fidelity"] == "observed_l1"
    if level == 1:
        assert fills(result) == [(100, 100, 5)]
    else:
        assert commands(result) == []
        assert fills(result) == []
        assert balances(result)[(0, 0)][:2] == (20000, 0)


@pytest.mark.parametrize("tif,expected", [
    ("ioc", [(10, 100, 3)]), ("fok", []), ("gtc", [(10, 100, 3), (10, 100, 7)]),
])
def test_declared_minute_path_splits_arrival_and_later_passive_capacity(tif, expected):
    second = 1_000_000_000
    minute = 60 * second
    arrival = 10 * second
    print_at = 40 * second
    tape = (
        book_event(1, arrival, levels=((1, 99, 1), (-1, 100, 3)), received=minute),
        book_event(2, 30 * second, levels=((1, 100, 1), (-1, 101, 97)), previous=1, received=minute),
        book_event(3, print_at, kind="trade", trade_id=7, aggressor_side=-1, price_ticks=100,
                   lots=97, previous=2, received=minute),
    )
    request_at_arrival = place(10, arrival, price=100, lots=10, tif=tif)
    raw = request(tape, (request_at_arrival,), age=minute)
    raw = replace(raw, as_of=minute, fx=tuple(replace(price, maximum_age_ns=minute) for price in raw.fx))
    result = run(raw)
    assert result.metadata["economic_fidelity"] == "synthetic"
    assert fills(result) == expected
    fill_clocks = [row["economic_at"] for row in reports(result) if row["report_kind"] == 3]
    assert fill_clocks == {"ioc": [arrival], "fok": [], "gtc": [arrival, print_at]}[tif]
    assert _order_state(result, 10)[1] == 0


def test_two_same_clock_orders_share_one_five_lot_opportunity():
    tape = (book_event(1, 1, levels=((-1, 100, 5),)),)
    pair = (place(10, 2, price=100, lots=4, tif="ioc"), place(11, 2, price=100, lots=4, tif="ioc"))
    result = run(request(tape, pair))
    assert fills(result) == [(10, 100, 4), (11, 100, 1)]
    assert balances(result)[(0, 0)][:2] == (19500, 0)


@pytest.mark.parametrize("tif", ("ioc", "fok"))
@pytest.mark.parametrize("same_account", (True, False))
def test_legacy_stp_uses_physical_account_identity_before_external_depth(tif, same_account):
    tape = (book_event(1, 1, levels=((1, 99, 1), (-1, 100, 2), (-1, 102, 3))),)
    maker = place(10, 2, side=-1, price=101, lots=2, post_only=True)
    taker = place(20, 3, price=102, lots=5, tif=tif)
    if not same_account:
        taker = replace(taker, command=replace(taker.command, account=1))
    raw = request(tape, (maker, taker))
    opening = (*raw.opening_balances, (0, 1, (2, 0, 0, 0, 0, 0, 0)),
               (1, 0, (20000, 0, 0, 0, 0, 0, 0)))
    result = run(replace(raw, accounts=(0, 1), opening_balances=opening))
    assert _order_state(result, 10) == (0, 2, "Working", "None")
    resources = balances(result)
    assert resources[(0, 1)][:2] == (0, 2)
    assert resources[(0, 0)][:2] == (20000, 0)
    if same_account:
        assert fills(result) == []
        assert "STP_CANCEL_TAKER" in result.native.order_execution.report_reasons
        assert resources[(1, 0)][:2] == (20000, 0)
    else:
        assert fills(result) == [(20, 100, 2), (20, 102, 3)]
        assert resources[(1, 0)][:2] == (19494, 0)
        assert resources[(1, 1)][0] == 5


def grouped_book(mode, tif, *, same_group=True, later_lots=3, wanted=5, control=False):
    tape = (book_event(1, 1, levels=((1, 99, 1), (-1, 100, 2), (-1, 102, later_lots))),)
    maker = place(10, 2, side=-1, price=101, lots=2, post_only=True)
    taker = place(20, 3, price=102, lots=wanted, tif=tif)
    taker = replace(taker, command=replace(taker.command, account=1))
    scheduled = (maker, taker)
    if control:
        later = place(30, 4, price=102, lots=2 + later_lots, tif="fok")
        scheduled += (replace(later, command=replace(later.command, account=2)),)
    raw = request(tape, scheduled, feedback_latency=1)
    liquidity = raw.order_bundle.liquidity_bundle
    accounts = (SyntheticStpAccountV1(account=0, group=7, mode="cancel_taker"),
                SyntheticStpAccountV1(account=1, group=7 if same_group else 8, mode=mode))
    opening = (*raw.opening_balances, (0, 1, (2, 0, 0, 0, 0, 0, 0)),
               (1, 0, (20000, 0, 0, 0, 0, 0, 0)))
    if control:
        accounts += (SyntheticStpAccountV1(account=2, group=9, mode="cancel_taker"),)
        opening += ((2, 0, (20000, 0, 0, 0, 0, 0, 0)),)
    policy = SyntheticDepthStpBundleV1(profile=liquidity.profile, events=liquidity.events, stp_accounts=accounts)
    return replace(raw, accounts=tuple(row.account for row in accounts), opening_balances=opening,
                   order_bundle=replace(raw.order_bundle, liquidity_bundle=policy))


@pytest.mark.parametrize("mode,tif,expected,maker_held,reason", [
    ("cancel_taker", "ioc", [(20, 100, 2)], 2, "STP_CANCEL_TAKER"),
    ("cancel_taker", "gtc", [(20, 100, 2)], 2, "STP_CANCEL_TAKER"),
    ("cancel_taker", "fok", [], 2, "STP_CANCEL_TAKER"),
    ("cancel_both", "ioc", [(20, 100, 2)], 0, "STP_CANCEL_BOTH"),
    ("cancel_both", "fok", [], 2, "STP_CANCEL_BOTH_FOK_UNSUPPORTED"),
    ("cancel_maker", "ioc", [(20, 100, 2), (20, 102, 3)], 0, "STP_CANCEL_MAKER"),
    ("cancel_maker", "fok", [(20, 100, 2), (20, 102, 3)], 0, "STP_CANCEL_MAKER"),
])
def test_synthetic_stp_modes_apply_at_the_own_maker_price(mode, tif, expected, maker_held, reason):
    raw = grouped_book(mode, tif)
    result = run(raw)
    assert fills(result) == expected
    assert reason in result.native.order_execution.report_reasons
    assert _order_state(result, 20)[:3] == (sum(lots for _, _, lots in expected), 0, "Terminal")
    assert _order_state(result, 10)[1] == maker_held
    cash = balances(result)
    assert cash[(0, 0)][:2] == (20000, 0)
    assert cash[(0, 1)][:2] == (2 - maker_held, maker_held)
    assert cash[(1, 0)][:2] == (20000 - sum(price * lots for _, price, lots in expected), 0)
    assert cash.get((1, 1), (0,))[0] == sum(lots for _, _, lots in expected)
    if reason == "STP_CANCEL_BOTH_FOK_UNSUPPORTED":
        assert not [row for row in reports(result) if row["order_id"] == 20 and row["report_kind"] == 1]
    policy = result.metadata["synthetic_depth_stp_v1"]
    assert policy["accounts"] == ((0, 7, "cancel_taker"), (1, 7, mode))


def test_distinct_group_and_full_prefix_each_avoid_maker_cancellation():
    other = run(grouped_book("cancel_maker", "fok", same_group=False))
    prefix = run(grouped_book("cancel_maker", "fok", wanted=2))
    assert fills(other) == [(20, 100, 2), (20, 102, 3)]
    assert fills(prefix) == [(20, 100, 2)]
    for result in (other, prefix):
        assert balances(result)[(0, 1)][:2] == (0, 2)
        assert "STP_CANCEL_MAKER" not in result.native.order_execution.report_reasons


def test_post_only_rejects_a_same_group_maker_even_without_crossing_external_quotes():
    raw = grouped_book("cancel_maker", "gtc")
    rest, incoming = raw.order_bundle.scheduled_commands
    incoming = replace(incoming, command=replace(incoming.command, price_ticks=101, post_only=True))
    liquidity = raw.order_bundle.liquidity_bundle
    book_without_cross = book_event(1, 1, levels=((1, 99, 1), (-1, 102, 3)))
    bundle = replace(raw.order_bundle, scheduled_commands=(rest, incoming),
                     liquidity_bundle=replace(liquidity, events=(book_without_cross,)))
    result = run(replace(raw, order_bundle=bundle))
    assert fills(result) == []
    assert "POST_ONLY_WOULD_TAKE" in result.native.order_execution.report_reasons
    assert balances(result)[(0, 1)][:2] == (0, 2)


@pytest.mark.parametrize("same_group", (True, False))
@pytest.mark.parametrize("arrival", ("prior-maker", "in-flight", "amend"))
def test_grouped_post_only_checks_the_book_at_arrival_and_preserves_prior_hold(same_group, arrival):
    raw = grouped_book("cancel_maker", "gtc", same_group=same_group)
    bundle = raw.order_bundle
    rest, incoming = bundle.scheduled_commands
    amend = arrival == "amend"
    incoming = replace(incoming, command=replace(incoming.command, price_ticks=99 if amend else 101, post_only=True))
    if amend:
        # The buy entered first. Its replacement must check the newer resting sell.
        rest = replace(rest, economic_at=5, available_at=5, received_at=5)
        change = place(30, 10, action="amend", order_id=20, revision_id=2, demand_unit="lots", demand_count=5)
        change = replace(change, command=replace(change.command, price_ticks=101))
        scheduled = (incoming, rest, change)
    else:
        scheduled = (rest, incoming)
    # With latency, both commands are sent before either is admitted.
    profile = replace(bundle.profile, submit_latency_ns=5 if arrival == "in-flight" else 0)
    book_without_cross = book_event(1, 1, levels=((1, 90, 1), (-1, 102, 3)))
    liquidity = replace(bundle.liquidity_bundle, events=(book_without_cross,))
    result = run(replace(raw, order_bundle=replace(bundle, profile=profile, scheduled_commands=scheduled,
                                                    liquidity_bundle=liquidity)))
    assert fills(result) == []
    assert ("POST_ONLY_WOULD_TAKE" in result.native.order_execution.report_reasons) == same_group
    assert balances(result)[(0, 1)][:2] == (0, 2)
    held = (495 if amend else 0) if same_group else 505
    assert balances(result)[(1, 0)][:2] == (20000 - held, held)
    assert _order_state(result, 20)[1] == (5 if held else 0)


@pytest.mark.parametrize("tif", ("ioc", "fok"))
def test_grouped_post_only_ignores_immediate_order_at_same_arrival(tif):
    raw = grouped_book("cancel_taker", "gtc")
    first, incoming = raw.order_bundle.scheduled_commands
    first = replace(first, command=replace(first.command, tif=tif, post_only=False))
    incoming = replace(incoming, economic_at=2, available_at=2, received_at=2,
                       command=replace(incoming.command, price_ticks=101, post_only=True))
    book = book_event(1, 1, levels=((1, 90, 1), (-1, 102, 3)))
    liquidity = replace(raw.order_bundle.liquidity_bundle, events=(book,))
    bundle = replace(raw.order_bundle, scheduled_commands=(first, incoming), liquidity_bundle=liquidity)
    result = run(replace(raw, order_bundle=bundle))
    assert fills(result) == []
    assert _order_state(result, 10)[1:3] == (0, "Terminal")
    assert _order_state(result, 20)[1:3] == (5, "Working")
    assert balances(result)[(1, 0)][:2] == (19495, 505)


@pytest.mark.parametrize("total,expected", [(3, 3), (6, 5)])
def test_grouped_post_only_amend_after_quote_moves_through_resting_price(total, expected):
    # No print. Only the size increase creates a new taker opportunity.
    tape = (
        book_event(1, 1, levels=((1, 90, 1), (-1, 102, 3))),
        book_event(2, 3, previous=1, levels=((1, 90, 1), (-1, 98, 3))),
    )
    commands = (
        place(10, 2, price=99, post_only=True),
        place(20, 4, action="amend", order_id=10, revision_id=2, demand_unit="lots", demand_count=total),
    )
    result = run(request(tape, commands))
    assert fills(result) == []
    assert _order_state(result, 10)[1:3] == (expected, "Working")
    assert balances(result)[(0, 0)][:2] == (20000 - 99 * expected, 99 * expected)
    assert ("POST_ONLY_WOULD_TAKE" in result.native.order_execution.report_reasons) == (total > 5)


def test_grouped_post_only_size_reduction_retains_priority_with_a_stale_book():
    raw = grouped_book("cancel_taker", "gtc")
    sell, buy = raw.order_bundle.scheduled_commands
    buy = replace(buy, economic_at=2, available_at=2, received_at=2,
                  command=replace(buy.command, price_ticks=101, post_only=True))
    sell = replace(sell, economic_at=5, available_at=5, received_at=5,
                   command=replace(sell.command, post_only=False))
    shrink = place(30, 7, action="amend", order_id=20, revision_id=2, demand_unit="lots", demand_count=3)
    book = book_event(1, 1, levels=((1, 90, 1), (-1, 102, 3)))
    liquidity = raw.order_bundle.liquidity_bundle
    liquidity = replace(liquidity, events=(book,), profile=replace(liquidity.profile, maximum_age_ns=2))
    bundle = replace(raw.order_bundle, scheduled_commands=(buy, sell, shrink), liquidity_bundle=liquidity)
    result = run(replace(raw, order_bundle=bundle))
    assert fills(result) == []
    assert _order_state(result, 10)[1:3] == (2, "Working")
    assert _order_state(result, 20)[1:3] == (3, "Working")
    assert balances(result)[(1, 0)][:2] == (19697, 303)


def test_opt_in_stp_own_maker_has_priority_at_an_equal_external_price():
    raw = grouped_book("cancel_taker", "ioc")
    rest, incoming = raw.order_bundle.scheduled_commands
    rest = replace(rest, command=replace(rest.command, price_ticks=100))
    result = run(replace(raw, order_bundle=replace(raw.order_bundle, scheduled_commands=(rest, incoming))))
    assert fills(result) == []
    assert "STP_CANCEL_TAKER" in result.native.order_execution.report_reasons
    assert balances(result)[(0, 1)][:2] == (0, 2)


def test_cancel_maker_fok_shortfall_rolls_back_maker_and_preserves_book_for_other_group():
    result = run(grouped_book("cancel_maker", "fok", later_lots=2, control=True))
    assert fills(result) == [(30, 100, 2), (30, 102, 2)]
    assert "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY" in result.native.order_execution.report_reasons
    assert "STP_CANCEL_MAKER" not in result.native.order_execution.report_reasons
    assert balances(result)[(0, 1)][:2] == (0, 2)
    assert balances(result)[(1, 0)][:2] == (20000, 0)


def test_cancel_maker_fok_precommit_failure_preserves_original_holds_and_fills():
    raw = replace(grouped_book("cancel_maker", "fok"), maximum_operations=5)
    with pytest.raises(ValueError, match="Capacity") as failure:
        run(raw)
    partial = SimpleNamespace(native=failure.value.quantbt_financial_partial)
    assert fills(partial) == []
    assert balances(partial)[(0, 1)][:2] == (0, 2)
    assert not [row for row in reports(partial) if row["reason"] == "STP_CANCEL_MAKER"]


def test_grouped_fok_consumption_and_effective_cancel_survive_cold_restore():
    raw = replace(grouped_book("cancel_maker", "fok"), carry_bundle=CarryBundle(()))
    maker, _ = raw.order_bundle.scheduled_commands
    prefix = replace(raw, as_of=2, order_bundle=replace(raw.order_bundle, scheduled_commands=(maker,)))
    root = FinancialExecutionRequestV1(financial=audited(prefix))
    full = FinancialExecutionRequestV1(financial=audited(raw))
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        owner.append(full, expected_generation=0)
        _advance(owner)
        checkpoint = owner.checkpoint(caller_schema="oma.stp.test.v1", caller_state=b"book")
    restored, caller = NativeFinancialStreamSessionV2.restore(root, checkpoint,
        expected_sha256=sha256(checkpoint).hexdigest(), caller_schema="oma.stp.test.v1")
    with restored:
        assert caller == b"book"
        result = restored.result(finalize=True)
    assert fills(result) == [(20, 100, 2), (20, 102, 3)]
    assert balances(result)[(0, 1)][:2] == (2, 0)


@pytest.mark.parametrize("first,second,exit_lots", [(110, 99, 5), (99, 110, 0)])
def test_declared_intraminute_paths_with_the_same_ohlc_have_distinct_trailing_outcomes(
    first, second, exit_lots,
):
    second_ns = 1_000_000_000
    path = [(4, 100), (20, first), (40, second), (60, 107)]
    assert (path[0][1], max(price for _, price in path),
            min(price for _, price in path), path[-1][1]) == (100, 110, 99, 107)
    policy = AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5))
    spec = task(policy, place=template(style="market", price_ticks=None),
                starts_at=second_ns, submit_at=second_ns, deadline_at=61 * second_ns)
    value = algorithm_request(
        spec,
        opportunities=(opportunity(1, 3 * second_ns, 5),
                       opportunity(2, 41 * second_ns, 5, side=-1, price=104)),
        observations=tuple(observation(i, at * second_ns, price)
                           for i, (at, price) in enumerate(path, 1)),
    )
    value = replace(value, as_of=62 * second_ns,
                    fx=tuple(replace(price, maximum_age_ns=63 * second_ns) for price in value.fx))
    result = run(value)
    sells = [row for row in reports(result) if row["report_kind"] == 3 and row["side"] == -1]
    expected = [(41 * second_ns, 104, 5)] if exit_lots else []
    assert [(row["economic_at"], row["fill_price_ticks"], row["fill_delta_lots"]) for row in sells] == expected
    assert balances(result)[(0, 0)][0] == (20020 if exit_lots else 19500)
