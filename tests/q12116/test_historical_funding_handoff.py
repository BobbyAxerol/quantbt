"""Late funding measures original inventory at the economic timestamp."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_hedge import funding_entitlement_by_side, hedge_order_sides, position_fill_by_side
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1

from .test_predeclared_funding_handoff import (
    CALLER_BYTES, CALLER_SCHEMA, NativeFinancialStreamSessionV2, _actions, _balances, _client_views,
    _first_owner, _metrics, _restore, _rows, at_horizon, config, funding_suffix, funding_tape,
    reference, submitted_clocks, with_financial,
)


def historical_tape(cut, cross, *, economic_at=3, predeclared=False):
    _, template, plan = funding_tape(cut, cross)
    data = template.financial
    entitlement, payment, correction = data.carry_bundle.events
    events = (
        replace(entitlement, economic_at=economic_at, available_at=25, received_at=25),
        replace(payment, economic_at=26, available_at=26),
        replace(correction, economic_at=27, available_at=27),
    )
    whole = with_financial(template, replace(data, carry_bundle=replace(data.carry_bundle, events=events)))
    source = at_horizon(whole, cut)
    if not predeclared:
        source = replace(source, financial=replace(source.financial, carry_bundle=replace(data.carry_bundle, events=())))
    return source, whole, plan


def historical_requests(cut, cross, *, economic_at=3, predeclared=False):
    source, whole, plan = historical_tape(cut, cross, economic_at=economic_at, predeclared=predeclared)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root = funding_suffix(prior, source, cut)
    tail = funding_suffix(prior, whole, cut, new_funding=not predeclared)
    return prior, root, tail, whole, plan


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize(('cut', 'economic_at', 'predeclared'), (
    (23, 3, False), (23, 3, True), (8, 8, False),
), ids=('learned-after-cut', 'registered-before-cut', 'same-time-as-close'))
def test_delayed_entitlement_uses_historical_lots_after_detaching(cross, cut, economic_at, predeclared):
    prior, root, tail, whole, plan = historical_requests(cut, cross, economic_at=economic_at, predeclared=predeclared)
    views, expected = reference(whole, plan, cut)
    assert not any(row['account'] == 0 and row['lots'] for row in _rows(prior, 'account.terminal_positions'))
    options = config(prior, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        assert _balances(owner.result()) == _balances(prior)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        assert _client_views(owner) == views
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == int(cut == 8)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
    entitlement, = _rows(result, 'carry.entitlements')
    payment, = _rows(result, 'carry.funding_payments')
    assert (entitlement['lots'], payment['amount'], payment['revision']) == (1, -2, 1)
    assert _balances(result) == _balances(expected) == {(0, 0): (106, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == [33, 31]
    assert _metrics(result) == _metrics(expected)
    assert [_metrics(result)[key] for key in ('closed_count', 'net_pnl', 'allocated_funding_cost', 'win_rate')] == [2, -2, 2, .5]
    assert submitted_clocks(result, {1001, 1002, 1003}) == submitted_clocks(expected, {1001, 1002, 1003})


def test_registered_late_funding_keeps_original_history_through_two_detachments():
    first_cut, second_cut = 8, 23
    source, whole, plan = historical_tape(first_cut, True, economic_at=8, predeclared=True)
    initial = _first_owner(source, plan).with_action_fx_basis((source,))
    first_suffix = funding_suffix(initial, at_horizon(whole, second_cut), first_cut)
    with NativeFinancialStreamSessionV2(first_suffix, **config(initial, plan)) as owner:
        early = _client_views(owner)
        middle = owner.result(finalize=True).with_action_fx_basis((first_suffix,))
    assert not any(row['lots'] for row in _rows(middle, 'account.terminal_positions'))
    final_suffix = funding_suffix(middle, whole, second_cut)
    with NativeFinancialStreamSessionV2(final_suffix, **config(middle, plan)) as owner:
        late = _client_views(owner)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = owner.result(finalize=True).with_action_fx_basis((final_suffix,))
    expected_views, expected = reference(whole, plan, first_cut)
    assert early | late == expected_views
    assert _balances(result) == _balances(expected) == {(0, 0): (106, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    assert _metrics(result) == _metrics(expected)
    entitlement, = _rows(result, 'carry.entitlements')
    assert entitlement['lots'] == 1


@pytest.mark.parametrize("cross", (False, True), ids=("isolated", "pooled-cross"))
def test_named_close_funding_fixing_keeps_its_cutoff_through_detach_and_restore(cross):
    first_cut, second_cut = 8, 23
    _, whole, plan = historical_tape(first_cut, cross, economic_at=first_cut, predeclared=True)
    data = whole.financial
    close, = [row for row in data.order_bundle.recorded_reports if row.event_id == 310]
    assert close.economic_at == first_cut and close.operation.payload[-1] == -1
    fixing, payment, revision = data.carry_bundle.events
    events = (replace(fixing, causes=(close.event_id,)), payment, revision)
    whole = with_financial(whole, replace(data, carry_bundle=replace(data.carry_bundle, events=events)))
    source = at_horizon(whole, first_cut)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root = funding_suffix(prior, source, first_cut)
    middle_request = funding_suffix(prior, at_horizon(whole, second_cut), first_cut)
    tail = funding_suffix(prior, whole, first_cut)
    options = config(prior, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        owner.append(tail, expected_generation=0)
        _client_views(owner)
        warm = owner.result(finalize=True).with_action_fx_basis((root, tail))
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        _client_views(owner)
        cold = owner.result(finalize=True).with_action_fx_basis((root, tail))
    with NativeFinancialStreamSessionV2(middle_request, **options) as owner:
        _client_views(owner)
        middle = owner.result(finalize=True).with_action_fx_basis((middle_request,))
    last_request = funding_suffix(middle, whole, second_cut)
    with NativeFinancialStreamSessionV2(last_request, **config(middle, plan)) as owner:
        _client_views(owner)
        twice = owner.result(finalize=True).with_action_fx_basis((last_request,))

    _, direct = reference(whole, plan, first_cut)
    for result in (direct, warm, cold, twice):
        entitlement, = _rows(result, "carry.entitlements")
        assert (entitlement["lots"], entitlement["paid"]) == (0, True)
        assert _rows(result, "carry.funding_payments") == [
            dict(payment_id=1002, entitlement=1001, amount=0, revision=1),
        ]
        assert not any(row.get("channel") == "Funding" for row in _rows(result, "account.operations"))
        assert _balances(result) == {(0, 0): (108, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
        assert _metrics(result)["net_pnl"] == 0


@pytest.mark.parametrize("cross", (False, True), ids=("isolated", "pooled-cross"))
def test_unpaid_import_keeps_the_original_fixing_clock(cross):
    cut = 6
    source, whole, plan = funding_tape(cut, cross, predeclared=False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root = funding_suffix(prior, source, cut)

    def tail(economic_at):
        data = whole.financial
        fixing, payment, revision = data.carry_bundle.events
        modified = with_financial(whole, replace(data, carry_bundle=replace(data.carry_bundle,
            events=(fixing, replace(payment, economic_at=economic_at), revision))))
        return funding_suffix(prior, modified, cut, new_funding=True)

    options = config(prior, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        _client_views(owner)
        snapshot = owner.state()
        with pytest.raises(ValueError, match="payment economic clock precedes its fixing"):
            owner.append(tail(2), expected_generation=0)
        assert owner.state() == snapshot
        with pytest.raises(ValueError, match="imported funding payment predates its physical owner"):
            owner.append(tail(5), expected_generation=0)
        assert owner.state() == snapshot
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    # V6 keeps economic operations within their physical owner lifetime.
    # Availability and the client receipt can come later.
    for economic_at in (6, 24):
        valid = tail(economic_at)
        with _restore(root, packet, options) as owner:
            owner.append(valid, expected_generation=0)
            _client_views(owner)
            result = owner.result(finalize=True).with_action_fx_basis((root, valid))
        assert _balances(result) == {(0, 0): (106, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
        payment, = _rows(result, "carry.funding_payments")
        assert (payment["amount"], payment["revision"]) == (-2, 1)
        bill, = [row for row in _rows(result, "account.operations")
                 if row.get("channel") == "Funding" and row["correlation_id"] == 1002]
        assert (bill["economic_at"], bill["available_at"], bill["count"]) == (economic_at, 24, -1)


def _causal_tape(horizon, *, availability, caused, hedge, unproved=False):
    settlement = 0 if hedge else 1
    operations = tuple(
        position_fill_by_side(operation_id=identity, source_event_id=identity, account=0, instrument=0,
            position_side='long', lots=lots, economic_at=at, available_at=at, price='100')
        if hedge else FinancialOperation(identity, identity, 'position_fill', (0, 0, lots), at, at, price='100')
        for identity, at, lots in ((99, 1, 3), (101, 5, 2), (102, 5, 1), (103, 6, 4))
    )
    events = ()
    if hedge:
        operations = (operations[0], position_fill_by_side(operation_id=100, source_event_id=100,
            account=0, instrument=0, position_side='short', lots=-2, economic_at=2, available_at=2,
            price='100'), *operations[1:])
        events += (hedge_order_sides(account=0, symbol=0, started_at=0),)
    else:
        original = operations[1]
        # Both revisions arrive after the causal prefix, even at the same clock.
        same_clock = FinancialOperation(104, original.source_event_id, 'correction',
            (original.operation_id,), 5, 5, revision=1,
            replacement=replace(original, payload=(0, 0, 3), revision=1))
        later = FinancialOperation(105, original.source_event_id, 'correction',
            (original.operation_id,), 6, 6, revision=2,
            replacement=replace(original, payload=(0, 0, 4), available_at=6, revision=2))
        operations = (*operations[:3], same_clock, operations[3], later)
        events += (CarryEvent(301, 'fx', (1, 100), 7, 7, 301, 0, reference='3', revision=2),)
    if unproved:
        events += (CarryEvent(300, 'funding_estimate', (0, 0), 5, 6, 300, 0, rate='0.02'),)
    causes = (300,) if unproved else (101,) if caused else ()
    entitlement = CarryEvent(201, 'funding_entitlement', (0, 0, 5), 5, availability, 302, 0,
        reference='100', received_at=availability, causes=causes)
    if hedge:
        entitlement = funding_entitlement_by_side(entitlement, 'long')
    payment = CarryEvent(202, 'funding_payment', (201,), 8, 8, 302, 1, rate='0.01',
        received_at=9, causes=(201,))
    events += (entitlement, payment)
    if not hedge:
        events += (CarryEvent(203, 'funding_correction', (202,), 9, 9, 302, 2, rate='0.02',
            received_at=10, causes=(202,), revision=1),)
    def price(value):
        return FinancialPrice(value, 0, 0, revision=1, maximum_age_ns=100)
    request = FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency('1'),) * (settlement + 1),
        instruments=(FinancialInstrument(settlement, '1'),), operations=operations,
        as_of=horizon, reporting_currency=0, fx=(price(1.),) if hedge else (price(1.), price(2.)),
        marks=(price(100.),), opening_balances=((0, settlement, (1000, 0, 0, 0, 0, 0, 0)),),
        retention='audit', admission='recorded_fact',
        carry_bundle=CarryBundle(tuple(row for row in events if row.available_at <= horizon)))
    return FinancialExecutionRequestV1(financial=FinancialAuditedReplayRequestV2.from_financial(request,
        audit_plan=FinancialAuditPlanV1(opening_at=0, maximum_operations=128, maximum_cash_postings=512,
            maximum_position_postings=512, maximum_state_cells=512, maximum_auxiliary_rows=1024)))


@pytest.mark.parametrize('hedge', (False, True), ids=('net-fx-correction', 'hedge-long'))
@pytest.mark.parametrize('caused,lots', ((True, 5), (False, 3)), ids=('after-named-fill', 'boundary-first'))
def test_funding_fixing_retains_causal_lots_when_observed_late(caused, lots, hedge):
    def request(horizon, *, availability=7):
        return _causal_tape(horizon, availability=availability, caused=caused, hedge=hedge)

    prefix, paid, final = (request(horizon) for horizon in (6, 8, 10))
    before_schema = 'test.funding.causal-fixing'
    with NativeFinancialStreamSessionV2(prefix) as owner:
        assert owner.advance_orders() is None
        assert _rows(owner.result(), 'carry.funding_payments') == []
        before = owner.checkpoint(caller_schema=before_schema, caller_state=b'before fixing publication')
        owner.append(paid, expected_generation=0)
        assert owner.advance_orders() is None
        assert _rows(owner.result(), 'carry.funding_payments') == [
            dict(payment_id=202, entitlement=201, amount=-lots, revision=0),
        ]
    cold, state = NativeFinancialStreamSessionV2.restore(prefix, before,
        expected_sha256=sha256(before).hexdigest(), caller_schema=before_schema)
    with cold:
        assert state == b'before fixing publication'
        cold.append(paid, expected_generation=0)
        assert cold.advance_orders() is None
        assert [row['amount'] for row in _rows(cold.result(), 'carry.funding_payments')] == [-lots]
        after = cold.checkpoint(caller_schema=before_schema, caller_state=b'payment booked')
    resumed, state = NativeFinancialStreamSessionV2.restore(prefix, after,
        expected_sha256=sha256(after).hexdigest(), caller_schema=before_schema)
    with resumed:
        assert state == b'payment booked'
        resumed.append(final, expected_generation=1)
        assert resumed.advance_orders() is None
        cold_final = resumed.result(finalize=True)

    immediate, delayed = (QuantBTEndpoint.fill_replay(accounting_backend='native_currency_v1',
        report_level='audit').simulate(financial_request=value) for value in (request(10, availability=5), final))
    revision = 0 if hedge else 1
    for result in (immediate, delayed, cold_final):
        fixing, = _rows(result, 'carry.entitlements')
        assert (fixing['lots'], fixing['paid']) == (lots, True)
        assert _rows(result, 'carry.funding_payments') == [
            dict(payment_id=202, entitlement=201, amount=-lots * (1 + revision), revision=revision),
        ]
        assert [op['count'] for op in _rows(result, 'account.operations')
                if op.get('channel') == 'Funding'] == [-lots] * (1 + revision)
        wallet, = _rows(result, 'account.terminal_balances')
        assert wallet['available'] == 1000 - lots * (1 + revision)
        positions = _rows(result, 'account.terminal_positions')
        assert sorted(row['lots'] for row in positions) == ([-2, 10] if hedge else [12])
        assert result.nav == wallet['available'] * (1 if hedge else 3)


def test_late_funding_refuses_a_same_economic_cause_without_fixing_clock_proof():
    request = _causal_tape(10, availability=7, caused=True, hedge=False, unproved=True)
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend='native_currency_v1', report_level='audit')
    with pytest.raises(ValueError, match='proved same-clock causal history'):
        endpoint.simulate(financial_request=request)


@pytest.mark.parametrize("hedge", (False, True), ids=("net", "hedge"))
def test_payment_economic_clock_cannot_precede_a_late_fixing(hedge):
    def request(horizon, pay_at):
        typed = _causal_tape(horizon, availability=7, caused=True, hedge=hedge)
        carry = typed.financial.carry_bundle
        rows = tuple(replace(row, economic_at=pay_at) if row.event_id == 202 else row
                     for row in carry.events if row.event_id != 203)
        return with_financial(typed, replace(typed.financial, carry_bundle=replace(carry, events=rows)))

    bad = request(8, 4)
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    invalid = "payment must cite its exact fixing" if hedge else "payment economic clock precedes its fixing"
    with pytest.raises(ValueError, match=invalid):
        endpoint.simulate(financial_request=bad)

    prefix = request(7, 4)
    with NativeFinancialStreamSessionV2(prefix) as owner:
        assert owner.advance_orders() is None
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    for pay_at in (5, 6, 8):
        cold, state = NativeFinancialStreamSessionV2.restore(prefix, packet,
            expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA)
        with cold:
            assert state == CALLER_BYTES
            before = cold.state()
            with pytest.raises(ValueError, match=invalid):
                cold.append(bad, expected_generation=0)
            assert cold.state() == before
            assert _rows(cold.result(), "carry.funding_payments") == []
            cold.append(request(8, pay_at), expected_generation=0)
            assert cold.advance_orders() is None
            result = cold.result(finalize=True)
        wallet, = _rows(result, "account.terminal_balances")
        assert wallet["available"] == 995
        bill, = [row for row in _rows(result, "account.operations") if row.get("channel") == "Funding"]
        assert (bill["economic_at"], bill["available_at"], bill["count"]) == (pay_at, 8, -5)
