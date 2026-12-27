"""AG507. BAR1M stop-limit retouch after reconnect on the remaining lot."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.q12116.test_oma_bar1m_close_stream import CALLER, actor_bytes, facts, resume_actor
from tests.q12116.test_oma_bar1m_suffix_protection import (
    ARRIVAL,
    ASSETS,
    C2,
    C3,
    C4,
    END,
    ENTRY,
    FEEDBACK_POLICIES,
    PRE_RECEIPT,
    RECEIPT,
    ZERO,
    TimedActor,
    balances,
    bundle,
    commands,
    endpoint,
    fill_prices,
    fills,
    place,
    protection_market,
    protection_request,
    reports,
    suffix_request,
)

SEED = 20261507


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def _revisit_market(bar1_high: str, bar1_vol: str):
    market = protection_market("OHLC", low="90")
    bars = [source.to_dict() for source in market.execution_minutes.rows]
    bars[0]["payload"]["close"] = "91"
    bars[1]["payload"].update(open="91", high=bar1_high, low="91", close="91", volume=bar1_vol)
    return replace(market, execution_minutes=bundle("ag507-revisit", (bars,), assets=ASSETS))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("bar1_high", ["91", "92", "93"])
@pytest.mark.parametrize("bar1_vol", ["1", "2"])
def test_ag507_h1a_stop_limit_revisit_and_resting_last_lot(
    request, feedback: str, bar1_high: str, bar1_vol: str
):
    base_req = protection_request(stop_limit_distance=3, deadline=END + 10)
    comp = base_req.financial
    req = replace(
        base_req,
        financial=replace(
            comp,
            opening_balances=((0, 0, (20_000, *ZERO[1:])), (0, 1, (1, *ZERO[1:]))),
        ),
    )
    ordinary = 30
    actor = TimedActor((ARRIVAL, place(ordinary, 0, side=-1, price=92, lots=1).command))
    market = _revisit_market(bar1_high, bar1_vol)
    res = endpoint().simulate(
        financial_request=req, market_inputs=market, strategy=actor, feedback_policy=feedback
    )
    got_fills = [[int(r["order_id"]), int(r["economic_at"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"])] for r in fills(res)]
    child, = [r for r in commands(res) if r["reduce_only"]]
    # Because ENTRY (100, BUY LIMIT 95) arrives at C2-2 and ordinary (30, SELL LIMIT 92)
    # arrives at C2-1 (92 <= 95, crossing our own resting buy), Self-Trade Prevention
    # explicitly cancels ordinary with STP_CANCEL_TAKER at C3!
    ord_reasons = [r["reason"] for r in reports(res) if r["order_id"] == ordinary and r["reason"]]
    assert ord_reasons == ["STP_CANCEL_TAKER"]
    # Stop-limit child (101) triggers on bar 0 (limit=92), stays unfilled in bar 0,
    # and fills at C4 (92) iff bar1_high >= 92!
    if int(bar1_high) >= 92:
        exp_child = [int(child["order_id"]), C4, 92, 1]
        exp_fill_count = 2
        assert any(r[0] == child["order_id"] and r[1] == C4 and r[2] == 92 for r in got_fills)
        exp_base = 1
    else:
        exp_child = None
        exp_fill_count = 1
        assert all(r[0] != child["order_id"] for r in got_fills)
        exp_base = 2
    assert len(got_fills) == exp_fill_count
    assert got_fills[0] == [ENTRY, C3, 95, 1]
    got_base = sum(balances(res)[(0, 1)][:3])
    assert got_base == exp_base
    _record(
        {
            "round": "AG507",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "bar1_high": int(bar1_high), "bar1_vol": int(bar1_vol)},
            "clock": {"bar0_close": C3, "bar1_close": C4, "receipt": RECEIPT},
            "currency": "quote_ticks_int",
            "got": {
                "fills": got_fills,
                "base_remaining": got_base,
                "child_id": int(child["order_id"]),
                "ordinary_reasons": ord_reasons,
            },
            "exp": {
                "exp_fill_count": exp_fill_count,
                "exp_child": exp_child,
                "exp_base": exp_base,
                "ordinary_reasons": ["STP_CANCEL_TAKER"],
            },
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff", [C3 - 1, PRE_RECEIPT])
def test_ag507_h1b_checkpoint_restore_and_bar1_revisit_divergence(
    request, feedback: str, cutoff: int
):
    req = protection_request(stop_limit_distance=3, deadline=END + 10)
    mkt_hit = _revisit_market("92", "2")
    mkt_miss = _revisit_market("91", "2")
    assert mkt_hit.execution_minutes.rows[1].to_dict()["payload"]["high"] == "92"
    assert mkt_miss.execution_minutes.rows[1].to_dict()["payload"]["high"] == "91"
    prep_hit = prepare_bar1m_close(req, mkt_hit, feedback_policy=feedback)
    prep_miss = prepare_bar1m_close(req, mkt_miss, feedback_policy=feedback)

    whole_actor = TimedActor()
    whole = endpoint().simulate(financial_request=req, market_inputs=mkt_hit, strategy=whole_actor, feedback_policy=feedback)
    ctrl = endpoint().simulate(financial_request=req, market_inputs=mkt_miss, strategy=TimedActor(), feedback_policy=feedback)

    actor = TimedActor()
    with Bar1MCloseStreamV1(prep_hit, horizon=cutoff) as warm:
        warm.drain(actor)
        caller = actor_bytes(actor)
        ckpt = warm.checkpoint(caller_schema=CALLER, caller_state=caller)
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        warm_res = warm.result(finalize=True)
    pkt = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, restored = Bar1MCloseStreamV1.restore(prep_hit, pkt, expected_sha256=ckpt.fingerprint, caller_schema=CALLER)
    with cold:
        assert restored == caller
        saved = resume_actor(restored)
        ca = TimedActor()
        ca.trace, ca.submitted = saved.trace, saved.submitted
        cold.append(END, expected_generation=0)
        cold.drain(ca)
        cold_res = cold.result(finalize=True)

    assert facts(cold_res) == facts(warm_res) == facts(whole)
    got_hit = [list(x) for x in fill_prices(cold_res)]
    got_miss = [list(x) for x in fill_prices(ctrl)]
    assert got_hit == [[1, 95, 1], [-1, 92, 1]]
    assert got_miss == [[1, 95, 1]]
    assert got_hit != got_miss
    assert prep_hit.plan.plan_fingerprint != prep_miss.plan.plan_fingerprint
    mutated = deepcopy(got_hit)
    mutated[1][1] -= 1
    diff = _first_diff(mutated, got_hit)
    assert diff
    _record(
        {
            "round": "AG507",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "cutoff": cutoff},
            "clock": {"cutoff": cutoff, "bar0_close": C3, "bar1_close": C4},
            "currency": "quote_ticks_int",
            "got": {
                "hit_fills": got_hit,
                "miss_fills": got_miss,
                "post_cut_inputs_differ": True,
                "mutation_diff": diff,
            },
            "exp": {"hit_fills": [[1, 95, 1], [-1, 92, 1]], "miss_fills": [[1, 95, 1]]},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag507_h2_regression_stop_limit_unfilled_on_last_trigger(request, feedback: str):
    market = protection_market("OHLC", low="90")
    bars = [source.to_dict() for source in market.execution_minutes.rows]
    bars[0]["payload"]["close"] = "91"
    market = replace(market, execution_minutes=bundle("suffix-protection", (bars,), assets=ASSETS))
    req = protection_request(stop_limit_distance=3)
    res = endpoint().simulate(financial_request=req, market_inputs=market, strategy=TimedActor(), feedback_policy=feedback)
    got_fills = [list(x) for x in fill_prices(res)]
    assert got_fills == [[1, 95, 1]]
    got_base = sum(balances(res)[(0, 1)][:3])
    assert got_base == 1
    _record(
        {
            "round": "AG507",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"feedback": feedback},
            "clock": {"bar0_close": C3, "receipt": RECEIPT},
            "currency": "quote_ticks_int",
            "got": {"fills": got_fills, "base_remaining": got_base},
            "exp": {"fills": [[1, 95, 1]], "base_remaining": 1},
        }
    )


@pytest.mark.parametrize("guard", ["deadline_at_c4", "raw_component_handshake"])
def test_ag507_h3_guard_deadline_and_handshake(request, guard: str):
    if guard == "deadline_at_c4":
        with pytest.raises(ValueError, match="expire after the execution end") as exc:
            prepare_bar1m_close(
                protection_request(deadline=C4),
                protection_market("OHLC", low="90"),
                feedback_policy="SEQUENTIAL_FEEDBACK",
            )
        got = {"error": str(exc.value)}
        exp = {"error_match": "expire after the execution end"}
    else:
        from _quantbt_native import _quantbt_native as native

        prepared = prepare_bar1m_close(
            protection_request(), protection_market("OHLC", low="90"), feedback_policy="SEQUENTIAL_FEEDBACK"
        )
        with pytest.raises(ValueError, match="SCHEMA_HANDSHAKE_REQUIRED") as exc:
            native.NativeFeedbackSessionCore.from_financial_request(
                prepared.request.financial, feedback_policy="SEQUENTIAL_FEEDBACK"
            )
        owner = native.NativeFeedbackSessionCore.from_financial_request(suffix_request().financial)
        owner.close()
        got = {"error": str(exc.value)}
        exp = {"error_match": "SCHEMA_HANDSHAKE_REQUIRED"}
    _record(
        {
            "round": "AG507",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "quote_ticks_int",
            "got": got,
            "exp": exp,
        }
    )
