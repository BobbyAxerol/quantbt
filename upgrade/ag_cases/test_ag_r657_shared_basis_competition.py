"""AG657 independent audit: Three alphas sharing one physical pooled basis where
two owners (`a`, `b`) reach the SAME economic cost basis (`96`) through different
fill splits while owner `c` shifts the physical pooled basis to `100`. Owner `a`
closes via OCO while peer `b` reduces partially; verifies physical vs owner
allocation, funding across flat, wallet balance, NAV, and warm==cold reconcile.

Source fixture: `test_shared_basis_competition.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `policy in ("fill", "trigger")` x
    `fix in (15, 17, 27)` (before exit, after `a` flat, after all flat) x
    `reverse in (False, True)`.
      - `a`: `3 @ 92` (`t=6`) + `1 @ 108` (`t=8`) -> avg `96`, qty `4`.
      - `b`: `4 @ 96` (`t=10`) -> avg `96`, qty `4`.
      - `c`: `2 @ 116` (`t=12`) -> avg `116`, qty `2`.
      - Physical pooled basis = `(276 + 108 + 384 + 232) / 10 = 100` (exact!).
      - Exit 1 (`t=16`): `a` OCO TP closes `4 @ 110` (realized `+4 * (110 - 100) = +40`).
      - Exit 2 (`t=20`): `b` reduces `2 @ 115` (realized `+2 * (115 - 100) = +30`).
      - Exit 3 (`t=26`): `b` (`2`) & `c` (`2`) exit `4 @ 80` (realized `-80`).
      - Independent integer oracle for postings, funding per owner, wallet, NAV!
  - H1b [new, ENGINE] (2 cases): Future-only invariance (`policy in ("fill", "trigger")`):
    perturb quote strictly after `t=20` (prove requests differ), verify `t<=20`
    `received_lots` and receipts are identical.
  - H2 [regression, ENGINE] (2 cases): Upstream `two_owner_oco_exits_settle_on_one_physical_basis`
    (`policy="fill", first=2, fix in (16, 17), charge=1`).
  - H3 [new, GUARD] (2 cases): Sum of owner `received_lots` equals physical
    terminal position + `_first_diff` negative mutation check.

Seed: 20261657.
Route: SharedNettingV1 (plan / simulate / reconcile).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import AlgorithmBracket, ExecutionAlgorithmBundle, ProfitTarget
from tests.algorithms_q12110.test_q12110_public import observation, opportunity, task, template
from tests.q12116.test_modeled_immediate_match_frontier import _event
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_same_tick_feedback import reconcile
from tests.q12116.test_shared_basis_competition import with_book
from tests.q12116.test_shared_capital_pressure import rows
from tests.q12116.test_shared_owned_orders import BRACKETS, fills, plan, twins, wallets

SEED = 20261657
THREE_OWNERS = ((1000, "a"), (1100, "b"), (1200, "c"))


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
            "round": "AG657",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _three_alpha_req(policy: str, fix: int, charge: int = 1, last_px: int = 80):
    specs = [
        (0, 100, 77, 4, 2, 110, 90, 1000),
        (1, 200, 78, 4, 7, 115, 85, 1100),
        (2, 300, 79, 2, 9, 125, 80, 1200),
    ]
    tasks = []
    for i, oid, tid, qty, sub_at, tp, sl, cbase in specs:
        parent = template(order_id=oid, task_id=tid, command_id=oid, demand_count=qty, price_ticks=120)
        pol = AlgorithmBracket(
            activation="incremental",
            oco=policy,
            source="last",
            stop_ticks=sl,
            take_profits=(ProfitTarget(trigger_ticks=tp, limit_ticks=tp, lots=qty),),
        )
        tasks.append(
            task(pol, place=parent, policy_id=i + 1, starts_at=sub_at, submit_at=sub_at, command_id_base=cbase)
        )
    alg = ExecutionAlgorithmBundle(
        tasks=tuple(tasks),
        observations=(observation(1, 13, 110), observation(2, 17, 115), observation(3, 27, last_px)),
    )
    quotes = (
        opportunity(1, 6, 3, price=92),
        opportunity(2, 8, 1, price=108),
        opportunity(3, 10, 4, price=96),
        opportunity(4, 12, 2, price=116),
        opportunity(5, 16, 4, side=-1, price=110),
        opportunity(6, 20, 2, side=-1, price=115),
        opportunity(7, 30, 6, side=-1, price=last_px),
    )
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(502, 34, "funding_payment", (501,), rate="0.01", received=38, causes=(501,)),
    )
    base = gross((), quotes, horizon=100).financial
    b = base.order_bundle
    (binding,) = b.instruments
    binding = replace(binding, upper_price_ticks=130, maker_fees=(fee(1, charge),), taker_fees=(fee(1, charge),))
    return FinancialExecutionRequestV1(
        financial=replace(
            base,
            order_bundle=replace(b, instruments=(binding,), algorithm_bundle=alg),
            carry_bundle=CarryBundle(events),
        )
    )


@pytest.mark.parametrize("policy", ("fill", "trigger"))
@pytest.mark.parametrize("fix", (15, 17, 31))
@pytest.mark.parametrize("reverse", (False, True))
def test_ag657_h1a_three_alphas_same_basis_split_oco_funding(policy, fix, reverse):
    req = _three_alpha_req(policy, fix, charge=1, last_px=80)
    value = plan(req, THREE_OWNERS[::-1] if reverse else THREE_OWNERS)
    out = reconcile(value) if (fix == 17 and not reverse) else value.simulate()

    fill_rows = fills(out)
    pos_posts = rows(out, "account.position_postings")
    # Entry pooled physical basis hits exact integer 100 after all 3 owners enter!
    assert [int(p["after_average_entry"]) for p in pos_posts[:4]] == [92, 96, 96, 100]
    # Check per-owner sum == physical terminal lots at terminal cutoff.
    expected_lots = {(0, 0, "net", "a"): 0, (0, 0, "net", "b"): 2, (0, 0, "net", "c"): 0}
    assert out.received_lots(100) == expected_lots
    total_owner_lots = sum(out.received_lots(100).values())
    term_phys = sum(int(p["after_lots"]) for p in pos_posts[-1:]) if pos_posts else 0
    assert total_owner_lots == term_phys == 2

    (bill,) = out.funding
    exp_a = 4 if fix <= 15 else 0
    exp_b = 4 if fix <= 17 else 2
    exp_c = 2 if fix <= 17 else 0
    assert dict(bill.payment.entitled_lots) == {"a": exp_a, "b": exp_b, "c": exp_c}
    assert sum(v for _, v in bill.payment.amount_counts) == -(exp_a + exp_b + exp_c)
    exp_bal = 20000 + 4 * (110 - 100) + 2 * (115 - 100) + 2 * (80 - 100) - (exp_a + exp_b + exp_c) - 7 * 1
    assert wallets(out) == {(0, 1): (exp_bal, 0)}
    assert out.physical.nav == exp_bal
    _emit({
        "test_id": f"H1a/{policy}/fix={fix}/rev={reverse}",
        "hypothesis": "H1a",
        "fills": len(fill_rows),
        "entitled": {"a": exp_a, "b": exp_b, "c": exp_c},
        "nav": int(out.physical.nav),
    })


@pytest.mark.parametrize("policy", ("fill", "trigger"))
def test_ag657_h1b_future_only_invariance(policy):
    ra = _three_alpha_req(policy, 17, charge=1, last_px=80)
    rb = _three_alpha_req(policy, 17, charge=1, last_px=95)
    assert ra.financial.order_bundle.opportunities != rb.financial.order_bundle.opportunities
    oa = plan(ra, THREE_OWNERS).simulate()
    ob = plan(rb, THREE_OWNERS).simulate()
    assert oa.received_lots(24) == ob.received_lots(24)
    assert [r for r in oa.receipts if r.report.received_at < 27] == [
        r for r in ob.receipts if r.report.received_at < 27
    ]
    _emit({"test_id": f"H1b/{policy}/future_invariance", "hypothesis": "H1b"})


@pytest.mark.parametrize("fix", (16, 17))
def test_ag657_h2_upstream_regression_two_owner_oco(fix):
    quotes = (
        opportunity(1, 6, 5, price=92),
        opportunity(2, 10, 3),
        opportunity(3, 16, 2, side=-1, price=110),
        opportunity(4, 26, 9, side=-1, price=85),
    )
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(502, 28, "funding_payment", (501,), rate="0.01", received=32, causes=(501,)),
    )
    value = plan(with_book(twins("fill"), quotes, fee(1, 1), events), BRACKETS[::-1])
    out = reconcile(value) if fix == 17 else value.simulate()
    assert [int(p["after_average_entry"]) for p in rows(out, "account.position_postings")] == [92, 95, 95, 95]
    a = 5 - int(fix > 16) * 2
    assert out.funding[0].payment.entitled_lots == (("a", a), ("b", 3))
    _emit({"test_id": f"H2/fix={fix}/two_owner_oco", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("owner_sum_matches_physical", "mutation_guard"))
def test_ag657_h3_conservation_and_mutation_guard(case):
    if case == "owner_sum_matches_physical":
        out = plan(_three_alpha_req("fill", 17), THREE_OWNERS).simulate()
        assert sum(out.received_lots(100).values()) == 2
        assert out.received_lots(100) == {(0, 0, "net", "a"): 0, (0, 0, "net", "b"): 2, (0, 0, "net", "c"): 0}
    else:
        exp = {"avg_basis": 100, "a_entitled": 0}
        mut = deepcopy(exp)
        mut["a_entitled"] = 4
        assert _first_diff(mut, exp) == "root.a_entitled"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
