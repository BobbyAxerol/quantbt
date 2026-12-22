"""AG543-B. Verify the two GTC credit thresholds before any new fill."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution import (
    OrderExecutionCommand,
    OrderExecutionScheduledCommand,
)

from tests.q12116.test_modeled_immediate_match_frontier import _command, _event
from tests.q12116.test_shared_mark_fx_admission import scenario
from tests.q12116.test_shared_owned_orders import fills, plan, wallets

SEED = 202615432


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
        rows.append(rec)
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _build(
    credit: int,
    *,
    with_40: bool,
    fx_age: int,
    ma: int = 24,
    fa: int = 24,
    amend_at: int | None = None,
    fx_refreshed: bool = False,
):
    base = scenario(110, 3, ma, fa, age=100, credit=credit, send_quote=False)
    req = base.financial_request
    f = req.financial
    book = f.order_bundle

    cmds = list(book.scheduled_commands)
    owners = [(10, "a"), (20, "b"), (30, "c")]
    if with_40:
        extra40 = _command(40, 24, 0, -1, 2, 100)
        extra40 = replace(extra40, command=replace(extra40.command, symbol=1))
        cmds.append(extra40)
        owners.append((40, "d"))
    if amend_at is not None:
        amend30 = OrderExecutionScheduledCommand(
            command=OrderExecutionCommand(
                command_id=31, action="amend", order_id=30, revision_id=2,
                demand_unit="lots", demand_count=1, price_ticks=100,
            ),
            event_id=10031, source_id=20031, source_sequence=0,
            economic_at=amend_at, available_at=amend_at, received_at=amend_at,
        )
        cmds.append(amend30)
        owners.append((31, "c"))

    events = list(f.carry_bundle.events)
    events[-1] = replace(events[-1], payload=(1, fx_age))
    if fx_refreshed:
        events.append(
            replace(_event(520, 31, "fx", (1, 100), reference="3", received=50), available_at=31, revision=3)
        )
    else:
        events.append(
            replace(_event(520, 45, "fx", (1, 100), reference="3", received=50), available_at=45, revision=3)
        )

    req = replace(
        req,
        financial=replace(
            f,
            order_bundle=replace(book, scheduled_commands=tuple(cmds)),
            carry_bundle=CarryBundle(tuple(sorted(events, key=lambda e: e.available_at))),
        ),
    )
    return plan(req, tuple(owners))


def _summarize(out):
    r30 = [
        {
            "kind": str(r.report.kind),
            "at": int(r.report.economic_at),
            "recv": int(r.report.received_at),
            "working": int(r.report.working),
            "reason": getattr(r.report, "reject_reason", getattr(r.report, "reason", None)),
        }
        for r in out.receipts
        if r.order_id == 30
    ]
    r40 = [
        {
            "kind": str(r.report.kind),
            "at": int(r.report.economic_at),
            "recv": int(r.report.received_at),
            "working": int(r.report.working),
            "reason": getattr(r.report, "reject_reason", getattr(r.report, "reason", None)),
        }
        for r in out.receipts
        if r.order_id == 40
    ]
    w = wallets(out)
    fls = [(str(r.owner), int(r.order_id), int(r.signed_lots)) for r in fills(out)]
    sym_by_oid = {10: 0, 20: 1, 30: 1, 40: 1}
    running = {0: 0, 1: 0}
    net_trace = []
    for owner, oid, sl in fls:
        sym = sym_by_oid[oid]
        running[sym] += sl
        net_trace.append({
            "owner": owner, "order_id": oid, "symbol": sym,
            "signed_lots": sl, "net_sym0": running[0], "net_sym1": running[1],
        })
    oe = out.physical.native.order_execution
    reject_codes = [int(x) for x in oe.report_reject_codes.tolist()] if hasattr(oe, "report_reject_codes") else []
    report_reasons = [str(x) for x in oe.report_reasons] if hasattr(oe, "report_reasons") else []
    return {
        "r30": r30,
        "r40": r40,
        "w00_avail": int(w[(0, 0)][0]),
        "w00_res": int(w[(0, 0)][1]),
        "w01_avail": int(w[(0, 1)][0]),
        "w01_res": int(w[(0, 1)][1]),
        "fills": [list(x) for x in fls],
        "net_trace": net_trace,
        "exits": [],
        "report_reject_codes": reject_codes,
        "report_reasons": report_reasons,
    }


def _ord40_expected(credit: int) -> tuple[bool, int]:
    # Independent arithmetic oracle from inputs:
    # mark=110 (econ=18, avail=24), fx=3 (econ=19, avail=24, age=100)
    # w(0,1)=67, UPL_sym0=2*(110-100)=20 -> sym0 eq=87*3=261
    # w(0,0)=credit+1 -> nav = 262 + credit (includes ord 30's 4 cash reserve!)
    # IM_40 = (2*110*3 + (3+2+2)*100)/5 = (660 + 700)/5 = 272
    # Each working GTC (30 & 40) adds min_fee=2 to the risk requirement -> required = 272 + 4 = 276 (credit >= 14)!
    nav = 262 + credit
    im_40 = 272
    accepted = nav >= (im_40 + 4)
    return accepted, (8 if accepted else 4)


@pytest.mark.parametrize("credit", [11, 12, 13, 14, 15, 17, 18, 46])
@pytest.mark.parametrize("with_40", [False, True])
def test_ag543b_no_quote_hold_boundary(request, credit: int, with_40: bool):
    """Fresh FX (age=100, avail=24), NO quote after admission: reads exact working hold directly!"""
    out = _build(credit, with_40=with_40, fx_age=100).simulate()
    got = _summarize(out)
    assert ["a", 10, 2] in got["fills"] and ["b", 20, -3] in got["fills"], (
        f"early funding shortfall before ord 30/40: fills={got['fills']}"
    )
    nav = 262 + credit
    im_30, im_40 = 232, 272

    if not with_40:
        exp_sub = {"r30_first": "Accepted", "r40_first": "NONE", "w00_res": 4, "w00_avail": (credit + 1) - 4}
        exp_40_acc = None
    else:
        exp_40_acc, exp_hold = _ord40_expected(credit)
        exp_sub = {
            "r30_first": "Accepted",
            "r40_first": "Accepted" if exp_40_acc else "Rejected",
            "w00_res": exp_hold,
            "w00_avail": (credit + 1) - exp_hold,
        }
    got_sub = {
        "r30_first": got["r30"][0]["kind"],
        "r40_first": got["r40"][0]["kind"] if got["r40"] else "NONE",
        "w00_res": got["w00_res"],
        "w00_avail": got["w00_avail"],
    }
    assert _first_diff(got_sub, exp_sub) is None, (
        f"credit={credit} with_40={with_40} mismatch {_first_diff(got_sub, exp_sub)}: got={got_sub} exp={exp_sub} reasons={got['report_reasons']}"
    )
    if with_40 and not exp_40_acc:
        assert "order risk initial deficit requires a nonreversing risk reduction" in got["report_reasons"]
    mut = deepcopy(got_sub)
    mut["w00_res"] += 1
    assert _first_diff(mut, exp_sub) == "root.w00_res"

    _emit({
        "round": "AG543-B",
        "test_id": request.node.nodeid,
        "kind": "new",
        "layer": "ENGINE",
        "params": {"credit": credit, "with_40": with_40, "ma": 24, "fa": 24, "fx_age": 100},
        "clock": {"fx_econ": 19, "fx_avail": 24, "fx_max_age": 100, "fx_expire": 119, "ord30_at": 25, "ord40_at": 26},
        "currency": "native_ticks",
        "got": got_sub,
        "exp": exp_sub,
        "fills": got["fills"],
        "exits": [],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(abs(r[2]) for r in got["fills"]),
        "branch_evidence": {
            "nav_at_admission": nav,
            "im_30": im_30,
            "im_40": im_40,
            "nav_minus_im40": nav - im_40,
            "ord40_accepted_exp": exp_40_acc,
            "net_trace": got["net_trace"],
            "report_reject_codes": got["report_reject_codes"],
            "report_reasons": got["report_reasons"],
            "mut_check": "root.w00_res",
        },
    })


@pytest.mark.parametrize("credit", [11, 14, 17, 18, 46])
@pytest.mark.parametrize("amend_at", [None, 29, 32])
@pytest.mark.parametrize("fx_refreshed", [False, True])
def test_ag543b_amend_and_stale_fx_no_quote(request, credit: int, amend_at: int | None, fx_refreshed: bool):
    """Compare no-amend vs amend at t=29 (stale) / t=32 (post-refresh) with NO quote after admission."""
    out = _build(credit, with_40=True, fx_age=9, amend_at=amend_at, fx_refreshed=fx_refreshed).simulate()
    got = _summarize(out)
    assert ["a", 10, 2] in got["fills"] and ["b", 20, -3] in got["fills"], (
        f"early funding shortfall before ord 30/40: fills={got['fills']}"
    )
    exp_40_acc, _ = _ord40_expected(credit)
    r30_working = got["r30"][-1]["working"]
    r40_working = got["r40"][-1]["working"] if exp_40_acc else 0
    exp_hold = 2 * r30_working + 2 * r40_working
    got_sub = {
        "r30_first": got["r30"][0]["kind"],
        "r40_first": got["r40"][0]["kind"],
        "w00_res": got["w00_res"],
        "w00_avail": got["w00_avail"],
    }
    exp_sub = {
        "r30_first": "Accepted",
        "r40_first": "Accepted" if exp_40_acc else "Rejected",
        "w00_res": exp_hold,
        "w00_avail": (credit + 1) - exp_hold,
    }
    assert _first_diff(got_sub, exp_sub) is None, (
        f"mismatch {_first_diff(got_sub, exp_sub)}: got={got_sub} exp={exp_sub}"
    )
    if fx_refreshed:
        assert r30_working == (1 if amend_at == 32 else 2)
        assert r40_working == (2 if exp_40_acc else 0)
    mut = deepcopy(got_sub)
    mut["w00_avail"] += 1
    assert _first_diff(mut, exp_sub) == "root.w00_avail"

    _emit({
        "round": "AG543-B",
        "test_id": request.node.nodeid,
        "kind": "new",
        "layer": "ENGINE",
        "params": {"credit": credit, "amend_at": amend_at, "fx_refreshed": fx_refreshed, "fx_age": 9},
        "clock": {"fx_econ": 19, "fx_avail": 24, "fx_max_age": 9, "fx_expire": 28, "fx_refresh": 31 if fx_refreshed else 45, "amend_at": amend_at},
        "currency": "native_ticks",
        "got": got_sub,
        "exp": exp_sub,
        "fills": got["fills"],
        "exits": [],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(abs(r[2]) for r in got["fills"]),
        "branch_evidence": {
            "nav_at_admission": 262 + credit,
            "im_30": 232,
            "im_40": 272,
            "r30_working": r30_working,
            "r40_working": r40_working,
            "net_trace": got["net_trace"],
            "report_reasons": got["report_reasons"],
            "mut_check": "root.w00_avail",
        },
    })


@pytest.mark.parametrize("credit,exp_30", [(46, "Rejected"), (47, "Accepted")])
def test_ag543b_ord30_boundary_ma26_fa26(request, credit: int, exp_30: str):
    """Per Codex ACK 06:01:18Z: shift mark/FX available 24->26 (keep obs 18/19) to isolate ord 30 boundary 46 vs 47 with both a and b filled!"""
    out = _build(credit, with_40=False, fx_age=100, ma=26, fa=26).simulate()
    got = _summarize(out)
    assert ["a", 10, 2] in got["fills"] and ["b", 20, -3] in got["fills"]
    # At t=25 with ma=26, fa=26, engine uses mark=100, fx=2:
    # nav = 67*2 + credit + 1 = 135 + credit; required_30 = (2*100*2 + 500)/5 + 2 = 182 => credit >= 47
    got_sub = {"r30_first": got["r30"][0]["kind"], "w00_res": got["w00_res"], "w00_avail": got["w00_avail"]}
    exp_hold = 4 if exp_30 == "Accepted" else 0
    exp_sub = {"r30_first": exp_30, "w00_res": exp_hold, "w00_avail": (credit + 1) - exp_hold}
    assert _first_diff(got_sub, exp_sub) is None
    mut = deepcopy(got_sub)
    mut["w00_res"] += 1
    assert _first_diff(mut, exp_sub) == "root.w00_res"

    _emit({
        "round": "AG543-B",
        "test_id": request.node.nodeid,
        "kind": "new",
        "layer": "ENGINE",
        "params": {"credit": credit, "ma": 26, "fa": 26},
        "clock": {"mark_obs": 18, "mark_avail": 26, "fx_obs": 19, "fx_avail": 26, "ord30_at": 25},
        "currency": "native_ticks",
        "got": got_sub,
        "exp": exp_sub,
        "fills": got["fills"],
        "exits": [],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(abs(r[2]) for r in got["fills"]),
        "branch_evidence": {"nav_at_25": 135 + credit, "required_30": 182, "net_trace": got["net_trace"], "mut_check": "root.w00_res"},
    })
