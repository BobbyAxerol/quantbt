# Committed Order-Risk Prices V1

This additive local-candidate contract extends ordinary financial orders. It
does not replace native accounting, create a second account, add a margin model
or refresh a price merely because time advanced. Follow the
[owner-approved registration](risk_observation_registration.md).

## Calling Convention

```python
from dataclasses import replace
from quantbt.core.order_risk_observations import OrderRiskObservationPlan

orders = replace(
    orders,
    # initial_risk still supplies explicit rules and per-price maximum ages.
    risk_observation_plan=OrderRiskObservationPlan(),
)
request = replace(request, order_bundle=orders)
```

Both `FinancialReplayRequest` and `FinancialExecutionRequestV1` keep their
existing public routes. New capability `order_risk_observations_v1` and native
`ORDER_RISK_OBSERVATION_SCHEMA_VERSION == 1` are mandatory for this option.
Package versions/API/ABI alone do not grant it. An old wheel fails explicitly;
there is no silent fixed-risk downgrade or Python risk replay.

`risk_observation_plan=None` is the legacy default and keeps the original
fixed initial-risk snapshot. The public P-CARRY sample opts in explicitly with
recipe/provider/strategy identity `q121-public-carry-committed-risk-v3`.
Old v1/v2 histories are not a compatible model-training archive for that recipe.
The additive dataclass field can change exact request hashes even at default
`None`; no serialized-request hash compatibility across that schema change is
promised. The legacy nominal economic family and financial behavior remain.

## Native Authority

The existing CarrySession commits source FX/marks through its existing causal
clock. Admission/fill preflight projects only those committed prices into the
initial risk request; it does not scan the input tape or call Python.

- Price value, economic time, availability and revision remain source facts.
- Effective maximum age is `min(initial risk policy, committed source limit)`.
- Missing source or missing initial policy remains missing. There is no last-
  good-price fallback or automatic stablecoin conversion.
- Initial collateral schedules, locked eligibility, margin parameters and
  profile clocks are not copied from display/NAV configuration or refreshed.
- Risk currency must equal the committed frame's declared reporting currency.
  Another numeraire requires a separate contract, not reinterpretation of FX.
- A price committed after an earlier decision cannot influence that decision.
  Late stale observations do not regain freshness through later availability.
- Order admission and actual fill both retain risk revalidation. Earlier
  acceptance is not permission to fill against stale inputs later.

The option is native-owned, checkpointed with the order state, and enabled once
at opening. Invalid observation transactions cannot publish a partial price
update. Native checkpoints and new-run initialization keep separate account/
order state. Existing public financial-session reset/checkpoint restrictions
are unchanged; this is not portable full-WFO recovery.

## Supported Boundary

Schema 1 supports ordinary modeled opportunities/static commands/callbacks with
the bounded initial gross-risk contract. Scenarios, dated risk-rule changes,
obligations/horizons, commitments, planner/factor bands, recorded reports,
package/algorithm/depth bundles and product-managed marks are not certified by
this integration and are rejected where this option is requested. Do not use
raw NAV marks to bypass an expiry/definition mask or a package's joint-risk
authority. Those domains retain their existing explicit contracts without this
new option.

Output metadata declares `risk_observation_source` and
`risk_execution_status="COMMITTED_CARRY_PRICES_COMPLETION_ENVELOPE_V1"`.
This remains a completion-envelope preflight, not continuous venue liquidation.
Sample outputs do not certify venue margin tiers, publication timing, fills or
economic superiority. Long-study data/support/output/time gates remain separate.
