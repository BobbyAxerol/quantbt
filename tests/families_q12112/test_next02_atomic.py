"""Literal funded spot-triangle receipts through the public arbitrage facade."""

import sys
from dataclasses import asdict, replace
from hashlib import sha256
from types import SimpleNamespace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import native_financial_module
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee, OrderExecutionScheduledCommand
from quantbt.core.order_execution_rules import OrderExecutionFeeProfile, OrderExecutionFeeSchedule, OrderExecutionFeeTier
from quantbt.core.package_execution import (
    PACKAGE_ATOMIC_MULTI_CURRENCY_CAPABILITY, SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY, PackagePlan, PackageTrade,
)
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.q12116.test_physical_action_durable_receipts import _advance

from .support import balances, command, opportunity, price, request, rows, run, spot


def _wallet(count):
    return (count, 0, 0, 0, 0, 0, 0)


def _fee(currency, rate, minimum=0):
    return OrderExecutionFee(currency=currency, basis="native_per_lot", rate=rate, minimum_count=minimum)


def atomic_triangle_request(*, b_open=30_000, c_open=60_000, third_depth=12,
                            mixed_fees=False, independent=False, policy=SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY):
    first_fees = (_fee(1, "0.1"),)
    opening = ((0, 0, _wallet(10_000)), (0, 1, _wallet(b_open)), (0, 2, _wallet(c_open)))
    if mixed_fees:
        first_fees += (_fee(0, "0.05"), _fee(3, "0.0329"))
        opening += ((0, 3, _wallet(200)),)
    bindings = (
        spot(0, 0, 1, fees=first_fees, quantity_quantum="1"),
        spot(1, 1, 2, fees=(_fee(2, "0.1"),), quantity_quantum="1"),
        spot(2, 0, 2, fees=(_fee(0, "0.08", minimum=100),), quantity_quantum="1"),
    )
    trades = ((0, -1, 10, 2), (1, -1, 20, 3), (2, 1, 12, 5))
    nodes = tuple(PackageTrade(node_id=symbol + 1, not_before=5,
                               command=command(symbol, symbol, side, lots, price=ticks))
                  for symbol, side, lots, ticks in trades)
    plan = PackagePlan(package_id=1, account=0, profile_revision=1, starts_at=2, deadline_at=20,
                       policy=policy, nodes=nodes)
    tape = (
        opportunity(0, 0, -1, 4, 2, 10), opportunity(1, 1, -1, 4, 3, 20),
        opportunity(2, 2, 1, 4, 5, third_depth),
    )
    scheduled = ()
    if independent:
        tape = (opportunity(3, 0, -1, 1, 2, 1), *tape)
        scheduled = tuple(OrderExecutionScheduledCommand(
            command=command(index, 0, -1, lots, price=2, tif="ioc"), event_id=event,
            source_id=event, source_sequence=0, economic_at=at, available_at=at, received_at=at,
        ) for index, event, at, lots in ((7, 20_001, 2, 1), (8, 20_002, 7, 10)))
    value = request((plan,), bindings, tape, currencies=len(opening), as_of=10,
                    opening_balances=opening, fx=tuple(price(1) for _ in opening))
    return replace(value, order_bundle=replace(value.order_bundle, scheduled_commands=scheduled))


def _fill_times(result):
    execution = getattr(result, "native", result).order_execution
    return [int(times[0]) for times, lots in zip(execution.report_times.reshape(-1, 3),
                                               execution.report_fill_delta_lots, strict=True) if lots]


def test_three_prefunded_children_commit_actual_currency_counts_and_round_fees():
    result = run(atomic_triangle_request(), family="triangular")
    assert balances(result) == {(0, 0): _wallet(10_100), (0, 1): _wallet(29_900), (0, 2): _wallet(59_800)}
    assert _fill_times(result) == [5, 5, 5]
    package = result.native.order_execution.packages
    assert "ATOMIC_COMMITTED" in package.trace_kinds
    assert rows(package, "package_flags")[0]["quantity_complete"]

    mixed = run(atomic_triangle_request(mixed_fees=True), family="triangular")
    # Extra input fee 10 × .05 A, and a third-asset fee 10 × .0329 D rounded to .33 D.
    assert balances(mixed) == {(0, 0): _wallet(10_050), (0, 1): _wallet(29_900),
                               (0, 2): _wallet(59_800), (0, 3): _wallet(167)}
    assert _fill_times(mixed) == [5, 5, 5]


@pytest.mark.parametrize("b_open,c_open", ((1_999, 60_000), (30_000, 5_999)))
def test_one_quantum_prefund_shortfall_cannot_use_simultaneous_leg_receipts(b_open, c_open):
    result = run(atomic_triangle_request(b_open=b_open, c_open=c_open), family="triangular")
    assert balances(result) == {(0, 0): _wallet(10_000), (0, 1): _wallet(b_open), (0, 2): _wallet(c_open)}
    assert result.native.order_execution.original_fill_count == 0
    trace = result.native.order_execution.packages
    assert "ATOMIC_CHILD_ADMISSION_REJECTED" in trace.trace_reasons
    assert not rows(trace, "package_flags")[0]["quantity_complete"]


@pytest.mark.parametrize("fee_tier_at", (0, 8), ids=("active-tier", "future-tier"))
def test_shared_quote_volume_tier_cannot_fund_a_later_atomic_child(fee_tier_at):
    # A10 -> B20 -> C5 -> A5. The first two symbols share B quote-volume.
    # Opening B20 covers the second principal exactly. The first fill crosses
    # the B20 tier and would let the second pay a B1 fee from new proceeds.
    # Pin the SELL execution domain so the ordinary variable-price fee guard
    # does not reject a counterexample that uses a single executable price.
    bindings = (replace(spot(0, 0, 1, quantity_quantum="1"), upper_price_ticks=2),
                spot(1, 2, 1, quantity_quantum="1"),
                spot(2, 0, 2, quantity_quantum="1"))
    legs = ((0, -1, 10, 2), (1, 1, 5, 4), (2, 1, 5, 1))
    nodes = tuple(PackageTrade(node_id=symbol + 1, not_before=5,
                               command=command(symbol, symbol, side, lots, price=ticks))
                  for symbol, side, lots, ticks in legs)
    plan = PackagePlan(package_id=1, account=0, profile_revision=1, starts_at=2, deadline_at=20,
                       policy=SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY, nodes=nodes)
    tape = tuple(opportunity(symbol, symbol, side, 4, ticks, lots)
                 for symbol, side, lots, ticks in legs)
    opening = ((0, 0, _wallet(10_000)), (0, 1, _wallet(2_000)), (0, 2, _wallet(500)))
    value = request((plan,), bindings, tape, opening_balances=opening, as_of=10)
    base_tier = OrderExecutionFeeTier(minimum_committed_count=0, taker_fees=())
    higher_tier = OrderExecutionFeeTier(minimum_committed_count=2_000, taker_fees=(_fee(1, "0.2"),))
    schedules = (OrderExecutionFeeSchedule(revision=1, effective_at=0, available_at=0, tiers=(base_tier,)),)
    if fee_tier_at:
        schedules += (OrderExecutionFeeSchedule(revision=2, effective_at=fee_tier_at, available_at=fee_tier_at,
                                                tiers=(base_tier, higher_tier)),)
    else:
        schedules = (replace(schedules[0], tiers=(base_tier, higher_tier)),)
    fee_profile = OrderExecutionFeeProfile(account=0, currency=1, opening_volume_count=0, schedules=schedules)
    result = run(replace(value, order_bundle=replace(value.order_bundle, fee_profiles=(fee_profile,))),
                 family="triangular")
    trace = result.native.order_execution.packages
    if fee_tier_at:
        assert _fill_times(result) == [5, 5, 5]
        assert balances(result) == {(0, 0): _wallet(9_500), (0, 1): _wallet(2_000), (0, 2): _wallet(500)}
    else:
        assert _fill_times(result) == []
        assert balances(result) == {(account, asset): wallet for account, asset, wallet in opening}
        assert "ATOMIC_MULTICURRENCY_VOLUME_FEES_UNSUPPORTED" in trace.trace_reasons


def test_third_depth_shortfall_rolls_back_staged_fees_and_depth_only():
    result = run(atomic_triangle_request(third_depth=11, independent=True), family="triangular")
    # The earlier sell of 1 and later sell of 10 consume only the real 11 A.
    assert _fill_times(result) == [2, 7]
    assert balances(result) == {(0, 0): _wallet(8_900), (0, 1): _wallet(32_090), (0, 2): _wallet(60_000)}
    trace = result.native.order_execution.packages
    assert "ATOMIC_INSUFFICIENT_MATCHED_PORTION" in trace.trace_reasons
    assert "ATOMIC_COMMITTED" not in trace.trace_kinds


def test_legacy_atomic_policy_keeps_single_settlement_guard():
    value = atomic_triangle_request(policy="sim_account_atomic")
    result = run(value, family="triangular")
    assert "ATOMIC_CROSS_SETTLEMENT_FX_UNSUPPORTED" in result.native.order_execution.packages.trace_reasons
    assert result.native.order_execution.original_fill_count == 0


def test_new_capability_is_required_before_opening_owner(monkeypatch):
    value = atomic_triangle_request()
    envelope = FinancialExecutionRequestV1(financial=value)
    assert PACKAGE_ATOMIC_MULTI_CURRENCY_CAPABILITY in envelope.handshake.required_capabilities
    old_capabilities = tuple(capability for capability in envelope.handshake.required_capabilities
                             if capability != PACKAGE_ATOMIC_MULTI_CURRENCY_CAPABILITY)
    old = SimpleNamespace(q121_boundary_descriptor=lambda: asdict(replace(
        envelope.handshake, required_capabilities=old_capabilities)))
    monkeypatch.setitem(sys.modules, "_quantbt_native", old)
    for request_value in (value, envelope):
        with pytest.raises(ContractError, match=PACKAGE_ATOMIC_MULTI_CURRENCY_CAPABILITY):
            native_financial_module(request_value)
    with pytest.raises(ContractError, match=PACKAGE_ATOMIC_MULTI_CURRENCY_CAPABILITY):
        run(value, family="triangular")


@pytest.mark.parametrize("restore", (False, True))
def test_multicurrency_commit_survives_checkpoint_without_rebooking(restore):
    value = replace(atomic_triangle_request(), carry_bundle=CarryBundle(()))
    root = FinancialExecutionRequestV1(financial=audited(replace(value, as_of=5)))
    full = FinancialExecutionRequestV1(financial=audited(value))

    def advance(owner):
        owner.append(full, expected_generation=0)
        _advance(owner)
        return owner.result(finalize=True)

    with NativeFinancialStreamSessionV2(root) as stream:
        _advance(stream)
        assert _fill_times(stream.result()) == [5, 5, 5]
        if restore:
            checkpoint = stream.checkpoint(caller_schema="next02.atomic.v1", caller_state=b"committed")
        else:
            resumed = advance(stream)
    if restore:
        restored, caller = NativeFinancialStreamSessionV2.restore(
            root, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema="next02.atomic.v1",
        )
        with restored:
            assert caller == b"committed"
            resumed = advance(restored)
    fresh = run(value, family="triangular")
    assert balances(resumed) == balances(fresh)
    assert _fill_times(resumed) == _fill_times(fresh) == [5, 5, 5]


def test_postcommit_transport_error_exposes_the_same_committed_native_fills(monkeypatch):
    import quantbt.backends.financial_stream_adapter as adapter

    value = replace(atomic_triangle_request(), carry_bundle=CarryBundle(()))
    root = FinancialExecutionRequestV1(financial=audited(value))

    def fail_projection(*args, **kwargs):
        raise RuntimeError("delivery failed after the native result")

    with NativeFinancialStreamSessionV2(root) as stream:
        _advance(stream)
        with monkeypatch.context() as patch:
            patch.setattr(adapter, "_adapt_native_financial_context", fail_projection)
            with pytest.raises(RuntimeError, match="delivery failed") as failure:
                stream.result(finalize=True)
        partial = failure.value.quantbt_financial_partial
        assert partial is stream.last_native_result
        assert _fill_times(partial) == [5, 5, 5]
        later = stream.result()
        assert _fill_times(later) == _fill_times(partial)
        assert balances(later) == balances(partial)
