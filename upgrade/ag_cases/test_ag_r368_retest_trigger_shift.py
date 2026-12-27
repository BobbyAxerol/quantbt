"""AG368 RETEST (Codex 07:27:21Z PARTIAL review — separate from sealed v1):
Moves the EXACT SAME price `114` across `t=10` vs `t=16`, holding `t=11: 109`
(a 5-tick drawdown ONLY if `114` was already observed at `t=10`!), with
identical quotes (`t=4, 6, 8, 10, 12, 20`). Uses independent tick-level
first-passage calculation, checkpoint cutoff between the two exits (`cut=14`),
actual fee rows, and exact non-`int`-truncated `Decimal`/`float` NAV.

Notes:
  - Anchor price is NOT emitted as a dedicated field in trace records; it is
    recorded as inferred from the independent first-passage observation stream.
  - `H3` places executable liquidity AFTER the last observation (`t=14, 16`)
    so any spurious premature trigger would execute and fail the guard.

Hypotheses:
  - H1 [new, ENGINE] (8 cases): side in (-1, 1), partial in (1, 3),
    peak_at in (10, 16) (same price `114` moved across `t=11: 109`).
  - H2 [regression, ENGINE] (2 cases): `peak_at=10, partial=2, side in (-1, 1)`
    with cold restore strictly between partial exit (`t=12`) and final exit (`t=20`).
  - H3 [new, GUARD] (2 cases): 4-tick dip only (`t=13` last obs) with executable
    liquidity AFTER last observation (`t=14, 16`) never triggers early on `side in (-1, 1)`.

The integrated companion also checks a fee per fill at three cold cutoffs.
Seed: 20262368.
Route: native Q121 trailing drawdown algorithm + cold restore.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import observation, reports, commands, balances
from tests.q12116.test_modeled_immediate_match_frontier import _event, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import restart, trial

SEED = 20262368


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


def _independent_first_passage(obs_pts: list[tuple[int, int]], distance: int = 5):
    peak = None
    for t, v in obs_pts:
        peak = v if peak is None else max(peak, v)
        if peak - v >= distance:
            return t, peak
    return None, peak


def _build_retest(side: int, partial: int, peak_at: int, *, end: int = 100, dip_only: bool = False):
    def px(v: int) -> int:
        return 100 + side * (v - 100)

    if dip_only:
        obs_pts = [(5, 100), (7, 110), (9, 106), (11, 110), (13, 106)]
    else:
        # Codex 07:50:30Z: strictly identical base stream; ONLY insert (peak_at, 114)!
        base_pts = [(5, 100), (7, 110), (11, 109), (13, 115), (15, 110), (18, 113)]
        obs_pts = sorted([*base_pts, (peak_at, 114)])

    trigger, inferred_peak = _independent_first_passage(obs_pts, distance=5)
    f = trial().financial
    b = f.order_bundle
    alg = b.algorithm_bundle
    (spec,) = alg.tasks
    spec = replace(spec, template=replace(spec.template, side=side))
    observations = tuple(observation(i + 1, t, px(v)) for i, (t, v) in enumerate(obs_pts) if t <= end)

    liquidity = [_quote(19, 4, side, 5, 100)]
    liquidity.extend(_quote(20 + i, 6 + 2 * i, -side, 5, px(105)) for i in range(3))  # t=6, 8, 10
    if dip_only:
        # Liquidity AFTER last observation (t=13) catches any spurious premature trigger!
        liquidity.extend((_quote(50, 14, -side, 5, px(105)), _quote(51, 16, -side, 5, px(105))))
    else:
        liquidity.extend((_quote(50, 12, -side, partial, px(108)), _quote(51, 20, -side, 5, px(117))))

    events = (
        _event(501, 13, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(502, 17, "funding_payment", (501,), rate="0.01", received=25, causes=(501,)),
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
    return req, trigger, inferred_peak


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("partial", [1, 3])
@pytest.mark.parametrize("peak_at", [10, 16])
def test_ag368_retest_h1_same_price_shifted_across_trigger(request, side: int, partial: int, peak_at: int):
    def px(v: int) -> int:
        return 100 + side * (v - 100)

    full, trigger, inferred_peak = _build_retest(side, partial, peak_at)
    assert trigger == (11 if peak_at == 10 else 15)
    direct = _simulate(full)
    # Cutoff strictly between t=12 partial fill and t=20 final fill.
    cold = restart(_build_retest(side, partial, peak_at, end=14)[0], full)
    assert reports(cold) == reports(direct)

    actual_fills = [
        [int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in reports(cold) if r["fill_delta_lots"]
    ]
    fee_rows = list(cold.native.order_execution.report_fee_counts.tolist())
    bill, = cold.financial_audit_page("carry.funding_payments", 0)["rows"]

    if peak_at == 10:
        exp_fills = [[4, 5, 100], [12, partial, px(108)], [20, 5 - partial, px(117)]]
        eligible = 5 - partial
        exp_pnl = side * ((px(108) - 100) * partial + (px(117) - 100) * (5 - partial))
    else:
        exp_fills = [[4, 5, 100], [20, 5, px(117)]]
        eligible = 5
        exp_pnl = side * ((px(117) - 100) * 5)
    exp_funding = -side * eligible
    exp_fees = []
    exp_nav = format((Decimal(20000) + Decimal(exp_pnl) + Decimal(exp_funding)).normalize(), "f")

    assert commands(cold) == commands(direct)
    _assert_exit(commands(cold), reports(cold), side, trigger)
    exit_req_clocks = [c["requested_at"] for c in commands(cold) if c["reduce_only"]]
    got = {
        "fill_clocks_lots_px": actual_fills,
        "report_fee_counts": [int(x) for x in fee_rows],
        "exit_requested_after_trigger": exit_req_clocks == [trigger],
        "funding_amount": int(bill["amount"]),
        "nav_exact": format(Decimal(str(cold.nav)).normalize(), "f"),
        "cold_eq_direct": reports(cold) == reports(direct),
    }
    exp = {
        "fill_clocks_lots_px": exp_fills,
        "report_fee_counts": exp_fees,
        "exit_requested_after_trigger": True,
        "funding_amount": exp_funding,
        "nav_exact": exp_nav,
        "cold_eq_direct": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav_exact"] = str(Decimal(bad["nav_exact"]) + Decimal("0.5"))
    assert _first_diff(bad, exp) == "nav_exact"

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
                "peak_at": peak_at,
                "cut": 14,
                "inferred_peak_anchor": px(inferred_peak),
                "anchor_note": "inferred from observation stream (not directly emitted in trace)",
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
def test_ag368_retest_h2_reg_between_exits_restore(request, side: int):
    full, trigger, _ = _build_retest(side, 2, 10)
    assert trigger == 11
    direct = _simulate(full)
    cold = restart(_build_retest(side, 2, 10, end=14)[0], full)
    assert reports(cold) == reports(direct)
    assert commands(cold) == commands(direct)
    _assert_exit(commands(cold), reports(cold), side, trigger)
    _record(
        {
            "round": "AG368",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "partial": 2, "peak_at": 10, "cut": 14},
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
def test_ag368_retest_h3_liquidity_after_last_obs_catches_no_early_trigger(request, side: int):
    full, trigger, _ = _build_retest(side, 2, 10, dip_only=True)
    assert trigger is None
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
            "expected": "no_exit_with_post_obs_liquidity_at_14_16",
        }
    )


def _assert_exit(sent, received, side, trigger):
    assert len(sent) == 2
    entry, exit_ = sent
    assert not entry["reduce_only"] and entry["side"] == side
    assert exit_["order_id"] != entry["order_id"]
    assert exit_["command_id"] != entry["command_id"]
    assert exit_["reduce_only"] and exit_["side"] == -side
    assert (exit_["requested_at"], exit_["demand_count"]) == (trigger, 5)
    fills = [r for r in received if r["fill_delta_lots"]]
    assert len(fills) >= 2
    for index, row in enumerate(fills):
        source = exit_ if index else entry
        for field in ("order_id", "command_id", "side", "revision_id", "task_id"):
            assert row[field] == source[field]
        assert source["requested_at"] <= row["economic_at"] <= row["received_at"]


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("peak_at", [10, 16])
@pytest.mark.parametrize("cut", [11, 14, 17])
def test_paid_trailing_exit_command_and_fill_lineage(request, side, peak_at, cut):
    """Shift only the 114 observation. Charge a minimum per actual fill."""
    from tests.q12116.test_order_depth_cash_path import fee

    def build(end):
        req, _, _ = _build_retest(side, 3, peak_at, end=end)
        f = req.financial
        b = f.order_bundle
        fees = (fee(1, 2),)
        instrument = replace(b.instruments[0], maker_fees=fees, taker_fees=fees)
        book = replace(b, instruments=(instrument,))
        return replace(req, financial=replace(f, order_bundle=book))

    full = build(100)
    direct = _simulate(full)
    cold = restart(build(cut), full)
    assert commands(direct) == commands(cold)
    assert reports(direct) == reports(cold)
    trigger = 11 if peak_at == 10 else 15
    clip = 3 if peak_at == 10 else 0
    remaining = 5 - clip
    expected = [[4, 5, 100]]
    if clip:
        expected.append([12, clip, 100 + side * 8])
    expected.append([20, remaining, 100 + side * 17])
    nav = 20000 + 8 * clip + 17 * remaining - side * remaining - 2 * len(expected)
    for result in (direct, cold):
        sent = commands(result)
        rows = reports(result)
        _assert_exit(sent, rows, side, trigger)
        fills = [[r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"]]
                 for r in rows if r["fill_delta_lots"]]
        assert fills == expected
        fees = result.native.order_execution.report_fee_counts.tolist()
        assert fees == [2] * len(expected)
        bill, = result.financial_audit_page("carry.funding_payments", 0)["rows"]
        assert Decimal(str(bill["amount"])) == -side * remaining
        cash, held = balances(result)[0, 1][:2]
        assert held == 0 and cash == nav == result.nav
        assert result.native.position_lots.tolist() == [0]

    entry, exit_ = sent
    for bad in (sent[:1], [entry, dict(exit_, requested_at=trigger - 1)],
                [entry, dict(exit_, order_id=entry["order_id"])]):
        with pytest.raises(AssertionError):
            _assert_exit(bad, rows, side, trigger)
    _record(dict(
        round="AG368", test_id=request.node.nodeid, kind="companion", tag="ENGINE",
        params=dict(side=side, peak_at=peak_at, cut=cut),
        got=dict(exit_requested=exit_["requested_at"], fills=fills, fees=fees,
                 bill=bill["amount"], cash=cash, held=held, nav=result.nav),
    ))
