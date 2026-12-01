"""Keep atomic native postings and the canonical valuation path across retention."""

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice, FinancialReplayRequest
from quantbt.metrics.reporting.drawdown import scan_ordered_mark_depth
from tests.accounting_q12104.test_oma_fixed_valuation import BASIS, MINUTE, audited


@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
def test_atomic_spot_exchange_preserves_native_extrema_under_hourly_sampling(retention):
    hour = 60 * MINUTE
    changes = CarryBundle(tuple(
        CarryEvent(i, "fx", (1, 2 * hour), at, at, 71, i, reference=str(price), revision=i)
        for i, (at, price) in enumerate(((2 * MINUTE, 110), (3 * MINUTE, 80),
                                        (4 * MINUTE, 95), (hour, 98)), start=2)
    ))
    trade = FinancialOperation(1, 1, "spot_fill", (0, 1, 0, 1), MINUTE, MINUTE, price="100")
    request = FinancialReplayRequest(
        (0,), (FinancialCurrency("1"), FinancialCurrency("1")), (trade,), hour, 0,
        (FinancialPrice(1., 0, 0, maximum_age_ns=2 * hour),
         FinancialPrice(100., 0, 0, maximum_age_ns=2 * hour)),
        opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)),), carry_bundle=changes,
        retention=retention, observation_plan=FinancialObservationPlan(opening_at=0, maximum_snapshots=12),
    )
    if retention == "audit":
        request = audited(request)
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level=retention)
    result = endpoint.simulate(financial_request=request)

    history = result.observation_history
    assert result.native.status == "COMPLETE" and history.complete
    assert result.native.posting_count == 2
    assert result.native.balance_keys.reshape(-1, 2).tolist() == [[0, 0], [0, 1]]
    assert result.native.balance_counts.reshape(-1, 7)[:, 0].tolist() == [0, 1]
    clocks = history.buffers["clocks"][:, 0]
    nav = history.buffers["nav"]
    assert clocks.tolist() == [0, MINUTE, 2 * MINUTE, 3 * MINUTE, 4 * MINUTE, hour, hour]
    assert nav.tolist() == [100., 100., 110., 80., 95., 98., 98.]
    canonical_depth = scan_ordered_mark_depth(clocks, nav)
    assert canonical_depth == pytest.approx(30 / 110)
    assert scan_ordered_mark_depth(clocks[[0, -1]], nav[[0, -1]]) == pytest.approx(.02)
    assert scan_ordered_mark_depth(clocks, nav) == canonical_depth
    if retention == "audit":
        assert result.fixed_fact_valuation(request, sample_times_ns=(), reporting=BASIS).drawdown_depth == canonical_depth
