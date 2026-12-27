"""AG620 independent audit: Netted risk attribution across fixing vs receipt
positions, maintenance closeout across net-long/net-short, net-flat zero
cashflow, and scope/account-mode guards!

Source fixture: `test_netted_risk_attribution.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (6 cases): `(fixing_at, available) in ((9, 9), (9, 20), (12, 12))`
    x `revised in (False, True)` verifying funding uses actual sleeve lots at
    fixing (NOT receipt position), exact amount counts, fixing/received clock,
    and NAV!
  - H1b [new, ENGINE] (6 cases): `side in (1, -1)` x `depth in (0, 32, 80)` on
    `native_maintenance_uses_real_fills_and_preserves_offsets`, verifying
    proportional liquidation attribution, realized quote counts, balances, NAV.
  - H2 [regression, ENGINE] (2 cases): `net_flat_funding_does_not_create_a_virtual_cashflow`
    and `funding_receipt_wakes_a_new_target_after_the_native_partial_closeout`.
  - H3 [new, GUARD] (2 cases): mismatched `financial_attribution` raises
    `OutcomeInvalid("does not bind")` and physical HEDGE binding raises
    `ValueError("NET account")`.

Seed: 20261620.
Route: NativeFinancialStreamSessionV2 + NettedAlphaIntentsV1.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio.netted_intents import NettedTargetBatchV1
from quantbt.core.carry import CarryBundle
from quantbt.core.outcome_source import OutcomeInvalid
from tests.q12116.test_bb_native_causal_session import PX, book_rows, native_request
from tests.q12116.test_hedge_order_lifecycle import hedge_case
from tests.q12116.test_netted_alpha_intents import INTENTS, market
from tests.q12116.test_netted_risk_attribution import (
    _actor,
    _closeout_request,
    _funding_payload,
    _run,
)
from tests.test_mac_p11_joint import _opportunity, _qualified_request

SEED = 20261620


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
            "round": "AG620",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": rec.get("exits", []),
            "raw_row_count": rec.get("raw_row_count", 0),
            "raw_total_lots": rec.get("raw_total_lots", 0),
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("fixing_at,available", [(9, 9), (9, 20), (12, 12)])
@pytest.mark.parametrize("revised", [False, True])
def test_ag620_h1a_funding_uses_fixing_position(
    request, fixing_at: int, available: int, revised: bool
):
    base = market().financial
    orders = replace(base.order_bundle, decision_times=(3, 12, 17, 35))
    req = _qualified_request(
        replace(
            base,
            order_bundle=orders,
            carry_bundle=CarryBundle(_funding_payload(fixing_at, available, revised=revised)),
        )
    )
    open_ = NettedTargetBatchV1(
        decision_at=3,
        expires_at=11,
        reference_ticks=PX,
        reference_received_at=2,
        limit_ticks=PX,
        targets=INTENTS,
    )
    transfer = NettedTargetBatchV1(
        decision_at=12,
        expires_at=35,
        reference_ticks=PX,
        reference_received_at=11,
        limit_ticks=PX,
        targets=(("1h", 20), ("4h", -80), ("6h", 140)),
    )
    make = lambda: _actor(req, opening=tuple((k, 0) for k, _ in INTENTS), batches=(open_, transfer))
    actor, out = _run(req, make, cut=17)
    (funding,) = actor.financial_attribution(out).funding
    factor = 2 if revised else 1
    got = {
        "final_lots": {k: int(r.lots) for k, r in actor.accounts.items()},
        "entitled": [[k, int(v)] for k, v in funding.entitled_lots],
        "amounts": [[k, int(v)] for k, v in funding.amount_counts],
        "meta": [int(funding.fixing_at), int(funding.received_at), int(funding.revision)],
        "nav": int(out.nav),
    }
    exp = {
        "final_lots": {"1h": 20, "4h": -80, "6h": 140},
        "entitled": [[k, int(v)] for k, v in INTENTS],
        "amounts": [["1h", -12 * factor], ["4h", 8 * factor], ["6h", -4 * factor]],
        "meta": [fixing_at, 31 if revised else 30, int(revised)],
        "nav": 20_000 - 2 - 8 * factor,
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"fixing_at": fixing_at, "available": available, "revised": revised},
        "clock": {"fixing_at": fixing_at, "available": available},
        "got": got,
        "exp": exp,
        "fills": got["amounts"],
        "raw_row_count": len(got["amounts"]),
        "raw_total_lots": sum(abs(v) for _, v in got["amounts"]),
        "branch_evidence": {"mut_check": "root.nav"},
    })


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("depth", [0, 32, 80])
def test_ag620_h1b_maintenance_attribution_real_fills(request, side: int, depth: int):
    req = _closeout_request(depth, side=side)
    opening = tuple((owner, side * lots) for owner, lots in INTENTS)
    actor, out = _run(req, lambda: _actor(req, opening=opening), cut=30)
    proof = actor.financial_attribution(out)
    first = depth * 120 // 160
    other = depth - first
    (cash_row,) = book_rows(out, "account.terminal_balances")
    exp_avail = 1650 - 8 - 18 * depth - (2 if depth else 0)
    actual_liq = (
        [[k, int(q), int(r)] for k, q, r in proof.liquidation_fills[0].portions]
        if proof.liquidation_fills
        else []
    )
    got = {
        "lots": {k: int(v.lots) for k, v in actor.accounts.items()},
        "liq": actual_liq,
        "avail": int(cash_row["available"]),
        "nav": int(out.nav),
    }
    exp = {
        "lots": {"1h": side * (120 - first), "4h": -side * 80, "6h": side * (40 - other)},
        "liq": [["1h", -side * first, 1], ["6h", -side * other, 1]] if depth else [],
        "avail": exp_avail,
        "nav": exp_avail - 20 * (80 - depth),
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["avail"] += 1
    assert _first_diff(mut, exp) == "root.avail"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "depth": depth},
        "clock": {"cut": 30},
        "got": got,
        "exp": exp,
        "fills": actual_liq,
        "raw_row_count": len(actual_liq),
        "raw_total_lots": sum(abs(x[1]) for x in actual_liq),
        "branch_evidence": {"mut_check": "root.avail"},
    })


@pytest.mark.parametrize("case", ["net_flat", "funding_wake"])
def test_ag620_h2_regression_flat_and_wake(request, case: str):
    if case == "net_flat":
        base = native_request(times=(10, 35), carry=_funding_payload(7, 7)).financial
        req = _qualified_request(base)
        actor, out = _run(req, lambda: _actor(req, opening=(("a", 3), ("b", -3))))
        (funding,) = actor.financial_attribution(out).funding
        rows = book_rows(out, "account.cash_postings")
        actual_amounts = [[k, int(v)] for k, v in funding.amount_counts]
        assert actual_amounts == [["a", 0], ["b", 0]]
        assert rows == []
        got = {"amounts": actual_amounts, "postings": len(rows)}
        exp = {"amounts": [["a", 0], ["b", 0]], "postings": 0}
    else:
        req0 = _closeout_request(32)
        base = req0.financial
        opp = _opportunity(2, at=32, symbol=0, side=-1, price=82 * 10_000, lots=8)
        orders = replace(base.order_bundle, opportunities=(*base.order_bundle.opportunities, opp))
        req = _qualified_request(replace(base, order_bundle=orders, as_of=40))
        batch = NettedTargetBatchV1(
            decision_at=30,
            expires_at=40,
            reference_ticks=82 * 10_000,
            reference_received_at=29,
            limit_ticks=82 * 10_000,
            targets=(("1h", 88), ("4h", -80), ("6h", 32)),
        )
        actor, out = _run(req, lambda: _actor(req, batches=(batch,)), cut=30)
        end_lots = int(book_rows(out, "account.terminal_positions")[0]["lots"])
        actual_amounts = [[k, int(v.lots)] for k, v in actor.accounts.items()]
        got = {"end_lots": end_lots, "outstanding": len(actor.outstanding_target_times)}
        exp = {"end_lots": 40, "outstanding": 0}
        assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"case": case},
        "clock": {"regression": case},
        "got": got,
        "exp": exp,
        "fills": actual_amounts,
        "raw_row_count": len(actual_amounts),
        "raw_total_lots": sum(abs(v) for _, v in actual_amounts),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("kind", ["scope_mismatch", "hedge_refused"])
def test_ag620_h3_attribution_and_account_guards(request, kind: str):
    if kind == "scope_mismatch":
        req = _closeout_request(32)
        actor, out = _run(req, lambda: _actor(req, opening=INTENTS), cut=30)
        other = _actor(_closeout_request(80))
        with pytest.raises(OutcomeInvalid, match="does not bind") as err:
            other.financial_attribution(out)
        err_name = type(err.value).__name__
    else:
        req = hedge_case(horizon=0)
        with pytest.raises(ValueError, match="NET account") as err:
            _actor(req, opening=(("a", 0), ("b", 0)))
        err_name = type(err.value).__name__
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"kind": kind},
        "clock": {"guard": kind},
        "got": {"error": err_name},
        "exp": {"error": "OutcomeInvalid" if kind == "scope_mismatch" else "ValueError"},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": kind},
    })
