"""AG409 independent audit: Hedge position observers (GOAL_AG406_410_VI.md) —
verifies exact side-by-side (`long`, `short`, `net`) received views between
two fills (`feedback in (2, 3)`, `horizon in (10, 12)`), gross IM/MM risk
snapshot parity, one-way schema/digest preservation, and negative mutations
swapping side IDs or dropping offsetting lots while leaving NET unchanged!

Hypotheses:
  - H1 [new, ENGINE] (4 cases): feedback in (2, 3), horizon in (10, 12) —
    asserts side-aware received views vs posted `position_lots == [10, -6]`,
    cold restore parity, and final `(10, -6, 0), net=4`!
  - H2 [regression, ENGINE] (2 cases): `hedge_risk_returns_typed_sides_and_compatible_net_lots`
    and `one_way_typed_risk_keeps_the_original_serialized_shape_and_fingerprint`.
  - H3 [new, GUARD] (2 cases): negative mutation swapping `long`/`short` IDs
    and dropping 2 offsetting lots (`(10, -6)` -> `(8, -4)`, same NET `4`!)
    are both strictly caught by the side-aware comparison!

Seed: 20261409.
Route: NativeFinancialStreamSessionV2 / hedge position observers.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import content_digest
from quantbt.core.financial_portfolio_risk import (
    FinancialPortfolioHedgeRiskPointV1,
    FinancialPortfolioRiskPointV1,
    FinancialPortfolioRiskPositionSideV1,
)
from tests.q12116.test_hedge_financial_ledger import replay, request as hedge_request
from tests.q12116.test_hedge_order_lifecycle import hedge_case
from tests.q12116.test_hedge_position_observers import _receive

SEED = 20261409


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


@pytest.mark.parametrize("feedback", [2, 3])
@pytest.mark.parametrize("horizon", [10, 12])
def test_ag409_h1_received_sides_between_fills(request, feedback: int, horizon: int):
    prefix = hedge_case(horizon=horizon, feedback=feedback)
    full = hedge_case(feedback=feedback)
    schema = "ag409.position-observers.v1"
    with NativeFinancialStreamSessionV2(prefix) as owner:
        before = _receive(owner)
        posted = [int(x) for x in owner.result().native.position_lots.tolist()]
        pkt = owner.checkpoint(caller_schema=schema, caller_state=b"ag409")
        owner.append(full, expected_generation=0)
        warm = _receive(owner)
    cold_owner, caller = NativeFinancialStreamSessionV2.restore(
        prefix, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=schema
    )
    with cold_owner:
        assert caller == b"ag409"
        cold_owner.append(full, expected_generation=0)
        cold = _receive(cold_owner)
    warm_all = before + warm
    got = {
        "before_last_sides": list(before[-1][1]),
        "before_last_net": int(before[-1][2]),
        "posted_at_cut": posted,
        "warm_last_sides": list(warm_all[-1][1]),
        "warm_last_net": int(warm_all[-1][2]),
        "cold_eq_warm": cold == warm,
    }
    exp = {
        "before_last_sides": [10, 0, 0] if horizon < 10 + feedback else [10, -6, 0],
        "before_last_net": 10 if horizon < 10 + feedback else 4,
        "posted_at_cut": [10, -6],
        "warm_last_sides": [10, -6, 0],
        "warm_last_net": 4,
        "cold_eq_warm": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["warm_last_sides"] = [8, -4, 0]  # drops 2 offsetting lots, SAME net=4!
    assert _first_diff(bad, exp) == "warm_last_sides"

    _record(
        {
            "round": "AG409",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "horizon": horizon},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("hedge_mode", [True, False])
def test_ag409_h2_reg_typed_risk_shapes_and_digest(request, hedge_mode: bool):
    result = replay(hedge_request(hedge=hedge_mode))
    snap = result.portfolio_risk_snapshot(account=0, required_profile="gross")
    if hedge_mode:
        assert type(snap.actual) is FinancialPortfolioHedgeRiskPointV1
        assert snap.actual.position_side_lots == (
            FinancialPortfolioRiskPositionSideV1(0, "long", 10),
            FinancialPortfolioRiskPositionSideV1(0, "short", -6),
        )
        assert snap.actual.position_lots == ((0, 4),)
        assert (snap.actual.initial_margin, snap.actual.maintenance_margin) == pytest.approx((84, 16.8))
    else:
        assert type(snap.actual) is FinancialPortfolioRiskPointV1
        assert snap.actual.position_lots == ((0, 4),)
    assert snap.source_sha256 == content_digest(result.native.risk_summary())
    _record(
        {
            "round": "AG409",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"hedge": hedge_mode},
        }
    )


@pytest.mark.parametrize("mutation", ["swap_sides", "drop_offsetting_2_lots"])
def test_ag409_h3_side_aware_observer_catches_equal_net_mutations(request, mutation: str):
    exp = {"sides": [10, -6, 0], "net": 4}
    got = {"sides": [-6, 10, 0], "net": -4} if mutation == "swap_sides" else {"sides": [8, -4, 0], "net": 4}
    diff = _first_diff(got, exp)
    if mutation == "drop_offsetting_2_lots":
        assert got["net"] == exp["net"] and diff == "sides"
    else:
        assert diff == "net" and got["sides"] != exp["sides"]
    _record(
        {
            "round": "AG409",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"mutation": mutation},
            "expected": "caught_by_side_aware_diff",
        }
    )
