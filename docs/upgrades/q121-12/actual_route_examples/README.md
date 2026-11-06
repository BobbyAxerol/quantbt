# Q121-12 Source Examples

Local candidate integration, not an installed-package or release certificate.
The public synthetic builders are in
[family fixtures](../../../../tests/families_q12112/). They contain no private
alpha, provider data or ticker-specific execution. Monetary values use declared
currency quanta; order demand is native lots/counts, not an inferred weight.

## Existing Facades, One Financial Owner

```python
from quantbt import QuantBTEndpoint
from quantbt.core.financial_family import FamilyExecutionSpec

# spec binds stable assets/accounts/instruments to request-local numeric IDs.
# request is an immutable FinancialReplayRequest with an OrderExecutionBundle.
endpoint = QuantBTEndpoint.arbitrage(
    arb_type=spec.family,
    spec=spec,
    accounting_backend="native_currency_v1",
    backend="rust",
    input_mode="orders",
    report_level="audit",
)
result = endpoint.simulate(financial_request=request)
report = result.summary()
```

The corresponding existing facades accept:

```python
endpoint = QuantBTEndpoint.options(
    financial_family=option_family_spec,
    accounting_backend="native_currency_v1", backend="rust",
    input_mode="orders", report_level="audit",
)
endpoint = QuantBTEndpoint.portfolio(
    financial_family=portfolio_family_spec,
    accounting_backend="native_currency_v1", backend="rust",
    input_mode="strategy", report_level="audit",
)
result = endpoint.simulate(financial_request=request, strategy=policy)
```

The policy implements `on_order_event(context)` and emits typed commands using
received facts only. Arbitrary strategy code remains Python-owned; matching,
reservations, actual positions, funds, debt, claims, carry and product lifecycle
remain with `CarrySessionV1/FinancialAccountV1`. All three facades use the same
order runner. There is no alternate family account engine or financial replay
in reporting.

## Executable Bounded Samples

The [evidence runner](../../../../tools/q121_runtime/family_evidence.py) executes
the source builders for funding, financed spot/perp, basis, calendar roll,
prefix-ratio stat pair, basket, triangle/leftover, prefunded/transfer-dependent
cross-venue, three receipt forms and European option/perp/scenario margin.
Run through the registered qualification owner with a fresh name/output path:

```bash
.venv/bin/python tools/q121_runtime/qualify.py --phase q121-12 \
  --name family-example-unique --candidate -- \
  .venv/bin/python tools/q121_runtime/family_evidence.py \
  --output .maturin/q121-12/attempt-001/family-example-unique
```

Here `.venv/bin/python` means the existing parent project's tooling interpreter;
do not create a new environment. Candidate restoration and resource admission
must precede execution; after cleanup the extracted extension needs restoration
from its retained exact wheel before rerun. The runner is a bounded batch of
synthetic examples plus matched retention measurements, not a user-alpha study.

## Fail-Closed Boundaries

- `arbitrage` uses `spec=FamilyExecutionSpec` itself. It does not silently
  translate or ignore a simultaneous legacy `ArbitrageSpec`.
- Account economics, fees, clocks, partitions and lifecycle belong to the
  native request. Legacy factory economics cannot override that request.
- Legacy linear package paths now reject spot/inverse/option legs and ignored
  borrow/yield settings. Two equal linear PnL proxies were not native-asset/debt
  accounting. Linear-only valid legacy routes are preserved.
- A schema/identity binding is not a historical venue certificate. AMM/chain,
  American/physical/quanto and unqualified observed RFQ/profile scopes reject.
- Cross-venue cash is partitioned. Transfer claims are not spendable until
  actual credit; partially credited assets cannot fund the whole next order.
- Package completion does not mean the account is flat. Surviving inventory,
  hedge, debt and product claims remain in the native result.
- Returns/TWR/DD remain unavailable without the later canonical account-return
  panel. Physical NAV, flows and native due amounts remain available.
- Late-published historical funding requires native historical-entitlement
  capabilityV1. It uses committed actual lots at the economic boundary, not
  current/publication-time or requested lots. Sealed entitlements require an
  explicit funding-correction to adjust payment. Ambiguous terminal-settlement
  histories fail closed; see the [current report](../late_entitlement_report.md).
