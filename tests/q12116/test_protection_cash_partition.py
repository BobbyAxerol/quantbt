"""Check protective cash, inventory and shared capacity at each price visit."""

from dataclasses import replace
import pytest
from tests.algorithms_q12110.test_q12110_public import (
    balances,
    observation,
    opportunity,
    request,
    run,
    template,
    task,
    AlgorithmTrailing,
    TrailingDistance,
)
from tests.liquidity_q12109.test_public_depth import fills
from .test_oma_actual_fill_bracket import bracket_request
from .test_order_depth_cash_path import charged
from . import test_oma_bar1m_lifecycle_protection as minute


def spot(out, expected, fee):
    assert [(px, lots) for _, px, lots in fills(out)] == expected
    assert list(out.native.order_execution.report_fee_counts) == [fee] * len(expected)
    buy, *sales = expected
    cash = 20000 - buy[0] * buy[1] + sum(p * n for p, n in sales) - fee * len(expected)
    held = buy[1] - sum(n for p, n in sales)
    assert balances(out)[0, 0][:2] == (cash, 0)
    assert balances(out)[0, 1][:2] == (held, 0)
    assert out.nav == cash + held * 100


@pytest.mark.parametrize("activation", ["first_fill", "parent_terminal_with_fill"])
@pytest.mark.parametrize("first", [1, 3, 9, 10])
@pytest.mark.parametrize("charge", [1, 3])
def test_two_profit_levels_compete_with_fill_oco_stop(activation, first, charge):
    root = bracket_request(activation)
    book = root.order_bundle
    obs = tuple(
        observation(i, t, p)
        for i, (t, p) in enumerate([(8, 110), (11, 120), (14, 90), (17, 140)], 1)
    )
    quotes = tuple(
        opportunity(i, t, n, side=-1, price=p)
        for i, (t, p, n) in enumerate(
            [(9, 110, first), (12, 120, 10), (15, 90, 40), (18, 140, 40)], 2
        )
    )
    book = replace(
        book,
        opportunities=(book.opportunities[0], *quotes),
        algorithm_bundle=replace(book.algorithm_bundle, observations=obs),
    )
    result = run(charged(replace(root, order_bundle=book), charge))
    # TP1 retains priority at 120. Stop can first claim 20 free lots.
    # Only after TP2 cancellation can its unfilled share be closed.
    expected = [
        (100, 40),
        (110, first),
        (120, 10 - first),
        (120, first),
        (90, 20),
        (90, 10 - first),
    ]
    spot(result, [(p, n) for p, n in expected if n], charge)


@pytest.mark.parametrize("clip", [1, 2, 4])
@pytest.mark.parametrize("trigger", [104, 105, 106])
@pytest.mark.parametrize("rebound", [107, 130])
def test_trailing_rebound_respects_the_executed_remainder(clip, trigger, rebound):
    policy = AlgorithmTrailing(
        source="last", distance=TrailingDistance(kind="ticks", value=5)
    )
    spec = task(policy, place=template(style="market", price_ticks=None))
    path = [100, 110, trigger, rebound]
    ticks = tuple(observation(i, 2 * i + 2, p) for i, p in enumerate(path, 1))
    # The last observation is a rebound. No later print can trigger a
    # previously unarmed sale and a latched sale can use only the residual.
    quotes = (
        opportunity(1, 3, 5),
        opportunity(2, 7, 5, side=-1, price=111),
        opportunity(3, 9, clip, side=-1, price=101),
        opportunity(4, 11, 6, side=-1, price=rebound - 1),
    )
    result = run(charged(request(spec, observations=ticks, opportunities=quotes), 2))
    expected = [(100, 5)]
    if trigger <= 105:
        expected.extend([(101, clip), (rebound - 1, 5 - clip)])
    spot(result, expected, 2)


def cold(req, market, timed, feedback):
    prepared = minute.prepare_bar1m_close(req, market, feedback_policy=feedback)
    actor = minute.LifecycleActor(timed)
    with minute.Bar1MCloseStreamV1(prepared, horizon=minute.PRE_RECEIPT) as stream:
        stream.drain(actor)
        packet = stream.checkpoint(
            caller_schema=minute.CALLER, caller_state=actor.caller_bytes()
        )
    resume, state = minute.Bar1MCloseStreamV1.restore(
        prepared,
        packet,
        expected_sha256=packet.fingerprint,
        caller_schema=minute.CALLER,
    )
    with resume:
        actor = minute.LifecycleActor.restore(timed, state)
        resume.append(minute.END, expected_generation=0)
        resume.drain(actor)
        return resume.result(finalize=True)


@pytest.mark.parametrize("feedback", minute.FEEDBACK_POLICIES)
@pytest.mark.parametrize("volume", range(10, 24))
@pytest.mark.parametrize("late", [False, True])
def test_bar1m_priority_partitions_tp_and_independent_order(feedback, volume, late):
    z = minute
    effect = z.C2 + 14 * z.SECOND if late else z.EARLY
    timed, req, market = z.combined_case(
        z.amend(total=2, price=106), effect, entry_price=115
    )
    market = replace(
        z.cor12_market(volume=str(volume)),
        modeled_lifecycle_policy=market.modeled_lifecycle_policy,
    )
    result, actor = z.execute(req, market, timed, feedback)
    assert z.amendment_report(result, actor)["report_kind"] == z.AMENDED
    competing = [(z.ORDER, 2), (z.ENTRY + 1, 4)]
    budget = volume - 10
    history = [(z.ENTRY, 10, 95, False)]
    for key, qty in competing[::-1] if late else competing:
        done = min(qty, budget)
        if done:
            history.append((key, done, 106, False))
        budget -= done
    stop = min(budget, 6)
    if stop:
        history.append((z.ENTRY + 2, stop, 91, False))
    # The second minute has a fresh one-lot budget at 100.
    retry = int(stop < 6)
    if retry:
        history.append((z.ENTRY + 2, 1, 100, True))
    assert [
        (
            r["order_id"],
            r["fill_delta_lots"],
            r["fill_price_ticks"],
            r["economic_at"] > z.C3,
        )
        for r in z.fills(result)
    ] == history
    cash = 20000 - 950 + sum(n * p for _, n, p, _ in history[1:])
    inventory = 12 - sum(n for _, n, _, _ in history[1:])
    other = sum(n for key, n, _, _ in history if key == z.ORDER)
    # Only six lots can back the initial stop. The stop fill cancels the
    # TP and the replacement reserves its released lots at the same cursor.
    profit = sum(n for key, n, _, _ in history if key == z.ENTRY + 1)
    released = 4 - profit
    locked = (2 - other) + (6 - stop - retry) + released
    changes = [
        (r["order_id"], r["report_kind"], r["working_count"])
        for r in z.reports(result)
        if (r["order_id"] == z.ENTRY + 1 and r["report_kind"] == 7)
        or r["order_id"] == z.ENTRY + 3
    ]
    assert changes == (
        [(z.ENTRY + 1, 7, 0), (z.ENTRY + 3, 1, released)] if released else []
    )
    assert z.balances(result)[0, 0] == (cash, *z.ZERO[1:])
    assert z.balances(result)[0, 1] == (inventory - locked, locked, *z.ZERO[2:])
    assert result.nav == cash + inventory * 100
    if volume in (11, 15, 21):
        replay = cold(req, market, timed, feedback)
        assert z.facts(replay) == z.facts(result)
        assert (
            replay.native.modeled_bar_path_fills_v1()
            == result.native.modeled_bar_path_fills_v1()
        )
