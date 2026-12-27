"""AG365 independent audit: Hedge position observers — scales the short leg so
`net == 0` while BOTH sides remain open (`long=+10, short=-10`, gross=20),
cuts session between the two receipts (`horizon in (8, 10, 12)`) and reconnects,
comparing warm == cold == fresh observations, `side_keys`, `position_lots`,
`gross_exposure`, `IM`, `MM`, against a truly flat one-way control (`net=0,
gross=0, IM=0, MM=0`).

Hypotheses:
  - H1 [new, ENGINE] (12 cases): short_lots in (6, 10), feedback in (2, 3),
    cut in (8, 10, 12) — verifies exact received side tuples, warm==cold==fresh,
    snapshot `position_lots`, `position_side_lots`, `gross_exposure`, `IM`, `MM`.
  - H2 [regression, ENGINE] (2 cases): `test_hedge_risk_returns_typed_sides_and_compatible_net_lots`
    and `test_one_way_typed_risk_keeps_the_original_serialized_shape_and_fingerprint`.
  - H3 [new, GUARD] (2 cases): one-way truly flat (`10` then `-10`, `hedge=False`)
    gives `position_lots=((0,0),), IM=0, MM=0` vs hedge zero-net (`long=+10, short=-10`)
    having `gross=20, IM>0, MM>0`.

Seed: 20261365.
Route: native Q121 NativeFinancialStreamSessionV2 + portfolio_risk_snapshot.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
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
from quantbt.core.financial_replay import FinancialOperation
from tests.q12116.test_hedge_financial_ledger import replay as hreplay, request as hrequest
from tests.q12116.test_hedge_order_lifecycle import LONG_ENTRY, SHORT_ENTRY, hedge_case
from tests.q12116.test_hedge_position_observers import _receive

SEED = 20261365
SCHEMA = "test.ag365.hedge-observers.v1"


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


def _scaled_hedge(short_lots: int, feedback: int, horizon: int):
    base = hedge_case(horizon=horizon, feedback=feedback)
    ob = base.financial.order_bundle
    cmds = tuple(
        replace(c, command=replace(c.command, demand_count=short_lots))
        if c.command.order_id == SHORT_ENTRY
        else c
        for c in ob.scheduled_commands
    )
    qts = tuple(
        replace(q, lots=short_lots) if q.side == -1 and q.price_ticks == 110 else q
        for q in ob.opportunities
    )
    return replace(base, financial=replace(base.financial, order_bundle=replace(ob, scheduled_commands=cmds, opportunities=qts)))


@pytest.mark.parametrize("short_lots", [6, 10])
@pytest.mark.parametrize("feedback", [2, 3])
@pytest.mark.parametrize("cut", [8, 10, 12])
def test_ag365_h1_hedge_zero_net_and_reconnect_observers(
    request, short_lots: int, feedback: int, cut: int
):
    prefix = _scaled_hedge(short_lots, feedback, cut)
    full = _scaled_hedge(short_lots, feedback, 40)
    short_cmd = next(c.command for c in full.financial.order_bundle.scheduled_commands if c.command.order_id == SHORT_ENTRY)
    assert short_cmd.demand_count == short_lots
    assert full.financial.order_bundle.profile.feedback_latency_ns == feedback

    with NativeFinancialStreamSessionV2(prefix) as owner:
        before = _receive(owner)
        pkt = owner.checkpoint(caller_schema=SCHEMA, caller_state=b"ag365")
        owner.append(full, expected_generation=0)
        warm = _receive(owner)
    detached, caller = NativeFinancialStreamSessionV2.restore(
        prefix, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=SCHEMA
    )
    with detached:
        assert caller == b"ag365"
        detached.append(full, expected_generation=0)
        cold = _receive(detached)
        res = detached.result(finalize=True)
    with NativeFinancialStreamSessionV2(full) as owner:
        fresh = _receive(owner)
    assert warm == cold and before + warm == fresh
    all_obs = before + cold

    snap = res.portfolio_risk_snapshot(account=0, required_profile="gross")
    assert type(snap.actual) is FinancialPortfolioHedgeRiskPointV1
    # Mark is 105: gross = (10 + short_lots) * 105; IM = 0.05 * gross; MM = 0.01 * gross.
    exp_gross = float((10 + short_lots) * 105)
    exp_im = round(exp_gross * 0.05, 8)
    exp_mm = round(exp_gross * 0.01, 8)
    exp_net = 10 - short_lots

    # Exact receipt schedule from hedge_case(): LONG cmd@1, fill@5; SHORT cmd@7, fill@10.
    full_obs = [
        [1 + feedback, [0, 0, 0], 0],
        [5 + feedback, [10, 0, 0], 10],
        [7 + feedback, [10, 0, 0], 10],
        [10 + feedback, [10, -short_lots, 0], exp_net],
    ]
    exp_bef = [x for x in full_obs if x[0] <= cut]
    exp_cold_obs = [x for x in full_obs if x[0] > cut]

    got = {
        "before_count": len(before),
        "before_last_obs": [int(before[-1][0]), list(before[-1][1]), int(before[-1][2])],
        "cold_obs": [[int(x[0]), list(x[1]), int(x[2])] for x in cold],
        "final_obs": [int(all_obs[-1][0]), list(all_obs[-1][1]), int(all_obs[-1][2])],
        "native_position_sides": [int(x) for x in res.native.position_sides.tolist()],
        "pos_lots": [[int(i), int(q)] for i, q in snap.actual.position_lots],
        "side_lots": [[int(x.instrument), str(x.position_side), int(x.lots)] for x in snap.actual.position_side_lots],
        "im": round(float(snap.actual.initial_margin), 8),
        "mm": round(float(snap.actual.maintenance_margin), 8),
    }
    exp = {
        "before_count": len(exp_bef),
        "before_last_obs": exp_bef[-1],
        "cold_obs": exp_cold_obs,
        "final_obs": full_obs[-1],
        "native_position_sides": [1, 2],
        "pos_lots": [[0, exp_net]],
        "side_lots": [[0, "long", 10], [0, "short", -short_lots]],
        "im": exp_im,
        "mm": exp_mm,
    }
    assert _first_diff(got, exp) is None

    # Verify strict cutoff partition without relying on cold[-1] when cold is empty.
    assert len(before) + len(cold) == len(fresh)
    assert all(int(x[0]) <= cut for x in before)
    assert all(int(x[0]) > cut for x in cold)

    bad = deepcopy(got)
    bad["side_lots"][1][1] = "long"
    assert _first_diff(bad, exp) == "side_lots"

    _record(
        {
            "round": "AG365",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"short_lots": short_lots, "feedback": feedback, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("hedge", [True, False])
def test_ag365_h2_reg_typed_portfolio_risk_snapshot(request, hedge: bool):
    result = hreplay(hrequest(hedge=hedge))
    snap = result.portfolio_risk_snapshot(account=0, required_profile="gross")
    if hedge:
        assert type(snap.actual) is FinancialPortfolioHedgeRiskPointV1
        assert snap.actual.position_side_lots == (
            FinancialPortfolioRiskPositionSideV1(0, "long", 10),
            FinancialPortfolioRiskPositionSideV1(0, "short", -6),
        )
    else:
        assert type(snap.actual) is FinancialPortfolioRiskPointV1
    assert snap.actual.position_lots == ((0, 4),)
    assert snap.source_sha256 == content_digest(result.native.risk_summary())
    _record(
        {
            "round": "AG365",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"hedge": hedge},
        }
    )


@pytest.mark.parametrize("close_lots", [10])
@pytest.mark.parametrize("mode", ["one_way_flat", "hedge_zero_net"])
def test_ag365_h3_one_way_flat_vs_hedge_zero_net(request, close_lots: int, mode: str):
    if mode == "one_way_flat":
        req_ow = hrequest(hedge=False)
        ops = (
            req_ow.operations[0],
            FinancialOperation(102, 202, "position_fill", (0, 0, -close_lots), 20, 20, price="110", fees=((0, 100, 202),)),
        )
        snap = hreplay(replace(req_ow, operations=ops)).portfolio_risk_snapshot(account=0, required_profile="gross")
        assert type(snap.actual) is FinancialPortfolioRiskPointV1
        assert snap.actual.position_lots == ((0, 0),)
        assert snap.actual.initial_margin == 0.0 and snap.actual.maintenance_margin == 0.0
    else:
        with NativeFinancialStreamSessionV2(_scaled_hedge(close_lots, 3, 40)) as ow:
            _receive(ow)
            res = ow.result(finalize=True)
        snap = res.portfolio_risk_snapshot(account=0, required_profile="gross")
        assert type(snap.actual) is FinancialPortfolioHedgeRiskPointV1
        assert snap.actual.position_lots == ((0, 0),)
        assert snap.actual.initial_margin == pytest.approx(105.0)
        assert snap.actual.maintenance_margin == pytest.approx(21.0)
    _record(
        {
            "round": "AG365",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"mode": mode, "close_lots": close_lots},
            "expected": "flat_zero_im_vs_hedge_nonzero_im",
        }
    )
