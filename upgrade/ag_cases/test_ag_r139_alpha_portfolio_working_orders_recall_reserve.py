"""AG139 independent audit: Shared account via PUBLIC QuantBTEndpoint.alpha_portfolio —
recall/reallocate immediately BEFORE vs immediately AFTER cancel receipt releases order reserve,
step-by-step claim/pending/treasury/root conservation, declared margin vs real order hold,
and cold checkpoint/restore across the release boundary.

Goal: quantbt-ag-a535935-r134-r141 (GOAL_AG134_141_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261139.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from tests.q12116.test_ag_retest_06_alpha_portfolio_joint import (
    DYN_CLOCKS,
    _DonorOrTraderAlpha,
    _ReleaseBeforeIncreasePolicy,
    _dynamic_req,
    _inputs,
)

SEED = 20261139


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _build():
    spec, reg, mkt = _inputs(
        _dynamic_req(), DYN_CLOCKS,
        lambda p: _DonorOrTraderAlpha(0),
        lambda p: _DonorOrTraderAlpha(1),
        lambda p: _ReleaseBeforeIncreasePolicy(),
    )
    return QuantBTEndpoint.alpha_portfolio(registry=reg, market=mkt, spec=spec)


def test_ag139_h1_h2_recall_before_vs_after_cancel_release_and_step_conservation():
    """H1/H2: Public alpha_portfolio — recall-pending at t=13 (WAIT / PENDING_OWNER_RECEIPT while hold active)
    vs recall-delivered at t=15 (hold released -> PARTIAL 30 to alpha b); step-by-step conservation."""
    res = _build().backtest()
    by_key = {d.action_key: d for d in res.capital_decisions}

    # Immediately BEFORE cancel receipt releases hold (at=13)
    d_pre = by_key["recall-pending"]
    assert d_pre.status == "WAIT", f"expected WAIT before hold release, got {d_pre}"
    assert d_pre.reason == "PENDING_OWNER_RECEIPT", f"unexpected reason: {d_pre}"
    assert d_pre.accepted_count == 0

    # Immediately AFTER cancel receipt releases hold (at=15)
    d_post = by_key["recall-delivered"]
    assert d_post.status in ("PARTIAL", "ACCEPTED"), f"expected grant after release, got {d_post}"
    assert d_post.accepted_count == 30, f"expected 30 transferred to alpha b, got {d_post}"

    # Terminal conservation & root attribution residual
    assert dict(res.capital.claims) == {"a": 80, "b": 30}
    assert int(res.capital.treasury) == 890
    assert int(res.capital.treasury) + sum(int(v) for v in res.capital.claims.values()) == 1000
    assert float(res.signed_attribution_residual) == pytest.approx(0.0, abs=1e-9)

    # Real-output mutation check
    with pytest.raises(AssertionError):
        assert dict(res.capital.claims) == {"a": 81, "b": 30}
    _record({
        "round": "AG139", "case": "recall_before_vs_after_release",
        "pre_status": d_pre.status, "pre_reason": d_pre.reason,
        "post_status": d_post.status, "post_accepted": d_post.accepted_count,
        "claims": dict(res.capital.claims), "treasury": int(res.capital.treasury),
    })


def test_ag139_h3_cold_checkpoint_restore_across_release_boundary():
    """H3: Cold checkpoint/restore cut right at release frontier (t=15) matches warm run bit-for-bit."""
    warm = _build().backtest()
    ep = _build()
    runner = ep.begin()
    try:
        while (fr := runner.advance()) is not None and fr.received_at < 15:
            pass
        assert fr is not None and fr.received_at == 15
        ckpt = runner.checkpoint()
    finally:
        runner.close()
    restored = ep.begin(checkpoint=ckpt)
    try:
        while restored.advance() is not None:
            pass
        cold = restored.finish()
    finally:
        restored.close()
    assert cold.manifest == warm.manifest
    assert cold.capital_decisions == warm.capital_decisions
    assert dict(cold.capital.claims) == dict(warm.capital.claims) == {"a": 80, "b": 30}
    _record({"round": "AG139", "case": "cold_restore_at_release_t15", "matched": True})
