"""Declared option stresses use the actual native derivative positions at each cutoff."""

from dataclasses import fields, replace
from hashlib import sha256
import json

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import content_digest
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_maintenance import maintenance_check
from quantbt.core.product_lifecycle import ProductBundle, ProductEvent, ProductProfile
from quantbt.core.risk import (
    OKX_OPTION_EXPIRY_CAPABILITY,
    OKX_OPTIONS_MARGIN_CAPABILITY,
    CollateralSchedule,
    CollateralTier,
    MarginParameters,
    OkxOptionChargeV1,
    OkxOptionRiskUnitV1,
    OkxOptionsRiskProfileV1,
    OkxStressGroupsV1,
    RiskProfile,
    RiskScenario,
)
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_modeled_immediate_match_frontier import _command, _event, _fills, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_physical_action_partial_cancel import _order_state

from .test_venue_portfolio_margin_lifecycle import OKX_FORMULA


def option_portfolio(*, cash=100, orders=(), quotes=(), carry=(), horizon=30, floor=10000):
    data = gross((), horizon=horizon, mark=10).financial
    book = data.order_bundle
    first, = book.instruments
    second = replace(first, symbol=1, instrument=1)
    marks = (data.marks[0], replace(data.marks[0], value=100.))
    anchor = replace(book.initial_risk.frame, marks=marks)
    stress = OkxStressGroupsV1(**{f"mr{i}": (j,) for j, i in enumerate((1, 2, 3, 4, 5, 6, 9), 1)})
    units = (
        OkxOptionRiskUnitV1(unit_id=1, contracts=(OkxOptionChargeV1(
            instrument=0, long_per_lot_usd=1., short_per_lot_usd=2.),),
            stress=stress, maximum_raw_charge_usd=floor),
        OkxOptionRiskUnitV1(unit_id=2, contracts=(OkxOptionChargeV1(
            instrument=1, long_per_lot_usd=2., short_per_lot_usd=2.),),
            stress=stress, maximum_raw_charge_usd=floor),
    )
    grid = (
        (12., 95.), (11., 100.), (13., 100.), (11., 99.), (10.5, 100.), (20., 90.), (10., 100.),
    )
    scenarios = tuple(RiskScenario(i, replace(anchor, marks=tuple(replace(row, value=value)
                                     for row, value in zip(marks, shocked))), (1., 1.))
                      for i, shocked in enumerate(grid, 1))
    profile = OkxOptionsRiskProfileV1(
        **{f.name: getattr(book.initial_risk.profiles[0], f.name) for f in fields(RiskProfile)
           if f.name not in ("method", "margin", "collateral")},
        anchor=anchor, units=units, source_sha256=content_digest((OKX_FORMULA, "MR1-MR7, MR9")),
        policy_sha256=content_digest((anchor, units, scenarios)),
        margin=MarginParameters(0., 0.),
        collateral=tuple(CollateralSchedule(i, (CollateralTier(None, 1.),)) for i in range(2)),
    )
    initial = replace(book.initial_risk, frame=anchor, profiles=(profile,), scenarios=scenarios)
    terminal = replace(initial, frame=replace(anchor, as_of=horizon),
                       scenarios=tuple(replace(s, frame=replace(s.frame, as_of=horizon)) for s in scenarios))
    currencies = tuple(replace(row, principal_limit=0) for row in data.currencies)
    instruments = (replace(data.instruments[0], product="premium", price_domain="nonnegative"), data.instruments[0])
    book = replace(book, instruments=(first, second), scheduled_commands=orders, opportunities=quotes,
                   initial_risk=initial, profile=replace(book.profile, submit_latency_ns=0))
    return FinancialExecutionRequestV1(financial=replace(
        data, marks=marks, order_bundle=book, instruments=instruments, currencies=currencies,
        risk_request=terminal, carry_bundle=CarryBundle(carry),
        opening_positions=((0, 0, -2, 10., 0), (0, 1, 1, 100., 0)),
        opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),)))


def point(result):
    return result.portfolio_risk_snapshot(account=0, required_profile="okx_options_margin").actual


def test_option_unit_losses_are_summed_after_each_unit_reduces_its_stress_grid():
    request = option_portfolio()
    assert OKX_OPTIONS_MARGIN_CAPABILITY in request.handshake.required_capabilities
    result = _simulate(request)
    configuration = json.loads(result.metadata["risk_configuration_json"])
    assert configuration["actual_execution"] == "MODELED_NATIVE_VENUE_ACCOUNT_ADMISSION_V1"
    risk = point(result)
    # Short two options. Worst extreme is 20 cash; half is 10.
    # MR3, MR4 and MR5 add 6 + 2 + 1. Other unit adds 5 + 1.
    assert risk.maintenance_margin == 25.
    assert risk.initial_margin == pytest.approx(32.5)
    assert risk.eligible_collateral == 80.
    components = dict(risk.venue_components)
    assert components["unit_1_MR6_usd"] == 10.
    assert components["unit_1_MR7_usd"] == 4.
    assert components["unit_1_MM_usd"] == 19.
    assert components["unit_2_MM_usd"] == 6.


def test_option_working_margin_cap_rejects_excess_and_premium_posts_once_across_restore():
    orders = (_command(10, 1, 0, -1, 1, 10), _command(20, 2, 0, -1, 3, 10))
    initial = option_portfolio(cash=70, orders=orders, horizon=5)
    suffix = option_portfolio(cash=70, orders=orders, quotes=(_quote(1, 10, -1, 1, 10),))
    with NativeFinancialStreamSessionV2(initial) as owner:
        _advance(owner)
        pre = owner.result()
        assert _order_state(pre, 10)[:3] == (0, 1, "Working")
        assert _order_state(pre, 20)[:3] == (0, 0, "Terminal")
        packet = owner.checkpoint(caller_schema="test.okx.options", caller_state=b"one-working")
    cold, caller = NativeFinancialStreamSessionV2.restore(initial, packet, expected_sha256=sha256(packet).hexdigest(),
                                                          caller_schema="test.okx.options")
    with cold:
        assert caller == b"one-working"
        assert point(cold.result()) == point(pre)
        cold.append(suffix, expected_generation=0)
        _advance(cold)
        filled = cold.result(finalize=True)
    risk = point(filled)
    assert _fills(filled) == [(10, 0, 10, -1, "10")]
    assert risk.position_lots == ((0, -3), (1, 1))
    assert risk.maintenance_margin == 34.5
    balance, = _rows(filled, "account.terminal_balances")
    assert (balance["available"], balance["reserved"]) == (80, 0)


def test_okx_cash_expiry_retires_order_and_pays_fixed_claim_after_restore():
    option = ProductProfile(0, "premium_call", 1, 1, 10, 8, 10, 10, 14, strike="100")
    definition = ProductEvent(301, "definition", (), 1, 1, 2501, 0, profile=option)
    fixing = ProductEvent(302, "fixing", (0, 8, 10, 1), 10, 12, 2501, 1, value="120")
    expiry = ProductEvent(303, "expiry_retire_orders_v1", (0, 0, 302, 1), 10, 12, 2501, 2,
                          causes=(302,), received_at=15)
    payment = ProductEvent(304, "payment", (303, 40), 16, 16, 2501, 3,
                            causes=(303,), fees=((1, 2, 123),))
    orders = (_command(40, 4, 0, 1, 1, 9, reduce_only=True),
              _command(41, 11, 0, 1, 1, 9, reduce_only=True))

    def at(horizon):
        body = option_portfolio(horizon=horizon, orders=tuple(row for row in orders if row.available_at <= horizon)).financial
        events = tuple(row for row in (definition, fixing, expiry, payment) if row.available_at <= horizon)
        return FinancialExecutionRequestV1(financial=replace(body, product_bundle=ProductBundle(events)))

    prefix, final = at(9), at(20)
    assert OKX_OPTION_EXPIRY_CAPABILITY in final.handshake.required_capabilities
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        before = owner.result()
        assert _order_state(before, 40)[:2] == (0, 1)
        balance, = _rows(before, "account.terminal_balances")
        assert (balance["available"], balance["reserved"]) == (91, 9)
        checkpoint = owner.checkpoint(caller_schema="test.okx.option-expiry", caller_state=b"working")
    cold, caller = NativeFinancialStreamSessionV2.restore(prefix, checkpoint,
        expected_sha256=sha256(checkpoint).hexdigest(), caller_schema="test.okx.option-expiry")
    with cold:
        assert caller == b"working"
        cold.append(final, expected_generation=0)
        _advance(cold)
        completed = cold.result(finalize=True)

    pending = _simulate(at(14))
    balance, = _rows(pending, "account.terminal_balances")
    assert (balance["available"], balance["reserved"], balance["payable"]) == (100, 0, 40)
    assert point(pending).position_lots == ((0, 0), (1, 1))

    for result in (completed, _simulate(final)):
        assert not _fills(result)
        assert point(result).position_lots == ((0, 0), (1, 1))
        assert point(result).maintenance_margin == 6
        balance, = _rows(result, "account.terminal_balances")
        assert (balance["available"], balance["reserved"], balance["payable"]) == (58, 0, 0)
        assert [row["count"] for row in _rows(result, "account.fees")] == [2]
        retired, = [row for row in reports(result) if row["reason"] == "PRODUCT_EXPIRY_RETIREMENT"]
        assert (retired["order_id"], retired["economic_at"], retired["received_at"]) == (40, 10, 15)
        rejected, = [row for row in reports(result) if row["order_id"] == 41]
        assert rejected["reason"] == "product is not tradable at this frontier"


@pytest.mark.parametrize("changed_mark,floor", ((True, 10000), (False, 3)))
def test_revised_mark_or_unqualified_reduction_band_cannot_authorize_admission(changed_mark, floor):
    events = (_event(301, 1, "mark", (0, 1000), reference="11"),) if changed_mark else ()
    order = _command(10, 2, 0, -1, 1, 10)
    result = _simulate(option_portfolio(orders=(order,), carry=events, floor=floor))
    assert _order_state(result, 10)[:3] == (0, 0, "Terminal")
    assert not point(result).available


@pytest.mark.parametrize("cash,expected_lots", ((45, -1), (46, -2)))
def test_qualified_option_ioc_triggers_at_100_percent_and_preserves_other_risk_unit(cash, expected_lots):
    authority = maintenance_check(event_id=51, source_id=9051, source_sequence=0,
        at=10, account=0, symbol=0, order_id=51, task_id=51, command_id=51, maximum_lots=1, limit_ticks=10)
    result = _simulate(option_portfolio(cash=cash, quotes=(_quote(1, 10, 1, 1, 10),), carry=(authority,)))
    risk = point(result)
    assert risk.position_lots == ((0, expected_lots), (1, 1))
    assert _fills(result) == ([(51, 0, 10, 1, "10")] if expected_lots == -1 else [])
    balance, = _rows(result, "account.terminal_balances")
    assert (balance["available"], balance["reserved"]) == (35 if expected_lots == -1 else 46, 0)
    assert risk.liquidation_headroom == (9.5 if expected_lots == -1 else 1.)
