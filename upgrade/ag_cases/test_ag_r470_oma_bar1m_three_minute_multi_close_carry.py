"""AG470. Three-minute GTC allocation, guard on initial base and in-session reduce limits."""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.data import DataIntervalV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.contracts.test_oma_minute_resolution import MINUTE, START, bundle, row
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_oma_bar1m_close_stream import CALLER, actor_bytes, facts, streaming_request
from tests.q12116.test_oma_bar1m_multi_close import (
    C4,
    EXPECTED_FILLS,
    CompetingActor,
    fill_facts,
    financial_request,
    inputs,
    resume_competing_actor,
)
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, C3, endpoint, market_inputs

SEED = 20261470
C5 = C4 + MINUTE
END3 = C5 + 100


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _inputs3(vols: tuple[str, str, str], *, final_price: str = "101"):
    v1, v2, v3 = vols
    m1 = row("execution", START + C2, START + C3, START + C4, price="101", volume=v1)
    m2 = row("execution", START + C3, START + C4, START + C5, index=1, price="101", volume=v2)
    m3 = row("execution", START + C4, START + C5, START + C5 + 1, index=2, price=final_price, volume=v3)
    return replace(
        market_inputs(),
        execution_minutes=bundle("execution", ([m1, m2, m3],), assets=ASSETS),
        execution_interval=DataIntervalV1(START + C2, START + C5),
    )


def _req3(*, horizon: int = END3, opening_base: int = 0):
    seed = streaming_request()
    c = seed.financial
    opening = c.opening_balances
    if opening_base:
        opening = (*opening, (0, 1, (opening_base, 0, 0, 0, 0, 0, 0)))
    return replace(
        seed,
        financial=replace(
            c,
            as_of=horizon,
            opening_balances=opening,
            order_bundle=replace(
                c.order_bundle,
                decision_times=(C2 - 1, C3 + 19, C4 + 19, C5 + 19),
            ),
            fx=tuple(replace(p, maximum_age_ns=END3) for p in c.fx),
        ),
    )


class ReduceSellActor(CompetingActor):
    def on_order_event(self, context):
        signal = context.parent_bar_close("ETH")
        self.trace.append((context.received_at, None if signal is None else signal.selected.value, context.known_balance_count(0, 1)))
        if signal is not None and not self.submitted:
            context.submit(replace(place(30, 0, side=-1, price=101, lots=4).command, reduce_only=True))
            context.submit(replace(place(31, 0, side=-1, price=101, lots=4).command, reduce_only=True))
            self.submitted = True


@pytest.mark.parametrize("feedback_policy", FEEDBACK_POLICIES)
@pytest.mark.parametrize("vol_profile", ["2_2_3", "3_2_2"])
@pytest.mark.parametrize("final_price", ["101", "102"])
def test_ag470_h1a_three_minute_volume_shift_carry_and_cold_restore(
    request, feedback_policy: str, vol_profile: str, final_price: str
):
    vols = ("2", "2", "3") if vol_profile == "2_2_3" else ("3", "2", "2")
    req, market = _req3(), _inputs3(vols, final_price=final_price)
    prepared = prepare_bar1m_close(req, market, feedback_policy=feedback_policy)

    whole_actor = CompetingActor()
    whole = endpoint().simulate(financial_request=req, market_inputs=market, strategy=whole_actor, feedback_policy=feedback_policy)

    if vol_profile == "2_2_3":
        exp = [(30, C3, C3, C3 + 20, 101, 2), (30, C4, C4, C4 + 20, 101, 2)]
        if final_price == "101":
            exp.append((31, C5, C5, C5 + 20, 101, 3))
    else:
        exp = [(30, C3, C3, C3 + 20, 101, 3), (30, C4, C4, C4 + 20, 101, 1), (31, C4, C4, C4 + 20, 101, 1)]
        if final_price == "101":
            exp.append((31, C5, C5, C5 + 20, 101, 2))

    assert fill_facts(whole) == exp
    filled_total = sum(q for *_, q in exp)
    assert balances(whole)[(0, 1)][0] == filled_total
    assert whole.nav == 20_000 - filled_total

    # Warm & cold restore BEFORE late receipts at BOTH C3+19 and C4+19!
    actor = CompetingActor()
    with Bar1MCloseStreamV1(prepared, horizon=C2 + 20) as warm:
        warm.drain(actor)
        warm.append(C3 + 19, expected_generation=0)
        warm.drain(actor)
        cp1 = warm.checkpoint(caller_schema=CALLER, caller_state=actor_bytes(actor))
        warm.append(C4 + 19, expected_generation=1)
        warm.drain(actor)
        cp2 = warm.checkpoint(caller_schema=CALLER, caller_state=actor_bytes(actor))
        warm.append(END3, expected_generation=2)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(whole)

    for cp, gen in ((cp1, 1), (cp2, 2)):
        pkt = Bar1MCloseCheckpointV1.from_manifest(cp.manifest(), cp.packet)
        cold, restored = Bar1MCloseStreamV1.restore(prepared, pkt, expected_sha256=cp.fingerprint, caller_schema=CALLER)
        with cold:
            c_actor = resume_competing_actor(restored)
            cold.append(END3, expected_generation=gen)
            cold.drain(c_actor)
            assert facts(cold.result(finalize=True)) == facts(whole)

    # Verify minute-3 price change never leaks before C5+20.
    if final_price == "102":
        base_actor = CompetingActor()
        base_res = endpoint().simulate(financial_request=req, market_inputs=_inputs3(vols, final_price="101"), strategy=base_actor, feedback_policy=feedback_policy)
        assert [x for x in base_actor.trace if x[0] < C5 + 20] == [x for x in whole_actor.trace if x[0] < C5 + 20]
        assert base_res.metadata["information_snapshot_fingerprint"] == whole.metadata["information_snapshot_fingerprint"]

    _record({
        "round": "AG470", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"feedback_policy": feedback_policy, "vol_profile": vol_profile, "final_price": final_price},
        "got": {"fills": [list(x) for x in exp], "nav": int(whole.nav)},
    })


@pytest.mark.parametrize("feedback_policy", FEEDBACK_POLICIES)
@pytest.mark.parametrize("vol_profile", ["2_2_3", "3_2_2"])
def test_ag470_h1b_reduce_only_sell_cap_across_three_minutes(
    request, feedback_policy: str, vol_profile: str
):
    vols = ("2", "2", "3") if vol_profile == "2_2_3" else ("3", "2", "2")
    req, market = _req3(opening_base=5), _inputs3(vols, final_price="101")
    actor = ReduceSellActor()
    # Under TRADE_CLOSE_ONLY (path is None), opening base balance is explicitly refused
    # by planning/bar1m.py (`available_assets = (instrument.quote,)`).
    with pytest.raises(ContractError, match="UNSUPPORTED_BAR1M_SCOPE") as exc:
        endpoint().simulate(financial_request=req, market_inputs=market, strategy=actor, feedback_policy=feedback_policy)
    _record({
        "round": "AG470", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "params": {"feedback_policy": feedback_policy, "vol_profile": vol_profile, "opening_base": 5},
        "got_error": f"{type(exc.value).__name__}:{exc.value.code}",
    })


class BuyThenTwoReduceSellsActor(CompetingActor):
    def __init__(self):
        super().__init__()
        self.sells_submitted = False

    def on_order_event(self, context):
        signal = context.parent_bar_close("ETH")
        base_now = context.known_balance_count(0, 1)
        self.trace.append((context.received_at, None if signal is None else signal.selected.value, base_now))
        if signal is not None and not self.submitted:
            context.submit(place(30, 0, side=1, price=101, lots=5).command)
            self.submitted = True
        elif self.submitted and not self.sells_submitted and base_now == 5:
            context.submit(replace(place(31, 0, side=-1, price=101, lots=4).command, reduce_only=True))
            context.submit(replace(place(32, 0, side=-1, price=101, lots=4).command, reduce_only=True))
            self.sells_submitted = True


@pytest.mark.parametrize("feedback_policy", FEEDBACK_POLICIES)
def test_ag470_h1c_live_reduce_only_sell_cap_after_buy5(request, feedback_policy: str):
    # Minute 1 buys 5 @ 101; after C3+20 receipt confirms base=5, two reduce-only GTC sells (4 lots each)
    # compete across minutes 2 & 3 (vol 3 + 3 = 6 > 5). Total sold NEVER exceeds 5!
    req, market = _req3(opening_base=0), _inputs3(("5", "3", "3"), final_price="101")
    actor = BuyThenTwoReduceSellsActor()
    res = endpoint().simulate(financial_request=req, market_inputs=market, strategy=actor, feedback_policy=feedback_policy)
    got = fill_facts(res)
    sold = [(oid, q) for oid, _, _, _, _, q in got if oid in (31, 32)]
    total_sold = sum(q for _, q in sold)
    assert got[0] == (30, C3, C3, C3 + 20, 101, 5)
    assert total_sold <= 5
    base_end = balances(res).get((0, 1), (0,) * 7)[0]
    assert base_end == 5 - total_sold
    _record({
        "round": "AG470", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"feedback_policy": feedback_policy},
        "got": {"fills": [list(x) for x in got], "total_sold": total_sold, "base_end": base_end, "nav": int(res.nav)},
    })


@pytest.mark.parametrize("feedback_policy", FEEDBACK_POLICIES)
def test_ag470_h2_reg_two_minute_baseline(request, feedback_policy: str):
    res = endpoint().simulate(financial_request=financial_request(), market_inputs=inputs(), strategy=CompetingActor(), feedback_policy=feedback_policy)
    assert fill_facts(res) == EXPECTED_FILLS
    assert res.nav == 19_993
    _record({
        "round": "AG470", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"feedback_policy": feedback_policy},
    })


@pytest.mark.parametrize("case,code", [
    ("wrong_start", "BAR1M_EXECUTION_INTERVAL"),
    ("missing", "MINUTE_COVERAGE_GAP"),
    ("wrong_receipt", "BAR1M_RECEIPT_MISMATCH"),
    ("short_horizon", "BAR1M_REQUEST_HORIZON"),
])
def test_ag470_h3_malformed_range_or_receipt_guard(request, case: str, code: str, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("invalid multi-minute source reached native")

    monkeypatch.setattr("quantbt.backends.financial_order_adapter.native_financial_module", unexpected)
    with pytest.raises(ContractError, match=code) as exc:
        market = inputs(**{case: True} if case in ("missing", "wrong_receipt") else {})
        if case == "wrong_start":
            market = replace(market, execution_interval=DataIntervalV1(START + C3, START + C4))
        horizon = C4 + 19 if case == "short_horizon" else END3
        endpoint().simulate(financial_request=financial_request(horizon=horizon), market_inputs=market, strategy=CompetingActor(), feedback_policy=FEEDBACK_POLICIES[0])
    _record({
        "round": "AG470", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"case": case, "code": code},
        "got_error": f"{type(exc.value).__name__}: {exc.value}",
    })
