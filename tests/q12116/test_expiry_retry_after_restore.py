"""A transport retry cannot post settlement twice after a detached expiry handoff."""

from dataclasses import replace

import pytest

from .test_live_product_handoff import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    NativeFinancialStreamSessionV2,
    _balances,
    _client_views,
    _first_owner,
    _metrics,
    _restore,
    _rows,
    claims,
    config,
    live_product_suffix,
    product_reference,
    product_tape,
)


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("cut", [16, 17])
@pytest.mark.parametrize("registered", [False, True])
def test_expiry_retry_before_and_after_cold_restore(cross, cut, registered):
    source, whole, plan = product_tape(cut, cross, predeclared=registered)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    root = live_product_suffix(prior, source, cut)
    tail = live_product_suffix(prior, whole, cut, new_products=not registered)

    def checkpoint(owner):
        return owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    def retry(owner):
        before = checkpoint(owner)
        # A lost transport response can be requested again for exactly the
        # last accepted input. Moving the horizon invalidates that retry.
        assert owner.append(tail, expected_generation=0) == admitted
        assert checkpoint(owner) == before
        shifted = replace(
            tail, financial=replace(tail.financial, as_of=tail.financial.as_of + 1)
        )
        with pytest.raises(ValueError, match="conflicting admission retry"):
            owner.append(shifted, expected_generation=0)
        assert checkpoint(owner) == before
        return before

    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        admitted = owner.append(tail, expected_generation=0)
        packet = retry(owner)
    with _restore(root, packet, options) as cold:
        retry(cold)
        views = _client_views(cold)
        actual = cold.result(finalize=True).with_action_fx_basis((root, tail))
    expected_views, expected = product_reference(whole, plan, cut)
    assert views == expected_views
    assert [views[at][0] for at in (20, 21, 31)] == [(0, 2), (0, 1), (0, 0)]
    settled = [
        row
        for row in _rows(actual, "account.operations")
        if row["kind"] == "PositionSettlement"
    ]
    assert len(settled) == (2 if cut == 16 else 0)
    assert claims(actual) == {2002: (5, 0, 0), 2003: (5, 0, 0)}
    assert _balances(actual) == _balances(expected)
    assert _metrics(actual) == _metrics(expected)
