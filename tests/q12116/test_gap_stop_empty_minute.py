"""Keep a triggered protective sell across a minute with no executable volume."""

from dataclasses import replace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.contingent import QuantitySpecV1
from quantbt.contracts.data import DataIntervalV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, fills
from tests.contracts.test_oma_minute_resolution import MINUTE, START, bundle, row
from tests.q12116.test_minute_protection_gap_competition import case
from tests.q12116.test_oma_bar1m_close_stream import (
    CALLER,
    actor_bytes,
    facts,
    resume_actor,
)
from tests.q12116.test_oma_bar1m_modeled_suffix import TimedActor
from tests.q12116.test_oma_bar1m_multi_close import C4
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, C3, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import protection_request

C5 = C4 + MINUTE
END = C5 + 100


def fixture(path, clip, volume, opening, deadline=END + 10):
    request = protection_request(
        activation="full_fill",
        lots=10,
        profit_share=QuantitySpecV1("share", 2, 5),
        deadline=deadline,
    )
    f = request.financial
    book = f.order_bundle
    decisions = tuple(
        sorted({*book.decision_times, C4 + 19, C4 + 20, C5 + 19, C5 + 20})
    )
    f = replace(
        f,
        as_of=END,
        order_bundle=replace(book, decision_times=decisions),
        fx=tuple(replace(fx, maximum_age_ns=END) for fx in f.fx),
    )
    market = case(path, clip, 92, volume)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[1]["effective_to_ns"] = START + C5
    last = row("execution", START + C4, START + C5, START + C5 + 1, index=2, volume="1")
    last["payload"].update(open=str(opening), high="94", low="85", close="87")
    data = bundle("stop-after-gap", ([*bars, last],), assets=ASSETS)
    return replace(request, financial=f), replace(
        market,
        execution_minutes=data,
        execution_interval=DataIntervalV1(START + C2, START + C5),
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("opening", [90, 91, 92])
@pytest.mark.parametrize("volume", [0, 1])
def test_stop_after_partial_tp_and_thin_gap(feedback, path, opening, volume):
    req, market = fixture(path, 2, volume, opening)
    actor = TimedActor()
    out = endpoint().simulate(
        financial_request=req,
        market_inputs=market,
        strategy=actor,
        feedback_policy=feedback,
    )
    # Entry 10 at 95, then TP 2 at 106. The first stop limit has six lots,
    # enough to serve both minutes even if the gap consumes one.
    value = max(91, opening)
    want = [(100, 95, 10, C3), (101, 106, -2, C3)]
    if volume:
        want.append((102, 91, -1, C4))
    want.append((102, value, -1, C5))
    assert [
        (
            r["order_id"],
            r["fill_price_ticks"],
            r["side"] * r["fill_delta_lots"],
            r["economic_at"],
        )
        for r in fills(out)
    ] == want
    assert all(r["received_at"] == r["economic_at"] + 20 for r in fills(out))
    cash3 = 20_000 - 950 + 212
    cash4 = cash3 + volume * 91
    cash5 = cash4 + value
    assert sum(balances(out)[0, 0][:3]) == cash5
    assert balances(out)[0, 1][:3] == (0, 7 - volume, 0)
    assert out.nav == cash5 + 100 * (7 - volume)
    for at, before, after in [(C4, cash3, cash4), (C5, cash4, cash5)]:
        assert {c for time, _, c in actor.trace if time == at + 19} == {before}
        observed = [c for time, _, c in actor.trace if time == at + 20]
        assert observed and observed[-1] == after
    if opening != 92:
        return
    prepared = prepare_bar1m_close(req, market, feedback_policy=feedback)
    prefix = TimedActor()
    with Bar1MCloseStreamV1(prepared, horizon=C4 + 19) as stream:
        stream.drain(prefix)
        packet = stream.checkpoint(
            caller_schema=CALLER, caller_state=actor_bytes(prefix)
        )
    cold, state = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=CALLER
    )
    with cold:
        restored = TimedActor()
        saved = resume_actor(state)
        restored.trace, restored.submitted = saved.trace, saved.submitted
        cold.append(END, expected_generation=0)
        cold.drain(restored)
        assert facts(cold.result(finalize=True)) == facts(out)
        assert restored.trace == actor.trace


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_protection_deadline_must_cover_last_minute(feedback):
    request, market = fixture("OHLC", 2, 0, 90, deadline=C5)
    with pytest.raises(ContractError, match="expire after the execution end"):
        prepare_bar1m_close(request, market, feedback_policy=feedback)


class ReceiptLedger(TimedActor):
    """Bind balances to visible fills, including repeated callbacks at one clock."""

    def __init__(self):
        super().__init__()
        self.snapshots = []

    def on_order_event(self, context):
        super().on_order_event(context)
        obs = context.observations
        visible = tuple(
            int(ids[0])
            for ids, codes in zip(
                obs.received_report_ids.reshape(-1, 6),
                obs.received_report_codes.reshape(-1, 2),
                strict=True,
            )
            if int(codes[0]) == 3
        )
        totals = tuple(
            sum(context.known_balance_count(0, currency, bucket) for bucket in range(3))
            for currency in (0, 1)
        )
        self.snapshots.append((context.received_at, visible, totals))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("clip", [1, 3])
@pytest.mark.parametrize("volume", [0, 1])
def test_every_callback_reconciles_only_visible_fills(feedback, path, clip, volume):
    req, market = fixture(path, clip, volume, 90)
    actor = ReceiptLedger()
    out = endpoint().simulate(
        financial_request=req,
        market_inputs=market,
        strategy=actor,
        feedback_policy=feedback,
    )
    tape = fills(out)
    assert len(tape) == 3 + volume
    received = set()
    cash, base = 20_000, 0
    for at, visible, actual in actor.snapshots:
        for identity in visible:
            if identity in received:
                continue
            fill = tape[len(received)]
            assert (identity, at) == (fill["report_id"], fill["economic_at"] + 20)
            received.add(identity)
            delta = fill["side"] * fill["fill_delta_lots"]
            cash -= delta * fill["fill_price_ticks"]
            base += delta
        assert actual == (cash, base), (at, visible)
    assert received == {r["report_id"] for r in tape}
    assert (cash, base) == (
        20_000 - 950 + 106 * clip + 91 * (volume + 1),
        9 - clip - volume,
    )
