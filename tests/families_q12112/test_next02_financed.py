"""Two financed spot routes with literal money, debt and hold oracles."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialCurrency
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee, OrderExecutionScheduledCommand
from quantbt.core.package_execution import PackageFinancial, PackagePlan, PackageResource, PackageTrade
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.q12116.test_physical_action_durable_receipts import _advance

from .support import balances, carry, command, family_spec, opportunity, price, request, run, spot


def _wallet(available, *, held=0, principal=0, interest=0):
    return available, held, 0, principal, interest, 0, 0


def _financial(node, kind, fields, *, at=0):
    return PackageFinancial(node_id=node, event=carry(30_000 + node, kind, fields), not_before=at)


def _term(identifier, currency, cap, *, rate="0.01", at=0):
    return carry(identifier, "borrow_terms", (0, currency, 10, 0, cap, 0, 1000), at, rate=rate)


def _fee(currency, basis="quote_notional"):
    return OrderExecutionFee(currency=currency, basis=basis, rate="0.01", minimum_count=0)


def _tracked_request(plans, bindings, tape, events, fx, caps, *, opening, scheduled=(), as_of=12):
    profile = RiskProfile(account=0, profile_id=28, revision=1, effective_at=0, available_at=0,
                          maximum_age_ns=1000, method="gross",
                          collateral=tuple(CollateralSchedule(currency, (CollateralTier(None, 1.0),))
                                           for currency in range(len(fx))),
                          margin=MarginParameters(0.2, 0.1))
    initial_risk = RiskRequest(frame=RiskFrame(0, 0, fx, ()), profiles=(profile,))
    value = request(plans, bindings, tape, as_of=as_of, fx=fx, opening_balances=opening,
                    currencies=len(caps),
                    carry_bundle=CarryBundle(tuple(events)),
                    risk_request=replace(initial_risk, frame=replace(initial_risk.frame, as_of=as_of)))
    return replace(value, currencies=tuple(FinancialCurrency("0.01", principal_limit=cap) for cap in caps),
                   order_bundle=replace(value.order_bundle, initial_risk=initial_risk, scheduled_commands=scheduled))


def _plan(identifier, nodes, *, starts=2):
    return PackagePlan(package_id=identifier, account=0, profile_revision=1, starts_at=starts,
                       deadline_at=20, policy="sequential", locus="native", nodes=tuple(nodes))


def financed_pair_request(*, repay=True, competing=False, pending_cancel=False, as_of=12):
    bindings = (spot(0, 1, 0, fees=(_fee(0),)), spot(1, 2, 0, fees=(_fee(0),)))
    nodes = [
        _financial(1, "borrow", (0, 0, 20_000)),
        _financial(2, "borrow", (0, 2, 1_000)),
        PackageTrade(node_id=3, after=(1,), command=command(0, 0, 1, 2_000, price=10)),
        PackageTrade(node_id=4, not_before=4,
                     command=command(1, 1, -1, 1_000, price=20, tif="gtc" if pending_cancel else "ioc"),
                     after=(2,), resource=PackageResource(from_node=2, account=0, currency=2, maximum_count=1_000)),
        PackageTrade(node_id=5, not_before=12, command=command(2, 0, -1, 2_000, price=10)),
        PackageTrade(node_id=6, not_before=12, command=command(3, 1, 1, 615, price=20)),
        _financial(7, "accrue", (0, 0, 0)),
        _financial(8, "accrue", (0, 2, 0)),
    ]
    if repay:
        nodes.extend((_financial(9, "repay", (0, 0, 20_300, 1, 0)),
                      _financial(10, "repay", (0, 2, 1_015, 1, 0))))
    plans = [_plan(1, nodes)]
    if competing:
        plans.extend((_plan(2, (_financial(11, "borrow", (0, 0, 1)),), starts=7),
                      _plan(3, (_financial(12, "borrow", (0, 2, 1)),), starts=7)))
    events = (_term(21_000, 0, 20_000), _term(21_001, 2, 1_000),
              _term(21_002, 0, 20_000, at=7, rate="0.02"), _term(21_003, 2, 1_000, at=7, rate="0.02"))
    tape = (opportunity(0, 0, 1, 3, 10, 2_000), opportunity(1, 1, -1, 3, 20, 600),
            opportunity(2, 0, -1, 11, 10, 2_000), opportunity(3, 1, 1, 11, 20, 615))
    scheduled = ()
    if pending_cancel:
        scheduled = (OrderExecutionScheduledCommand(
            command=OrderExecutionCommand(command_id=91, order_id=200_000, action="cancel"),
            event_id=22_001, source_id=22_001, source_sequence=0, economic_at=5, available_at=5, received_at=5,
        ),)
    return _tracked_request(plans, bindings, tape, events, (price(1), price(10), price(20)),
                            (20_000, 0, 1_000), opening=((0, 0, _wallet(100_000)),),
                            scheduled=scheduled, as_of=as_of)


def financed_triangle_request():
    bindings = (spot(0, 0, 1, fees=(_fee(1),)), spot(1, 1, 2, fees=(_fee(2),)),
                spot(2, 0, 2, fees=(_fee(0, "base_quantity"),)))
    nodes = (
        _financial(1, "borrow", (0, 0, 10_000)),
        _financial(2, "borrow", (0, 1, 2_000)),
        PackageTrade(node_id=3, not_before=4, command=command(0, 1, -1, 2_000, price=2, tif="ioc"),
                     after=(2,), resource=PackageResource(from_node=2, account=0, currency=1, maximum_count=2_000)),
        PackageTrade(node_id=4, not_before=6, command=command(1, 0, -1, 10_000, price=2),
                     after=(1,), resource=PackageResource(from_node=1, account=0, currency=0, maximum_count=10_000)),
        PackageTrade(node_id=5, not_before=8, command=command(2, 2, 1, 10_300, price=4)),
        _financial(6, "repay", (0, 0, 10_100, 1, 0), at=12),
        _financial(7, "repay", (0, 1, 2_020, 1, 0), at=12),
    )
    events = (_term(21_000, 0, 10_000), _term(21_001, 1, 2_000))
    tape = (opportunity(0, 1, -1, 3, 2, 1_200), opportunity(1, 0, -1, 6, 2, 10_000),
            opportunity(2, 2, 1, 8, 4, 10_300))
    return _tracked_request((_plan(1, nodes),), bindings, tape, events,
                            (price(1), price(0.5), price(0.25)), (10_000, 2_000, 0),
                            opening=((0, 2, _wallet(404_000)),))


def _fills(result):
    execution = result.native.order_execution
    return [(int(time[0]), int(key[0]), int(side) * int(lots))
            for time, key, side, lots in zip(execution.report_times.reshape(-1, 3),
                                             execution.report_keys.reshape(-1, 2), execution.report_sides,
                                             execution.report_fill_delta_lots, strict=True) if lots]


def test_two_financed_spot_legs_keep_debt_separate_until_repaid():
    entry = run(financed_pair_request(as_of=5), family="stat_arb_pair")
    assert balances(entry)[(0, 0)] == _wallet(111_680, principal=20_000)
    assert balances(entry)[(0, 2)] == _wallet(400, principal=1_000)
    assert _fills(entry) == [(3, 0, 2_000), (4, 1, -600)]

    unpaid = run(financed_pair_request(repay=False), family="stat_arb_pair")
    # Two five-ns intervals at 1% and 2% per ten ns give 3 Q and .15 B interest.
    assert balances(unpaid)[(0, 0)] == _wallet(119_057, principal=20_000, interest=300)
    assert balances(unpaid)[(0, 2)] == _wallet(1_015, principal=1_000, interest=15)

    value = financed_pair_request()
    actual = run(value, family="stat_arb_pair")
    wallet = balances(actual)
    assert wallet[(0, 0)] == _wallet(98_757)
    assert wallet.get((0, 1), _wallet(0)) == wallet.get((0, 2), _wallet(0)) == _wallet(0)
    assert actual.nav == pytest.approx(987.57)
    assert _fills(actual) == [(3, 0, 2_000), (4, 1, -600), (12, 0, -2_000), (12, 1, 615)]
    portfolio = QuantBTEndpoint.portfolio(financial_family=family_spec(value, "stat_arb_pair"),
                                          accounting_backend="native_currency_v1", backend="rust")
    assert balances(portfolio.simulate(financial_request=value)) == balances(actual)


def test_same_clock_competing_packages_cannot_exceed_either_credit_limit():
    control = run(financed_pair_request(as_of=8), family="stat_arb_pair")
    result = run(financed_pair_request(competing=True, as_of=8), family="stat_arb_pair")
    assert balances(result) == balances(control)
    assert balances(result)[(0, 0)] == _wallet(111_680, principal=20_000, interest=100)
    assert balances(result)[(0, 2)] == _wallet(400, principal=1_000, interest=5)
    assert _fills(result) == [(3, 0, 2_000), (4, 1, -600)]
    legs = result.summary()["packages"]["legs"]
    assert [row["actor_known_disposition"] for row in legs if row["package_id"] in (2, 3)] == [
        "REJECTED_OR_UNFILLED", "REJECTED_OR_UNFILLED",
    ]


@pytest.mark.parametrize("currency,cap", ((0, 19_999), (2, 999)))
def test_one_quantum_loan_shortfall_stops_dependent_spot_trades(currency, cap):
    value = financed_pair_request(as_of=5)
    limited = tuple(replace(spec, principal_limit=cap) if index == currency else spec
                    for index, spec in enumerate(value.currencies))
    result = run(replace(value, currencies=limited), family="stat_arb_pair")
    wallet = balances(result)
    assert wallet.get((0, currency), _wallet(0))[3] == 0
    # A committed first loan remains debt if the second loan is refused.
    assert wallet[(0, 0)][3] == (20_000 if currency == 2 else 0)
    assert _fills(result) == []


def test_borrowed_inventory_hold_releases_at_effective_cancel():
    before = run(financed_pair_request(pending_cancel=True, as_of=6), family="stat_arb_pair")
    after = run(financed_pair_request(pending_cancel=True, as_of=7), family="stat_arb_pair")
    assert balances(before)[(0, 2)] == _wallet(0, held=400, principal=1_000)
    assert balances(after)[(0, 2)] == _wallet(400, principal=1_000, interest=5)
    assert _fills(after) == _fills(before) == [(3, 0, 2_000), (4, 1, -600)]


def test_triangle_finances_two_assets_before_their_trade_proceeds_exist():
    result = run(financed_triangle_request(), family="triangular")
    assert _fills(result) == [(4, 1, -1_200), (6, 0, -10_000), (8, 2, 10_300)]
    assert balances(result) == {(0, 0): _wallet(97), (0, 1): _wallet(18_580), (0, 2): _wallet(365_176)}
    assert result.nav == pytest.approx(1006.81)


@pytest.mark.parametrize("restore", (False, True))
def test_financed_pair_continues_from_receipted_debt_without_rebooking(restore):
    value = replace(financed_pair_request(), risk_request=None)
    orders = value.order_bundle
    prefix = replace(value, as_of=10,
                     order_bundle=replace(orders, opportunities=orders.opportunities[:2]))
    root = FinancialExecutionRequestV1(financial=audited(prefix))
    full = FinancialExecutionRequestV1(financial=audited(value))

    def advance(owner):
        owner.append(full, expected_generation=0)
        _advance(owner)
        return owner.result(finalize=True)

    with NativeFinancialStreamSessionV2(root) as stream:
        _advance(stream)
        assert balances(stream.result())[(0, 2)] == _wallet(400, principal=1_000, interest=5)
        if restore:
            checkpoint = stream.checkpoint(caller_schema="next02.finance.v1", caller_state=b"before-repay")
        else:
            resumed = advance(stream)
    if restore:
        restored, caller = NativeFinancialStreamSessionV2.restore(
            root, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema="next02.finance.v1",
        )
        with restored:
            assert caller == b"before-repay"
            resumed = advance(restored)
    fresh = run(value, family="stat_arb_pair")
    assert balances(resumed) == balances(fresh)
    assert _fills(resumed) == _fills(fresh)
