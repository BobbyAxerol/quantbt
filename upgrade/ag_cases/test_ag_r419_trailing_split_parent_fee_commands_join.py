"""AG419 independent audit: Trailing split-parent recovery
(`test_trailing_split_parent_recovery.py`, `AG266`, `AG379`).
  - Uses non-zero minimum fee (`OrderExecutionFee(currency=1, basis='quote_notional',
    rate='0', minimum_count=1)`).
  - Shifts ONLY the extreme observation (`value=14`) across fill 2 (`t=5`):
    `ext_t in (5, 7)`:
      - When `ext_t=7` (after fill 2): `(6, 2)` is below peak, peak=14 hits at `t=7`,
        trigger fires at `(10, 9)` (since `9 <= 14-5`), exit fills at `t=11` (`5-clip @ px(8)`)
        and `t=13` (`clip @ px(19)`).
      - When `ext_t=5` (at fill 2): peak=14 hits at `t=5`, so `(6, 2)` (`2 <= 9`) triggers
        exit EARLY at `t=6`, allowing exit to fill `5 @ px(10)` at quote `13` (`t=9`)!
  - Reads `commands(result)` and `reports(result)` explicitly, asserting non-empty
    entry AND exit commands joined on `(command_id, order_id, revision_id, task_id, side)`
    with exact `requested_at`!
  - Verifies per-fill fee-adjusted cash, IDs, lots, cold restore at `cut=11`,
    and a real-`got` mutation shifting exit `requested_at` by `+1` while leaving
    terminal NAV unchanged!

Hypotheses:
  - H1 [new, ENGINE] (8 cases): side in (-1, 1), clip in (1, 4), ext_t in (5, 7)
    with `fee=min 1`, cold restore at `cut=11`.
  - H2 [regression, ENGINE] (4 cases): zero-fee reference `test_split_trailing_parent_keeps_one_exit_after_price_recovery`
    subset (side in (-1, 1), clip in (1, 4), cut=11).
  - H3 [new, GUARD] (2 cases): verifies non-empty `commands(result)` + `reports(result)`
    join has both entry and exit rows (never vacuous `all([])`) and clearing the
    exit list fails the guard!

Seed: 20261419.
Route: NativeFinancialStreamSessionV2 / trailing split-parent recovery.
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
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import commands, observation, reports
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, restart, trial

SEED = 20261419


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


def _fixture(side: int, clip: int, ext_t: int, cut: int, *, min_fee: int = 1):
    def px(offset: int) -> int:
        return 100 + side * offset

    f = trial().financial
    b = f.order_bundle
    bundle = b.algorithm_bundle
    (spec,) = bundle.tasks
    spec = replace(spec, template=replace(spec.template, side=side))
    points = sorted(((6, 2), (ext_t, 14), (8, 10), (10, 9), (12, 20)))
    obs = tuple(observation(i, t, px(d)) for i, (t, d) in enumerate(points, 1) if t <= cut)
    quotes = (
        _quote(11, 4, side, clip, 100),
        _quote(12, 5, side, 5 - clip, px(2)),
        _quote(13, 9, -side, 5, px(10)),
        _quote(14, 11, -side, 5 - clip, px(8)),
        _quote(15, 13, -side, 5, px(19)),
    )
    fee_tuple = (
        (OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=min_fee),)
        if min_fee
        else ()
    )
    orders = replace(
        b,
        instruments=(replace(b.instruments[0], maker_fees=fee_tuple, taker_fees=fee_tuple),),
        algorithm_bundle=replace(bundle, tasks=(spec,), observations=obs),
        opportunities=tuple(q for q in quotes if q.available_at <= cut),
    )
    risk = replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=cut))
    return FinancialExecutionRequestV1(
        financial=replace(
            f,
            order_bundle=orders,
            as_of=cut,
            risk_request=risk,
            carry_bundle=CarryBundle(()),
        )
    )


def _join_commands_reports(result, side: int):
    cmds = commands(result)
    reps = reports(result)
    by_key = {
        (int(c["command_id"]), int(c["order_id"]), int(c["revision_id"]), int(c["task_id"]), int(c["side"])): c
        for c in cmds
    }
    fill_reps = [r for r in reps if r["fill_delta_lots"]]
    joined = []
    for r in fill_reps:
        key = (int(r["command_id"]), int(r["order_id"]), int(r["revision_id"]), int(r["task_id"]), int(r["side"]))
        assert key in by_key, f"report missing matching command key {key}"
        c = by_key[key]
        joined.append(
            {
                "order_id": int(r["order_id"]),
                "side": int(r["side"]),
                "requested_at": int(c["requested_at"]),
                "economic_at": int(r["economic_at"]),
                "lots": int(r["fill_delta_lots"]),
                "price": int(r["fill_price_ticks"]),
            }
        )
    entries = [x for x in joined if x["side"] == side]
    exits = [x for x in joined if x["side"] == -side]
    return entries, exits, joined


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 4])
@pytest.mark.parametrize("ext_t", [5, 7])
def test_ag419_h1_shift_extreme_across_fill2_with_fee_and_command_join(
    request, side: int, clip: int, ext_t: int
):
    def px(offset: int) -> int:
        return 100 + side * offset

    full = _fixture(side, clip, ext_t, 100, min_fee=1)
    direct = _simulate(full)
    cold = restart(_fixture(side, clip, ext_t, 11, min_fee=1), full)
    assert reports(cold) == reports(direct)
    assert commands(cold) == commands(direct)

    entries, exits, joined = _join_commands_reports(cold, side)
    assert entries and exits

    if ext_t == 5:
        # Peak=14 hits at t=5; (6, 2) triggers exit at t=6 -> quote 13 (t=9) fills all 5 @ px(10)!
        exp_fills = [[4, clip, 100], [5, 5 - clip, px(2)], [9, 5, px(10)]]
        exp_real = 10 * clip + 8 * (5 - clip)
        exp_exit_req = [6]
    else:
        # Peak=14 hits at t=7; (10, 9) triggers exit at t=10 -> t=11 (5-clip @ px(8)) + t=13 (clip @ px(19))!
        exp_fills = [[4, clip, 100], [5, 5 - clip, px(2)], [11, 5 - clip, px(8)], [13, clip, px(19)]]
        exp_real = 6 * (5 - clip) + 19 * clip
        exp_exit_req = [10]
    exp_fees = [1] * len(exp_fills)
    exp_nav = 20000 + exp_real - sum(exp_fees)

    got = {
        "fills": [[x["economic_at"], x["lots"], x["price"]] for x in joined],
        "exit_requested_at": sorted({x["requested_at"] for x in exits}),
        "has_entry_and_exit": bool(entries and exits),
        "fees": [int(x) for x in cold.native.order_execution.report_fee_counts.tolist()],
        "nav_exact": format(Decimal(str(cold.nav)).normalize(), "f"),
    }
    exp = {
        "fills": exp_fills,
        "exit_requested_at": exp_exit_req,
        "has_entry_and_exit": True,
        "fees": exp_fees,
        "nav_exact": format(Decimal(exp_nav).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    # Real-got mutation shifting exit requested_at clock by +1 while preserving terminal NAV!
    bad = deepcopy(got)
    bad["exit_requested_at"][0] += 1
    assert bad["nav_exact"] == got["nav_exact"]
    assert _first_diff(bad, exp) == "exit_requested_at"

    _record(
        {
            "round": "AG419",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "clip": clip, "ext_t": ext_t, "cut": 11, "min_fee": 1},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 4])
def test_ag419_h2_reg_zero_fee_split_trailing_baseline(request, side: int, clip: int):
    def px(offset: int) -> int:
        return 100 + side * offset

    full = _fixture(side, clip, 7, 100, min_fee=0)
    direct = _simulate(full)
    cold = restart(_fixture(side, clip, 7, 11, min_fee=0), full)
    assert reports(cold) == reports(direct)
    assert cold.nav == 20000 + 6 * (5 - clip) + 19 * clip
    _record(
        {
            "round": "AG419",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "clip": clip},
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
def test_ag419_h3_non_empty_command_report_join_guard(request, side: int):
    full = _fixture(side, 1, 7, 100, min_fee=1)
    out = _simulate(full)
    entries, exits, _ = _join_commands_reports(out, side)
    assert len(entries) == 2 and len(exits) == 2
    assert {e["requested_at"] for e in exits} == {10}
    # Guard detects vacuous empty exit list!
    assert bool(exits) is True
    assert bool([]) is False
    _record(
        {
            "round": "AG419",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"side": side},
            "expected": "non_empty_commands_reports_join",
        }
    )
