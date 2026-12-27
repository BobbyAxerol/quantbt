"""AG541. Check cross-minute risk recovery and one-tick liquidation economics."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports

from tests.q12116.test_oma_bar1m_active_maintenance import (
    C3, END, ENTRY, RECEIPT, RiskActor,
)
from tests.q12116.test_oma_bar1m_close_stream import facts
from tests.q12116.test_oma_bar1m_cross_minute_maintenance import (
    ARRIVAL_ORDER, CALLER, cash_and_position, cross_minute_case, execute,
)
from tests.q12116.test_oma_bar1m_multi_close import C4
from tests.q12116.test_oma_joint_funding_risk import _clock, _rows

SEED = 20261541


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows_out = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows_out.append({
            "round": "AG541",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": rec["currency_unit"],
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows_out, indent=2) + "\n", encoding="utf-8")


def _role() -> str:
    return os.environ.get("AG_ROLE", "unknown")


def _case_with_exec_px(
    future_mark: str, exec_px: int, *, future_high: str = "120"
):
    req, inputs = cross_minute_case(
        first_mark="65", future_mark=future_mark, depth=4, funded=False
    )
    if future_high != "120":
        bars = [r.to_dict() for r in inputs.execution_minutes.rows]
        bars[1]["payload"]["high"] = future_high
        from tests.q12116.test_oma_bar1m_active_maintenance import derivative_bundle
        inputs = replace(inputs, execution_minutes=derivative_bundle("ag541-exec", (bars,)))
    active = inputs.active_maintenance
    quotes = tuple(
        replace(q, event=replace(q.event, price_ticks=exec_px))
        for q in active.executable_quotes
    )
    checks = tuple(
        replace(c, payload=(*c.payload[:-1], exec_px))
        for c in active.additional_checks
    )
    return req, replace(
        inputs,
        active_maintenance=replace(active, executable_quotes=quotes, additional_checks=checks),
    )


def _measure(res):
    cash_avail, cash_res, lots, realized = cash_and_position(res)
    fees = [int(r["count"]) for r in _rows(res, "account.fees")]
    fls = [
        {
            "order_id": int(r["order_id"]),
            "side": int(r["side"]),
            "price_ticks": int(r["fill_price_ticks"]),
            "lots": int(r["fill_delta_lots"]),
        }
        for r in fills(res)
    ]
    exits = [dict(r) for r in fls if r["order_id"] == ARRIVAL_ORDER]
    return {
        "raw_row_count": len(fls),
        "raw_total_lots": sum(r["lots"] for r in fls),
        "cash_available": int(cash_avail),
        "cash_reserved": int(cash_res),
        "terminal_lots": int(lots),
        "realized": int(realized),
        "fees": fees,
        "fills": fls,
        "exits": exits,
    }


def _oracle(future_mark: str, exec_px: int):
    reduced = future_mark == "65"
    # Entry 10 lots @ 100, fee=2, opening=300 -> cash=298.
    # If reduced: 4 lots sold @ exec_px, fee=2 -> realized = 4*(exec_px - 100), cash = 298 + realized - 2
    realized = 4 * (exec_px - 100) if reduced else 0
    cash = 298 + realized - (2 if reduced else 0)
    fls = [{"order_id": ENTRY, "side": 1, "price_ticks": 100, "lots": 10}]
    if reduced:
        fls.append({"order_id": ARRIVAL_ORDER, "side": -1, "price_ticks": exec_px, "lots": 4})
    exits = [dict(r) for r in fls if r["order_id"] == ARRIVAL_ORDER]
    return {
        "raw_row_count": len(fls),
        "raw_total_lots": sum(r["lots"] for r in fls),
        "cash_available": cash,
        "cash_reserved": 0,
        "terminal_lots": 6 if reduced else 10,
        "realized": realized,
        "fees": [2, 2] if reduced else [2],
        "fills": fls,
        "exits": exits,
    }


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("future_mark", ["65", "80"])
@pytest.mark.parametrize("exec_px", [65, 66])
@pytest.mark.parametrize("horizon", [C3, C4 + 19])
def test_ag541_h1a_cross_minute_1tick_exec_px_and_checkpoint(
    request, feedback: str, future_mark: str, exec_px: int, horizon: int
):
    req, inputs = _case_with_exec_px(future_mark, exec_px)
    prepared = prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    expected_res, expected_actor = execute(req, inputs, feedback)

    actor = RiskActor()
    with Bar1MCloseStreamV1(prepared, horizon=horizon) as warm:
        warm.drain(actor)
        cp = warm.checkpoint(caller_schema=CALLER, caller_state=actor.caller())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        warm_res = warm.result(finalize=True)
        assert facts(warm_res) == facts(expected_res)

    archive = Bar1MCloseCheckpointV1.from_manifest(cp.manifest(), cp.packet)
    restored, caller = Bar1MCloseStreamV1.restore(
        prepared, archive, expected_sha256=archive.fingerprint, caller_schema=CALLER,
    )
    with restored:
        r_actor = RiskActor.restore(caller)
        restored.append(END, expected_generation=0)
        restored.drain(r_actor)
        cold_res = restored.result(finalize=True)
        assert facts(cold_res) == facts(expected_res)
        assert r_actor.caller() == expected_actor.caller()

    got = _measure(cold_res)
    exp = _oracle(future_mark, exec_px)
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"

    mut = deepcopy(got)
    mut["cash_available"] += 1
    assert _first_diff(mut, exp) == "root.cash_available"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"feedback": feedback, "future_mark": future_mark, "exec_px": exec_px, "horizon": horizon},
        "clock": {"horizon": horizon, "entry_recv": RECEIPT, "c3": C3, "c4": C4},
        "currency_unit": "native_ticks",
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "exits": got["exits"],
        "raw_row_count": got["raw_row_count"],
        "raw_total_lots": got["raw_total_lots"],
        "branch_evidence": {"warm_eq_cold": True, "mut_check": "root.cash_available"},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("future_mark", ["65", "80"])
def test_ag541_h1b_future_high_divergence_invariance(request, feedback: str, future_mark: str):
    r_base, i_base = _case_with_exec_px(future_mark, 65, future_high="110")
    r_mut, i_mut = _case_with_exec_px(future_mark, 65, future_high="120")
    assert i_base.execution_minutes.rows[1].to_dict()["payload"]["high"] != i_mut.execution_minutes.rows[1].to_dict()["payload"]["high"]

    res_base, _ = execute(r_base, i_base, feedback)
    res_mut, _ = execute(r_mut, i_mut, feedback)
    got_base = _measure(res_base)
    got_mut = _measure(res_mut)
    assert _first_diff(got_base, got_mut) is None

    mut = deepcopy(got_base)
    mut["realized"] += 1
    assert _first_diff(mut, got_mut) == "root.realized"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"feedback": feedback, "future_mark": future_mark},
        "clock": {"future_high_base": 110, "future_high_mut": 120},
        "currency_unit": "native_ticks",
        "got": got_base,
        "exp": got_mut,
        "fills": got_base["fills"],
        "exits": got_base["exits"],
        "raw_row_count": got_base["raw_row_count"],
        "raw_total_lots": got_base["raw_total_lots"],
        "branch_evidence": {"mut_check": "root.realized"},
    })


@pytest.mark.parametrize("future_mark,exp_cash,exp_lots", [("65", 160, 6), ("80", 298, 10)])
def test_ag541_h2_regression_cross_minute(request, future_mark: str, exp_cash: int, exp_lots: int):
    req, inputs = cross_minute_case(first_mark="65", future_mark=future_mark, depth=4, funded=False)
    res, _ = execute(req, inputs, FEEDBACK_POLICIES[0])
    got = cash_and_position(res)
    assert got == (exp_cash, 0, exp_lots, -136 if exp_lots == 6 else 0)
    fls = [{"order_id": int(r["order_id"]), "lots": int(r["fill_delta_lots"])} for r in fills(res)]
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"future_mark": future_mark},
        "clock": {"c3": C3, "c4": C4},
        "currency_unit": "native_ticks",
        "got": {"cash": int(got[0]), "lots": int(got[2])},
        "exp": {"cash": exp_cash, "lots": exp_lots},
        "fills": fls,
        "exits": [dict(r) for r in fls if r["order_id"] == ARRIVAL_ORDER],
        "raw_row_count": len(fls),
        "raw_total_lots": sum(r["lots"] for r in fls),
        "branch_evidence": {"regression": "test_cross_minute_arrival_uses_actual_risk_and_eligible_depth"},
    })


@pytest.mark.parametrize("guard_kind", ["sealed_boundary", "stale_quote"])
def test_ag541_h3_guards_with_nearest_valid(request, guard_kind: str):
    fb = FEEDBACK_POLICIES[0]
    if guard_kind == "sealed_boundary":
        with pytest.raises(ValueError, match="BAR1M_RISK_DELAY.*next minute") as exc:
            prepare_bar1m_close(*cross_minute_case(arrival_at=C3), feedback_policy=fb)
    else:
        with pytest.raises(ContractError, match="BAR1M_RISK_QUOTE_CLOCK") as exc:
            prepare_bar1m_close(*cross_minute_case(quote_age=1), feedback_policy=fb)
    valid_res, _ = execute(*cross_minute_case(), fb)
    valid_cash = int(cash_and_position(valid_res)[0])
    assert valid_cash == 160
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"guard_kind": guard_kind},
        "clock": {"guard": "prepare_bar1m_close"},
        "currency_unit": "n/a",
        "got": {"error": f"{type(exc.value).__name__}:{exc.value}", "nearest_valid_cash": valid_cash},
        "exp": {"rejected": True, "nearest_valid_cash": 160},
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": guard_kind},
    })
