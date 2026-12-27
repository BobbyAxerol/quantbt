"""Public-path TWAP witness independent of historical source qualification."""

from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from tools.q121_runtime import runtime_pexec, sourceprep_pexec


@pytest.mark.parametrize("last_ask", [111, 112, 137])
@pytest.mark.parametrize("tail_ask", [105, 180])
@pytest.mark.parametrize("book_at", [10, 11, 13])
def test_twap_reprices_only_the_last_slice(last_ask, tail_ask, book_at):
    spec = sourceprep_pexec.build_spec()
    request = runtime_pexec.build_request(spec)
    bundle = request.order_bundle
    liquidity = bundle.liquidity_bundle
    first, last, tail = liquidity.events
    bid, ask = last.levels
    assert (last.economic_at, ask.side, ask.price_ticks) == (10, -1, 111)
    tick = replace(
        last, economic_at=book_at, available_at=book_at, received_at=book_at,
        levels=(bid, replace(ask, price_ticks=last_ask)),
    )
    assert tail.economic_at == 20
    tail = replace(tail, levels=(tail.levels[0], replace(tail.levels[1], price_ticks=tail_ask)))
    # Only the snapshot visible at t12 can determine the final child's price.
    price_at_12 = last_ask if book_at < 12 else 100
    request = replace(request, order_bundle=replace(
        bundle, liquidity_bundle=replace(liquidity, events=(first, tick, tail))
    ))
    result = QuantBTEndpoint.event_driven(
        **spec["future_transport"]["endpoint_kwargs"]
    ).simulate(financial_request=request)
    native = result.native
    order = native.order_execution
    fills = [
        (tuple(times), int(price), int(q))
        for times, price, q in zip(
            order.report_times.reshape(-1, 3), order.report_fill_price_ticks,
            order.report_fill_delta_lots, strict=True
        ) if q
    ]
    assert fills == [((2, 2, 2), 100, 2), ((7, 7, 7), 100, 2), ((12, 12, 12), price_at_12, 1)]
    state = {(c, i): 0 for c in range(2) for i in range(7)}
    state[0, 0] = 20000
    changes = {}
    for meta, counts in zip(
        native.posting_metadata.reshape(-1, 7).tolist(),
        native.posting_counts.reshape(-1, 2).tolist(), strict=True
    ):
        _, _, at, available, account, currency, bucket = meta
        before, after = counts
        assert account == 0 and at == available
        assert state[currency, bucket] == before
        state[currency, bucket] = after
        changes[at, currency] = changes.get((at, currency), 0) + after - before
    assert {k: v for k, v in changes.items() if v} == {
        (2, 0): -200, (2, 1): 2, (7, 0): -200, (7, 1): 2,
        (12, 0): -price_at_12, (12, 1): 1,
    }
    assert {k: v for k, v in state.items() if v} == {(0, 0): 19600 - price_at_12, (1, 0): 5}
    assert native.nav == native.collateral_adjusted_value == 20100 - price_at_12
    assert native.audit_posting_rows == native.posting_count
    assert native.posting_count == native.posting_metadata.size // 7
