# APF Coverage, Shared Loss And Open-MTM Reporting

These candidate core 1.2.1 views consume retained evidence. They do not run a
strategy, fit an allocator, change a score/capital allocation or certify venue
execution. `result` below is an existing `APFResult` from `QuantBTDiagnostics.apf`.

## Sample Coverage

```python
coverage = result.sample_coverage()  # Immutable Record, schema v1.
coverage_data = coverage.data       # Detached JSON-compatible dictionary.
figure = result.plot(view="coverage", theme="light", export="coverage.png")
```

The heatmaps show **counts**, not correlations or covariance estimates:

- `pairwise.valid_counts` uses retained coincident valid simple-return periods.
- `pairwise.eligible_counts` additionally respects the requested role/stage.
- `joint.support` is the whole dossier's eligible intersection. It is not
  automatically the evaluation window or the training sample.
- `evaluation_support` projects the retained research evaluation support.
- `training.fit` retains its own run order, training vintages, exact intervals,
  cutoff, covariance estimator and status. No pairwise matrix is substituted
  for a joint training covariance.

Exact interval membership masks, run keys, roles and clocks remain in the JSON
projection. Self/unretained cells are `null`, not zero support; a retained
zero-overlap pair remains zero. Missing/insufficient fit data stays unavailable.
This projection does not authenticate an externally authored result or fit.

`size` and canonical `preset` do not apply to `view="coverage"`. Existing
contribution/positioning/canonical calls keep their routing. PNG/SVG/PDF export
is explicit and refuses overwriting or writing inside a protected evidence root.

## Shared-Loss Warning

```python
warnings = result.research_warnings().data
text = result.markdown()
```

The warning projects the existing paired diagnostics whenever shared losses
were observed. It reports counts, Pearson, joint-loss frequency, conditional
severity and finite-quantile co-exceedance with their original status/support.
It has **no newly fitted threshold** and does not alter a canonical verdict.
Near-zero correlation cannot hide observed shared losses; zero observed shared
losses is not proof of independence. Periods are not independent stress episodes,
and a finite-quantile diagnostic is not an asymptotic tail-dependence forecast.

## Open MTM And Elapsed Drawdown

Each normalized `series[i].panel` exposes:

- `worst_periods`: up to ten references into the original complete `rows`, ranked
  by net simple return with source-chronology ties. Counts, omitted rows and cutoff
  ties are explicit. These are actual observed intervals, not invented daily bars.
- `drawdown_reporting`: flow-adjusted unit-NAV drawdown including open MTM,
  reduced by the shared MET account/episode authority. Duration is elapsed
  peak-to-recovery or last observed mark, not a count of underwater daily closes.
- Corresponding `metrics` retain units and validity status. Closed-trade/action
  statistics remain unavailable without their separate authoritative ledger.

Missing valuation/gaps qualify only their observed prefix; independent
recapitalization segments are never stitched. Equal-NAV same-time marks may
coalesce with disclosure; distinct NAVs at one timestamp preserve all-mark
maximum depth but make elapsed-duration detail unavailable. No clock is shifted
or high/low path inferred. Exact episode clock fields use integer nanoseconds;
numeric metric records keep their canonical MET representation and support.

The underlying `reduce_unit_path(..., include_drawdown_details=False)` keeps its
existing default dictionary. The explicit detail option reuses the same reducer,
not a second account or a different financial calculator.
