"""AG659 independent audit: Shared mark/FX admission — flipping sibling wallet
net equity sign with debt so higher FX REDUCES buying power, testing two
different mark expiry deadlines sharing one FX pair, future-only invariance,
and stale FX explicit rejection guards.

Source fixture: `test_shared_mark_fx_admission.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `mark in (100, 50)` x `fx in (1, 3)` x
    `credit_gap in (-1, 0, 1)`. With `mark=50` (`upl = 2*(50-100) = -100`),
    wallet 1 net equity flips from `+67` to `-33`, so higher FX (`1 -> 3`)
    REDUCES total NAV and flips buying power at the exact integer boundary!
  - H1b [new, ENGINE] (8 cases): `mark_deadline in (24, 26)` x
    `fx_deadline in (24, 26)` x `reverse in (False, True)` with `send_quote=True`
    (plus refreshed `revision=3` mark & fx at `t=45` for terminal valuation).
    Verifies independent mark cutoff vs shared FX cutoff and receipt sequence.
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`mark in (100, 50)`):
    perturb `t=45` carry event strictly after `t=30` fill (prove requests differ),
    verify `t<=30` receipts and wallets are identical.
  - H2 [regression, ENGINE] (2 cases): Upstream `stale_sibling_wallet_cannot_finance_order_or_later_fill`
    (`kind="fx", deadline in (24, 30)`).
  - H3 [new, GUARD] (3 cases): Stale FX triggers `Rejected` at `deadline=24`,
    external `accrue_payable` posting rejected by `SharedNettingV1` ownership
    guard, + `_first_diff` negative mutation check.

Seed: 20261659.
Route: SharedNettingV1 (scenario / reconcile).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from tests.q12116.test_modeled_immediate_match_frontier import _event
from tests.q12116.test_same_tick_feedback import reconcile
from tests.q12116.test_shared_mark_fx_admission import scenario
from tests.q12116.test_shared_owned_orders import fills, plan, wallets
from tests.q12116.test_spot_liability_frontier import fact

SEED = 20261659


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
    rec = {**rec, "test_id": os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]}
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
            "round": "AG659",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("mark", (100, 50))
@pytest.mark.parametrize("fx", (1, 3))
@pytest.mark.parametrize("credit_gap", (-1, 0, 1))
def test_ag659_h1a_debt_flips_fx_conversion_sign(mark, fx, credit_gap):
    # Wallet 1 net equity = 67 + 2*(mark - 100) (+67 at mark=100, -33 at mark=50).
    # At admission (t=25), required = (2*mark*fx + 500)/5 + 2.
    # nav = (67 + 2*(mark - 100))*fx + credit + 1.
    # Exact boundary: credit = required - 1 - eq1*fx.
    eq1 = 67 + 2 * (mark - 100)
    req_num = Fraction(2 * mark * fx + 500, 5) + 2
    boundary_credit = int(req_num) - 1 - eq1 * fx
    if Fraction(boundary_credit) < req_num - 1 - eq1 * fx:
        boundary_credit += 1
    credit = max(4, boundary_credit + credit_gap)
    value = scenario(mark, fx, 24, 24, credit=credit)
    out = value.simulate()
    nav = eq1 * fx + credit + 1
    accept = Fraction(nav) >= req_num
    got = {
        "order30": [r.report.kind for r in out.receipts if r.order_id == 30],
        "nav": int(out.physical.nav),
        "wallet0": list(wallets(out)[(0, 0)]),
    }
    exp = {
        "order30": ["Accepted" if accept else "Rejected"],
        "nav": int(nav),
        "wallet0": [credit + 1 - 4 * int(accept), 4 * int(accept)],
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": f"H1a/mark={mark}/fx={fx}/gap={credit_gap}",
        "hypothesis": "H1a",
        "accept": bool(accept),
        "nav": int(nav),
    })


@pytest.mark.parametrize("mark_deadline", (24, 26))
@pytest.mark.parametrize("fx_deadline", (24, 26))
@pytest.mark.parametrize("reverse", (False, True))
def test_ag659_h1b_shared_fx_with_different_mark_deadlines(mark_deadline, fx_deadline, reverse):
    value = scenario(110, 3, 24, 24, age=mark_deadline - 18, send_quote=True)
    req = value.financial_request
    f = req.financial
    events = list(f.carry_bundle.events)
    events[-1] = replace(events[-1], payload=(1, fx_deadline - 19))
    events.extend([
        replace(_event(520, 45, "mark", (0, 100), reference="100", received=50), revision=3),
        replace(_event(521, 45, "fx", (1, 100), reference="2", received=50), revision=3),
    ])
    request = replace(req, financial=replace(f, carry_bundle=CarryBundle(tuple(events))))
    owners = ((10, "a"), (20, "b"), (30, "c"))
    bound = plan(request, owners[::-1] if reverse else owners)
    out = reconcile(bound) if reverse else bound.simulate()
    ok_25 = mark_deadline >= 25 and fx_deadline >= 25
    # Both prices expire strictly before t=30 (26 < 30), so accepted order cancels before fill.
    expected = ["Accepted", "Canceled"] if ok_25 else ["Rejected"]
    assert [r.report.kind for r in out.receipts if r.order_id == 30] == expected
    assert [(r.owner, r.signed_lots) for r in fills(out)] == [("a", 2), ("b", -3)]
    _emit({
        "test_id": f"H1b/m={mark_deadline}/fx={fx_deadline}/rev={reverse}",
        "hypothesis": "H1b",
        "expected": expected,
    })


@pytest.mark.parametrize("mark", (100, 50))
def test_ag659_h1c_future_only_invariance(mark):
    def build(ref_val: str):
        value = scenario(mark, 3, 24, 24, send_quote=True)
        req = value.financial_request
        f = req.financial
        events = (*f.carry_bundle.events, replace(
            _event(520, 45, "mark", (0, 100), reference=ref_val, received=50), revision=3
        ))
        return plan(replace(req, financial=replace(f, carry_bundle=CarryBundle(events))),
                    ((10, "a"), (20, "b"), (30, "c")))

    va = build("100")
    vb = build("250")
    assert va.financial_request.financial.carry_bundle != vb.financial_request.financial.carry_bundle
    oa = va.simulate()
    ob = vb.simulate()
    assert [r for r in oa.receipts if r.report.economic_at <= 30] == [
        r for r in ob.receipts if r.report.economic_at <= 30
    ]
    assert wallets(oa) == wallets(ob)
    _emit({"test_id": f"H1c/mark={mark}/future_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("deadline", (24, 30))
def test_ag659_h2_upstream_regression_stale_fx(deadline):
    value = scenario(110, 3, 24, 24, age=100, send_quote=True)
    req = value.financial_request
    f = req.financial
    events = list(f.carry_bundle.events)
    events[-1] = replace(events[-1], payload=(1, deadline - 19))
    events.append(replace(_event(520, 45, "fx", (1, 100), reference="2", received=50), revision=3))
    out = plan(replace(req, financial=replace(f, carry_bundle=CarryBundle(tuple(events)))),
               ((10, "a"), (20, "b"), (30, "c"))).simulate()
    expected = ["Rejected"] if deadline < 25 else ["Accepted", "Filled"]
    assert [r.report.kind for r in out.receipts if r.order_id == 30] == expected
    _emit({"test_id": f"H2/fx_deadline={deadline}", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("stale_fx_reject", "external_posting_guard", "mutation_guard"))
def test_ag659_h3_guard_and_mutation(case):
    if case == "stale_fx_reject":
        value = scenario(110, 3, 24, 24, age=100, send_quote=True)
        req = value.financial_request
        f = req.financial
        events = list(f.carry_bundle.events)
        events[-1] = replace(events[-1], payload=(1, 24 - 19))
        events.append(replace(_event(520, 45, "fx", (1, 100), reference="2", received=50), revision=3))
        out = plan(replace(req, financial=replace(f, carry_bundle=CarryBundle(tuple(events)))),
                   ((10, "a"), (20, "b"), (30, "c"))).simulate()
        (rej,) = [r for r in out.receipts if r.order_id == 30]
        assert rej.report.kind == "Rejected"
    elif case == "external_posting_guard":
        value = scenario(100, 1, 24, 24)
        f = value.financial_request.financial
        req = replace(value.financial_request, financial=replace(
            f, operations=(*f.operations, fact(71, "accrue_payable", 100, 0)),
        ))
        with pytest.raises(ValueError, match="without external postings"):
            plan(req, ((10, "a"), (20, "b"), (30, "c")))
    else:
        exp = {"order30": ["Rejected"], "nav": 254}
        mut = deepcopy(exp)
        mut["order30"] = ["Accepted"]
        assert _first_diff(mut, exp) == "root.order30[0]"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
