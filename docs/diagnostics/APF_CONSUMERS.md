# APF Consumer Wrappers

[The runnable example functions](../../examples/apf_consumers.py) show two
read-only consumers of the same installed `QuantBTDiagnostics` service. They
do not execute a strategy, simulation, allocation or financial replay.

## Notebook

Build immutable `EvidenceBundle` values from explicit manifests and retained
tables, then pass the exact run-key tuple and `APFPlan`:

```python
from quantbt.diagnostics.apf import APFPlan, EvidenceBundle
from examples.apf_consumers import notebook_returns

bundle = EvidenceBundle.from_frames(manifest, economic_path=economic_path)
plan = APFPlan(
    asof_ns=cutoff_ns,
    reporting_currency="USD",
    risk_numeraire="USD",
    calendar="UTC_24x7",
    frequency_ns=None,
)
result = notebook_returns(bundles=(bundle,), runs=(bundle.manifest.key,), plan=plan)
```

The manifest and rows must supply their real provenance, availability, flow and
valuation contracts. A missing FX, flow boundary, role or valuation is not
repaired by the wrapper. An in-memory bundle does not certify external facts.

## Application Handler

Use the same explicit selection and plan with committed directory evidence:

```python
from examples.apf_consumers import portal_returns

result = portal_returns(roots=(archive_root,), runs=selected_run_keys, plan=plan)
public_response = result.to_json(public=True)
```

`portal_returns` is the numerical handler, not a web server or an authentication
boundary. The application must authorize roots, run identities and disclosure
before calling it. Private canonical output and a redacted public response are
different presentation contracts. Never compare a redacted JSON digest to a
private digest and call the difference a numerical discrepancy.

Both wrappers delegate validation, normalization, canonical returns, support
and metric statuses to `prepare_returns`; neither calculates its own metrics.
They require an explicit cutoff and exact run-key tuple, not an implicit latest
run or source label. Every call creates a separate service/cache owner.

## CLI And Parity

The existing CLI uses the same canonical service:

```bash
python -m quantbt.diagnostics.apf --root ARCHIVE --plan PLAN.json --run RUN_KEY_JSON
```

For the same semantic bundles, run order and plan, compare the full canonical
`result.to_dict()` and `result.identity` before presentation. Verify source
table hashes and preserve unavailable metric/status fields. Work counters and
rendering are not alternative return estimators.

These examples require installed QuantBT. They add no SDK endpoint, dependency,
database, account engine or server. Their source checks are not a substitute
for candidate-wheel execution; the current qualification status belongs in the
[acceptance register](../upgrades/q121-16/CURRENT_ACCEPTANCE_STATUS.md).
