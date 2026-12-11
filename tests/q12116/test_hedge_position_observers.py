"""Side-aware received positions, audit frontiers and stored portfolio risk."""
from dataclasses import asdict
from hashlib import sha256

import pytest

from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import content_digest
from quantbt.core.financial_portfolio_risk import (
    FinancialPortfolioHedgeRiskPointV1,
    FinancialPortfolioRiskPointV1,
    FinancialPortfolioRiskPositionSideV1,
)
from tests.test_order_report_frontier_contract import orders, report

from .test_hedge_financial_ledger import replay, request
from .test_hedge_order_lifecycle import hedge_case


def _observed_positions(view):
    context = FinancialOrderContext(view, _maximum=0)
    side_counts = tuple(context.known_position_count_by_side(0, 0, side)
                        for side in ("long", "short", "net"))
    assert view.known_position_count(0, 0) == context.known_position_count(0, 0)
    assert view.known_position_count(0, 0) == sum(side_counts)
    assert view.known_position_count(0, 1 << 30) == 0
    assert view.known_position_keys.reshape(-1, 2).tolist() in ([], [[0, 0]])
    keys = view.known_position_side_keys.reshape(-1, 3).tolist()
    assert all(key[:2] == [0, 0] and key[2] in (1, 2) for key in keys)
    by_code = {key[2]: lots for key, lots in zip(keys, view.known_position_side_lots, strict=True)}
    assert (by_code.get(1, 0), by_code.get(2, 0)) == side_counts[:2]
    assert view.known_position_side_valid.all()
    assert not view.known_position_side_keys.flags.writeable
    return view.received_at, side_counts, context.known_position_count(0, 0)


def _receive(owner):
    observations = []
    for _ in range(16):
        view = owner.advance_orders()
        if view is None:
            return observations
        observations.append(_observed_positions(view))
        owner.submit_orders(())
    pytest.fail("native financial receipt frontier did not drain")


def test_hedge_received_positions_show_each_side_only_after_its_receipt():
    prefix = hedge_case(horizon=10, feedback=3)
    full = hedge_case(feedback=3)
    caller_schema = "test.hedge.position-observers.v1"
    with NativeFinancialStreamSessionV2(prefix) as owner:
        before = _receive(owner)
        assert before[-1][1:] == ((10, 0, 0), 10)
        # The short fill has already posted, even though its receipt is pending.
        assert owner.result().native.position_lots.tolist() == [10, -6]
        packet = owner.checkpoint(caller_schema=caller_schema, caller_state=b"receipt not due")
        owner.append(full, expected_generation=0)
        warm = _receive(owner)
    detached, caller = NativeFinancialStreamSessionV2.restore(
        prefix, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=caller_schema,
    )
    with detached:
        assert caller == b"receipt not due"
        detached.append(full, expected_generation=0)
        cold = _receive(detached)
    with NativeFinancialStreamSessionV2(full) as owner:
        fresh = _receive(owner)
    assert warm == cold and before + warm == fresh
    assert warm[-1] == (13, (10, -6, 0), 4)


def test_hedge_risk_returns_typed_sides_and_compatible_net_lots():
    result = replay(request())
    snapshot = result.portfolio_risk_snapshot(account=0, required_profile="gross")
    for point in (snapshot.actual, snapshot.declared_all_completed.values):
        assert type(point) is FinancialPortfolioHedgeRiskPointV1
        assert point.position_side_lots == (
            FinancialPortfolioRiskPositionSideV1(0, "long", 10),
            FinancialPortfolioRiskPositionSideV1(0, "short", -6),
        )
        assert point.position_lots == ((0, 4),)
        assert (point.initial_margin, point.maintenance_margin) == pytest.approx((84, 16.8))
    assert snapshot.source_sha256 == content_digest(result.native.risk_summary())


def test_one_way_typed_risk_keeps_the_original_serialized_shape_and_fingerprint():
    result = replay(request(hedge=False))
    snapshot = result.portfolio_risk_snapshot(account=0, required_profile="gross")
    assert type(snapshot.actual) is FinancialPortfolioRiskPointV1
    assert snapshot.actual.position_lots == ((0, 4),)
    manifest = asdict(snapshot)
    actual = manifest["actual"]
    assert set(actual) == {
        "status", "available", "profile_id", "profile_revision", "method", "margin_pool_id",
        "economic_nav", "eligible_collateral", "initial_margin", "maintenance_margin",
        "initial_shortfall", "maintenance_shortfall", "position_lots", "currency_exposures",
        "scenario_losses", "issues",
    }
    assert snapshot.fingerprint == content_digest(manifest)
    assert snapshot.source_sha256 == content_digest(result.native.risk_summary())


def test_report_frontier_decodes_side_rows_and_preserves_the_one_way_summary():
    source = orders()
    frontier = source.report_frontiers[0]
    frontier.positions_by_side = [(0, 0, "net", 4)]
    assert report(source) == report()
    frontier.positions = [(0, 0, 4)]
    frontier.known_positions = [(0, 0, 10)]
    frontier.positions_by_side = [(0, 0, "long", 10), (0, 0, "short", -6)]
    frontier.known_positions_by_side = [(0, 0, "long", 10)]
    decoded, = report(source)["frontiers"]
    assert decoded["positions"] == [{"account": 0, "instrument": 0, "lots": 4}]
    assert decoded["positions_by_side"] == [
        {"account": 0, "instrument": 0, "position_side": "long", "lots": 10},
        {"account": 0, "instrument": 0, "position_side": "short", "lots": -6},
    ]
    assert decoded["known_positions_by_side"] == [
        {"account": 0, "instrument": 0, "position_side": "long", "lots": 10},
    ]
