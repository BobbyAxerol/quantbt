"""AG560. owned bar funding consecutive revisions."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from quantbt.planning.bar1m import prepare_bar1m_close

from tests.q12116.test_bar1m_pooled_composition import cold_result
from tests.q12116.test_bar1m_pooled_trading import C2, C5, END, PoolReader, pool_case
from tests.q12116.test_modeled_immediate_match_frontier import _command
from tests.q12116.test_oma_bar1m_funding_episode_custody import four_revision_market, with_later_fixing
from tests.q12116.test_oma_bar1m_intraminute_funding import C3, C4, MINUTE, NEXT_PAYMENT, PAYMENT, Actor, endpoint, market, request as make_request
from tests.q12116.test_owned_bar_funding import owned
from tests.q12116.test_shared_owned_orders import fills, wallets

SEED = 20261560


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
            "round": "AG560",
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


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize(
    "after,depth,rate,lots,cost,closed",
    [
        (False, 4, "0.002", 10, -2, 4),
        (False, 0, "0.002", 10, -2, 0),
        (False, 4, "-0.002", 10, 2, 0),
        (True, 4, "0.002", 0, 0, 0),
    ],
)
def test_ag560_h1a_one_seal_fixing_and_partial_liq(
    request, feedback, after: bool, depth: int, rate: str, lots: int, cost: int, closed: int
):
    r = make_request()
    m = with_later_fixing(market(entry_after_entitlement=after, depth=depth, rate=rate), C3 + 38)
    p = prepare_bar1m_close(r, m, feedback_policy=feedback)
    plan = owned(p)
    out = endpoint().simulate(financial_request=r, market_inputs=m, strategy=Actor(), feedback_policy=feedback)
    split = plan.reconcile(out, expected_plan_identity=plan.identity)
    (bill,) = split.funding
    got = {
        "lots": int(bill.payment.entitled_lots[0][1]),
        "cost": int(bill.payment.amount_counts[0][1]),
        "net_after": int(split.received_lots(C3 + 38)[0, 0, "net", "a"]),
        "cash": int(wallets(split)[0, 1][0]),
    }
    exp = {"lots": lots, "cost": cost, "net_after": 10 - closed, "cash": 200 + cost - 18 * closed}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["cash"] += 1
    assert _first_diff(mut, exp) == "root.cash"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": str(feedback), "after": after, "depth": depth, "rate": rate},
        "clock": {"econ": C3, "recv": C3 + 38},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"mut_check": "root.cash"},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag560_h1a_consecutive_revisions_preserve_original_lots(request, feedback):
    r, m, end = four_revision_market()
    p = prepare_bar1m_close(r, m, feedback_policy=feedback)
    plan = owned(p)
    out = cold_result(p, Actor, C4 + 2 * MINUTE + 26, end)
    split = plan.reconcile(out, expected_plan_identity=plan.identity)
    got_bills = [
        [int(b.payment.payment_id), int(b.payment.revision), int(b.payment.entitled_lots[0][1]), int(b.payment.amount_counts[0][1])]
        for b in split.funding
    ]
    exp_bills = [[int(NEXT_PAYMENT), 0, 6, -6], [int(PAYMENT), 4, 10, -3]]
    got = {"bills": got_bills, "cash": int(wallets(split)[0, 1][0])}
    exp = {"bills": exp_bills, "cash": 119}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["bills"][1][2] += 1
    assert _first_diff(mut, exp) == "root.bills[1][2]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": str(feedback), "mode": "four_revision_restore"},
        "clock": {"cut": C4 + 2 * MINUTE + 26},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"mut_check": "root.bills[1][2]"},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag560_h1b_depth_shift_keeps_fixing_allocation_invariant(request, feedback):
    r = make_request()
    m0 = with_later_fixing(market(depth=0, rate="0.002"), C3 + 38)
    m4 = with_later_fixing(market(depth=4, rate="0.002"), C3 + 38)
    assert m0 != m4
    def bill_of(m):
        p = prepare_bar1m_close(r, m, feedback_policy=feedback)
        pl = owned(p)
        out = endpoint().simulate(financial_request=r, market_inputs=m, strategy=Actor(), feedback_policy=feedback)
        (b,) = pl.reconcile(out, expected_plan_identity=pl.identity).funding
        return {"lots": int(b.payment.entitled_lots[0][1]), "cost": int(b.payment.amount_counts[0][1])}
    g0, g4 = bill_of(m0), bill_of(m4)
    assert _first_diff(g0, g4) is None
    mut = deepcopy(g0)
    mut["cost"] += 1
    assert _first_diff(mut, g4) == "root.cost"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"feedback": str(feedback)},
        "clock": {"depths": [0, 4]},
        "got": g0,
        "exp": g4,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.cost"},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag560_h2_regression_two_wallets_barrier(request, feedback):
    r, m = pool_case(third_traded=False, funding=True)
    b = r.financial.order_bundle
    orders = (*b.scheduled_commands, _command(82, C2 - 6, 0, 1, 2, 100))
    r = type(r)(financial=replace(r.financial, order_bundle=replace(b, scheduled_commands=orders)))
    p = prepare_bar1m_close(r, m, feedback_policy=feedback)
    (task,) = b.algorithm_bundle.tasks
    owners = ((task.command_id_base, "a"), *((s.command.command_id, "b" if s.command.order_id == 82 else "c") for s in orders))
    plan = owned(p, owners)
    out = cold_result(p, PoolReader, C5 + 25, END)
    split = plan.reconcile(out, expected_plan_identity=plan.identity)
    actual_fills = [
        [int(f.order_id), int(f.signed_lots), int(f.physical_realized_count), bool(f.forced)]
        for f in fills(split)
    ]
    forced_lots = sum(f.signed_lots for f in fills(split) if f.forced)
    assert forced_lots == -4
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"feedback": str(feedback)},
        "clock": {"regression": "two_wallets_barrier"},
        "got": {"forced_lots": int(forced_lots)},
        "exp": {"forced_lots": -4},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("bad_kind", ["forged_fixing", "early_settlement"])
def test_ag560_h3_forged_visit_guard(request, monkeypatch, bad_kind: str):
    r = make_request()
    m = market()
    policy = FEEDBACK_POLICIES[0]
    plan = owned(prepare_bar1m_close(r, m, feedback_policy=policy))
    out = endpoint().simulate(financial_request=r, market_inputs=m, strategy=Actor(), feedback_policy=policy)
    from quantbt.alpha_portfolio import _owned_funding_visits as visits
    from quantbt.alpha_portfolio import _owned_readback as readback
    raw = out.native.modeled_bar_funding_episodes_v1()
    (row,) = raw["rows"]
    edited = dict(raw, rows=[dict(row, fixing=row["settlement"])]) if bad_kind == "forged_fixing" else dict(raw, rows=[dict(row, settlement=dict(row["settlement"], received_at=C3))])
    proxy = SimpleNamespace(modeled_bar_funding_episodes_v1=lambda: edited)
    monkeypatch.setattr(
        readback,
        "funding_visits",
        lambda req, native, dispatch, pages: visits.funding_visits(req, proxy, dispatch, pages),
    )
    with pytest.raises((OutcomeInvalid, OutcomeUnavailable, ValueError)) as exc:
        plan.reconcile(out, expected_plan_identity=plan.identity)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"bad_kind": bad_kind},
        "clock": {"guard": bad_kind},
        "got": {"error_type": type(exc.value).__name__},
        "exp": {"rejected": True},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": bad_kind},
    })
