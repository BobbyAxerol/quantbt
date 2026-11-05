# Q121-02 Migration Examples

Existing frame/spec calls remain valid. No source data or historical artifact is
rewritten. Candidate versions1.2.1/0.4.4 are owner-approved targets, not installed
artifacts produced by this phase. Native API0.4 and core ABI0.5 remain legacy axes.

## Exact Planning

```python
from quantbt.contracts import (
    DecimalQuantumV1, common_lot_step, BudgetMode, FeeCurrencyRole,
    quote_budget_to_base,
)

package_step = common_lot_step(["0.06", "0.10"])  # Decimal('0.30')
feasible = DecimalQuantumV1(package_step).quantize("0.50", "floor")
base = quote_budget_to_base("100", "10", DecimalQuantumV1("0.01"),
    mode=BudgetMode.FEE_INCLUSIVE, fee_role=FeeCurrencyRole.QUOTE, fee_rate="0.01")
# Planning:9.90gross base. Actual fee rounding/fill costs need the execution ledger.
```

## Mini Consumer

```python
import json
from pathlib import Path
from quantbt import DataCapabilityRequestV1, read_mini_bundle, QuantBTEndpoint

root = Path("tests/fixtures/q12102_data/adp_core")
request = DataCapabilityRequestV1.from_dict(json.loads((root / "request.json").read_text()))
bundle = read_mini_bundle(root, request)
market = QuantBTEndpoint.prepare_market(bundle)
print(market.symbols, market.capability_witness.to_dict())
market.close()
```

The public synthetic pack has13rows and two market instruments, including explicit
zero borrow capacity. It demonstrates parsing, units, checksums, required layers,
clocks and opening-state guards. It does not demonstrate debt postings or a
13-row trading result. This full request deliberately includes layers the legacy
execution adapter cannot consume: actual execution must fail closed, not drop them.
For a bar-only legacy request, request only the qualified OHLCV layers and join
their stable IDs to an explicit canonical catalog.

## Canonical Profiles On Existing Preparation

Construct immutable asset/instrument identities, aliases, five profile revisions
and `InstrumentDefinitionV1`, then `InstrumentCatalogV1`. A minimal legacy fee
payload is `{"policy":"one_way_quote_rate_v1","rate":"0.0004"}`; the remaining
supported policies are listed in [profile catalog](profile_fixture_catalog.json).
Values are exact decimal strings. Tick/lot values must be positive exact quanta.

```python
# catalog and specs are caller-owned typed declarations, not inferred from symbols.
instruments = QuantBTEndpoint.prepare_instruments(
    specs=specs, catalog=catalog, effective_at=run_start, known_at=run_start,
    fee_rate=0.0004, leverage=1.0,
)
plan = QuantBTEndpoint.prepare_execution_plan(
    market=market, instruments=instruments, catalog=catalog,
)
```

Existing specs must match canonical tick, lot, multiplier, fees and leverage;
metadata must bind the explicit venue and settlement asset. Use
`AccountConfig(base_currency=settlement_asset_id, ...)` for canonical event
execution, not a guessed FX conversion. `effective_at`/`known_at` without a
catalog are rejected. If the run crosses a definition change, use a certified
definition scheduler/state-carry contract when available; do not split/reset a
continuing account merely to bypass this guard. Separate diagnostic accounts
are independent experiments, not a stitched continuous-account result.

## Handshake And Errors

```python
from quantbt.contracts import BoundaryHandshakeV1, require_native_boundary
import _quantbt_native

request = BoundaryHandshakeV1(required_capabilities=("q121.numeric.v1",))
require_native_boundary(request, _quantbt_native)
# With native0.4.3: SCHEMA_HANDSHAKE_REQUIRED, before financial execution.
```

Every new native descriptor must explicitly declare request/result/instrument/data/
numeric/API/ABI/capability fields. An equal package version or partial descriptor
cannot stand in for that handshake. Known `prepared-execution-v2` readers remain;
attaching Q121 capabilities to a legacy request rejects `SEMANTIC_DOWNGRADE`.

Errors expose `code`, `field`, `details` and `action`. Examples include
`PROFILE_HISTORY_GAP`, `KNOWLEDGE_LOOKAHEAD`, `LEGACY_FIELD_MISMATCH`,
`MISSING_BORROW_CAPACITY`, `STALE_DATA`, `SEQUENCE_GAP`, `UNIT_MISMATCH`,
`DATA_RUNTIME_CAPABILITY_REQUIRED` and `ACCOUNT_NUMERAIRE_MISMATCH`.
No error should be handled by substituting zero, the newest file or another symbol.
