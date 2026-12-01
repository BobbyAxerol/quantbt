# Regime Intelligence Research dossier

The shared publication reader can reopen an authorized committed Research
generation and follow a failed or abstained Forward origin to its source.
[Publication and Forward review](RI_DOSSIER_PUBLICATION.md)

`QuantBTDiagnostics.research_dossier` assembles three immutable diagnostic
records. It preserves each independently declared cohort, cutoff, permission
identity and evidence reference. The JSON includes original numeric values,
nullable fields, support and blockers. Markdown presents values from those same
records.

| Section | Public evidence owner |
| --- | --- |
| Opportunity, exposure and recognized costs | `QuantBTDiagnostics.analyze_regime_mechanism` on one completed account |
| Retained parameter cells and ranks | `AlphaDiagnostics.qualify_regime_panel` with a sealed partition and retained paths |
| Matched Forward development labels | `ResearchDecisionReport.compare_forward_origins` on a registered Mode 4 roster |

Use the [synthetic example](../../examples/regime_intelligence_research.py) to
generate the original evidence, a Python export and a detachable request.
Run it from the repository root with QuantBT installed.

```bash
python -m examples.regime_intelligence_research ./ri-research-example
python -m quantbt.diagnostics.apf \
  --research-dossier-request ./ri-research-example/request \
  --research-dossier-request-id "$(cat ./ri-research-example/request/COMMITTED)" \
  --output ./ri-research-cli
```

For a request transferred from another source, obtain the reviewed request
SHA-256 from its producer. The request manifest binds the exact three canonical
JSON member files. The CLI validates the committed marker, reviewed request
identity and each member before assembling the dossier. The export contains
`dossier.json`, `report.md` and `ri_manifest.json` with member byte counts
and hashes. The writer creates `COMMITTED` last in a new directory outside
the source roots.

The example uses synthetic retained evidence and covers one read-only
Research slice. It can display evidence from the three different cohorts
together while their metrics and clocks remain scoped to their own populations.
Forward displays raw Sharpe-label differences; native execution, actual
activation and independent confirmation require their own receipts.

## Headless realized exposure

Install the `viz` extra. The chart reads original active nanoseconds from
the mechanism section and displays observed and unobserved interval
support. A state without observed intervals has no bar value. The full
mechanism and table identities remain in the chart metadata.

```python
from quantbt.diagnostics.apf.research_dossier import ResearchDossier

dossier = ResearchDossier.read_export("./ri-research-cli")
figure = dossier.plot_exposure(export="./realized-exposure.png")
```

The caller owns the returned figure and its pages in
`figure.quantbt_pages`. Use `figure.quantbt_export_paths` to find all
output files after pagination. The chart accepts up to 32 states and
preserves the dossier bytes, original units and unobserved gaps.
