"""Compare valuation grids on one executed QuantBT account."""

import json

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest
from quantbt.metrics.reporting.flow_units import FlowAwareReportingContractV1


def main():
    minute = 60_000_000_000
    samples = (minute, 2 * minute, 3 * minute)
    events = tuple(
        CarryEvent(i, "mark", (0, 10 * minute), i * minute, i * minute, 1, i, reference=str(price))
        for i, price in enumerate((120, 108, 90, 110), start=1)
    )
    original = FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency("1"),), operations=(), as_of=4 * minute,
        reporting_currency=0, fx=(FinancialPrice(1., 0, 0, maximum_age_ns=10 * minute),),
        instruments=(FinancialInstrument(0, "1"),),
        marks=(FinancialPrice(100., 0, 0, maximum_age_ns=10 * minute),),
        opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 1, 100., 0),), carry_bundle=CarryBundle(events),
        retention="audit",
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=samples, capture_events=False),
    )
    audit = FinancialAuditPlanV1(opening_at=0, maximum_operations=32, maximum_cash_postings=64,
                                maximum_position_postings=64, maximum_state_cells=128,
                                maximum_auxiliary_rows=256)
    request = FinancialAuditedReplayRequestV2.from_financial(original, audit_plan=audit)
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    executed = endpoint.simulate(financial_request=request)
    basis = FlowAwareReportingContractV1("currency:0", "currency:0")
    coarse = executed.fixed_fact_valuation(request, sample_times_ns=(), reporting=basis)
    fine = executed.fixed_fact_valuation(request, sample_times_ns=samples, reporting=basis)
    print(json.dumps({
        "resolution": fine.resolution,
        "same_execution": fine.execution_identity == coarse.execution_identity,
        "fine_nav": fine.economic_nav,
        "coarse_drawdown": coarse.drawdown_depth,
        "fine_drawdown": fine.drawdown_depth,
        "status": fine.status,
    }, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
