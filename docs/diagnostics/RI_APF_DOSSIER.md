# Regime-aware APF dossier

Use the existing QuantBT diagnostics service for one single-axis,
same-capital APF comparison and one separately authorized allocation plan.
The dossier preserves the exact observations, statuses and evidence
identities in JSON. Its Markdown reads those values.

## Run the synthetic example

```bash
python examples/regime_intelligence_apf.py ./ri-apf-example
```

Choose a new output directory. The example creates six sealed inputs for
three comparable synthetic accounts and their separately committed research
prefixes, plus `plan.json`, `request.json` and `runs.json`. It checks Python
in-memory and directory equality before exporting the dossier.
[Runnable example](../../examples/regime_intelligence_apf.py)

The same inputs can be submitted to the existing APF CLI.

```bash
python -m quantbt.diagnostics.apf \
  --root ./ri-apf-example/archive \
  --plan ./ri-apf-example/plan.json \
  --regime-request ./ri-apf-example/request.json \
  --run '{"source_namespace":"synthetic","producer_id":"ri-apf-example","run_id":"incumbent-a","revision":"full"}' \
  --run '{"source_namespace":"synthetic","producer_id":"ri-apf-example","run_id":"incumbent-b","revision":"full"}' \
  --run '{"source_namespace":"synthetic","producer_id":"ri-apf-example","run_id":"candidate","revision":"full"}' \
  --output ./ri-apf-example/cli-dossier
```

## Typed Python entry points

```python
comparison_record = diagnostics.compare_regimes(
    plan=evaluation_plan, comparison=comparison, access=diagnostic_access
)
allocation_record = diagnostics.plan_regime_allocation(
    comparison=comparison_record, training_plan=prefix_plan,
    request=allocation, baseline=comparison.baseline, access=selection_access,
)
dossier = diagnostics.regime_dossier(
    comparison=comparison_record, allocation=allocation_record
)
dossier.export(new_directory)
```

The `APFRegimeComparisonV1` input binds one baseline-scope
`QuickContextV1`, an incumbent opening clock, the exact run order and
each run's source revision grants. The comparison plan declares a common
currency, exact period frequency, role and stage. The mandate fixes
same-capital funding and a fixed grid beginning with zero, with up to
nine total sizes. When the request contains multiple nonzero sizes,
`tails.by_size` preserves the tail estimates and blocked reasons in
the registered order. The existing two-point request retains its
single tail object. Use
`APFRegimeAllocationV1` with the resulting comparison identity, a distinct
IS prefix for each logical run, a decision cutoff, later effective time
and explicit pretrade weights and cash. The prefix requires selection
rights separate from diagnostic report rights. The runnable example
contains all raw CLI fields and their source bindings.

### Common-sample coverage

Set `include_cohort_audit=True` on `compare_regimes` or add
`"include_cohort_audit": true` to the CLI request. The comparison
then retains the exact calendar and joint-return mask identity,
each state's matched and excluded periods, the counts of authorized
valid closing exposure samples and their missing reasons, and the
manifest lineage with each sleeve's funded baseline weight. This
produces a distinct comparison identity for the allocation request.
Closing exposure uses the closing valuation's receipt clock. Matched
returns use the availability clock of their full set of inputs.
The Markdown includes the state counts and whether crisis inference
is available. The full audit is available under `cohort_audit`.

Within-state tails use that state's common observations. Baseline
stress uses the full observed baseline threshold before conditioning
on state. Each portfolio's own ES uses its own return path and the
same eligible calendar. The report preserves unknown-state mass and
separate return and exposure coverage. CRISIS inference and physical
collateral or venue overlap require qualified evidence for their
exact scope. The flag defaults to false for existing requests.
[Qualification and controls](../upgrades/ri/ri-follow-on-p07-apf-missingness.md)

The Python comparison accepts an optional `resource_catalog` and
`resource_ref` with the cohort audit. Register a role- and cutoff-bound
`quantbt.apf.regime_resource_evidence.v1` record with an exact producer,
portfolio binding and ordered account manifest and bundle revisions.
Use a list of registered identities for each account's collateral and
venue. An empty list attests none. Null records missing authority.
The report warns when the candidate and a baseline member share an
observed resource and retains the missing accounts. This membership
evidence has no effect on risk estimates, capital or weights.

The export commits `dossier.json`, `report.md`, a versioned manifest of
member hashes and a `COMMITTED` marker. A failed write cannot certify the
output. The output root must be new and outside input archives.

Native risk for the synthetic cohort reports `UNAVAILABLE`. The
allocation remains `PLAN_ONLY`. Qualified joint execution requires the
exact matched route and linked slot/order feedback. The dossier preserves
the blocker and the supported analytical results together. Whole-track
replay, graphical views and broader presets have separate acceptance.
[Existing joint account reader](APF_JOINT_REPLAY.md) ·
[RI-P report](../upgrades/ri/ri-p-04-apf-dossier.md)

## Headless state dependence

Install the `viz` extra. Use a dossier in memory or reopen an authorized
committed export, including one written by the CLI.

```python
from quantbt.diagnostics.apf import APFRegimeDossier

dossier = APFRegimeDossier.read_export("./ri-apf-example/cli-dossier")
figure = dossier.plot_dependence(state="B", export="./state-b-dependence.png")
```

The chart uses the original common-sample log-return Pearson cells for
the requested state, with a fixed −1 to +1 range centered at zero. Hatched
cells carry the original availability status and N. The self diagonal
has no retained cell. Run keys, cohort, counts, full values and reasons
are available in `figure.quantbt_dependence.data`. The chart accepts two
to eight runs and the caller owns the returned figure. A supplied
`expected_id` pins the reopened dossier to a separately reviewed ID.
