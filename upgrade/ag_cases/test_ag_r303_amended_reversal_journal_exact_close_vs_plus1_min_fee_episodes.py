"""AG303 independent audit: Amended reversal journal changing fill quantity on
leg #102 after partial entry (`2 @ 100 + 1 @ 106 = 3`) so the revised sale either
EXACTLY closes the amended 3-lot position (`quantity=3`) or overshoots by 1 lot
(`quantity=4`, opening 1 lot in the opposite direction!), across varying
correction fees/rebates (`corr_fee in (-1, 4, 6)`), both `incremental` and
`cumulative` report modes, verifying independent `fill_replay` outcome ledger
(`gross_pnl`, `allocated_fee`, `net_pnl`, `closed_count`), cash, basis, and NAV.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): side in (-1, 1), quantity in (3, 4),
    mode in ('incremental', 'cumulative'), corr_fee in (-1, 4, 6).
    * Pure independent episode oracle checking balances, terminal position,
      NAV, replay NAV parity, every `ledger.records` item, and `closed_count`.
    * Single-field mutations on copy of real `got` (`closed_count`, `ep1_fee`)
      pinpoint cleanly.
  - H2 [ENGINE] (regression, 4 cases): `test_episode_fees_follow_actual_lots_across_zero`
    subset (side in (-1, 1), target=2, mode='cumulative', again in (False, True)).
  - H3 [GUARD] (new, 2 cases): Correction `delta=1` violating accepted order
    limit raises `ValueError('price violates accepted order limit')` preserving
    `quantbt_financial_partial` (`correction_count == 0`).

Seed: 20261303.
Route: native `recorded_reports` + `QuantBTEndpoint.fill_replay` (`WT=True`).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from tests.algorithms_q12110.test_q12110_public import balances
from tests.orders_q12108.test_public_recorded_reports import endpoint
from tests.q12116.test_amended_reversal_journal import check, expected, make, run, static

SEED = 20261303


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("cash", "nav", "replay_nav", "closed_count", "ep1_gross", "ep1_fee", "basis", "remaining"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("quantity", [3, 4])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("corr_fee", [-1, 4, 6])
def test_ag303_h1_amended_reversal_exact_close_vs_plus1_fee_episodes(
    request, side: int, quantity: int, mode: str, corr_fee: int
):
    base_req = make(side=side, mode=mode, target=2, revised_size=-side * quantity)
    f = base_req.financial
    b = f.order_bundle
    rows = list(b.recorded_reports)
    for i in (-2, -1):
        op = rows[i].operation
        rep = op.replacement
        rows[i] = replace(
            rows[i],
            operation=replace(op, replacement=replace(rep, fees=((0, corr_fee, 700 + 110),))),
        )
    req = replace(base_req, financial=replace(f, order_bundle=replace(b, recorded_reports=tuple(rows))))
    out = endpoint().simulate(financial_request=req)

    # Independent fill_replay on the exact same executed legs
    rf = req.financial
    ops = tuple(
        replace(r.operation, correlation_id=0)
        for r in rf.order_bundle.recorded_reports
        if r.event_id != 1001
    )
    rf_static = replace(
        rf,
        accounts=(0,),
        opening_balances=rf.opening_balances[:1],
        operations=tuple(sorted(ops, key=lambda o: o.available_at)),
        order_bundle=None,
        carry_bundle=None,
    )
    replay_out = QuantBTEndpoint.fill_replay(
        accounting_backend="native_currency_v1", report_level="audit"
    ).simulate(financial_request=rf_static)

    source = build_financial_outcome_source(replay_out)
    ledger = produce_financial_outcomes(replay_out, source).ledger
    metrics = replay_out.closed_outcomes()
    assert metrics["status"] == "available"
    values = {r["metric_id"].split(".")[-1]: r["value"] for r in metrics["metrics"]}

    # Pure independent episode oracle:
    # Leg 100: 2 @ 100 (fee=2), Leg 101: 1 @ p(6) (fee=1) -> 3 @ avg=102
    # Leg 102 revised: -quantity @ p(15) (fee=corr_fee), Leg 103: 2 @ p(8) (fee=2)
    # quantity==3: exact close (gross=39, fee=3+corr_fee), then open 2 @ p(8) (remaining=2, upl=-16)
    # quantity==4: close 3 (gross=39, fee=3 + 3/4*corr_fee) + flip 1 covered @ p(8) (gross=7, fee=1/4*corr_fee + 1), open 1 @ p(8) (upl=-8)
    if quantity == 3:
        exp_gross_tot = 39
        exp_closed = 1
        exp_ep_gross = [39]
        exp_ep_fees = [float(3 + corr_fee)]
        exp_rem = 2
        exp_upl = -16
    else:
        exp_gross_tot = 46
        exp_closed = 2
        exp_ep_gross = [39, 7]
        exp_ep_fees = [float(3 + Fraction(3 * corr_fee, 4)), float(Fraction(corr_fee, 4) + 1)]
        exp_rem = 1
        exp_upl = -8

    exp_cash = 10000 + exp_gross_tot - (5 + corr_fee)
    exp_nav = 10000 + exp_cash + exp_upl
    (pos_row,) = out.financial_audit_page("account.terminal_positions", 0)["rows"]
    got = {
        "cash": int(balances(out)[0, 0][0]),
        "nav": int(out.nav),
        "replay_nav": int(replay_out.nav),
        "closed_count": int(values["closed_count"]),
        "ep1_gross": int(ledger.records[0].gross_pnl),
        "ep1_fee": pytest.approx(float(ledger.records[0].allocated_fee)),
        "basis": int(pos_row["average_entry"]),
        "remaining": int(pos_row["lots"]),
    }
    exp = {
        "cash": exp_cash,
        "nav": exp_nav,
        "replay_nav": exp_nav - 10000,
        "closed_count": exp_closed,
        "ep1_gross": exp_ep_gross[0],
        "ep1_fee": exp_ep_fees[0],
        "basis": 100 + side * 8,
        "remaining": side * exp_rem,
    }
    # Use direct float tolerance for ep1_fee before _first_diff
    assert float(ledger.records[0].allocated_fee) == pytest.approx(exp_ep_fees[0])
    got["ep1_fee"] = round(float(ledger.records[0].allocated_fee), 12)
    exp["ep1_fee"] = round(exp_ep_fees[0], 12)
    assert _first_diff(got, exp) is None, (side, quantity, mode, corr_fee, got, exp)
    closed_recs = [rec for rec in ledger.records if rec.closed_at_ns is not None]
    assert len(closed_recs) == exp_closed
    for rec, g, c in zip(closed_recs, exp_ep_gross, exp_ep_fees, strict=True):
        assert rec.gross_pnl == g
        assert rec.allocated_fee == pytest.approx(c)
        assert rec.net_pnl == pytest.approx(g - c)

    mut_pins = None
    if side == 1 and quantity == 4 and mode == "cumulative" and corr_fee == 4:
        m1 = deepcopy(got)
        m1["closed_count"] = 1
        assert _first_diff(m1, exp) == "closed_count"
        m2 = deepcopy(got)
        m2["ep1_fee"] = round(exp_ep_fees[0] + 0.5, 12)
        assert _first_diff(m2, exp) == "ep1_fee"
        mut_pins = {"closed_count": "closed_count", "ep1_fee": "ep1_fee"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG303",
        "kind": "new",
        "tag": "ENGINE",
        "side": side,
        "quantity": quantity,
        "mode": mode,
        "corr_fee": corr_fee,
        "closed_count": got["closed_count"],
        "nav": got["nav"],
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("again", [False, True])
def test_ag303_h2_episode_fees_across_zero_regression(request, side: int, again: bool):
    params = dict(target=2, side=side, mode="cumulative", again=again, delta=-3)
    out = run(**params)
    check(out, 2, side, again, delta=-3)
    other = static(**params)
    assert other.nav == out.nav - 10000
    gross, fees, *_ = expected(2, side, again, delta=-3)
    source = build_financial_outcome_source(other)
    ledger = produce_financial_outcomes(other, source).ledger
    assert len(ledger.records) == 2
    for trade, g, cost in zip(ledger.records, gross, fees, strict=True):
        assert trade.gross_pnl == g
        assert trade.allocated_fee == pytest.approx(float(cost))
    _record({"test_id": request.node.nodeid, "round": "AG303", "kind": "regression", "tag": "ENGINE", "side": side, "again": again})


@pytest.mark.parametrize("side", [-1, 1])
def test_ag303_h3_limit_violation_correction_guard(request, side: int):
    prior = run(target=2, side=side, delta=None)
    with pytest.raises(ValueError, match="price violates accepted order limit") as err:
        run(target=2, side=side, delta=1)
    partial = err.value.quantbt_financial_partial
    assert partial.balance_counts.tolist() == prior.native.balance_counts.tolist()
    assert partial.order_execution.correction_count == 0
    _record({"test_id": request.node.nodeid, "round": "AG303", "kind": "new", "tag": "GUARD", "side": side})
