"""AG-R003-T3: Bracket + trailing + partial + OCO + amend + cancel competing on one tick.

Single account, same symbol, limited exit depth = 5 lots at `100 - 5*side`:
  - Policy 1 (`AlgorithmBracket`, buying/selling 6 @ 100): 4 lots fill early
    (`TP=2@+10`, `Stop@-5`), 2 lots stay working (`100`).
  - Policy 2 (`AlgorithmTrailing`, 4 @ 100): all 4 fill early, extreme `100+15*side`,
    trail distance `5` -> stop at `100+10*side`.
  - Ordinary external order `500` (resting limit `3 @ 100+12*side`, `reduce_only=True`).
  - At `t=20`: `last=100-5*side` triggers BOTH protective stops simultaneously while
    external `amend` (`501`) reprices order `500` from `100+12*side -> 100-5*side` (qty `3->2`)
    and external `cancel` (`502`) cancels ordinary resting order `503` (or TP sibling)!

Verifies exact depth conservation (<= 5 exit fills on `t=20`), zero over-close/sign flip,
cash conservation `20_000 + sum(realized) - sum(fees)`, and cold checkpoint/restore parity
across `cut in (19, 20, 21, 25)`.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import LiquidityExecutionBundle, LiquidityExecutionProfile
from quantbt.core.order_algorithms import (
    AlgorithmBracket,
    AlgorithmTrailing,
    ExecutionAlgorithmBundle,
    ProfitTarget,
    TrailingDistance,
)
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import observation, reports, task, template
from tests.liquidity_q12109.test_public_depth import book_event, place
from tests.q12116.protected_tape import restart, run, view
from tests.q12116.test_oma_ordinary_margin import gross


def _competition_req(side: int, locus: str, oco: str, *, cut: int = 40):
    exit_px = 100 - 5 * side
    books = (
        book_event(1, 1, levels=((-side, 100, 8), (side, exit_px, 5))),
        book_event(2, 25, epoch=1, previous=1, levels=((side, exit_px, 20),)),
    )
    p1 = template(order_id=100, task_id=100, command_id=100, side=side, style="limit", price_ticks=100, demand_count=6)
    pol1 = AlgorithmBracket(
        activation="incremental", oco=oco, source="last",
        stop_ticks=exit_px,
        take_profits=(ProfitTarget(trigger_ticks=100 + 10 * side, limit_ticks=100 + 10 * side, lots=2),),
    )
    t1 = task(pol1, place=p1, policy_id=1, locus=locus, starts_at=2, submit_at=2, deadline_at=90, command_id_base=1000)

    p2 = template(order_id=200, task_id=200, command_id=200, side=side, style="limit", price_ticks=100, demand_count=4)
    pol2 = AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5))
    t2 = task(pol2, place=p2, policy_id=2, locus=locus, starts_at=4, submit_at=4, deadline_at=90, command_id_base=2000)

    obs = (
        observation(1, 8, 100),
        observation(2, 12, 100 + 15 * side),
        observation(3, 20, exit_px),
    )
    ext_500 = place(500, 10, lots=3, side=-side, price=100 + 12 * side)
    ext_500 = replace(ext_500, command=replace(ext_500.command, reduce_only=True))
    ext_503 = place(503, 11, lots=1, side=side, price=100 - 15 * side)
    amd_501 = replace(
        place(501, 20, lots=2, side=-side, price=exit_px),
        command=OrderExecutionCommand(
            command_id=501, action="amend", order_id=500, revision_id=2,
            demand_unit="lots", demand_count=2, price_ticks=exit_px,
        ),
    )
    cxl_502 = replace(
        place(502, 20, lots=1, side=side, price=100 - 15 * side),
        command=OrderExecutionCommand(command_id=502, action="cancel", order_id=503),
    )
    cmds = tuple(
        sorted(
            (c for c in (ext_500, ext_503, amd_501, cxl_502) if c.available_at <= cut),
            key=lambda c: (c.available_at, c.event_id),
        )
    )
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="1", minimum_count=0)
    raw = gross((), horizon=cut, fees=(fee,)).financial
    book = raw.order_bundle
    book = replace(
        book,
        profile=replace(book.profile, maximum_orders=64, maximum_reports_per_order=64),
        liquidity_bundle=LiquidityExecutionBundle(
            profile=LiquidityExecutionProfile(revision=1, model_id=1, fidelity="synthetic", maximum_age_ns=1000, maximum_levels=10),
            events=tuple(b for b in books if b.available_at <= cut),
        ),
        opportunities=(),
        scheduled_commands=cmds,
        instruments=(replace(book.instruments[0], upper_price_ticks=200),),
        algorithm_bundle=ExecutionAlgorithmBundle(
            tasks=(t1, t2),
            observations=tuple(o for o in obs if o.available_at <= cut),
        ),
    )
    return FinancialExecutionRequestV1(financial=replace(raw, order_bundle=book))


@pytest.mark.parametrize("locus", ("native", "client"))
@pytest.mark.parametrize("oco", ("fill", "trigger"))
@pytest.mark.parametrize("side", (1, -1))
def test_same_tick_depth_and_cash_conservation(locus, oco, side):
    res = run(_competition_req(side, locus, oco))
    fill_rows = [r for r in reports(res) if r["fill_delta_lots"]]
    assert fill_rows, "expected fills"
    # Running position must NEVER flip sign or exceed total opened lots (8).
    pos = 0
    realized_total = 0
    fee_total = 0
    avg_px = 100
    for r in fill_rows:
        qty = r["fill_delta_lots"]
        sgn = r["side"]
        px = r["fill_price_ticks"]
        fee_total += qty  # rate=1/lot
        if sgn == side:
            pos += qty
        else:
            assert qty <= pos, f"over-close at {r}"
            realized_total += qty * (px - avg_px) * side
            pos -= qty
    assert pos >= 0
    # Depth cap at t=20: at most 5 exit lots may execute before the t=25 replenishment!
    early_exits = sum(r["fill_delta_lots"] for r in fill_rows if r["side"] != side and r["economic_at"] < 25)
    assert early_exits <= 5
    seen = view(res)
    assert seen["position"] == [pos * side]
    assert seen["cash"] == 20_000 + realized_total - fee_total


@pytest.mark.parametrize("cut", (19, 20, 21, 25))
@pytest.mark.parametrize("locus", ("native", "client"))
def test_same_tick_competition_restore_parity(cut, locus):
    full = _competition_req(1, locus, "fill", cut=40)
    pref = _competition_req(1, locus, "fill", cut=cut)
    restored, _ = restart(pref, full)
    whole = run(full)
    assert view(restored) == view(whole)
    assert [r["reason"] for r in reports(restored) if r["reason"]] == [
        r["reason"] for r in reports(whole) if r["reason"]
    ]
