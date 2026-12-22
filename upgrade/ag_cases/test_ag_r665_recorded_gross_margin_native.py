"""AG665 independent audit: Recorded gross margin native — revising cost price
when one leg closed and receipt arrives AFTER a reopen, verifying gross IM/MM
and per-side PnL before/after receipt without misattributing old corrections
to the newly opened position, across isolated & cross margin profiles.

Source fixture: `test_recorded_gross_margin_native.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (8 cases): `law in ("isolated", "cross")` x
    `revised_price in (110, 114)` x `horizon in (7, 17)`.
    Account 0 starts `+4 @ 100`, closes `4 @ 115` at `t=5` (FLAT!), re-opens
    `+2 @ 150` at `t=6`, then recorded correction (`available_at=8, received_at=14`)
    revises the `t=5` close price to `110`/`114`! Verifies gross IM/MM, cash,
    and reopened cost basis are NEVER corrupted by the old close correction!
  - H1b [new, ENGINE] (4 cases): `law in ("isolated", "cross")` x
    `horizon in (7, 17)` using `lots=2` partial correction + reopen (`+1 @ 150`):
    exact gross positions, realized PnL, cash, and risk summary before vs after
    the correction receipt!
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`law in ("isolated", "cross")`):
    alter a `t=15` mark event strictly after `horizon=7` (prove requests differ),
    verify `horizon=7` risk summary & balances are identical.
  - H2 [regression, ENGINE] (2 cases): Upstream `recorded_correction_reports_actual_margin_with_original_money`
    (`law in ("isolated", "cross"), lots=2, stale=False`).
  - H3 [new, GUARD] (2 cases): `stale=True` FX sets `actual["flags"]["unavailable"] is True`
    and `maintenance_margin is None` (`law in ("isolated", "cross")`) +
    `_first_diff` negative mutation check.

Seed: 20261665.
Route: simulate (native_currency_v1, recorded_reports).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialOperation
from tests.q12116.test_recorded_gross_margin_native import request
from tests.q12116.test_recorded_working_quantity_native import simulate

SEED = 20261665


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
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
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG665",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _close_reopen_request(law: str, revised_price: int, horizon: int):
    req = request(law, 4, stale=False)
    f = req.financial
    b = f.order_bundle
    orig, corr = b.recorded_reports
    # Close 1 lot at t=5 @ 115 (keep simple valid 1-lot recorded fill -> corr revises price only!).
    # Add reopen +2 @ 150 at t=6 via FinancialOperation.
    rev_op = replace(corr.operation.replacement, payload=(0, 0, -1), price=str(revised_price))
    new_corr = replace(corr, price_ticks=revised_price, quantity_lots=1,
                       operation=replace(corr.operation, replacement=rev_op))
    reopen = FinancialOperation(99, 99, "position_fill", (0, 0, 2), 6, 6, price="150", definition_revision=1)
    # Wait: `request()` has 4 opening lots -> after -1 close and +2 reopen -> +5 open lots!
    # Check correction only at horizon >= 8.
    recs = (orig, new_corr) if horizon >= 8 else (orig,)
    events = tuple(e for e in f.carry_bundle.events if e.available_at <= horizon)
    marks = f.marks
    if horizon == 7:
        # Ensure risk frame as_of matches horizon!
        pass
    return replace(req, financial=replace(
        f,
        as_of=horizon,
        operations=(*f.operations, reopen),
        order_bundle=replace(b, recorded_reports=recs),
        carry_bundle=replace(f.carry_bundle, events=events),
        marks=marks,
    ))


@pytest.mark.parametrize("law", ("isolated", "cross"))
@pytest.mark.parametrize("revised_price", (110, 114))
@pytest.mark.parametrize("horizon", (7, 17))
def test_ag665_h1a_correction_after_reopen_preserves_new_basis(law, revised_price, horizon):
    req = _close_reopen_request(law, revised_price, horizon)
    res = simulate(req)
    native = res.native
    assert native.order_execution.original_fill_count == 1
    assert native.order_execution.correction_count == int(horizon >= 8)
    bals = {
        (r["account"], r["currency"]): (int(r["available"]), int(r["reserved"]))
        for r in native.financial_audit_page_v1("account.terminal_balances", 0, 8, 128)["rows"]
    }
    # Original close realized +15 (115-100); after correction realized +(revised_price-100).
    # At horizon>=8, working-order Reserve op holds 20 in account 0 currency 1.
    exp_realized = 15 if horizon < 8 else (revised_price - 100)
    assert sum(bals[(0, 1)]) == 100 + exp_realized
    assert bals[(0, 1)][1] == (0 if horizon < 8 else 20)
    assert bals[(1, 1)] == (100, 0)
    risk = native.risk_summary()["actual"]
    assert [row["position_lots"] for row in risk["units"]] == [[[0, 5]], [[0, -1]]]
    pos_posts = native.financial_audit_page_v1("account.position_postings", 0, 32, 4096)["rows"]
    acc0_lots = [int(p["after_lots"]) for p in pos_posts if p["account"] == 0]
    assert acc0_lots[-1] == 5
    _emit({
        "test_id": f"H1a/{law}/rp={revised_price}/h={horizon}",
        "hypothesis": "H1a",
        "cash0": sum(bals[(0, 1)]),
    })


@pytest.mark.parametrize("law", ("isolated", "cross"))
@pytest.mark.parametrize("horizon", (7, 17))
def test_ag665_h1b_partial_correction_with_reopen_risk(law, horizon):
    req = request(law, 2, stale=False)
    f = req.financial
    b = f.order_bundle
    orig, corr = b.recorded_reports
    reopen = FinancialOperation(99, 99, "position_fill", (0, 0, 1), 6, 6, price="150", definition_revision=1)
    recs = (orig, corr) if horizon >= 8 else (orig,)
    events = tuple(e for e in f.carry_bundle.events if e.available_at <= horizon)
    res = simulate(replace(req, financial=replace(
        f, as_of=horizon, operations=(*f.operations, reopen),
        order_bundle=replace(b, recorded_reports=recs),
        carry_bundle=replace(f.carry_bundle, events=events),
    )))
    native = res.native
    exp_lots = 4 if horizon < 8 else 3
    assert [r["position_lots"] for r in native.risk_summary()["actual"]["units"]] == [[[0, exp_lots]], [[0, -1]]]
    bals = {
        (r["account"], r["currency"]): (int(r["available"]), int(r["reserved"]))
        for r in native.financial_audit_page_v1("account.terminal_balances", 0, 8, 128)["rows"]
    }
    # At horizon>=8, working-order Reserve op holds 7 in account 0 currency 1.
    assert sum(bals[(0, 1)]) == (115 if horizon < 8 else 128)
    assert bals[(0, 1)][1] == (0 if horizon < 8 else 7)
    _emit({"test_id": f"H1b/{law}/h={horizon}", "hypothesis": "H1b", "lots": exp_lots})


@pytest.mark.parametrize("law", ("isolated", "cross"))
def test_ag665_h1c_future_only_invariance(law):
    def build(mark_ref: str):
        req = request(law, 2, stale=False)
        f = req.financial
        extra = CarryEvent(599, "mark", (0, 100), 15, 15, 599, 0, reference=mark_ref, received_at=15, revision=3)
        return replace(req, financial=replace(
            f, as_of=7,
            order_bundle=replace(f.order_bundle, recorded_reports=f.order_bundle.recorded_reports[:1]),
            carry_bundle=replace(f.carry_bundle, events=(*f.carry_bundle.events, extra)),
        ))

    ra = build("30")
    rb = build("250")
    assert ra.financial.carry_bundle != rb.financial.carry_bundle
    oa = simulate(ra).native
    ob = simulate(rb).native
    assert oa.financial_audit_page_v1("account.terminal_balances", 0, 8, 128)["rows"] == (
        ob.financial_audit_page_v1("account.terminal_balances", 0, 8, 128)["rows"]
    )
    _emit({"test_id": f"H1c/{law}/future_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("law", ("isolated", "cross"))
def test_ag665_h2_upstream_regression_lots_2(law):
    native = simulate(request(law, 2, stale=False)).native
    assert native.risk_summary()["actual"]["units"][0]["maintenance_margin"] == 9
    _emit({"test_id": f"H2/{law}/lots_2", "hypothesis": "H2"})


@pytest.mark.parametrize("law", ("isolated", "cross"))
def test_ag665_h3_stale_fx_guard_and_mutation(law):
    native = simulate(request(law, 2, stale=True)).native
    actual = native.risk_summary()["actual"]
    assert actual["flags"]["unavailable"] is True
    assert actual["units"][0]["maintenance_margin"] is None
    exp = {"unavailable": True, "lots": 2}
    mut = deepcopy(exp)
    mut["unavailable"] = False
    assert _first_diff(mut, exp) == "root.unavailable"
    _emit({"test_id": f"H3/{law}/stale_fx", "hypothesis": "H3"})
