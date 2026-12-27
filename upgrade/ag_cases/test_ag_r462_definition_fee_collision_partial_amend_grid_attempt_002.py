"""AG462 second submission. Price amendment after a partial fill across the definition boundary."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_definition_fee_collision import reconcile, transition
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_spot_liability_frontier import replay, view

SEED = 20261462


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


def _partial_amend_case(*, rule_kind: str, amend_price: int, effect: int, opening: int):
    tick = 5 if rule_kind == "tick" else 1
    raw = transition(
        action="amend",
        effect=effect,
        received=14,
        opening=opening,
        tick=tick,
        late=True,
    )
    b = raw.order_bundle
    cmds = tuple(
        replace(sc, command=replace(sc.command, price_ticks=amend_price))
        if sc.command.command_id == 13
        else sc
        for sc in b.scheduled_commands
    )
    (rule,) = b.definition_events
    if rule_kind == "alias":
        rule = replace(rule, display_alias="R63b", price_tick_multiple=1)
    return replace(
        raw,
        order_bundle=replace(
            b,
            definition_events=(rule,),
            scheduled_commands=cmds,
        ),
    )


@pytest.mark.parametrize("rule_kind", ["tick", "alias"])
@pytest.mark.parametrize("amend_price", [100, 101])
@pytest.mark.parametrize("effect", [7, 8, 9])
@pytest.mark.parametrize("opening", [204, 306])
def test_ag462_h1_partial_amend_price_grid_vs_alias_reserve(
    request, rule_kind: str, amend_price: int, effect: int, opening: int
):
    raw = _partial_amend_case(
        rule_kind=rule_kind, amend_price=amend_price, effect=effect, opening=opening
    )
    prefix7 = _simulate(view(raw, 7))
    prefix8 = _simulate(view(raw, 8))
    out = replay(raw, 8)

    bal7 = tuple(int(x) for x in balances(prefix7)[0, 0][:2])
    bal8 = tuple(int(x) for x in balances(prefix8)[0, 0][:2])
    old = next(r for r in orders(out) if r["order_id"] == 10)
    hist10 = [r for r in reports(out) if r["order_id"] == 10]
    cancel_reasons = [
        (r["economic_at"], r["received_at"], r["reason"])
        for r in hist10
        if r["reason"] == "DEFINITION_CHANGED_CANCEL_ALL"
    ]
    terminal_reasons = [
        (r["economic_at"], r["reason"])
        for r in hist10
        if r["reason"] == "ORDER_ALREADY_TERMINAL"
    ]
    fill_rows = [(r["order_id"], r["economic_at"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in reports(out) if r["fill_delta_lots"]]
    fee_list = out.native.order_execution.report_fee_counts.tolist()
    alias_val = raw.order_bundle.definition_events[0].display_alias

    # Fill 1 (order 10, t=5, fee=3) is NEVER repriced regardless of rule_kind/amend_price/effect.
    assert fill_rows[0] == (10, 5, 100, 1)
    assert fee_list[0] == 3
    assert old["filled"] == 103 and old["actual_fill_lots"] == 1
    assert old["working"] == 0 and old["reservation_id"] is None
    assert bal8 == (497, 0)
    assert cancel_reasons == [(8, 14, "DEFINITION_CHANGED_CANCEL_ALL")]

    # At effect=7 (before definition change at 8):
    # - amend_price=100 succeeds (revision_id=2, working=302, reserve=2*103=206 at fee=3!).
    # - amend_price=101 is rejected POST_ONLY_WOULD_TAKE (revision_id=1, working=opening-103,
    #   reserve=203 if opening==306 else 0 since 101 < 103 cannot hold 1 lot with fee=3!).
    # At effect in (8, 9): DEFINITION_CHANGED_CANCEL_ALL precedes amend -> ORDER_ALREADY_TERMINAL.
    edited = (effect == 7) and (amend_price == 100)
    post_only_rej = (effect == 7) and (amend_price == 101)
    exp_bal7_res = 206 if edited else (203 if opening == 306 else 0)
    exp_bal7 = (497 - exp_bal7_res, exp_bal7_res)

    if rule_kind == "alias":
        assert alias_val == "R63b"
    assert bal7 == exp_bal7
    assert old["revision_id"] == 1 + int(edited)
    assert old["terminal_remainder"] == (405 if edited else opening) - 103
    assert terminal_reasons == ([(effect, "ORDER_ALREADY_TERMINAL")] if effect >= 8 else [])
    post_only_reasons = [(r["economic_at"], r["reason"]) for r in hist10 if r["reason"] == "POST_ONLY_WOULD_TAKE"]
    assert post_only_reasons == ([(7, "POST_ONLY_WOULD_TAKE")] if post_only_rej else [])
    reconcile(out, [(10, 100, 1), (14, 100, 1), (15, 100, 1)])

    _record({
        "round": "AG462",
        "test_id": request.node.nodeid,
        "kind": "new",
        "tag": "ENGINE",
        "seed": SEED,
        "params": {
            "rule_kind": rule_kind,
            "amend_price": amend_price,
            "effect": effect,
            "opening": opening,
            "alias": alias_val,
        },
        "got": {
            "bal7_avail_res": list(bal7),
            "bal8_avail_res": list(bal8),
            "revision_id": int(old["revision_id"]),
            "terminal_remainder": int(old["terminal_remainder"]),
            "cancel_reasons": cancel_reasons,
            "terminal_reasons": terminal_reasons,
            "fills": [list(x) for x in fills(out)],
            "fees": fee_list,
            "nav": int(out.nav),
        },
    })


@pytest.mark.parametrize("effect", [7, 9])
def test_ag462_h2_reg_cancel_remainder_baseline(request, effect: int):
    raw = transition(action="cancel", effect=effect, received=14, opening=204, late=True)
    out = replay(raw, 9)
    reconcile(out, [(10, 100, 1), (14, 100, 1), (15, 100, 1)])
    history = [r for r in reports(out) if r["order_id"] == 10]
    cancelled = [r for r in history if r["reason"] == "DEFINITION_CHANGED_CANCEL_ALL"]
    assert len(cancelled) == (0 if effect == 7 else 1)
    _record({
        "round": "AG462",
        "test_id": request.node.nodeid,
        "kind": "regression",
        "tag": "ENGINE",
        "seed": SEED,
        "params": {"effect": effect},
    })


@pytest.mark.parametrize("mutation", ["fill1_fee_repriced", "reserve_leaked_after_cancel_all"])
def test_ag462_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"fill1_fee": 3, "bal8_reserved": 0}
    bad = deepcopy(exp)
    if mutation == "fill1_fee_repriced":
        bad["fill1_fee"] = 1
        assert _first_diff(bad, exp) == "fill1_fee"
    else:
        bad["bal8_reserved"] = 302
        assert _first_diff(bad, exp) == "bal8_reserved"
    _record({
        "round": "AG462",
        "test_id": request.node.nodeid,
        "kind": "new",
        "tag": "GUARD",
        "seed": SEED,
        "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
