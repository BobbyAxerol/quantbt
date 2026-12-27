"""Stop and trailing exits across a rule change with stale residual depth."""
from dataclasses import replace
import pytest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.liquidity_q12109.test_public_depth import book_event
from quantbt.core.order_execution_rules import OrderExecutionDefinition
from tests.algorithms_q12110.test_q12110_public import (
    AlgorithmBracket, ProfitTarget, book, observation, reports, request, task, template,
)
from .test_depth_definition_epoch import _audited
from .test_halt_trailing_settlement import tape
from .test_native_maintenance_price_grid import _simulate
from .test_order_depth_cash_path import charged
from .test_order_funding_collisions import restart, _quote


def change(bundle, at, step):
    return OrderExecutionDefinition(event_id=40002, source_id=90, source_sequence=0,
        economic_at=at, available_at=at, received_at=at + 6,
        binding=replace(bundle.instruments[0], definition_revision=2),
        display_alias="GRID", price_tick_multiple=step)


def stop(clip, ahead, cut=50, *, printed=94):
    spec = task(AlgorithmBracket(activation="incremental", oco="fill", source="last",
                stop_ticks=95, stop_limit_ticks=94, take_profits=(ProfitTarget(trigger_ticks=110, limit_ticks=110, lots=5),)), locus="native",
                place=template(style="market", price_ticks=None))
    books = (book(1, 1), book(2, 5, bids=((94, clip),), asks=((96, 10),)),
             book(3, 7, bids=((90, 9),), asks=((96, 10),)),
             replace(book(4, 11, bids=((92, 10),), asks=((94, ahead),) if ahead else ((98, 10),)), epoch=2, reset=True),
             book_event(5, 13, kind="trade", epoch=2, previous=4, trade_id=77, aggressor_side=1, price_ticks=printed, lots=5))
    seen = tuple(obs for obs in (observation(1, 5, 90), observation(2, 12, 110)) if obs.available_at <= cut)
    raw = charged(request(spec, books=books, observations=seen, feedback_latency=3), 1)
    b = raw.order_bundle
    return _audited(replace(raw, order_bundle=replace(b, definition_events=(change(b, 9, 2),))), cut)


def trail(side, clip, cut=100):
    req = tape(side, clip, 17, cut)
    body = req.financial
    b = body.order_bundle
    quotes = tuple(q if q.available_at != 20 else _quote(14, 20, -side, 5, 100 - side * 10)
                   for q in b.opportunities)
    defs = (change(b, 16, 5),) if cut >= 16 else ()
    return FinancialExecutionRequestV1(financial=replace(body, order_bundle=replace(b, opportunities=quotes, definition_events=defs)))


def replay(prefix, full, *pages):
    expected = _simulate(full)
    cold = restart(prefix, full)
    assert cold.nav == expected.nav
    assert reports(cold) == reports(expected)
    for page in ("account.cash_postings", "account.terminal_balances", *pages):
        assert cold.financial_audit_page(page, 0)["rows"] == expected.financial_audit_page(page, 0)["rows"]
    return cold


def trades(out):
    return [(r["economic_at"], r["received_at"], r["fill_delta_lots"], r["fill_price_ticks"])
            for r in reports(out) if r["fill_delta_lots"]]


@pytest.mark.parametrize("clip", [1, 3])
@pytest.mark.parametrize("ahead,printed", [(0, 94), (2, 94), (4, 94), (5, 94), (2, 92)])
@pytest.mark.parametrize("cut", [4, 5, 8, 9, 11, 12, 13, 15])
def test_stop_reissue_uses_only_visible_queue_after_reset(clip, ahead, printed, cut):
    cold = replay(stop(clip, ahead, cut, printed=printed), stop(clip, ahead, printed=printed), "account.fees")
    # A missing level gives no queue estimate. A visible level has external priority.
    extra = min(5 - clip, 5 - ahead) if ahead and printed == 94 else 0
    expected = [(2, 5, 5, 100), (5, 8, clip, 94)]
    if extra:
        expected.append((13, 16, extra, 94))
    assert trades(cold) == expected
    sold = clip + extra
    assert [r["count"] for r in cold.financial_audit_page("account.fees", 0)["rows"]] == [1] * len(expected)
    cash = 20000 - 500 + sold * 94 - len(expected)
    assert [(r["available"], r["reserved"]) for r in cold.financial_audit_page("account.terminal_balances", 0)["rows"]] == [
        (cash, 0), (0, 5 - sold)]
    assert cold.nav == cash + (5 - sold) * 100
    old, = [r for r in reports(cold) if r["reason"] == "DEFINITION_CHANGED_CANCEL_ALL"]
    assert (old["economic_at"], old["received_at"], old["filled_count"]) == (9, 15, clip)


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 2, 4])
@pytest.mark.parametrize("cut", [9, 14, 15, 16, 17, 19, 20, 22])
def test_partial_trail_reissue_after_funding_and_tick_change(side, clip, cut):
    out = replay(trail(side, clip, cut), trail(side, clip),
                 "account.position_postings", "carry.funding_payments", "carry.entitlements")
    assert trades(out) == [(4, 7, 5, 100), (14, 17, clip, 100 + 12 * side), (20, 23, 5 - clip, 100 - 10 * side)]
    assert [r["amount"] for r in out.financial_audit_page("carry.funding_payments", 0)["rows"]] == [-5 * side]
    assert out.nav == 20000 + 12 * clip - 10 * (5 - clip) - 5 * side
