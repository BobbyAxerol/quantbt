"""AG497. Coupled stop rounding and stop limit at a second-minute gap."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import ActualFillBracket, ExecutionAlgorithmBundle, FillProfitTarget
from tests.q12116 import test_minute_protection_gap_competition as m
from tests.q12116.test_oma_bar1m_suffix_protection import ARRIVAL, ENTRY, protection_request

SEED = 20261497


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


def _frac_request(rounding: RoundingMode, *, lots: int = 3):
    req = protection_request(activation="full_fill", lots=lots, stop_limit_distance=3)
    comp = req.financial
    orders = comp.order_bundle
    (spec,) = orders.algorithm_bundle.tasks
    # 3.5% below 88 = 84.92 -> FLOOR=84, CEILING=85
    frac = LevelSpecV1("fraction", 35, 1000)
    bracket = ActualFillBracket(
        activation="full_fill",
        anchor="activation_vwap",
        oco="fill",
        source="last",
        stop=frac,
        stop_rounding=rounding,
        stop_limit=LevelSpecV1("distance_ticks", 0) if False else None,
        take_profits=(
            FillProfitTarget(
                trigger=LevelSpecV1("distance_ticks", 10),
                limit=LevelSpecV1("distance_ticks", 10),
                quantity=QuantitySpecV1("share", 1),
                rounding=RoundingMode.EXACT,
            ),
        ),
    )
    # Use identical fractional stop & distance_ticks=1? Better: check stop_limit_distance=1 tick
    # OR stop=frac with RoundingMode.FLOOR/CEILING and stop_limit=LevelSpecV1("absolute_ticks", 84 or 85)!
    limit_tick = 84 if rounding is RoundingMode.FLOOR else 85
    bracket = replace(
        bracket,
        stop_limit=LevelSpecV1("absolute_ticks", limit_tick),
    )
    new_spec = replace(spec, policy=bracket)
    return FinancialExecutionRequestV1(
        financial=replace(
            comp,
            order_bundle=replace(orders, algorithm_bundle=ExecutionAlgorithmBundle(tasks=(new_spec,))),
        )
    )


def _gap_market(path: str, o1: int, h1: int, l1: int, c1: int, vol1: int):
    market = m.cor12_market(path)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[0]["payload"].update(open="88", high="92", low="84", close="84", volume="3")
    bars[1]["payload"].update(
        open=str(o1), high=str(h1), low=str(l1), close=str(c1), volume=str(vol1)
    )
    return replace(market, execution_minutes=m.bundle("ag497-gap", (bars,), assets=m.ASSETS))


def _run_warm_cold(req, market, feedback: str, cut: int):
    prepared = m.prepare_bar1m_close(req, market, feedback_policy=feedback)
    with m.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(m.TimedActor())
        snap = warm.checkpoint(caller_schema=m.CALLER, caller_state=b"stop")
        warm.append(m.END, expected_generation=0)
        warm.drain(m.TimedActor())
        direct = warm.result(finalize=True)
    pkt = m.Bar1MCloseCheckpointV1.from_manifest(snap.manifest(), snap.packet)
    cold, state = m.Bar1MCloseStreamV1.restore(
        prepared, pkt, expected_sha256=snap.fingerprint, caller_schema=m.CALLER
    )
    with cold:
        assert state == b"stop"
        cold.append(m.END, expected_generation=0)
        cold.drain(m.TimedActor())
        resumed = cold.result(finalize=True)
        assert m.facts(resumed) == m.facts(direct)
        assert resumed.native.modeled_bar_path_fills_v1() == direct.native.modeled_bar_path_fills_v1()
    return direct


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("rounding", [RoundingMode.FLOOR, RoundingMode.CEILING])
@pytest.mark.parametrize("bar1_open", [84, 85])
def test_ag497_h1a_fractional_stop_rounding_at_gap_open(
    request, feedback: str, path: str, rounding: RoundingMode, bar1_open: int
):
    req = _frac_request(rounding, lots=3)
    mkt = _gap_market(path, bar1_open, bar1_open, bar1_open, bar1_open, 2)
    direct = _run_warm_cold(req, mkt, feedback, m.C3 + 19)

    stop_limit = 84 if rounding is RoundingMode.FLOOR else 85
    sold = 2 if bar1_open >= stop_limit else 0
    exp_fills = [[ENTRY, 88, 3, m.C3]]
    if sold:
        exp_fills.append([101, bar1_open, -sold, m.C4])
    got_fills = [
        [int(r["order_id"]), int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"]), int(r["economic_at"])]
        for r in m.fills(direct)
    ]
    assert got_fills == exp_fills
    acks = [
        [int(r["order_id"]), int(r["economic_at"]), int(r["received_at"])]
        for r in m.reports(direct)
        if r["report_kind"] == 1
    ]
    assert [[a[0], a[1]] for a in acks] == [[ENTRY, ARRIVAL - 1], [101, m.C3]]
    exp_cash = 20000 - 3 * 88 + sold * bar1_open
    got_cash = int(sum(m.balances(direct)[0, 0][:3]))
    got_base = int(sum(m.balances(direct)[0, 1][:3]))
    assert got_cash == exp_cash
    assert got_base == 3 - sold
    assert direct.nav == exp_cash + 100 * (3 - sold)
    _record(
        {
            "round": "AG497",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "path": path, "rounding": rounding.value, "bar1_open": bar1_open, "stop_limit": stop_limit},
            "clock": {"arrival": ARRIVAL - 1, "arm_at": m.C3, "acks": acks, "cut": m.C3 + 19},
            "currency": "quote_ticks_int",
            "got": {"fills": got_fills, "cash": got_cash, "base": got_base, "nav": float(direct.nav)},
            "exp": {"fills": exp_fills, "cash": exp_cash, "base": 3 - sold, "nav": float(exp_cash + 100 * (3 - sold))},
        }
    )


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("rounding", [RoundingMode.FLOOR, RoundingMode.CEILING])
def test_ag497_h1b_fixed_open85_wick_after_exit_invariance(
    request, feedback: str, path: str, rounding: RoundingMode
):
    req = _frac_request(rounding, lots=3)
    mkt_flat = _gap_market(path, 85, 85, 85, 85, 3)
    mkt_wide = _gap_market(path, 85, 92, 80, 80, 3)
    res_flat = _run_warm_cold(req, mkt_flat, feedback, m.C3)
    res_wide = _run_warm_cold(req, mkt_wide, feedback, m.C3)
    econ_flat = {k: v for k, v in m.facts(res_flat).items() if k not in ("plan", "projection")}
    econ_wide = {k: v for k, v in m.facts(res_wide).items() if k not in ("plan", "projection")}
    assert econ_flat == econ_wide
    got_fills = [
        [int(r["order_id"]), int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"]), int(r["economic_at"])]
        for r in m.fills(res_flat)
    ]
    exp_fills = [[ENTRY, 88, 3, m.C3], [101, 85, -3, m.C4]]
    assert got_fills == exp_fills
    exp_cash = 20000 - 3 * 88 + 3 * 85
    assert int(sum(m.balances(res_flat)[0, 0][:3])) == exp_cash
    assert int(sum(m.balances(res_flat)[0, 1][:3])) == 0
    mutated = deepcopy(got_fills)
    mutated[1][1] = 84
    diff = _first_diff(mutated, exp_fills)
    assert diff and "[1][1]" in diff
    _record(
        {
            "round": "AG497",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "path": path, "rounding": rounding.value, "wick_after": ["flat_85", "wide_92_80"]},
            "clock": {"arm_at": m.C3, "exit_at": m.C4},
            "currency": "quote_ticks_int",
            "got": {"fills": got_fills, "exit_count": len(got_fills) - 1, "mutation_diff": diff},
            "exp": {"fills": exp_fills, "exit_count": 1},
        }
    )


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
def test_ag497_h2_regression_second85_depth1(request, feedback: str):
    mkt = _gap_market("OHLC", 85, 85, 85, 85, 1)
    req = protection_request(activation="full_fill", lots=3, stop_limit_distance=3)
    direct = _run_warm_cold(req, mkt, feedback, m.C3)
    got_fills = [
        [int(r["order_id"]), int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"]), int(r["economic_at"])]
        for r in m.fills(direct)
    ]
    exp_fills = [[ENTRY, 88, 3, m.C3], [101, 85, -1, m.C4]]
    assert got_fills == exp_fills
    _record(
        {
            "round": "AG497",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "second": 85, "depth": 1},
            "clock": {"arm_at": m.C3, "exit_at": m.C4},
            "currency": "quote_ticks_int",
            "got": {"fills": got_fills},
            "exp": {"fills": exp_fills},
        }
    )


@pytest.mark.parametrize("guard", ["nonexact_fraction", "zero_fraction"])
def test_ag497_h3_guard_invalid_level_rounding(request, guard: str):
    if guard == "zero_fraction":
        with pytest.raises((ContractError, ValueError)) as exc:
            LevelSpecV1("fraction", 0, 1000)
        got = {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)}
        exp = {"error_type": "ContractError/ValueError"}
    else:
        req = _frac_request(RoundingMode.EXACT, lots=3)
        mkt = _gap_market("OHLC", 85, 85, 85, 85, 2)
        with pytest.raises((ContractError, ValueError)) as exc:
            _run_warm_cold(req, mkt, m.FEEDBACK_POLICIES[0], m.C3)
        got = {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)}
        exp = {"error_type": "ContractError/ValueError"}
    _record(
        {
            "round": "AG497",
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
