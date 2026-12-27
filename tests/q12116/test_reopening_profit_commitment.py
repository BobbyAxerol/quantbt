"""Compare minute cursors and quote budgets after TP, stop trigger and a gap."""

import pytest
from quantbt.contracts._shared import ContractError
from tests.algorithms_q12110 import test_q12110_public as n
from dataclasses import replace
from tests.q12116 import test_minute_protection_gap_competition as m
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1


def opening_case(double, opening, depth, clip):
    market = m.cor12_market("OHLC")
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[0]["payload"].update(
        open="95", high="110", low="89", close="89", volume=str(10 + clip)
    )
    bars[1]["payload"].update(
        open=str(opening),
        high=str(max(100, opening)),
        low="85",
        close="87",
        volume=str(depth),
    )
    market = replace(
        market,
        execution_minutes=m.bundle("reopen-after-stop", (bars,), assets=m.ASSETS),
    )
    req = m.cor12_request()
    if double:
        f = req.financial
        b = f.order_bundle
        alg = b.algorithm_bundle
        (task,) = alg.tasks
        (tp,) = task.policy.take_profits
        tick = LevelSpecV1("distance_ticks", 13)
        far = replace(
            tp, trigger=tick, limit=tick, quantity=QuantitySpecV1("share", 1, 5)
        )
        task = replace(task, policy=replace(task.policy, take_profits=(tp, far)))
        req = replace(
            req,
            financial=replace(
                f, order_bundle=replace(b, algorithm_bundle=replace(alg, tasks=(task,)))
            ),
        )
    return req, market


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
def test_minute_ladder_rejected_before_execution(feedback):
    req, market = opening_case(True, 96, 10, 1)
    with pytest.raises(ContractError, match="UNSUPPORTED_MODELED_BAR_PATH_PROTECTION"):
        m.prepare_bar1m_close(req, market, feedback_policy=feedback)


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("opening", [90, 91, 96, 110])
@pytest.mark.parametrize("depth", [2, 6, 10])
@pytest.mark.parametrize("clip", [1, 3, 4])
@pytest.mark.parametrize("lag", [0, 19, 20])
def test_reopening_after_profit_and_stop_share_last_liquidity(
    feedback, opening, depth, clip, lag
):
    req, market = opening_case(False, opening, depth, clip)
    prepared = m.prepare_bar1m_close(req, market, feedback_policy=feedback)
    with m.Bar1MCloseStreamV1(prepared, horizon=m.C3 + lag) as stream:
        stream.drain(m.TimedActor())
        checkpoint = stream.checkpoint(caller_schema=m.CALLER, caller_state=b"reopen")
        stream.append(m.END, expected_generation=0)
        stream.drain(m.TimedActor())
        direct = stream.result(finalize=True)
    packet = m.Bar1MCloseCheckpointV1.from_manifest(
        checkpoint.manifest(), checkpoint.packet
    )
    cold, state = m.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=checkpoint.fingerprint, caller_schema=m.CALLER
    )
    with cold:
        assert state == b"reopen"
        cold.append(m.END, expected_generation=0)
        cold.drain(m.TimedActor())
        after = cold.result(finalize=True)
        assert m.facts(direct) == m.facts(after)
        assert (
            direct.native.modeled_bar_path_fills_v1()
            == after.native.modeled_bar_path_fills_v1()
        )
    # Both children are live on reopening. An older, marketable TP
    # precedes the waiting stop. Released lots need a later cursor.
    expected = [(100, 95, 10, m.C3), (101, 106, -clip, m.C3)]
    profit = 4 - clip
    tp_first = opening >= 106 and profit > 0
    price = max(opening, 91)
    first = min(depth, profit if tp_first else 6)
    expected.append((101 if tp_first else 102, price, -first, m.C4))
    second = min(depth - first, 6 if tp_first else profit)
    if second:
        expected.append((103, price + (-1 if opening == 110 else 1), -second, m.C4))
    assert [
        (
            r["order_id"],
            r["fill_price_ticks"],
            r["side"] * r["fill_delta_lots"],
            r["economic_at"],
        )
        for r in m.fills(direct)
    ] == expected
    assert all(r["received_at"] == r["economic_at"] + 20 for r in m.fills(direct))
    cash = 20000 - sum(p * q for _, p, q, _ in expected)
    held = sum(q for _, _, q, _ in expected)
    assert sum(m.balances(direct)[0, 0][:3]) == cash
    assert sum(m.balances(direct)[0, 1][:3]) == held
    assert direct.nav == cash + 100 * held


def ladder(delay, second, limit, lots, depth):
    profits = (
        n.ProfitTarget(trigger_ticks=110, limit_ticks=110, lots=2),
        n.ProfitTarget(trigger_ticks=120, limit_ticks=120, lots=lots),
    )
    spec = n.task(
        n.protection(profits=profits, limit=limit),
        place=n.template(style="market", price_ticks=None),
        locus="native",
    )
    obs = [n.observation(1, 5, 110), n.observation(2, 8, 120), n.observation(3, 11, 87)]
    quotes = [n.opportunity(1, 3, 5), n.opportunity(2, 6, 2, side=-1, price=110)]
    if second:
        quotes.append(n.opportunity(3, 9, 1, side=-1, price=120))
    quotes.extend(
        [
            n.opportunity(4, 17, depth, side=-1, price=89),
            n.opportunity(5, 24, 5, side=-1, price=99),
        ]
    )
    return n.run(
        n.request(
            spec,
            opportunities=tuple(quotes),
            observations=tuple(obs),
            feedback_latency=delay,
        )
    )


@pytest.mark.parametrize("delay", [0, 5])
@pytest.mark.parametrize("lots", [1, 2, 3])
@pytest.mark.parametrize("second", [0, 1])
@pytest.mark.parametrize("limit", [None, 93])
@pytest.mark.parametrize("depth", [1, 2, 5])
def test_two_target_ladder_respects_existing_commitments_and_quote_budget(
    delay, lots, second, limit, depth
):
    out = ladder(delay, second, limit, lots, depth)
    expected = [(3, 100, 5), (6, 110, -2)]
    if second:
        expected.append((9, 120, -1))
    # A fill-OCO stop cannot cancel a fully committed ladder without
    # a first execution. Partial commitment leaves a free initial clip.
    remaining = 3 - second
    if lots < 3:
        low = 0 if limit else min(remaining, depth)
        if low:
            expected.append((17, 89, -low))
        if remaining > low:
            expected.append((24, 99, low - remaining))
    totals = {}
    for row in n.fills(out):
        key = row["economic_at"], row["fill_price_ticks"]
        totals[key] = totals.get(key, 0) + row["side"] * row["fill_delta_lots"]
        assert row["received_at"] == row["economic_at"] + delay
    assert [(*key, q) for key, q in totals.items()] == expected
    n.assert_finances(
        out,
        quote=20000 - sum(p * q for _, p, q in expected),
        base=sum(q for _, _, q in expected),
    )
