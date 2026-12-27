"""Owner a (5 lots) sends a 5-lot IOC reduction into a three-level book; b (3 lots) must never move. Entry and mark 100.

One lot trades per level at 100, 99, 98 (mirrored for a short), so `levels` lots fill and 5 - levels are cancelled in the last
fill receipt (t3, received t6). A second IOC sent at 21 against a fresh snapshot (t20) closes the rest at 98 (102), received t26.
Cash = 20000 + side*sum((price-100)*lots) - fee per priced level. Fee is a flat 3 per level.
"""
from dataclasses import replace

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import (
    LiquidityExecutionBundle, LiquidityExecutionEvent, LiquidityExecutionLevel, LiquidityExecutionProfile)
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.outcome_source import OutcomeInvalid
from tests.q12116.test_modeled_immediate_match_frontier import _command
from tests.q12116.test_oma_ordinary_margin import gross


def page(out, name):
    rows, start = [], 0
    while start is not None:
        got = out.physical.financial_audit_page(name, start)
        rows += got["rows"]
        start = got["next_start"]
    return rows


def snapshot(sequence, at, side, levels):
    return LiquidityExecutionEvent(
        event_id=1000 + sequence, source_id=70, source_sequence=sequence, economic_at=at, available_at=at, received_at=at,
        symbol=0, epoch=1, sequence=sequence, kind="snapshot",
        levels=tuple(LiquidityExecutionLevel(side=side, price_ticks=p, lots=q) for p, q in levels))


def build(side, levels, fee, mode, *, size=None, at=21, policy="received_release_v1"):
    size = 5 - levels if size is None else size
    limit = 100 - 5 * side
    fees = (OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=fee),) if fee else ()
    f = gross((_command(10, 1, 0, -side, 5, limit, tif="ioc", reduce_only=True),
               _command(30, at, 0, -side, size, limit, tif="ioc", reduce_only=True)), (), opening_lots=8 * side, fees=fees).financial
    book = replace(f.order_bundle, opportunities=(), profile=replace(f.order_bundle.profile, report_mode=mode),
                   liquidity_bundle=LiquidityExecutionBundle(
                       events=(snapshot(1, 2, side, [(100 - side * i, 1) for i in range(levels)]),
                               snapshot(2, 20, side, [(100 - 2 * side, 9)])),
                       profile=LiquidityExecutionProfile(revision=1, model_id=1, fidelity="synthetic", maximum_age_ns=100, maximum_levels=10)))
    return SharedNettingV1.from_orders(
        financial_request=FinancialExecutionRequestV1(financial=replace(f, order_bundle=book)),
        command_owners=((10, "a"), (30, "a")), opening_splits=((0, 0, "a", 5 * side), (0, 0, "b", 3 * side)), reduction_policy=policy)


@pytest.mark.parametrize("mode", ("incremental", "cumulative"))
@pytest.mark.parametrize("fee", (0, 3))
@pytest.mark.parametrize("levels", (1, 2, 3))
@pytest.mark.parametrize("side", (1, -1))
def test_partial_sweep_returns_exactly_the_unfilled_lots(side, levels, fee, mode):
    plan = build(side, levels, fee, mode)
    out = plan.simulate()
    fills = [(r.order_id, r.signed_lots, r.report.fill_price_ticks, r.report.received_at) for r in out.receipts if r.signed_lots]
    assert fills == [(10, -side, 100 - side * i, 6) for i in range(levels)] + [(30, -side * (5 - levels), 100 - 2 * side, 26)]
    ends = [r for r in out.receipts if r.order_id == 10 and r.report.terminal]
    assert [(r.report.filled, r.reason) for r in ends] == [(levels, "IMMEDIATE_REMAINDER_CANCELED")]
    lost = sum(range(levels)) + 2 * (5 - levels)
    assert [r["count"] for r in page(out, "account.fees") if r["count"]] == ([fee] * (levels + 1) if fee else [])
    balance, = [r for r in page(out, "account.terminal_balances") if r["currency"] == 1]
    assert (balance["available"], balance["reserved"]) == (20_000 - lost - fee * (levels + 1), 0)
    for t in range(0, 40):
        a = 5 - (levels if t >= 6 else 0) - (5 - levels if t >= 26 else 0)
        assert out.received_lots(t) == {(0, 0, "net", "a"): a * side, (0, 0, "net", "b"): 3 * side}, t
    assert plan.reconcile(out.physical, expected_plan_identity=plan.identity).receipts == out.receipts


@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("levels", (1, 2, 3))
@pytest.mark.parametrize("change", ({"size": "one too many"}, {"at": 6}, {"policy": "received_fills_v1"}))
def test_early_excess_or_old_policy_is_refused(side, levels, change):
    if "size" in change:
        change = {"size": 6 - levels}
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        build(side, levels, 3, "incremental", **change).simulate()
