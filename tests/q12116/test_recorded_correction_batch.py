"""Bind separate order frontiers to one actual correction transaction."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOperation, RECORDED_CORRECTION_BATCH_CAPABILITY
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_recorded import (
    OrderExecutionRecordedCorrectionBatchV1,
    OrderExecutionRecordedCorrectionLegV1,
)
from tests.orders_q12108.test_public_recorded_reports import endpoint, fact, report

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_receipts import _actions, _inputs, _metrics, _run
from .test_recorded_correction_group import member
from .test_recorded_cumulative_working_correction import cumulative
from .test_recorded_spot_reduce_integrity import _native_rows
from .test_recorded_spot_reduction_group import reduction
from .test_recorded_working_quantity_native import LINEAR_CORRECTION


def correction_leg(original, *, operation_id, updated_quantity, through_quantity, price, fees, payload):
    root = original.operation
    replacement = replace(root, available_at=20, revision=1, price=price, fees=fees, payload=payload)
    operation = FinancialOperation(operation_id, root.source_event_id, "correction", (root.operation_id,),
        root.economic_at, 20, correlation_id=root.correlation_id, definition_revision=1,
        revision=1, replacement=replacement)
    correction = member(original, original.report_id + 1000, updated_quantity, operation)
    return OrderExecutionRecordedCorrectionLegV1(through_report_id=original.report_id,
        through_quantity_lots=through_quantity, members=(correction,))


def make_batch(legs, *, received=29):
    economic = max(row.economic_at for leg in legs for row in leg.members)
    return OrderExecutionRecordedCorrectionBatchV1(event_id=30, source_id=230, source_sequence=0,
        economic_at=economic, available_at=20, received_at=received, legs=legs)


def spot_batch(horizon=40, *, liability=None, through=None, suffix=False, separate=False,
               rebalance=False, conflicting_retry=False):
    financial = reduction(opening_base=630, competing=True).financial
    bundle = financial.order_bundle
    first, second, *_ = bundle.recorded_reports
    place, competing = bundle.scheduled_commands
    beta = int(separate)
    competing = replace(competing, command=replace(competing.command, demand_count=3, account=beta))
    b = replace(report(200, 12, 1, operation=replace(fact(1005, 12, lots=-1, fees=((1, 5, 701),)),
        correlation_id=20, payload=(beta, 1, 0, -100))), order_id=20)
    a_lots = 2 if rebalance else 1
    b_lots = 0 if rebalance else 1
    a_leg = correction_leg(second, operation_id=1200, updated_quantity=1 + a_lots,
        through_quantity=1 + a_lots, price="11", fees=((1, 5 * a_lots, 701),), payload=(0, 1, 0, -100 * a_lots))
    b_leg = correction_leg(b, operation_id=1201, updated_quantity=b_lots, through_quantity=b_lots,
        price="12", fees=((1, 5, 701),) if b_lots else (), payload=(beta, 1, 0, -100 * b_lots))
    if through is not None:
        b_leg = replace(b_leg, through_report_id=through)
    group = make_batch((a_leg, b_leg))
    retry_legs = (b_leg, a_leg) if conflicting_retry else group.legs
    retry = replace(group, event_id=31, source_id=231, legs=retry_legs)
    rows = [first, second, b, group, retry]
    if suffix:
        finish_a = fact(1002, 22, lots=-1, ticks=1200, fees=((1, 5, 701),))
        finish_b = replace(fact(1006, 24, lots=-2, ticks=1200, fees=((1, 10, 701),)),
                           correlation_id=20, payload=(beta, 1, 0, -200))
        rows.extend((report(102, 22, 3, operation=finish_a, received=34),
                     replace(report(201, 24, 3, operation=finish_b, received=36), order_id=20)))
    operations = ()
    currencies = financial.currencies
    if liability:
        currencies = (currencies[0], replace(currencies[1], principal_limit=100))
        operations = (FinancialOperation(70, 70, "borrow", (0, 1, 100), 15, 15),
                      FinancialOperation(71, 71, liability, (0, 1, 1), 17, 17))
    opening = financial.opening_balances if not separate else (
        (0, 0, (100000, 0, 0, 0, 0, 0, 0)), (0, 1, (315, 0, 0, 0, 0, 0, 0)),
        (1, 0, (80000, 0, 0, 0, 0, 0, 0)), (1, 1, (315, 0, 0, 0, 0, 0, 0)))
    return FinancialExecutionRequestV1(financial=replace(financial, as_of=horizon,
        accounts=(0, 1) if separate else (0,), currencies=currencies, opening_balances=opening,
        operations=tuple(op for op in operations if op.available_at <= horizon),
        order_bundle=replace(bundle, scheduled_commands=(place, competing),
            recorded_reports=tuple(row for row in rows if row.available_at <= horizon))))


def spot_state(native):
    balances = {(row["account"], row["currency"]): (row["available"], row["reserved"],
        row["principal"], row["interest"], row["payable"])
        for row in _native_rows(native, "account.terminal_balances")}
    holds = {row["reservation_id"]: row["count"] for row in _native_rows(
        native, "account.terminal_reservation_resources") if row["currency"] == 1}
    reserves = {(row["account"], row["parent_id"]): holds[row["reservation_id"]] for row in _native_rows(
        native, "account.terminal_reservations") if row["reservation_id"] in holds}
    return balances, reserves


def test_shared_account_cash_and_working_reserves_are_allocated_once():
    request = spot_batch()
    assert RECORDED_CORRECTION_BATCH_CAPABILITY in request.handshake.required_capabilities
    result = endpoint().simulate(financial_request=request)
    native = result.native
    assert spot_state(native) == ({(0, 0): (103300, 0, 0, 0, 0), (0, 1): (0, 315, 0, 0, 0)},
                                  {(0, 10): 105, (0, 20): 210})
    order = native.order_execution
    assert (order.original_fill_count, order.correction_count) == (3, 2)
    assert order.report_times.reshape(-1, 3)[-2:].tolist() == [[12, 20, 29], [12, 20, 29]]
    assert sum(order.report_fee_counts) == 15
    links = result.financial_audit_page("carry.execution_links", 0)["rows"]
    assert {(row["order_id"], row["operation_id"]) for row in links if row["operation_id"] in (1200, 1201)} == {
        (10, 1200), (20, 1201),
    }


def test_replacing_two_quantity_frontiers_releases_only_the_closed_order_reserve():
    native = endpoint().simulate(financial_request=spot_batch(rebalance=True)).native
    assert spot_state(native) == ({(0, 0): (103200, 0, 0, 0, 0), (0, 1): (0, 315, 0, 0, 0)},
                                  {(0, 20): 315})
    order = native.order_execution
    assert order.report_fill_delta_lots[-2:].tolist() == [1, -1]
    assert (order.original_fill_count, order.correction_count) == (3, 2)


def test_spot_effects_and_reserves_stay_with_their_physical_account():
    native = endpoint().simulate(financial_request=spot_batch(separate=True)).native
    assert spot_state(native) == ({
        (0, 0): (102100, 0, 0, 0, 0), (0, 1): (0, 105, 0, 0, 0),
        (1, 0): (81200, 0, 0, 0, 0), (1, 1): (0, 210, 0, 0, 0),
    }, {(0, 10): 105, (1, 20): 210})


@pytest.mark.parametrize(("options", "error", "base"), [
    (dict(liability="accrue_interest"), "exceeds owned working spot inventory", (100, 315, 100, 1, 0)),
    (dict(liability="accrue_payable"), "exceeds owned working spot inventory", (100, 315, 100, 0, 1)),
    (dict(through=199), "invalid order lifecycle transition", (0, 315, 0, 0, 0)),
], ids=["aggregate-interest", "aggregate-payable", "stale-second-order"])
def test_invalid_member_or_aggregate_funding_rolls_back_both_orders(options, error, base):
    with pytest.raises(ValueError, match=error) as failure:
        endpoint().simulate(financial_request=spot_batch(**options))
    native = failure.value.quantbt_financial_partial
    assert spot_state(native) == ({(0, 0): (103000, 0, 0, 0, 0), (0, 1): base},
                                  {(0, 10): 105, (0, 20): 210})
    assert (native.order_execution.original_fill_count, native.order_execution.correction_count) == (3, 0)
    assert {row["operation_id"] for row in _native_rows(native, "account.operations")}.isdisjoint({1200, 1201})


def test_retry_with_different_order_receipt_order_is_an_explicit_conflict():
    with pytest.raises(ValueError, match="DuplicateConflict") as failure:
        endpoint().simulate(financial_request=spot_batch(conflicting_retry=True))
    native = failure.value.quantbt_financial_partial
    assert spot_state(native)[0][(0, 0)][0] == 103300
    assert native.order_execution.correction_count == 2


@pytest.mark.parametrize("horizon", [19, 20])
def test_restore_retains_both_spot_receipts_and_only_executes_new_fills(horizon):
    request = spot_batch(horizon, suffix=True)
    with NativeFinancialStreamSessionV2(request, execution_source="recorded_reports") as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(request, None, packet) as owner:
        assert owner.continuation_work()["inherited_nonzero_fills"] == 3
        owner.append(spot_batch(suffix=True), expected_generation=0)
        clocks = []
        for _ in range(5):
            view = owner.advance_orders()
            if view is None:
                break
            clocks.append(view.received_at)
            if view.received_at == 29:
                assert view.known_balance_count(0, 0, 0) == 103300
                assert view.known_balance_count(0, 1, 1) == 315
            owner.submit_orders(())
        assert clocks == [29, 29, 34, 36]
        result = owner.result(finalize=True)
        assert spot_state(result.native) == ({(0, 0): (106900, 0, 0, 0, 0), (0, 1): (0, 0, 0, 0, 0)}, {})
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 2
        assert result.native.order_execution.correction_count == 2


def linear_batch(horizon=40, *, cross):
    source, plan = _inputs(horizon, cross=cross, with_fees=True)
    financial = source.financial
    bundle = financial.order_bundle
    originals = tuple(cumulative(row, 10, 1) for row in bundle.recorded_reports)
    legs = tuple(correction_leg(row, operation_id=410 + account, updated_quantity=1,
        through_quantity=1, price=price, fees=((0, fee, 700 + account),),
        payload=(account, 0, -1)) for account, (row, price, fee) in enumerate(
            zip(originals, ("115", "93"), (4, 2), strict=True)))
    group = replace(make_batch(legs, received=37), event_id=350, source_id=350)
    rows = (*originals, group, replace(group, event_id=351, source_id=351))
    bundle = replace(bundle, profile=replace(bundle.profile, report_mode="cumulative"),
                     recorded_reports=tuple(row for row in rows if row.available_at <= horizon))
    request = FinancialExecutionRequestV1(financial=replace(financial, order_bundle=bundle))
    capabilities = tuple(sorted({*request.handshake.required_capabilities, *source.handshake.required_capabilities,
                                 LINEAR_CORRECTION}))
    return replace(request, handshake=replace(request.handshake, required_capabilities=capabilities)), plan


def assert_linear_batch(result, *, delivered):
    actions = list(_actions(result).values())
    assert [row["native_net_counts"] for row in actions] == [{0: 11}, {0: -9}]
    assert [row["native_fee_counts"] for row in actions] == [{0: 4}, {0: 2}]
    completions = [row["completion"] for row in actions]
    assert [row["terminal_at_ns"] for row in completions] == ([37, 37] if delivered else [None, None])
    if delivered:
        assert completions[0]["terminal_sequence"] != completions[1]["terminal_sequence"]
    metrics = _metrics(result)
    assert tuple(metrics[key] for key in ("closed_count", "net_pnl", "allocated_fee", "win_rate")) == (
        (2, 2, 6, .5) if delivered else (0, 0, 0, None))


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("horizon", [32, 40], ids=["pending", "delivered"])
def test_linear_outcomes_wait_for_each_actual_receipt(cross, horizon):
    assert_linear_batch(_run(*linear_batch(horizon, cross=cross)), delivered=horizon == 40)


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_linear_restore_delivers_both_order_receipts_in_the_same_source_batch(cross):
    request, plan = linear_batch(20, cross=cross)
    with NativeFinancialStreamSessionV2(request, execution_source="recorded_reports", outcome_plan=plan) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(request, plan, packet) as owner:
        final, _ = linear_batch(cross=cross)
        owner.append(final, expected_generation=0)
        assert _advance(owner) == [31, 37, 37]
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 0
        assert_linear_batch(owner.result(finalize=True), delivered=True)
