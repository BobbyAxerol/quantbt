"""Basic source identity, distinct from09 replenishment/depth calibration."""
from dataclasses import replace

import pytest

from test_public_financial_orders import S, endpoint, fixture_request


def request_with_retry(*, conflicting):
    request = fixture_request(static=True)
    first = request.order_bundle.opportunities[0]
    second = replace(request.order_bundle.opportunities[1], symbol=0, side=1, lots=100,
        economic_at=12*S, available_at=12*S, received_at=12*S)
    retry = replace(first, event_id=99, source_id=199,
        economic_at=14*S if conflicting else first.economic_at,
        available_at=14*S if conflicting else first.available_at,
        received_at=14*S if conflicting else first.received_at)
    bundle = replace(request.order_bundle, instruments=request.order_bundle.instruments[:1],
        initial_risk=None, opportunities=(first, second, retry))
    return replace(request, order_bundle=bundle)


def test_changed_liquidity_identity_after_quote_replacement_cannot_refill_old_budget():
    with pytest.raises(ValueError, match="liquidity|[Dd]uplicate|source"):
        endpoint("orders").simulate(financial_request=request_with_retry(conflicting=True))


def test_exact_retry_does_not_mint_liquidity_or_duplicate_fills():
    result = endpoint("orders").simulate(financial_request=request_with_retry(conflicting=False))
    assert result.native.order_execution.original_fill_count == 2
    ids = result.native.balance_keys.reshape(-1, 2)
    values = result.native.balance_counts.reshape(-1, 7)
    assert next(int(value[0]) for key, value in zip(ids, values, strict=True) if tuple(key) == (0, 1)) == 400
    assert result.nav == 20000


def test_late_microstep_exact_retry_cannot_restore_a_superseded_budget():
    request = request_with_retry(conflicting=False)
    first, second, retry = request.order_bundle.opportunities
    second = replace(second, economic_at=first.economic_at, available_at=first.available_at,
        received_at=first.received_at, microstep=3)
    retry = replace(retry, microstep=5)
    request = replace(request, order_bundle=replace(request.order_bundle,
        opportunities=(first, second, retry)))
    result = endpoint("orders").simulate(financial_request=request)
    output = result.native.order_execution
    assert output.original_fill_count == 2
    keys, values = result.native.balance_keys.reshape(-1, 2), result.native.balance_counts.reshape(-1, 7)
    assert next(int(value[0]) for key, value in zip(keys, values, strict=True) if tuple(key) == (0, 1)) == 400
