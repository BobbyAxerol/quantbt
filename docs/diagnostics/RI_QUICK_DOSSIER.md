# Regime Intelligence Quick Dossier

The shared publication reader can reopen an authorized committed Quick
generation and follow episode evidence back to the original account marks.
[Publication and episode review](RI_DOSSIER_PUBLICATION.md)

`QuantBTDiagnostics.quick_dossier` packages the same authorized
[Quick analysis](RI_QUICK_METRICS.md) for Python, archive consumers and the
existing diagnostics CLI. The Quick scope is one completed continuous capital
segment with an attested absence of external flows, one currency, one hard
regime axis and exact account valuation periods.

```python
from quantbt.diagnostics import DirectoryEvidenceSource, QuantBTDiagnostics

service = QuantBTDiagnostics(DirectoryEvidenceSource(archive_root))
dossier = service.quick_dossier(
    run=run,
    plan=plan,
    access=current_access,
    source_dependencies=account_source_access,
    context=published_context,
    path_kind="CONTINUOUS_ACCOUNT_ATTRIBUTION",
)
data = dossier.data
destination = dossier.export(output_root)
```

The default metric outputs are `STATE_NET_PNL`, `STATE_PERIOD_RETURNS` and
`EPISODES`. Supply an explicit tuple to narrow the request or surface a known
missing population. `QUALIFICATION` and `DOSSIER` can build qualification-only
reports without normalizing an account panel. A denied access grant raises
before producing a dossier. The request binds the account, source revisions,
context, roles and cutoff. The authorization rules are shared with
[Quick preflight](RI_QUICK_PREFLIGHT.md).

Request `SELECTED_INTERVAL_GROWTH` through the same `outputs` field in
Python or the CLI to add a per-capital-segment table to the JSON and
Markdown dossier. The table shows descriptive compounded growth and
canonical log-return coverage for the account segment and each state.
[Quick metrics](RI_QUICK_METRICS.md)

## Runnable example and CLI

The [synthetic example](../../examples/regime_intelligence_quick.py) seals
completed marks, builds the Quick efficiency tape and exports the same
dossier from in-memory and directory-backed requests. Run it with an installed
QuantBT package and choose an unused output directory.

```bash
python examples/regime_intelligence_quick.py ./ri-quick-demo
python -m quantbt.diagnostics.apf \
  --root ./ri-quick-demo/archive \
  --plan ./ri-quick-demo/plan.json \
  --run "$(cat ./ri-quick-demo/run.json)" \
  --quick-request ./ri-quick-demo/quick-request.json \
  --output ./ri-quick-demo/cli-dossier
```

The CLI prints the canonical dossier JSON. Its request JSON uses
`quantbt.ri.quick_request.v1` with explicit access, context, source
dependencies, declared path and optional outputs. Use the generated request
as a template for caller-authorized inputs. Omit `--output` to print without
writing artifacts. The existing APF mode is selected when `--quick-request`
is absent.

## Evidence and export

- The dossier reports requested, fulfilled, partial and blocked outputs.
  Each output carries a disposition, reasons and a JSON pointer and digest
  when data exists. `UNAVAILABLE` can retain an empty observed population
  for review. Summary status is scoped to the requested fields.
- The optional mechanism evidence views link each blocked output to the
  retained account inventory used to reach that disposition.
  [Mechanism evidence](RI_QUICK_PREFLIGHT.md#mechanism-evidence)
- `dossier.json` retains exact numeric rows, units, validity, coverage,
  boundaries, cutoffs and source references. `report.md` presents those
  records for a reader and links to the exact data. Interpretation is
  descriptive and records abstention from predictive or policy hypotheses.
- `ri_manifest.json` binds the dossier, analysis, source, context, plan,
  usage and dependency identities and the length and SHA-256 of each member.
  Treat an export as committed only when `COMMITTED` matches the manifest
  SHA-256 and its members match the manifest. Rendering and export use only
  the detached report.
- Export requires a new directory outside protected archive roots and
  enforces a byte budget. Interrupted directories may remain for inspection.
  To retry, supply a fresh destination. These artifacts carry the permitted
  account evidence and should be shared only within its authorized scope.

The initial installed proof covers JSON and Markdown, a synthetic completed
account and the Python and CLI routes. See the [RI-11 Quick plan](../../upgrade/implement.md#ri-11)
for the qualification evidence and scope of further formats and presets.

## Headless charts

Install the `viz` extra to plot a Quick dossier. Use the original
`dossier` in memory, or reopen a caller-authorized sealed export from
Python. The reader verifies the commit marker and both member hashes.

```python
from quantbt.diagnostics import QuickDossier

dossier = QuickDossier.read_export("./ri-quick-demo/cli-dossier")
figure = dossier.plot(theme="light", export="./ri-quick-states.png")
```

The two panels show observed state net PnL in its original currency
and mean simple return per period as a fraction. Labels show eligible
and total period counts. Missing values, unavailable outputs and
opening availability are explicit. The renderer accepts up to
32 states per panel and returns every page in `figure.quantbt_pages`.
The caller owns the returned figures. Omit `export` for a figure only.
PNG and SVG pages use numbered siblings when paginated. Use PDF for a
single multipage file. Use a new destination outside the source archive
and dossier directories. Reading or plotting an export invokes no
simulation, normalization or optimizer and adds no files to the dossier.

## Canonical flow and reporting FX

For a completed account with explicit external events or a retained
cross-currency valuation tape, opt in to
`economics_profile="CANONICAL_FLOW_FX_V1"` on `preflight_quick`,
`analyze_quick` or `quick_dossier`. The CLI accepts the same optional
key in its Quick request. The evidence must bind every original source
revision and use a common reporting currency and risk numeraire.

The APF canonical return panel owns cash boundary valuation, FX
availability, unit NAV and economic PnL. The opted-in report includes
canonical period values and reasons, quartiles of observed simple
returns, and original unit-path observations in episode drawdown. Named
capital segments keep their separate investment paths. A missing FX or
valuation observation remains visible under its state and contributes
to coverage gaps.

Request `OCCUPANCY` to count periods and durations from the admitted
account opening grid. It can qualify independently of missing FX.
Use the ordinary request without the option for the single-currency
no-external-flow contract and its existing report format.
[Phase proof](../upgrades/ri/ri-goal-p03-flow-fx.md)
