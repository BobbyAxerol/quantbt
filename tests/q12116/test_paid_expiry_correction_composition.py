"""Carry correction authority for paid expiry claims across a detached owner."""

from dataclasses import replace

import pytest

from .test_expiry_correction_composition import (
    CALLER_BYTES, CALLER_SCHEMA, FX_CLOCKS, NativeFinancialStreamSessionV2,
    _balances, _first_owner, _metrics, _restore, _rows, assert_foreign_outcomes,
    claims, config, correction_reference, correction_suffix, foreign_claim_batch, known_book,
)
from .test_imported_cumulative_order_handoff import retain_terminal_history


def paid_expiry_tape(cross, hedged, explicit, *, mixed=False, early=False):
    cut = 17 if early else 19

    def request(horizon):
        source, plan = foreign_claim_batch(37, cross=cross, hedged=hedged)
        data = source.financial
        amounts = {2004: 2 if mixed else 5, 2005: 5, 2052: 2 if mixed else 5, 2053: 5}
        events = []
        for row in data.product_bundle.events:
            if row.event_id in amounts:
                row = replace(row, payload=(row.payload[0], amounts[row.event_id]))
            if early and row.event_id == 2005:
                row = replace(row, economic_at=17, available_at=17)
            if row.available_at <= horizon:
                events.append(row)
        source = replace(source, financial=replace(data, as_of=horizon,
            product_bundle=replace(data.product_bundle, events=tuple(events)),
            operations=tuple(row for row in data.operations if row.available_at <= horizon),
            carry_bundle=replace(data.carry_bundle, events=tuple(row for row in data.carry_bundle.events
                                                                if row.available_at <= horizon)),
            order_bundle=replace(data.order_bundle, recorded_reports=tuple(row for row in data.order_bundle.recorded_reports
                                                                           if row.available_at <= horizon))))
        return retain_terminal_history(source) if explicit else source, plan

    source, plan = request(cut)
    whole, _ = request(37)
    return source, whole, plan, cut


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('hedged', (False, True), ids=('same-side', 'hedged'))
@pytest.mark.parametrize('explicit', (False, True), ids=('automatic', 'explicit'))
def test_paid_expiry_reopens_only_the_original_claims(cross, hedged, explicit):
    source, whole, plan, cut = paid_expiry_tape(cross, hedged, explicit)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    assert claims(prior) == {2002: (5, 0, 0), 2003: (-5 if hedged else 5, 0, 0)}
    options = config(prior, plan)
    root, middle, tail = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20, 37))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert known_book(owner, cut) == {}
        assert _balances(owner.result()) == _balances(prior)
        assert claims(owner.result()) == (claims(prior) if explicit else {})
        owner.append(middle, expected_generation=0)
        first = known_book(owner, cut)
        assert claims(owner.result()) == {2002: (0, -5, 1), 2003: (-10, -5, 1) if hedged else (10, 5, 1)}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        remaining = known_book(owner, 20)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        final = owner.result(finalize=True).with_action_fx_basis((root, middle, tail))
    views, expected = correction_reference(whole, plan, cut)
    assert first | remaining == views
    assert _balances(final) == _balances(expected) and _metrics(final) == _metrics(expected)
    assert claims(final) == claims(expected)
    assert_foreign_outcomes(final, horizon=37, hedged=hedged)
    rows = [row for row in _rows(final, 'account.operations') if row['parent_row'] is None]
    revisions = [(row['settlement_id'], row['previous_remaining'], row['revised_remaining'])
                 for row in rows if row['kind'] == 'ModeledSettlementRevisionV3']
    assert revisions == [(2002, 0, -5), (2003, 0, -5 if hedged else 5)]
    assert not any(row['kind'] == 'PositionSettlement' for row in rows)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_mixed_paid_and_unpaid_claims_keep_separate_opening_liabilities(cross):
    source, whole, plan, cut = paid_expiry_tape(cross, True, False, mixed=True)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    assert claims(prior) == {2002: (5, 3, 0), 2003: (-5, 0, 0)}
    root, mid, tail = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20, 37))
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        assert known_book(owner, cut) == {}
        assert claims(owner.result()) == {2002: (5, 3, 0)}
        owner.append(mid, expected_generation=0)
        first = known_book(owner, cut)
        assert claims(owner.result()) == {2002: (0, -2, 1), 2003: (-10, -5, 1)}
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        second = known_book(owner, 20)
        final = owner.result(finalize=True).with_action_fx_basis((root, mid, tail))
    views, expected = correction_reference(whole, plan, cut)
    assert first | second == views
    assert_foreign_outcomes(final, horizon=37, hedged=True)
    assert _balances(final) == _balances(expected) and _metrics(final) == _metrics(expected)


def test_unopened_paid_claims_survive_a_second_detachment():
    source, whole, plan, cut = paid_expiry_tape(True, False, False, early=True)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    early = correction_suffix(prior, whole, cut, 18, False)
    with NativeFinancialStreamSessionV2(early, **config(prior, plan)) as owner:
        first = known_book(owner, cut)
        intermediate = owner.result(finalize=True).with_action_fx_basis((early,))
    assert not claims(intermediate)
    root, mid, tail = (correction_suffix(intermediate, whole, 18, at, False) for at in (18, 20, 37))
    options = config(intermediate, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert known_book(owner, 18) == {}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(mid, expected_generation=0)
        second = known_book(owner, 18)
        assert claims(owner.result()) == {2002: (0, -5, 1), 2003: (10, 5, 1)}
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        third = known_book(owner, 20)
        final = owner.result(finalize=True).with_action_fx_basis((root, mid, tail))
    views, expected = correction_reference(whole, plan, cut)
    assert first | second | third == views
    assert _balances(final) == _balances(expected) and _metrics(final) == _metrics(expected)
    assert_foreign_outcomes(final, horizon=37)


@pytest.mark.parametrize('invalid', ('missing-authority', 'early-payment'))
def test_dormant_claim_cannot_post_without_its_atomic_revision(invalid):
    source, whole, plan, cut = paid_expiry_tape(True, True, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, mid = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20))
    finance = mid.financial
    if invalid == 'missing-authority':
        events = tuple(row for row in finance.product_bundle.events if row.event_id != 2051)
        bad = replace(finance, product_bundle=replace(finance.product_bundle, events=events))
        reason = 'execution after the imported native product trading boundary|UnsupportedCorrection'
    else:
        payment = next(row for row in whole.financial.product_bundle.events if row.event_id == 2052)
        payment = replace(payment, economic_at=20, available_at=20, payload=(2002, 1))
        bad = replace(finance, product_bundle=replace(finance.product_bundle, events=(payment,)),
                      order_bundle=replace(finance.order_bundle, recorded_reports=()))
        reason = 'imported product settlement overpayment'
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        assert known_book(owner, cut) == {}
        previous = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        state = owner.state()
        with pytest.raises(ValueError, match=reason):
            owner.append(replace(mid, financial=bad), expected_generation=0)
        assert owner.state() == state and claims(owner.result()) == {}
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == previous
        owner.append(mid, expected_generation=0)
        known_book(owner, cut)
        assert claims(owner.result()) == {2002: (0, -5, 1), 2003: (-10, -5, 1)}
