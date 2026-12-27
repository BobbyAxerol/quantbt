"""AG559. shared reduction authority owner short."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand

from tests.q12116.test_hedge_pool_roster import cash, positions
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_oma_risk_recovery import cancel
from tests.q12116.test_shared_owned_orders import plan
from tests.q12116.test_shared_reduction_authority import OWNERS, envelope, pool_summary, split_plan

SEED = 20261559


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
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG559",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _build_split_req(side: int, total: int, with_second: bool, *, future_px: int | None = None):
    first = _command(10, 1, 0, -side, 4, 100, reduce_only=True)
    change = replace(
        cancel(30, 10, 7),
        command=OrderExecutionCommand(
            command_id=30, action="amend", order_id=10, revision_id=2,
            demand_unit="lots", demand_count=total, price_ticks=100,
        ),
    )
    cmds = [first, change]
    roster = [(10, "a"), (30, "a")]
    if with_second:
        cmds.append(_command(20, 15, 0, -side, 3, 100, reduce_only=True))
        roster.append((20, "b"))
    quotes = [_quote(1, 6, -side, 1, 100), _quote(2, 13, -side, 9, 100), _quote(3, 20, -side, 9, 100)]
    if future_px is not None:
        quotes.append(_quote(4, 25, -side, 1, future_px))
    req = gross(tuple(cmds), tuple(quotes), opening_lots=8 * side)
    split = ((0, 0, "a", 5 * side), (0, 0, "b", 3 * side))
    return req, tuple(roster), split


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("total", [2, 4, 5])
@pytest.mark.parametrize("with_second", [False, True])
def test_ag559_h1a_split_authority_amended_total(request, side: int, total: int, with_second: bool):
    req, roster, split = _build_split_req(side, total, with_second)
    out = split_plan(req, roster, split).simulate()
    got = {
        "a_at_8": int(out.received_lots(8)[0, 0, "net", "a"]),
        "b_at_8": int(out.received_lots(8)[0, 0, "net", "b"]),
        "a_at_9": int(out.received_lots(9)[0, 0, "net", "a"]),
        "b_at_9": int(out.received_lots(9)[0, 0, "net", "b"]),
        "a_final": int(out.received_lots(40)[0, 0, "net", "a"]),
        "b_final": int(out.received_lots(40)[0, 0, "net", "b"]),
    }
    exp = {
        "a_at_8": 5 * side,
        "b_at_8": 3 * side,
        "a_at_9": 4 * side,
        "b_at_9": 3 * side,
        "a_final": (5 - total) * side,
        "b_final": 0 if with_second else 3 * side,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["a_final"] += 1
    assert _first_diff(mut, exp) == "root.a_final"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"side": side, "total": total, "with_second": with_second},
        "clock": {"partial_a": 6, "amend_a": 7, "ord_b": 15, "quote3": 20},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": total + (3 if with_second else 0),
        "branch_evidence": {"b_untouched_by_a": True, "mut_check": "root.a_final"},
    })


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("total", [2, 4])
def test_ag559_h1b_future_quote_divergence_invariance(request, side: int, total: int):
    r_lo, ros, spl = _build_split_req(side, total, True, future_px=100)
    r_hi, _, _ = _build_split_req(side, total, True, future_px=110)
    assert r_lo.financial.order_bundle.opportunities[-1].price_ticks != r_hi.financial.order_bundle.opportunities[-1].price_ticks
    o_lo = split_plan(r_lo, ros, spl).simulate()
    o_hi = split_plan(r_hi, ros, spl).simulate()
    g_lo = {"a": int(o_lo.received_lots(22)[0, 0, "net", "a"]), "b": int(o_lo.received_lots(22)[0, 0, "net", "b"])}
    g_hi = {"a": int(o_hi.received_lots(22)[0, 0, "net", "a"]), "b": int(o_hi.received_lots(22)[0, 0, "net", "b"])}
    assert _first_diff(g_lo, g_hi) is None
    mut = deepcopy(g_lo)
    mut["b"] += 1
    assert _first_diff(mut, g_hi) == "root.b"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "total": total},
        "clock": {"future_quote": 25},
        "got": g_lo,
        "exp": g_hi,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.b"},
    })


@pytest.mark.parametrize("funding", [True, False])
def test_ag559_h2_regression_joint_two_fx_wallets(request, funding: bool):
    out = plan(envelope(funding=funding), OWNERS).simulate()
    assert cash(out.physical) == {(0, 0): 98800 if funding else 99800, (7, 1): 29900 if funding else 29800}
    row = pool_summary(out)
    assert row["nav"] == 1734 - 8 * funding
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"funding": funding},
        "clock": {"regression": "test_joint_two_fx_wallets_scenario_offsets_by_physical_side"},
        "got": {"nav": int(row["nav"])},
        "exp": {"nav": 1734 - 8 * funding},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("guard_kind", ["owner_short_1lot", "changed_scenario_grid"])
def test_ag559_h3_authority_and_scenario_guards(request, guard_kind: str):
    if guard_kind == "owner_short_1lot":
        req, roster, split = _build_split_req(1, 6, True)
        with pytest.raises(ValueError, match="opening lots") as exc:
            split_plan(req, roster, split)
    else:
        req = envelope().financial
        risk = req.risk_request
        shock = risk.scenarios[1]
        adapted = replace(shock, collateral_factors=(1.0, 0.7))
        with pytest.raises(ValueError, match="scenario grid") as exc:
            FinancialExecutionRequestV1(financial=replace(req, risk_request=replace(risk, scenarios=(risk.scenarios[0], adapted))))
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"guard_kind": guard_kind},
        "clock": {"guard": guard_kind},
        "got": {"error": type(exc.value).__name__},
        "exp": {"rejected": True},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": guard_kind},
    })
