"""Prospective request arithmetic; no native account is constructed."""
from datetime import datetime, timezone

from tests.q12116.test_financial_actor_public import control


def test_independent_daily_accrual_oracle_matches_complete_registered_request():
    row = control()
    request = row['request']
    day = 86_400_000_000_000
    hour = day // 24
    start = int(datetime(2021, 1, 1, tzinfo=timezone.utc).timestamp()) * 1_000_000_000
    assert request.opening_balances == ((0, 0, (20000, 0, 0, 0, 0, 0, 0)),)
    assert request.observation_plan.grid_times == (start + day, start + 2 * day)
    assert tuple((op.kind, op.payload, op.economic_at, op.available_at) for op in request.operations) == (
        ('accrue_receivable', (0, 0, 2), start + day - hour, start + day - hour),
        ('accrue_receivable', (0, 0, 3), start + 2 * day - hour, start + 2 * day - hour),
    )
    assert row['expected_daily_nav'] == (20000 + 2, 20000 + 2 + 3)
    assert row['expected_nav'] == 20000 + 2 + 3
    assert request.order_bundle.decision_times == (start + hour,)
    opportunity, = request.order_bundle.opportunities
    assert (opportunity.price_ticks, opportunity.lots, opportunity.economic_at,
        opportunity.available_at, opportunity.received_at) == (10, 1, start + 2 * day,
        start + 2 * day, start + 2 * day)
    assert request.retention == 'audit' and not row['actor'].sent and not row['actor'].received
