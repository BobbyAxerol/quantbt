"""AG167 amendment (attempt-002): Closes Codex REVIEW AG167 (2026-12-19T16:53:22Z).
Preserves sealed r167/attempt-001 untouched!
  - H1: Explicitly executes the BAR1M AlgorithmTrailing guard via prepare_bar1m_close across
        both FEEDBACK_POLICIES -> ContractError('UNSUPPORTED_MODELED_BAR_PATH_PROTECTION')
        matching 'expected native bracket tasks without external trigger observations'.
  - H2: On the supported native fill_replay short trailing stop untriggered branch (trigger=False,
        open short -5 @ 100), explicitly asserts result.nav (20_000.0 at mark=100), valuation status
        ('COMPLETE'), and exact open position lots (-5), with real-output mutation check through
        the SAME comparator helper.

Goal: quantbt-ag-a535935-r166-r170 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261167.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import observation, reports
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_bar1m_suffix_protection import protection_market, protection_request
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_order_funding_collisions import _quote, trial

SEED = 20261167


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_untriggered(status: str, lots: int, nav: float, exp_status: str, exp_lots: int, exp_nav: float) -> None:
    """Shared comparator for untriggered short trailing state and mutated real output."""
    assert status == exp_status, f"status mismatch: {status} != {exp_status}"
    assert lots == exp_lots, f"lots mismatch: {lots} != {exp_lots}"
    assert nav == pytest.approx(exp_nav, abs=1e-9), f"NAV mismatch: {nav} != {exp_nav}"


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag167b_h1_bar1m_algorithm_trailing_exact_guard(feedback: str):
    """H1: BAR1M rejects AlgorithmTrailing with exact ContractError message."""
    req = protection_request(enabled=True)
    mkt = protection_market("OHLC", low="91")
    trail_bundle = trial().financial.order_bundle.algorithm_bundle
    req_trail = replace(
        req,
        financial=replace(
            req.financial,
            order_bundle=replace(req.financial.order_bundle, algorithm_bundle=trail_bundle),
        ),
    )
    with pytest.raises(
        ContractError,
        match="UNSUPPORTED_MODELED_BAR_PATH_PROTECTION.*expected native bracket tasks without external trigger observations",
    ):
        prepare_bar1m_close(req_trail, mkt, feedback_policy=feedback)

    _record({
        "round": "AG167",
        "attempt": "002",
        "case": f"bar1m_trailing_guard_{feedback}",
        "guard": "UNSUPPORTED_MODELED_BAR_PATH_PROTECTION",
        "seed": SEED,
    })


def test_ag167b_h2_untriggered_short_trailing_nav_status_and_lots():
    """H2: Untriggered short trailing stop (obs drops to 87 then 91, 1 tick below trail 92)
    retains -5 open lots, COMPLETE valuation status, and exact NAV."""
    original = trial()
    f = original.financial
    book = f.order_bundle
    alg = book.algorithm_bundle
    (spec,) = alg.tasks
    spec = replace(spec, template=replace(spec.template, side=-1))
    obs = tuple(
        observation(i, t, 100 + d)
        for i, (t, d) in enumerate([(5, 0), (6, -13), (7, -9), (8, -17), (11, -16)], 1)
    )
    quotes = (
        _quote(11, 4, -1, 5, 100),
        _quote(12, 6, 1, 5, 88),
        _quote(13, 9, 1, 2, 85),
        _quote(14, 12, 1, 5, 86),
    )
    req = replace(
        original,
        financial=replace(
            f,
            as_of=100,
            risk_request=replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=100)),
            order_bundle=replace(book, algorithm_bundle=replace(alg, tasks=(spec,), observations=obs), opportunities=quotes),
            carry_bundle=CarryBundle(()),
        ),
    )
    res = _simulate(req)
    fills = [(r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"]) for r in reports(res) if r["fill_delta_lots"]]
    assert fills == [(4, 5, 100)]
    pos_rows = _rows(res, "account.terminal_positions")
    lots = sum(int(r["lots"]) for r in pos_rows)
    status = str(res.native.status)
    nav = float(res.nav)
    _assert_untriggered(status, lots, nav, "COMPLETE", -5, 20_000.0)

    # Real-output mutation check through SAME comparator
    with pytest.raises(AssertionError, match="lots mismatch"):
        _assert_untriggered(status, lots + 1, nav, "COMPLETE", -5, 20_000.0)

    _record({
        "round": "AG167",
        "attempt": "002",
        "case": "untriggered_short_nav_status_lots",
        "status": status,
        "lots": lots,
        "nav": nav,
        "seed": SEED,
    })
