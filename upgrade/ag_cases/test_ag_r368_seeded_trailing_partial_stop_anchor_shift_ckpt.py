"""AG368 original recovery cases with explicit command clocks.

The trigger stays at t13 in H1. Only later recovery prices change.
The companion retest moves a single observation across the first dip.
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
from tests.algorithms_q12110.test_q12110_public import commands, observation, reports
from tests.q12116.test_modeled_immediate_match_frontier import _event, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import restart, trial

SEED = 20261368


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


def _build_tape(side: int, partial: int, post_recovery: bool, *, end: int = 100, dip_only: bool = False):
    def px(v: int) -> int:
        return 100 + side * (v - 100)

    # Path before trigger:
    # t=5: 100, t=7: 110 (peak=110), t=9: 106 (dip=4, NO trigger!)
    # If dip_only: stays at 106..110 (never reaches 5-tick drawdown).
    # Otherwise: t=11: 115 (peak=115), t=13: 110 (dip=5 -> TRIGGER at 13!).
    # First fill @ t=14 (partial lots @ px(109)), funding fix @ t=15.
    # Post-trigger recovery obs @ t=16 (if post_recovery: 122 favorable, else 112 flat).
    # Final fill @ t=20 (5 - partial lots @ px(117)).
    if dip_only:
        obs_pts = [(5, 100), (7, 110), (9, 106), (11, 110), (13, 106)]
        trigger = 999
        first = 999
        final = 999
    else:
        obs_pts = [
            (5, 100),
            (7, 110),
            (9, 106),
            (11, 115),
            (13, 110),
            (16, 122 if post_recovery else 112),
            (18, 125 if post_recovery else 113),
        ]
        trigger = 13
        first = 14
        final = 20

    f = trial().financial
    b = f.order_bundle
    alg = b.algorithm_bundle
    (spec,) = alg.tasks
    spec = replace(spec, template=replace(spec.template, side=side))
    observations = tuple(
        observation(i + 1, t, px(v)) for i, (t, v) in enumerate(obs_pts) if t <= end
    )
    liquidity = [_quote(19, 4, side, 5, 100)]
    # Earlier executable quotes at t=6,8,10,12 expose any spurious early trigger.
    liquidity.extend(_quote(20 + i, 6 + 2 * i, -side, 5, px(105)) for i in range(4))
    if not dip_only:
        liquidity.extend(
            (
                _quote(50, first, -side, partial, px(109)),
                _quote(51, final, -side, 5, px(117)),
            )
        )
    fix = first + 1 if not dip_only else 15
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(
            502,
            17,
            "funding_payment",
            (501,),
            rate="0.01",
            received=25,
            causes=(501,),
        ),
    )
    req = FinancialExecutionRequestV1(
        financial=replace(
            f,
            as_of=end,
            risk_request=replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=end)),
            order_bundle=replace(
                b,
                algorithm_bundle=replace(alg, tasks=(spec,), observations=observations),
                opportunities=tuple(q for q in liquidity if q.available_at <= end),
            ),
            carry_bundle=CarryBundle(tuple(e for e in events if e.available_at <= end)),
        )
    )
    return req, trigger, first, final, fix


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("partial", [1, 3])
@pytest.mark.parametrize("post_recovery", [False, True])
@pytest.mark.parametrize("cut_kind", ["before_partial", "before_final"])
def test_ag368_h1_partial_stop_post_trigger_recovery_and_ckpt(
    request, side: int, partial: int, post_recovery: bool, cut_kind: str
):
    def px(v: int) -> int:
        return 100 + side * (v - 100)

    full, trigger, first, final, fix = _build_tape(side, partial, post_recovery)
    cut = trigger if cut_kind == "before_partial" else final - 1
    direct = _simulate(full)
    cold = restart(_build_tape(side, partial, post_recovery, end=cut)[0], full)
    assert reports(cold) == reports(direct)

    actual_fills = [
        [int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in reports(cold)
        if r["fill_delta_lots"]
    ]
    bill, = cold.financial_audit_page("carry.funding_payments", 0)["rows"]
    eligible = 5 - partial
    exp_funding = -side * eligible
    exp_first_px = px(109)
    exp_last_px = px(117)
    exp_nav = 20000 + side * (
        (exp_first_px - 100) * partial + (exp_last_px - 100) * (5 - partial) - eligible
    )
    assert commands(direct) == commands(cold)
    assert [c["requested_at"] for c in commands(cold) if c["reduce_only"]] == [13]
    entry_oid = actual_fills[0][0]
    exit_oid = actual_fills[1][0]
    got = {
        "fill_clocks_lots_px": [f[1:] for f in actual_fills],
        "exit_ids_match": actual_fills[1][0] == actual_fills[2][0] and entry_oid != exit_oid,
        "funding_amount": int(bill["amount"]),
        "nav": cold.nav,
        "cold_eq_direct": reports(cold) == reports(direct),
    }
    exp = {
        "fill_clocks_lots_px": [
            [4, 5, 100],
            [first, partial, exp_first_px],
            [final, 5 - partial, exp_last_px],
        ],
        "exit_ids_match": True,
        "funding_amount": exp_funding,
        "nav": exp_nav,
        "cold_eq_direct": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fill_clocks_lots_px"][1][1] += 1
    assert _first_diff(bad, exp) == "fill_clocks_lots_px"

    _record(
        {
            "round": "AG368",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "side": side,
                "partial": partial,
                "post_recovery": post_recovery,
                "cut_kind": cut_kind,
                "cut": cut,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("seed", [0, 3])
@pytest.mark.parametrize("side", [-1, 1])
def test_ag368_h2_reg_trailing_drawdown_baseline(request, seed: int, side: int):
    from random import Random

    rng = Random(9137 + seed)
    path = [100]
    for _ in range(rng.randint(3, 8)):
        path.append(max(path) + rng.randint(-4, 4))
    path.extend((115, 111, 110 - rng.randrange(4), 119, 120))
    step = next(i for i, x in enumerate(path) if max(path[: i + 1]) - x >= 5)
    trigger = 5 + step * 2
    first = trigger + 1
    partial = rng.randint(1, 4)
    fix = first + seed % 2
    final = trigger + 7

    def px(v: int) -> int:
        return 100 + side * (v - 100)

    f = trial().financial
    b = f.order_bundle
    alg = b.algorithm_bundle
    (spec,) = alg.tasks
    spec = replace(spec, template=replace(spec.template, side=side))
    observations = tuple(observation(i + 1, 5 + i * 2, px(v)) for i, v in enumerate(path))
    liquidity = [_quote(19, 4, side, 5, 100)]
    liquidity.extend(_quote(20 + i, 6 + 2 * i, -side, 5, px(105)) for i in range(step))
    liquidity.extend((_quote(50, first, -side, partial, px(path[step] - 1)), _quote(51, final, -side, 5, px(117))))
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(502, first + 3, "funding_payment", (501,), rate="0.01", received=final + 5, causes=(501,)),
    )
    full = FinancialExecutionRequestV1(
        financial=replace(
            f,
            as_of=100,
            risk_request=replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=100)),
            order_bundle=replace(b, algorithm_bundle=replace(alg, tasks=(spec,), observations=observations), opportunities=tuple(liquidity)),
            carry_bundle=CarryBundle(events),
        )
    )
    out = _simulate(full)
    assert [c["requested_at"] for c in commands(out) if c["reduce_only"]] == [trigger]
    assert [(r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"]) for r in reports(out) if r["fill_delta_lots"]] == [
        (4, 5, 100), (first, partial, px(path[step] - 1)), (final, 5 - partial, px(117)),
    ]
    _record(
        {
            "round": "AG368",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"seed": seed, "side": side},
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
def test_ag368_h3_four_tick_dip_never_triggers_trailing_stop(request, side: int):
    full, *_ = _build_tape(side, 2, False, dip_only=True)
    out = _simulate(full)
    assert not any(c["reduce_only"] for c in commands(out))
    actual_fills = [r for r in reports(out) if r["fill_delta_lots"]]
    assert [(r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"]) for r in actual_fills] == [(4, 5, 100)]
    _record(
        {
            "round": "AG368",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"side": side},
            "expected": "no_exit_on_4_tick_dip",
        }
    )
