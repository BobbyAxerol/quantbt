"""AG496. Rational price visits before and after amendments, with distinct next Opens."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import json
from math import ceil
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import reports
from tests.contracts.test_oma_minute_resolution import bundle
from tests.q12116.test_bar1m_rational_frontier import visit
from tests.q12116.test_oma_bar1m_lifecycle import (
    AMENDED,
    C2,
    C3,
    LATENCY,
    ORDER,
    PRE_RECEIPT,
    RECEIPT,
    REJECTED,
    SECOND,
    UPDATE,
    ZERO,
    amend,
    balances,
    execute,
    fill_rows,
    lifecycle_market,
    lifecycle_request,
    schedule,
)
from tests.q12116.test_oma_bar1m_public_close import ASSETS

SEED = 20261496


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


def _revisit(path: str, high: int, limit: int) -> Fraction:
    points = [100, high, 90, 100] if path == "OHLC" else [100, 90, high, 100]
    seen = 0
    for segment, (a, b) in enumerate(zip(points, points[1:])):
        step = 1 if b > a else -1
        for i in range(1, abs(b - a) + 1):
            tick = a + i * step
            if tick == limit:
                seen += 1
                if seen == 2:
                    return C2 + 20 * SECOND * (segment + Fraction(i, abs(b - a)))
    raise AssertionError("second visit not found")


def _market_vol(path: str, high: int, volume: str = "2", next_open: str | None = None):
    market = lifecycle_market(path, volume=volume, next_open=next_open)
    bars = [s.to_dict() for s in market.execution_minutes.rows]
    bars[0]["payload"]["high"] = str(high)
    return replace(market, execution_minutes=bundle("rational-ag496", (bars,), assets=ASSETS))


def _got_summary(result, actor):
    ord_reports = [
        {
            "report_id": int(r["report_id"]),
            "order_id": int(r["order_id"]),
            "revision_id": int(r["revision_id"]),
            "report_kind": int(r["report_kind"]),
            "economic_at": int(r["economic_at"]),
            "received_at": int(r["received_at"]),
            "fill_delta_lots": 0 if r["fill_delta_lots"] is None else int(r["fill_delta_lots"]),
            "fill_price_ticks": None if r["fill_price_ticks"] is None else int(r["fill_price_ticks"]),
            "reason": r["reason"],
        }
        for r in reports(result)
        if r["order_id"] == ORDER
    ]
    bal = balances(result)
    return {
        "fills": [list(x) for x in fill_rows(result)],
        "cash": list(bal[0, 0][:3]),
        "base": list(bal[0, 1][:3]),
        "pre_receipt_quotes": sorted({int(q) for at, _, q in actor.trace if at == PRE_RECEIPT}),
        "reports": ord_reports,
        "rejects": [r for r in ord_reports if r["report_kind"] == REJECTED or r["reason"]],
        "acks": [(r["revision_id"], r["economic_at"], r["received_at"]) for r in ord_reports if r["report_kind"] in (1, AMENDED)],
    }


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("action_kind", ("shrink_2_to_1", "reprice_108_to_114"))
@pytest.mark.parametrize("effect_side", ("floor", "ceil"))
def test_ag496_h1a_floor_ceil_shrink_and_reprice(
    request, feedback: str, path: str, action_kind: str, effect_side: str
):
    high, limit = 113, 108
    touch1 = visit(path, high, limit)
    assert touch1.denominator > 1
    effect = int(touch1) if effect_side == "floor" else ceil(touch1)
    upd = amend(total=1, price=108) if action_kind == "shrink_2_to_1" else amend(total=2, price=114)
    submitted = schedule(upd, effect, limit=limit, lots=2)
    req = lifecycle_request(submitted, base=2)
    mkt = _market_vol(path, high, volume="2")
    result, actor = execute(req, mkt, submitted, feedback)
    got = _got_summary(result, actor)

    if effect_side == "floor":
        if action_kind == "shrink_2_to_1":
            exp_fills = [[2, 108, 1, C3, C3, RECEIPT]]
            exp_cash, exp_base = [20108, 0, 0], [1, 0, 0]
        else:
            exp_fills = []
            exp_cash, exp_base = [20000, 0, 0], [0, 2, 0]
        assert got["rejects"] == []
        assert any(r["report_kind"] == AMENDED and r["revision_id"] == 2 for r in got["reports"])
    else:
        exp_fills = [[1, 108, 2, C3, C3, RECEIPT]]
        exp_cash, exp_base = [20216, 0, 0], [0, 0, 0]
        assert got["rejects"], got["reports"]

    assert got["fills"] == exp_fills
    assert got["cash"] == exp_cash
    assert got["base"] == exp_base
    assert got["pre_receipt_quotes"] == [20000]
    _record(
        {
            "round": "AG496",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "path": path, "action_kind": action_kind, "effect_side": effect_side},
            "clock": {
                "submit_place": C2 - 2,
                "arrival_place": C2 - 1,
                "submit_amend": effect - LATENCY["amend"],
                "effect_amend": effect,
                "touch1_num": touch1.numerator,
                "touch1_den": touch1.denominator,
                "acks": got["acks"],
                "seal": C3,
                "receipt": RECEIPT,
            },
            "currency": "quote_ticks_int",
            "got": {k: got[k] for k in ("fills", "cash", "base", "rejects", "acks")},
            "exp": {"fills": exp_fills, "cash": exp_cash, "base": exp_base},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("effect_point", ("floor_t1", "ceil_t1", "ceil_t2"))
def test_ag496_h1b_same_minute_revisit_and_future_invariance(
    request, feedback: str, path: str, effect_point: str
):
    high, limit = 113, 108
    touch1 = visit(path, high, limit)
    touch2 = _revisit(path, high, limit)
    assert touch1 < touch2
    effect = {"floor_t1": int(touch1), "ceil_t1": ceil(touch1), "ceil_t2": ceil(touch2)}[effect_point]
    upd = amend(total=1, price=limit)
    submitted = schedule(upd, effect, limit=114, lots=1)
    req = lifecycle_request(submitted, base=1)
    mkt_a = _market_vol(path, high, volume="1", next_open="100")
    mkt_b = _market_vol(path, high, volume="1", next_open="120")
    res_a, act_a = execute(req, mkt_a, submitted, feedback)
    res_b, act_b = execute(req, mkt_b, submitted, feedback)
    got_a = _got_summary(res_a, act_a)
    got_b = _got_summary(res_b, act_b)

    hit = effect_point in ("floor_t1", "ceil_t1")
    fill_px = 109 if effect_point == "ceil_t1" else 108
    exp_fills = [[2, fill_px, 1, C3, C3, RECEIPT]] if hit else []
    exp_cash = [20000 + fill_px * int(hit), 0, 0]
    exp_base = [0, 1 - int(hit), 0]
    assert got_a["fills"] == exp_fills
    assert got_a["cash"] == exp_cash
    assert got_a["base"] == exp_base
    if hit:
        assert got_a["fills"] == got_b["fills"]
    else:
        # Still resting at 108 after bar 1: bar-2 open=120 fills in bar 2 (C4),
        # while bar-1 PRE_RECEIPT trace stays identically 20000.
        assert got_b["pre_receipt_quotes"] == [20000]
        assert any(f[3] > C3 for f in got_b["fills"])
    assert got_a["pre_receipt_quotes"] == got_b["pre_receipt_quotes"] == [20000]

    mutated = deepcopy(got_a["cash"])
    mutated[0] += 1
    diff = _first_diff(mutated, exp_cash)
    assert diff and "[0]" in diff
    _record(
        {
            "round": "AG496",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "path": path, "effect_point": effect_point},
            "clock": {
                "submit_amend": effect - LATENCY["amend"],
                "effect_amend": effect,
                "touch1_num": touch1.numerator,
                "touch1_den": touch1.denominator,
                "touch2_num": touch2.numerator,
                "touch2_den": touch2.denominator,
                "acks": got_a["acks"],
            },
            "currency": "quote_ticks_int",
            "got": {"fills": got_a["fills"], "cash": got_a["cash"], "base": got_a["base"], "mutation_diff": diff},
            "exp": {"fills": exp_fills, "cash": exp_cash, "base": exp_base},
        }
    )


@pytest.mark.parametrize("shift", (-1, 0))
def test_ag496_h2_regression_cancel_rational_touch(request, shift: int):
    high, limit = 113, 108
    touch = visit("OHLC", high, limit)
    effect = ceil(touch) + shift
    cancel = OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=ORDER)
    submitted = schedule(cancel, effect, limit=limit)
    result, actor = execute(
        lifecycle_request(submitted), _market_vol("OHLC", high, volume="1"), submitted, FEEDBACK_POLICIES[0]
    )
    hit = int(touch <= effect)
    exp_fills = [[1, limit, 1, C3, C3, RECEIPT]] if hit else []
    got = _got_summary(result, actor)
    assert got["fills"] == exp_fills
    assert got["cash"] == [20000 + limit * hit, 0, 0]
    _record(
        {
            "round": "AG496",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"path": "OHLC", "high": high, "limit": limit, "shift": shift},
            "clock": {"effect": effect, "seal": C3, "receipt": RECEIPT},
            "currency": "quote_ticks_int",
            "got": {"fills": got["fills"], "cash": got["cash"]},
            "exp": {"fills": exp_fills, "cash": [20000 + limit * hit, 0, 0]},
        }
    )


@pytest.mark.parametrize("bad_price", (0, 2_000_000))
def test_ag496_h3_guard_invalid_amend_price(request, bad_price: int):
    effect = int(visit("OHLC", 113, 108))
    if bad_price == 0:
        with pytest.raises(ValueError) as exc:
            upd = amend(total=1, price=bad_price)
            submitted = schedule(upd, effect, limit=108)
            execute(lifecycle_request(submitted), _market_vol("OHLC", 113, volume="1"), submitted, FEEDBACK_POLICIES[0])
        got = {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)}
        exp = {"error_type": "ValueError"}
    else:
        upd = amend(total=1, price=bad_price)
        submitted = schedule(upd, effect, limit=108)
        result, actor = execute(
            lifecycle_request(submitted), _market_vol("OHLC", 113, volume="1"), submitted, FEEDBACK_POLICIES[0]
        )
        got = _got_summary(result, actor)
        assert got["rejects"], got["reports"]
        got = {"rejects": got["rejects"]}
        exp = {"rejected": True}
    _record(
        {
            "round": "AG496",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"bad_price": bad_price},
            "clock": {"effect": effect},
            "currency": "quote_ticks_int",
            "got": got,
            "exp": exp,
        }
    )
