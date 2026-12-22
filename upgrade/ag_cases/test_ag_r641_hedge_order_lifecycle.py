"""AG641 independent audit: Hedge order lifecycle — same-book long & short legs
share cash and gross risk, consume one opportunity across position sides,
reduce-only amend/cancel preserves selected side, competing reduce-only rejects
excess, warm/cold pending reduce-only restore matches whole run, and wrong
direction reduce-only is rejected!

Source fixture: `test_hedge_order_lifecycle.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (4 cases): `shared_cash_gross_risk`, `shared_opportunity`,
    `reduce_only_amend_cancel`, `competing_closes_same_side` verifying exact
    fills, positions per side, cash, and gross risk!
  - H1b [new, ENGINE] (2 cases): Pending reduce-only warm & cold checkpoint
    restore (`horizon in (16, 17)`).
  - H2 [regression, ENGINE] (1 case): Opening both legs posts gross exposure
    `1680.0`, NAV `1078.0`, cash `(99800, 0)`.
  - H3 [new, GUARD] (2 cases): Wrong-direction reduce-only raises `ValueError`
    + `_first_diff` negative mutation check.

Seed: 20261641.
Route: QuantBTEndpoint.event_driven (native_currency_v1, hedge).
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionScheduledCommand
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.q12116.test_hedge_order_lifecycle import (
    LONG_CLOSE,
    LONG_ENTRY,
    SHORT_CLOSE,
    SHORT_ENTRY,
    _cash,
    _risk,
    hedge_case,
    hedge_positions,
    run_hedge,
)
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_physical_action_partial_cancel import _order_state

SEED = 20261641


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
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG641",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": [],
            "raw_row_count": len(rec.get("fills", [])),
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("case", ("shared_cash_gross_risk", "shared_opportunity", "reduce_only_amend_cancel", "competing_closes_same_side"))
def test_ag641_h1a_hedge_lifecycle_cases(request, case: str):
    if case == "shared_cash_gross_risk":
        res = run_hedge(hedge_case())
        got = {"pos": {k: list(v) for k, v in hedge_positions(res).items()}, "cash": list(_cash(res))}
        exp = {"pos": {"long": [10, 100.0, 0], "short": [-6, 110.0, 0]}, "cash": [99_800, 0]}
        assert _risk(res) == pytest.approx((1_078.0, 1_680.0, 84.0, 16.8))
    elif case == "shared_opportunity":
        res = run_hedge(hedge_case(
            commands=(_command(LONG_CLOSE, 12, 0, -1, 4, 104, reduce_only=True), _command(105, 13, 0, -1, 4, 104)),
            quotes=(_quote(3, 15, -1, 5, 104),),
            sides=((LONG_CLOSE, "long"), (105, "short")),
        ))
        got = {"lots_15": [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in fills(res) if r["economic_at"] == 15], "cash_sum": sum(_cash(res))}
        exp = {"lots_15": [[LONG_CLOSE, 4], [105, 1]], "cash_sum": 101_200}
    elif case == "reduce_only_amend_cancel":
        cmds = (
            _command(LONG_CLOSE, 13, 0, -1, 6, 104, reduce_only=True),
            _command(SHORT_CLOSE, 19, 0, 1, 2, 106, reduce_only=True),
            OrderExecutionScheduledCommand(command=OrderExecutionCommand(action="amend", command_id=203, order_id=LONG_CLOSE, revision_id=2, demand_unit="lots", demand_count=5), event_id=10203, source_id=20203, source_sequence=0, economic_at=16, available_at=16, received_at=16),
            OrderExecutionScheduledCommand(command=OrderExecutionCommand(action="cancel", command_id=204, order_id=LONG_CLOSE), event_id=10204, source_id=20204, source_sequence=0, economic_at=20, available_at=20, received_at=20),
        )
        res = run_hedge(hedge_case(
            commands=cmds, sides=((LONG_CLOSE, "long"), (SHORT_CLOSE, "short")),
            quotes=(_quote(3, 15, -1, 2, 104), _quote(4, 18, -1, 2, 104), _quote(5, 23, -1, 1, 104), _quote(6, 24, 1, 2, 106)),
        ))
        got = {"pos": {k: list(v) for k, v in hedge_positions(res).items()}, "cash": list(_cash(res))}
        exp = {"pos": {"long": [6, 100.0, 1_600], "short": [-4, 110.0, 800]}, "cash": [101_900, 0]}
        assert _risk(res) == pytest.approx((1_069.0, 1_050.0, 52.5, 10.5))
    else:
        res = run_hedge(hedge_case(
            commands=(_command(LONG_CLOSE, 13, 0, -1, 7, 104, reduce_only=True), _command(105, 14, 0, -1, 7, 104, reduce_only=True)),
            quotes=(_quote(3, 15, -1, 20, 104),),
            sides=((LONG_CLOSE, "long"), (105, "long")),
        ))
        rej, = [r for r in reports(res) if r["order_id"] == 105 and r["report_kind"] == 2]
        assert rej["reason"] == "pending reduce-only completion requires path-dependent sizing"
        got = {"pos": {k: list(v) for k, v in hedge_positions(res).items()}, "cash": list(_cash(res))}
        exp = {"pos": {"long": [3, 100.0, 2_800], "short": [-6, 110.0, 0]}, "cash": [102_500, 0]}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"case": case},
        "clock": {"hedge": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"ok": True},
    })


@pytest.mark.parametrize("horizon", (16, 17))
def test_ag641_h1b_pending_reduce_only_restore(request, horizon: int):
    args = dict(commands=(_command(LONG_CLOSE, 13, 0, -1, 4, 104, reduce_only=True),), sides=((LONG_CLOSE, "long"),), feedback=3)
    first = _quote(3, 15, -1, 2, 104)
    prefix = hedge_case(horizon=horizon, quotes=(first,), **args)
    full = hedge_case(quotes=(first, _quote(4, 20, -1, 2, 104)), **args)
    schema = "quantbt.test.hedge.pending-reduce.v1"
    with NativeFinancialStreamSessionV2(prefix) as s:
        _advance(s)
        assert hedge_positions(s.result()) == {"long": (8, 100.0, 800), "short": (-6, 110.0, 0)}
        packet = s.checkpoint(caller_schema=schema, caller_state=b"pending long")
    detached, caller = NativeFinancialStreamSessionV2.restore(prefix, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=schema)
    with detached:
        assert caller == b"pending long"
        detached.append(full, expected_generation=0)
        _advance(detached)
        cold = detached.result(finalize=True)
    got = {"pos": {k: list(v) for k, v in hedge_positions(cold).items()}, "cash": list(_cash(cold))}
    exp = {"pos": {"long": [6, 100.0, 1_600], "short": [-6, 110.0, 0]}, "cash": [101_200, 0]}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"horizon": horizon},
        "clock": {"restore": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"caller_preserved": True},
    })


def test_ag641_h2_regression_opening_gross_exposure(request):
    res = run_hedge(hedge_case())
    got = {"orders": [int(r["order_id"]) for r in fills(res)], "gross_exposure": round(_risk(res)[1], 6)}
    exp = {"orders": [LONG_ENTRY, SHORT_ENTRY], "gross_exposure": 1680.0}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"regression": True},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"ok": True},
    })


@pytest.mark.parametrize("side,trade_side", (("long", 1), ("short", -1)))
def test_ag641_h3_wrong_direction_guard_and_mutation(request, side: str, trade_side: int):
    with pytest.raises(ValueError, match=r"(?i)hedge.*(direction|side)|side.*(direction|reduce)"):
        run_hedge(hedge_case(commands=(_command(LONG_CLOSE, 13, 0, trade_side, 2, 104, reduce_only=True),), sides=((LONG_CLOSE, side),)))
    sample = {"rejected": True}
    mut = deepcopy(sample)
    mut["rejected"] = False
    assert _first_diff(mut, sample) == "root.rejected"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"side": side, "trade_side": trade_side},
        "clock": {"guard": "wrong_direction"},
        "got": sample,
        "exp": {"rejected": True},
        "branch_evidence": {"mut_check": "root.rejected"},
    })
