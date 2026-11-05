# Q121-01 Baseline And Acceptance Handoff

This directory records baseline inventory and issue reproduction, not the
implementation of the 1.2.1 financial upgrade. No production Python/Rust,
financial defaults, WFO methodology, native wheel or package version changes.

Read the [phase report](phase-report.md), then these evidence groups:

| Question | Evidence |
|---|---|
| Which code and installed pair? | [Baseline](evidence/baseline_manifest.json), [actual source bindings](evidence/source_binding_map.json) |
| Which reported issues are present? | [Seven bounded observations](evidence/issue_repro_matrix.json) |
| What must the upgrade deliver? | [Frozen candidate scope](evidence/release_capability_matrix.json), [semantic decisions](evidence/semantic_change_register.json) |
| How will implementation be certified? | [310 requirements](evidence/acceptance_coverage_matrix.json), [96 work packages](evidence/work_package_tracker.json), [three evidence axes](evidence/certification_scope_matrix.json) |
| What data/policy is needed? | [Acceptance packs](evidence/acceptance_data_manifest.json), [generic control/pilot registry](evidence/real_strategy_pilot_registry.json) |
| How are tests and resources bounded? | [Execution plan](evidence/test_execution_plan.json), [benchmark plan](evidence/benchmark_plan.json) |
| What changes are needed for charts? | [Visualization requirements](evidence/visualization_requirements.json), [existing baseline plots](evidence/visualization_baseline.json) |

Apply the [renderer-binding amendment](evidence/benchmark_binding_amendment.json)
to the original unmeasured `plot_report` workload: its actual renderer is
quick_plot/reporting plot, not AlphaDiagnostics. The original plan hash is
retained; this corrects planning provenance, not a performance measurement.

## Reproduction

Set `QBT_PYTHON` to the existing non-editable core1.2.0/native0.4.3 environment.
The repo-local `.venv` was stale at this checkpoint; the capture rejects an
editable installed baseline. No installer or downloader is called. Use new
output directories, preserving prior attempts:

```bash
"$QBT_PYTHON" -B -m tools.q121_baseline.capture --output .maturin/q121-01/attempt-new/capture
"$QBT_PYTHON" -B -m tools.q121_baseline.manifests --capture .maturin/q121-01/attempt-new/capture/capture.json --output .maturin/q121-01/attempt-new/manifests
"$QBT_PYTHON" -B -m tools.q121_baseline.verify --capture .maturin/q121-01/attempt-new/capture/capture.json --manifest-dir .maturin/q121-01/attempt-new/manifests
```

Capture uses fresh isolated processes outside the checkout. Only B1 explicitly
inserts `src`; B0 uses installed canonical imports. Exact retained 1.2.0/0.4.3
wheel files are required at the recorded local release archive. A fresh PyPI
download, clean installation and rebuilt sdist are **not** performed here.
They remain separately approved final-package gates. All numeric pools are
set to one thread; retain at least5GiB disk reserve and the registered budgets.

The public manifests contain portable paths, hashes and small synthetic results.
Raw commands, original failed tests/reviews and process/cleanup details remain
in the ignored local attempt lane. Neither private alpha nor market data was
run or published. Future source/producer/artifact changes invalidate admission;
do not update hashes to disguise reuse of incompatible outcomes.

## Interpretation

`PRESENT` identifies a baseline defect or required capability gap, not a fix.
`ALREADY_FIXED` has the narrowly stated control support. A schema guard does
not certify execution. Full economic, observed-data and calibration requirements
stay `NOT_RUN`, even when the phase's inventory/provenance tests pass.

The reference arithmetic for receipt and triangle is explicitly not execution.
No result here promises profitable arbitrage, venue-exact liquidation, all-size
L2 realism, automatic Rust promotion or APF contribution superiority.

The next phase is Q121-02, only after a separate owner approval. Native candidate
package/schema/API/ABI versions must be frozen there before boundary changes;
the baseline0.4.3 wheel is not silently reused for new capabilities.
