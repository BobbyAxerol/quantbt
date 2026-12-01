# Retained fixed-fact valuation on the existing QuantBT SDK

The example runs `QuantBTEndpoint.fill_replay(...).simulate(financial_request=...)`
with an audited request carrying an explicit `FinancialObservationPlan`. The
request uses UTC nanoseconds and the original signed reporting-currency basis.
Both grids read the resulting account through `fixed_fact_valuation`.
[Runnable example](../../../examples/oma_fixed_fact_valuation.py)

```bash
python examples/oma_fixed_fact_valuation.py
```

The opening/closing grid observes NAV 100 and 110. The requested minute grid
observes 100, 120, 108, 90 and 110, for 25% sampled drawdown. The execution
identity is shared, while the reporting grid and valuation fingerprint bind
each projection separately. This scope is `VALUATION_ONLY`.

Existing calls continue using their configured market data and result scope.
Fine valuation requires retained observations from the paired executed request.
Unavailable or stale observations keep a reason, and requests for missing grid
points receive the existing typed error. Full within-minute order execution,
risk action and controlled WFO selection have distinct producer and data-role
gates. [Guide SDK scopes](../../../upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#146-v12--public-sdk-contract-optional-resolution-stable-endpoint)
