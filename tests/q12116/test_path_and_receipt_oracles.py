"""Enumerate complete tick walks, then check economic and received state independently."""

from dataclasses import replace
from hashlib import sha256
from itertools import accumulate, pairwise, product

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1, OrderSide, QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import AlgorithmTrailing, TrailingDistance

from .test_intrabar_literal_dual_touch import COSTS, bracket
from .test_oma_conditional_clocks import (
    _advance,
    assert_finances,
    audited,
    fills,
    observation,
    opportunity,
    request,
    task,
    template,
)


def walks():
    for steps in product((-1, 1), repeat=10):
        ticks = tuple(accumulate(steps, initial=100))
        if (max(ticks), min(ticks), ticks[-1]) == (102, 98, 100):
            yield ticks


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
def test_all_ten_step_paths_have_single_owned_exit(clock, backend, side):
    # Each segment is monotonic, including the first segment after the
    # resting limit is placed. No ambiguous within-segment turn is assumed.
    idx = pd.date_range("2026-01-01", periods=12, freq="1min", tz="UTC").as_unit("ns")
    opens = tuple((idx - pd.Timedelta(minutes=1)).asi8)

    def px(price):
        return 100 + side.sign * (price - 100)

    spec = replace(
        bracket(bar=1, waiting_limit=True),
        entry_timestamp=idx[1],
        side=side,
        entry_price=px(99),
        stop_loss_price=px(98),
        take_profit_price=px(101),
    )
    outcomes = []
    for ticks in walks():
        entry = ticks.index(99)
        end = next(i for i in range(entry + 1, len(ticks)) if ticks[i] in (98, 101))
        outcomes.append(ticks[end])
        levels = list(map(px, ticks))
        frame = pd.DataFrame(
            [(100,) * 4] * 2
            + [(x, max(x, y), min(x, y), y) for x, y in pairwise(levels)],
            index=idx,
            columns=["open", "high", "low", "close"],
            dtype=float,
        ).assign(volume=10.0)
        path = "OHLC" if side == OrderSide.BUY else "OLHC"
        ep = QuantBTEndpoint.native_event_bracket_orders(
            spec=spec,
            execution_contract=clock(opens, path),
            native_backend=backend,
            report_level="audit",
            **COSTS,
        )
        result = ep.simulate(data=frame)
        assert [(f.timestamp, f.price) for f in result.fills] == [
            (idx[entry + 1], px(99)),
            (idx[end + 1], levels[end]),
        ], ticks
        assert result.positions.iloc[-1, 0] == 0
        assert result.equity.iloc[-1] == pytest.approx(
            1000 + ticks[end] - 99 - 0.001 * (levels[entry] + levels[end])
        )
        actions = result.metadata["chronology_lifecycle_v1"]
        assert len(actions[actions.event_name == "cancel"]) == 1
    assert sorted(outcomes) == [98] * 15 + [101]


def trailing(sequence, limit=100):
    policy = AlgorithmTrailing(
        source="last", distance=TrailingDistance(kind="ticks", value=5)
    )
    owner = task(
        policy, place=template(style="market", price_ticks=None), locus="native"
    )
    seen = tuple(
        observation(i, t, v)
        for i, (t, v) in enumerate(zip((4, 5, 7, 9), sequence, strict=True), 1)
        if t <= limit
    )
    quotes = (
        opportunity(1, 3, 5),
        opportunity(2, 8, 2, side=-1, price=104),
        opportunity(3, 10, 5, side=-1, price=102),
    )
    model = request(
        owner,
        opportunities=tuple(q for q in quotes if q.available_at <= limit),
        observations=seen,
    )
    return FinancialExecutionRequestV1(
        financial=audited(replace(model, as_of=limit, carry_bundle=CarryBundle(())))
    )


@pytest.mark.parametrize("third", [104, 105, 106, 115])
def test_trailing_latch_survives_each_input_boundary(third):
    tape = (100, 110, third, 102)
    full = trailing(tape)

    def run_one(prefix):
        with NativeFinancialStreamSessionV2(prefix) as runner:
            _advance(runner)
            packet = runner.checkpoint(caller_schema="test.r8", caller_state=b"r8")
        restored, state = NativeFinancialStreamSessionV2.restore(
            prefix,
            packet,
            expected_sha256=sha256(packet).hexdigest(),
            caller_schema="test.r8",
        )
        assert state == b"r8"
        with restored:
            restored.append(full, expected_generation=0)
            _advance(restored)
            return restored.result(finalize=True)

    with NativeFinancialStreamSessionV2(full) as runner:
        _advance(runner)
        baseline = runner.result(finalize=True)
    for at in [2, 3, 4, 5, 7, 8, 9, 10]:
        result = run_one(trailing(tape, at))
        assert fills(result) == fills(baseline)
        expected = [(3, 100, 5)] + (
            [(8, 104, 2), (10, 102, 3)] if third <= 105 else [(10, 102, 5)]
        )
        assert [
            (v["economic_at"], v["fill_price_ticks"], v["fill_delta_lots"])
            for v in fills(result)
        ] == expected
        assert_finances(
            result, quote=20000 - 500 + sum(p * n for _, p, n in expected[1:]), base=0
        )


def test_every_tick_of_funding_and_cancel_recovery():
    from .test_oma_risk_recovery import cancel_snapshot, cancellation_request, reports

    full = cancellation_request(22)
    with NativeFinancialStreamSessionV2(full) as session:
        _advance(session)
        baseline = session.result(finalize=True)
    assert cancel_snapshot(baseline) == (110, (0, 0), 10)
    for at in range(1, 21):
        prefix = cancellation_request(at)
        with NativeFinancialStreamSessionV2(prefix) as session:
            _advance(session)
            packet = session.checkpoint(
                caller_schema="test.r8", caller_state=bytes([at])
            )
        restored, state = NativeFinancialStreamSessionV2.restore(
            prefix,
            packet,
            expected_sha256=sha256(packet).hexdigest(),
            caller_schema="test.r8",
        )
        assert state == bytes([at])
        with restored:
            restored.append(full, expected_generation=0)
            _advance(restored)
            result = restored.result(finalize=True)
        assert reports(result) == reports(baseline)
        assert cancel_snapshot(result) == (110, (0, 0), 10)


def test_independent_joint_wallet_and_position_ledger():
    from .test_shared_reduction_authority import OWNERS, envelope, plan, pool_summary

    out = plan(envelope(funding=True), OWNERS).simulate()

    def rows(name):
        return out.physical.financial_audit_page("account." + name, 0)["rows"]

    wallets = {(0, 0): 100000, (7, 1): 30000}
    buckets = {(a, c, "Available"): n for (a, c), n in wallets.items()}
    movements = {k: {} for k in wallets}
    for row in rows("cash_postings"):
        key = row["account"], row["currency"]
        bucket = (*key, row["bucket"])
        assert row["bucket"] in ("Available", "Reserved")
        assert buckets.get(bucket, 0) == row["before_count"]
        buckets[bucket] = row["after_count"]
        move = row["after_count"] - row["before_count"]
        operation = row["operation_id"]
        movements[key][operation] = movements[key].get(operation, 0) + move
        wallets[key] += move
    assert all(buckets.get((*k, "Reserved"), 0) == 0 for k in wallets)
    deltas = {k: [n for n in values.values() if n] for k, values in movements.items()}
    assert deltas == {(0, 0): [-100, -100, -1000], (7, 1): [-100, -100, 100]}
    positions = {}
    for row in rows("position_postings"):
        assert row["before_lots"] == 0
        n = row["after_lots"]
        k = (row["account"], row["instrument"], n > 0)
        assert k not in positions
        positions[k] = n, row["after_average_entry"]
    assert positions == {
        (0, 0, True): (10, 100),
        (0, 0, False): (-6, 110),
        (7, 1, True): (4, 50),
        (7, 1, False): (-2, 60),
    }
    for (account, symbol, _), (n, price) in positions.items():
        wallets[account, symbol] += 100 * n * ((105, 55)[symbol] - price)
    assert (wallets[0, 0] + 2 * wallets[7, 1]) / 100 == 1726 == pool_summary(out)["nav"]
