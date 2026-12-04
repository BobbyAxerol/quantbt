"""Approved historical actual-lot funding; independent native-count oracles."""
from dataclasses import replace

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle, requires_historical_funding
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialReplayRequest,
    native_financial_module,
)
from quantbt.core.package_execution import PackageFinancial
from .funding_calendar import late_after_exit
from .support import DAY, balances, carry, price, run


def fill(identifier, lots, at):
    return FinancialOperation(identifier, identifier, "position_fill", (0, 0, lots), at, at, price="100")


def replay_request(*, retention="audit", scale=1, revised=False, final_correction=True):
    operations = (fill(1, -2, 5 * scale), fill(2, 2, 12 * scale))
    if revised:
        replacement = replace(operations[0], payload=(0, 0, -3), available_at=15*scale, revision=1)
        operations += (FinancialOperation(3, 3, "correction", (1,), 15*scale, 15*scale,
                                         revision=1, replacement=replacement),)
        if final_correction:
            replacement = replace(replacement, payload=(0, 0, -4), available_at=25*scale, revision=2)
            operations += (FinancialOperation(4, 4, "correction", (1,), 25*scale, 25*scale,
                                             revision=2, replacement=replacement),)
    events = (carry(1001, "funding_entitlement", (0, 0, -99), 10*scale,
                    available_at=20*scale, received_at=21*scale, reference="100"),
              carry(1002, "funding_payment", (1001,), 22*scale, rate="0.001"))
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("0.01"),),
        instruments=(FinancialInstrument(0, "1"),), operations=operations, as_of=30*scale,
        reporting_currency=0, fx=(price(1, age=365*DAY),), marks=(price(100, age=365*DAY),),
        opening_balances=((0, 0, (100_000, 0, 0, 0, 0, 0, 0)),),
        carry_bundle=CarryBundle(events), retention=retention)


def replay(value):
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1",
        report_level=value.retention).simulate(financial_request=value)


@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
@pytest.mark.parametrize("scale", (1, DAY))
def test_closed_current_position_retains_past_entitlement_across_sparse_clocks(retention, scale):
    result = replay(replay_request(retention=retention, scale=scale))
    assert result.native.position_lots.tolist() == [0]
    assert balances(result)[(0, 0)] == (100_020, 0, 0, 0, 0, 0, 0)
    assert result.nav == pytest.approx(1000.2, abs=1e-10)
    assert result.summary()["funding_entitlement_policy"] == "historical_actual_lots_v1"
    if retention == "audit":
        payment = next(row for row in result.native.carry_trace.reshape(-1, 9).tolist() if row[0] == 1002)
        assert payment[5:8] == [-2, 20, -99]
    elif retention == "score":
        assert result.native.carry_trace.size == 0


@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
def test_funding_before_fill_at_same_economic_timestamp_even_when_published_late(retention):
    value = replay_request(retention=retention)
    # -3 opening, +1 before the boundary, +2 exactly at the boundary: flat now.
    value = replace(value, opening_positions=((0, 0, -3, 100.0, 0),),
                    operations=(fill(1, 1, 5), fill(2, 2, 10)))
    result = replay(value)
    assert result.native.position_lots.tolist() == [0]
    assert balances(result)[(0, 0)][0] == 100_020


@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
def test_latest_known_revision_seals_lots_and_later_fill_correction_cannot_rewrite_funding(retention):
    value = replay_request(retention=retention, revised=True)
    sealed = replay(replace(value, as_of=24))
    corrected = replay(value)
    assert sealed.native.position_lots.tolist() == [-1]
    assert corrected.native.position_lots.tolist() == [-2]
    assert balances(sealed)[(0, 0)][0] == balances(corrected)[(0, 0)][0] == 100_030
    events = value.carry_bundle.events
    explicit = carry(1003, "funding_correction", (1002,), 28, rate="0.002", revision=1)
    result = replay(replace(value, carry_bundle=replace(value.carry_bundle, events=(*events, explicit))))
    assert balances(result)[(0, 0)][0] == 100_060  # .3 original + .3 explicit adjustment, not .4/.8.
    if retention == "audit":
        rows = result.native.carry_trace.reshape(-1, 9).tolist()
        assert next(row for row in rows if row[0] == 1002)[5:8] == [-3, 30, -99]
        assert next(row for row in rows if row[0] == 1003)[5:8] == [-3, 30, -99]


def test_future_fill_revision_and_payment_rate_do_not_change_prefix():
    value = replay_request(revised=True)
    operation = value.operations[-1]
    changed_op = replace(operation, replacement=replace(operation.replacement, payload=(0, 0, -100)))
    events = value.carry_bundle.events
    changed = replace(value, operations=value.operations[:-1] + (changed_op,),
        carry_bundle=replace(value.carry_bundle, events=(events[0], replace(events[1], rate="-0.9"))))
    a = replay(replace(value, as_of=21))
    b = replay(replace(changed, as_of=21))
    assert balances(a) == balances(b)
    np.testing.assert_array_equal(a.native.position_lots, b.native.position_lots)
    np.testing.assert_array_equal(a.native.carry_trace, b.native.carry_trace)
    assert a.nav == b.nav == 1000


def test_public_spot_perp_entitlement_published_after_exit_uses_actual_past_two():
    value = late_after_exit()
    before = run(replace(value, as_of=34), family="spot_perp_cash_carry")
    after = run(value, family="spot_perp_cash_carry")
    assert before.native.position_lots.tolist() == after.native.position_lots.tolist() == [0]
    assert before.nav == pytest.approx(991.8, abs=1e-10)
    assert after.nav == pytest.approx(992.0, abs=1e-10)
    assert after.native.order_execution.original_fill_count == 4
    payment = next(row for row in after.native.carry_trace.reshape(-1, 9).tolist() if row[0] == 20_012)
    assert payment[5:8] == [-2, 20, 10]


def test_duplicate_payment_and_correction_deliveries_never_post_twice():
    value = replay_request(revised=True)
    events = value.carry_bundle.events
    correction = carry(1003, "funding_correction", (1002,), 28, rate="0.002", revision=1)
    result = replay(replace(value, carry_bundle=replace(value.carry_bundle,
        events=(*events, events[-1], correction, correction))))
    assert balances(result)[(0, 0)][0] == 100_060
    assert len([row for row in result.native.carry_trace.reshape(-1, 9) if row[0] == 1002]) == 1
    assert len([row for row in result.native.carry_trace.reshape(-1, 9) if row[0] == 1003]) == 1


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("rate,count", (("0.001", 20), ("-0.001", -20), ("0", 0)))
def test_historical_long_short_signed_or_explicit_zero_payment(side, rate, count):
    value = replay_request()
    operations = (fill(1, side * 2, 5), fill(2, -side * 2, 12))
    events = value.carry_bundle.events
    result = replay(replace(value, operations=operations,
        carry_bundle=replace(value.carry_bundle, events=(events[0], replace(events[1], rate=rate)))))
    assert balances(result)[(0, 0)][0] == 100_000 - side * count
    assert result.native.position_lots.tolist() == [0]


def test_unqualified_late_financial_fill_or_payment_before_entitlement_fails_closed():
    value = replay_request()
    late_fill = replace(value.operations[0], available_at=15)
    with pytest.raises(ValueError, match="local economic fill clock"):
        replay(replace(value, operations=(late_fill, value.operations[1])))
    events = value.carry_bundle.events
    early_payment = replace(events[1], economic_at=18, available_at=18, received_at=18)
    with pytest.raises(ValueError, match="missing funding entitlement"):
        replay(replace(value, carry_bundle=replace(value.carry_bundle, events=(events[0], early_payment))))


def test_old_wheel_rejects_history_requirement_in_shared_carry_input(monkeypatch):
    import _quantbt_native as native
    value = replay_request()
    monkeypatch.delattr(native, "FUNDING_ENTITLEMENT_HISTORY_SCHEMA_VERSION", raising=False)
    with pytest.raises(RuntimeError, match="historical funding entitlement v1"):
        native_financial_module(value)
    assert requires_historical_funding(value.carry_bundle)
    assert not requires_historical_funding(None)


def test_funding_entitlement_cannot_be_invented_by_an_endogenous_package_node():
    value = replay_request()
    with pytest.raises(ValueError, match="event.kind"):
        PackageFinancial(node_id=1, event=value.carry_bundle.events[0])
