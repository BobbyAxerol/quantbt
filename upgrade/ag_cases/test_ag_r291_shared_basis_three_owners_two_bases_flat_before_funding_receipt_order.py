"""AG291 independent audit: Three owners ('a', 'b', 'c') sharing one symbol with
two genuinely distinct entry prices (5 lots @ 92 on 'a', 3 lots @ 100 on 'b',
2 lots @ 100 on 'c' -> exact integer physical average cost 96), where owner 'c'
exits FLAT via its bracket TP before the funding fixing! Shift ONLY the funding
payment receipt clock (38 vs 46) and reverse owner binding order, verifying
per-owner quantities, aggregate fees, physical realized PnL, total PnL, NAV, and causal
received_lots cutoffs.

Hypotheses:
  - H1 [ENGINE+CONTROLLER] (new, 16 cases): policy in ('fill', 'trigger'),
    charge in (1, 2), pay_received in (38, 46), reverse in (False, True).
    * Three same-direction entry brackets: 'a' buys 5 @ 92 (t=6), 'b' buys 3 @ 100
      (t=8), 'c' buys 2 @ 100 (t=10) -> physical pos=10, avg_entry=96.
    * 'c' exits FLAT 2 @ 108 (t=18, before fixing t=20!) -> physical realized
      = 2 * (108 - 96) = +24!
    * Funding fixing at t=20 charges ONLY 'a' (5) and 'b' (3), ZERO on 'c' (flat!).
    * 'a' exits 2 @ 110 (t=26) -> realized = +28; 'b' exits 3 @ 85 (t=34) -> realized = -33.
    * Terminal balances stay invariant when the receipt time or binding order changes.
    * Negative single-field mutations ('wallet', 'entitled_lots') pinpoint cleanly.
  - H2 [ENGINE+CONTROLLER] (regression, 8 cases): `test_two_owner_oco_exits_settle_on_one_physical_basis`
    subset (policy in ('fill', 'trigger'), first in (1, 2), fix in (16, 17)).
  - H3a [GUARD] (new, 1 case): Missing owner binding raises ValueError/ContractError.
  - H3b [GUARD] (new, 1 case): Mixed-direction opposing manual command owned by 'c'
    alongside entry brackets raises ValueError("independent owners cannot consume
    each other's lots on the same book").

Seed: 20261291.
Route: `SharedNettingV1` shared basis (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import AlgorithmBracket, ExecutionAlgorithmBundle, ProfitTarget
from tests.algorithms_q12110.test_q12110_public import observation, opportunity, task, template
from tests.q12116.test_modeled_immediate_match_frontier import _command, _event
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_same_tick_feedback import reconcile
from tests.q12116.test_shared_basis_competition import with_book
from tests.q12116.test_shared_capital_pressure import rows
from tests.q12116.test_shared_owned_orders import BRACKETS, fills, plan, twins, wallets

SEED = 20261291
TRIPLETS = ((1000, "a"), (1100, "b"), (1200, "c"))


def _triplets(oco: str = "fill"):
    specs = [
        (100, 77, 5, 90, 110, 1, 1000),
        (200, 78, 3, 85, 115, 2, 1100),
        (300, 79, 2, 80, 108, 3, 1200),
    ]
    tasks = []
    for oid, tid, qty, sl, tp, pid, cbase in specs:
        parent = template(order_id=oid, task_id=tid, command_id=oid, demand_count=qty)
        policy = AlgorithmBracket(
            activation="incremental",
            oco=oco,
            source="last",
            stop_ticks=sl,
            take_profits=(ProfitTarget(trigger_ticks=tp, limit_ticks=tp, lots=qty),),
        )
        tasks.append(task(policy, place=parent, policy_id=pid, command_id_base=cbase))
    alg = ExecutionAlgorithmBundle(
        tasks=tuple(tasks),
        observations=(
            observation(1, 14, 108),
            observation(2, 22, 110),
            observation(3, 30, 85),
        ),
    )
    quotes = (
        opportunity(1, 6, 5, price=92),
        opportunity(2, 8, 3, price=100),
        opportunity(3, 10, 2, price=100),
        opportunity(4, 18, 2, side=-1, price=108),
        opportunity(5, 26, 2, side=-1, price=110),
        opportunity(6, 34, 9, side=-1, price=85),
    )
    base = gross((), quotes, horizon=100).financial
    return FinancialExecutionRequestV1(
        financial=replace(base, order_bundle=replace(base.order_bundle, algorithm_bundle=alg))
    )


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "avg_entries", "entitled_lots", "amounts", "wallet", "nav", "payment_received_at"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("policy", ["fill", "trigger"])
@pytest.mark.parametrize("charge", [1, 2])
@pytest.mark.parametrize("pay_received", [38, 46])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag291_h1_three_owners_two_bases_flat_before_funding_receipt_order(
    request, policy: str, charge: int, pay_received: int, reverse: bool
):
    base_req = _triplets(policy)
    quotes = base_req.financial.order_bundle.opportunities
    events = (
        _event(501, 20, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(502, 38, "funding_payment", (501,), rate="0.01", received=pay_received, causes=(501,)),
    )
    req = with_book(base_req, quotes, fee(1, charge), events)
    value = plan(req, TRIPLETS[::-1] if reverse else TRIPLETS)
    assert value.identity == plan(req, TRIPLETS).identity
    out = value.simulate()

    (bill,) = out.funding
    got = {
        "fills": [(r.owner, r.signed_lots, r.physical_realized_count) for r in fills(out)],
        "avg_entries": [int(p["after_average_entry"]) for p in rows(out, "account.position_postings")],
        "entitled_lots": tuple(bill.payment.entitled_lots),
        "amounts": tuple(bill.payment.amount_counts),
        "wallet": wallets(out),
        "nav": int(out.physical.nav),
        "payment_received_at": int(bill.payment.received_at),
    }
    # Pure independent oracle:
    # Fill 1 (t=6):  a +5 @ 92  -> pos=5,  avg=92
    # Fill 2 (t=8):  b +3 @ 100 -> pos=8,  avg=(460+300)//8 = 95
    # Fill 3 (t=10): c +2 @ 100 -> pos=10, avg=(460+300+200)//10 = 96
    # Fill 4 (t=18): c -2 @ 108 -> realized=2*(108-96)=+24, pos=8, avg=96 (c FLAT before fixing t=20!)
    # Fill 5 (t=26): a -2 @ 110 -> realized=2*(110-96)=+28, pos=6, avg=96
    # Fill 6 (t=34): b -3 @ 85  -> realized=3*(85-96)=-33, pos=3, avg=96
    # Funding @ fixing=20: a=5 (-5), b=3 (-3), c=0 (excluded, flat before fixing!)
    exp_a_ent = 5
    exp_b_ent = 3
    exp_bal = 20000 + 24 + 28 - 33 - exp_a_ent - exp_b_ent - 6 * charge
    exp = {
        "fills": [("a", 5, 0), ("b", 3, 0), ("c", 2, 0), ("c", -2, 24), ("a", -2, 28), ("b", -3, -33)],
        "avg_entries": [92, 95, 96, 96, 96, 96],
        "entitled_lots": (("a", exp_a_ent), ("b", exp_b_ent), ("c", 0)),
        "amounts": (("a", -exp_a_ent), ("b", -exp_b_ent), ("c", 0)),
        "wallet": {(0, 1): (exp_bal, 0)},
        "nav": exp_bal + 3 * (100 - 96),
        "payment_received_at": pay_received,
    }
    assert _first_diff(got, exp) is None, (policy, charge, pay_received, reverse, got, exp)

    # Verify causal received_lots cutoffs around c's TP exit (econ=18, recv=21) and b's stop exit (econ=34, recv=37)
    assert out.received_lots(20)[0, 0, "net", "c"] == 2
    assert out.received_lots(21)[0, 0, "net", "c"] == 0
    assert out.received_lots(37) == {
        (0, 0, "net", "a"): 3,
        (0, 0, "net", "b"): 0,
        (0, 0, "net", "c"): 0,
    }

    mut_pins = None
    if policy == "fill" and charge == 1 and pay_received == 38 and not reverse:
        m_w = deepcopy(got)
        m_w["wallet"] = {(0, 1): (exp_bal - 1, 0)}
        assert _first_diff(m_w, exp) == "wallet"
        m_e = deepcopy(got)
        m_e["entitled_lots"] = (("a", 3), ("b", 3), ("c", 0))
        assert _first_diff(m_e, exp) == "entitled_lots"
        mut_pins = {"wallet_minus_1": "wallet", "entitled_lots": "entitled_lots"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG291",
        "kind": "new",
        "tag": "ENGINE+CONTROLLER",
        "policy": policy,
        "charge": charge,
        "pay_received": pay_received,
        "reverse": reverse,
        "avg_entries": got["avg_entries"],
        "entitled_lots": [list(x) for x in got["entitled_lots"]],
        "nav": got["nav"],
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("policy", ["fill", "trigger"])
@pytest.mark.parametrize("first", [1, 2])
@pytest.mark.parametrize("fix", [16, 17])
def test_ag291_h2_two_owner_oco_basis_regression(request, policy: str, first: int, fix: int):
    quotes = (
        opportunity(1, 6, 5, price=92),
        opportunity(2, 10, 3),
        opportunity(3, 16, first, side=-1, price=110),
        opportunity(4, 26, 9, side=-1, price=85),
    )
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(502, 28, "funding_payment", (501,), rate="0.01", received=32, causes=(501,)),
    )
    value = plan(with_book(twins(policy), quotes, fee(1, 1), events), BRACKETS[::-1])
    out = reconcile(value) if fix == 17 and first == 2 else value.simulate()
    a = 5 - int(fix > 16) * first
    b = 3
    assert out.funding[0].payment.entitled_lots == (("a", a), ("b", b))
    assert out.physical.nav == 20000 + 15 * first - 30 - a - b - 4 + (5 - first) * 5
    _record({"test_id": request.node.nodeid, "round": "AG291", "kind": "regression", "tag": "ENGINE+CONTROLLER", "policy": policy, "first": first, "fix": fix})


def test_ag291_h3a_missing_owner_binding_guard(request):
    req = twins("fill")
    with pytest.raises((ValueError, ContractError), match="owner|command|binding|missing"):
        plan(req, BRACKETS[:1])
    _record({"test_id": request.node.nodeid, "round": "AG291", "kind": "new", "tag": "GUARD", "guard": "missing_owner_binding"})


def test_ag291_h3b_independent_owners_cannot_consume_each_others_lots_guard(request):
    base_req = twins("fill")
    rf = base_req.financial
    b = rf.order_bundle
    c_sell = _command(1201, 13, 0, -1, 2, 110)
    req = replace(base_req, financial=replace(rf, order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands, c_sell))))
    with pytest.raises(ValueError, match="independent owners cannot consume each other's lots on the same book"):
        plan(req, (*BRACKETS, (1201, "c")))
    _record({
        "test_id": request.node.nodeid,
        "round": "AG291",
        "kind": "new",
        "tag": "GUARD",
        "guard": "independent_owners_cross_direction_same_book",
    })
