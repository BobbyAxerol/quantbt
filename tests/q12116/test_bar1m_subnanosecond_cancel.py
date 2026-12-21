"""Hold the sell limit fixed and move its first visit by a fraction of a nanosecond."""

from dataclasses import replace
from fractions import Fraction

import pytest
from quantbt.contracts._shared import ContractError
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from tests.q12116 import test_oma_bar1m_lifecycle as life
from tests.q12116.test_bar1m_rational_frontier import prices


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("change", [-1, 0, 1])
@pytest.mark.parametrize("shift", [-1, 0, 1])
def test_cancel_straddles_fractional_visit(feedback, path, change, shift):
    # Synthetic stress grid. One tick in High separates paths on either
    # side of an integral timestamp, with unchanged OHLC ordering.
    start = 100 if path == "OHLC" else 90
    origin = life.C2 + (0 if path == "OHLC" else 20 * life.SECOND)
    level = 102
    span = 200_000 * (level - start) + change
    touch = origin + Fraction((level - start) * 20 * life.SECOND, span)
    effect = origin + 100_000 + shift
    hit = int(touch <= effect)
    assert hit == int(shift > 0 or (shift == 0 and change >= 0))
    cancel = OrderExecutionCommand(
        command_id=life.UPDATE, action="cancel", order_id=life.ORDER
    )
    schedule = life.schedule(cancel, effect, limit=level)
    request = life.lifecycle_request(schedule)
    market = prices(path, start + span)
    book = request.financial.order_bundle
    (instrument,) = book.instruments
    if change == shift == 0:
        with pytest.raises(ContractError, match="BAR1M_PATH_PRICE_BAND"):
            life.prepare_bar1m_close(request, market, feedback_policy=feedback)
    # Use an explicitly wider synthetic instrument. Keep the ceiling fixed
    # across every clock perturbation, including both modeled paths.
    book = replace(
        book, instruments=(replace(instrument, upper_price_ticks=2_500_000),)
    )
    request = replace(request, financial=replace(request.financial, order_bundle=book))
    result, actor = life.execute(request, market, schedule, feedback)
    assert (
        life.fill_rows(result) == [(1, level, 1, life.C3, life.C3, life.RECEIPT)] * hit
    )
    assert life.balances(result)[0, 0] == (20_000 + hit * level, *life.ZERO[1:])
    assert life.balances(result)[0, 1] == (1 - hit, *life.ZERO[1:])
    assert {cash for at, _, cash in actor.trace if at == life.PRE_RECEIPT} == {20_000}
    for fill in life.fills(result):
        assert actor.first_receipt[fill["report_id"]] == life.RECEIPT
    if shift != 0:
        return
    prepared = life.prepare_bar1m_close(request, market, feedback_policy=feedback)
    prefix = life.LifecycleActor(schedule)
    with life.Bar1MCloseStreamV1(prepared, horizon=life.PRE_RECEIPT) as warm:
        warm.drain(prefix)
        assert len(life.fills(warm.result())) == hit
        packet = warm.checkpoint(
            caller_schema=life.CALLER, caller_state=prefix.caller_bytes()
        )
    cold, state = life.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=life.CALLER
    )
    with cold:
        restored = life.LifecycleActor.restore(schedule, state)
        cold.append(life.END, expected_generation=0)
        cold.drain(restored)
        assert life.facts(cold.result(finalize=True)) == life.facts(result)
        assert restored.caller_bytes() == actor.caller_bytes()
