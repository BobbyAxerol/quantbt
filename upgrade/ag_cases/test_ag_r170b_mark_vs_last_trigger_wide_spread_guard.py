"""AG170 amendment (attempt-002): Closes Codex REVIEW AG170 (2026-12-19T16:53:22Z).
Preserves sealed r170/attempt-001 untouched!
Tests REAL trigger source isolation using AlgorithmTrailing(source='mark' vs 'last') with
DISTINCT ExecutionAlgorithmObservation streams (source='mark' vs source='last') on native
fill_replay!
  - H1 (mark breaches trail, last stays safe):
       Both mark & last peak @ 113 (5-tick trail=108). At t=7: mark drops to 91 (<108), while last
       stays at 109 (>108):
         * policy source='mark' TRIGGERS & exits against later quotes (1@115 + 4@114, nav=20_071)!
         * policy source='last' stays UNTRIGGERED (only entry 5@100, open lots=5, nav=20_000)!
  - H2 (mirrored: last breaches trail, mark stays safe):
       Flips streams at t=7 (last=91, mark=109):
         * policy source='last' TRIGGERS (1@115 + 4@114, nav=20_071)!
         * policy source='mark' stays UNTRIGGERED (5 lots open, nav=20_000)!
  - H3 (real-output mutation control through SAME comparator).

Goal: quantbt-ag-a535935-r166-r170 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261170.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.order_algorithms import ExecutionAlgorithmObservation
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, trial

SEED = 20261170


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _obs(eid: int, at: int, price: int, source: str, seq: int) -> ExecutionAlgorithmObservation:
    return ExecutionAlgorithmObservation(
        event_id=eid, source_id=900 if source == "mark" else 901, source_sequence=seq,
        economic_at=at, available_at=at, received_at=at,
        symbol=0, source=source, price_ticks=price,
    )


def _assert_trigger_isolation(actual_fills, actual_nav: float, exp_fills, exp_nav: float) -> None:
    assert actual_fills == exp_fills, f"fills mismatch: {actual_fills} != {exp_fills}"
    assert actual_nav == pytest.approx(exp_nav, abs=1e-9), f"NAV mismatch: {actual_nav} != {exp_nav}"


@pytest.mark.parametrize("policy_source", ("mark", "last"))
@pytest.mark.parametrize("breach_source", ("mark", "last"))
def test_ag170b_algorithm_trailing_mark_vs_last_source_isolation(policy_source: str, breach_source: str):
    """Only observations matching AlgorithmTrailing.source can trigger the trailing stop!"""
    original = trial()
    f = original.financial
    book = f.order_bundle
    alg = book.algorithm_bundle
    (spec,) = alg.tasks
    spec = replace(
        spec,
        template=replace(spec.template, side=1),
        policy=replace(spec.policy, source=policy_source),
    )

    obs = []
    eid = 1
    for seq, (t, p_mark, p_last) in enumerate([
        (5, 100, 100),
        (6, 113, 113),
        (7, 91 if breach_source == "mark" else 109, 91 if breach_source == "last" else 109),
        (8, 117, 117),
        (11, 116, 116),
    ]):
        obs.append(_obs(eid, t, p_mark, "mark", seq)); eid += 1
        obs.append(_obs(eid, t, p_last, "last", seq)); eid += 1

    quotes = (
        _quote(11, 4, 1, 5, 100),
        _quote(12, 6, -1, 5, 112),
        _quote(13, 9, -1, 1, 115),
        _quote(14, 12, -1, 5, 114),
    )
    req = replace(
        original,
        financial=replace(
            f,
            as_of=100,
            risk_request=replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=100)),
            order_bundle=replace(book, algorithm_bundle=replace(alg, tasks=(spec,), observations=tuple(obs)), opportunities=quotes),
            carry_bundle=CarryBundle(()),
        ),
    )
    res = _simulate(req)
    got_fills = [
        (r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in reports(res)
        if r["fill_delta_lots"]
    ]
    should_trigger = policy_source == breach_source
    exp_fills = [(4, 5, 100), (9, 1, 115), (12, 4, 114)] if should_trigger else [(4, 5, 100)]
    exp_nav = 20_071.0 if should_trigger else 20_000.0
    _assert_trigger_isolation(got_fills, float(res.nav), exp_fills, exp_nav)

    with pytest.raises(AssertionError, match="NAV mismatch"):
        _assert_trigger_isolation(got_fills, float(res.nav) + 1.0, exp_fills, exp_nav)

    _record({
        "round": "AG170",
        "attempt": "002",
        "policy_source": policy_source,
        "breach_source": breach_source,
        "triggered": should_trigger,
        "fills": got_fills,
        "nav": float(res.nav),
        "seed": SEED,
    })
