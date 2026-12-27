# QuantBT Documentation Map

[Version pair and migration](migration/quantbt_1_5_0.md) · `quantbt-engine==1.5.0` and
`quantbt-native==0.4.7` on supported Linux. [Capabilities, evidence and publication status](qualification_1_5_0.md).

Use this page as the first stop when deciding which QuantBT document to read.

Start with [Choosing a QuantBT backtest](execution_capabilities.md) for
order clocks, margin enforcement, shared inventory, evidence and exclusions.
Check [release status](release_packaging.md) before using checkout examples.

## Package At A Glance

| Public surface | Contract |
|---|---|
| Install | `pip install quantbt-engine` or `poetry add quantbt-engine` |
| Import | `from quantbt import QuantBTEndpoint` |
| Published rollback baseline for MAC | `quantbt-engine==1.3.0` with `quantbt-native==0.4.5`, identified by the [published artifact hashes](upgrades/mac-v0.5/p00/artifact_manifest.json) |
| GitHub MAC release | v1.4.0 identifies the earlier MAC source. Check the installed pair independently and retain the [original hashes](../upgrade/implement.md#mac-v05-p14). |
| Native companion install | Exact marked dependency on Linux x86_64 CPython 3.11-3.13; certified wheels require glibc, musl does not auto-fallback |
| Native policy | Rust auto only for exact one-symbol Native Strategy IR `score` at >=2,000 bars; Python/Numba otherwise |

The companion is an internal implementation package. Users do not import it
or choose a second public API. Start with [Native installation](native/install.md)
to verify the pair and [Endpoint contract](endpoint.md) to select a route.

## Start Here

| Need | Read |
|---|---|
| Install the package and understand the core/native pair | [Native companion installation](native/install.md) |
| Prepare final-source artifacts, migration, privacy and later CI/release | [1.2.0 qualification supplement](mode5/M5_12_RELEASE120_REPORT.md), historical [M5-12 checklist](mode5/M5_12_PREPARATION.md), [ACC-01 effective configuration](portfolio_review/ACC01_CONFIGURATION_AND_MIGRATION.md) |
| Inspect the exact Rust-auto route, evidence, fallbacks, and rollback controls | [Public Rust Promotion](native/public_rust_promotion.md) |
| Choose the right backend | [Backend selection](backend_selection.md) |
| Call QuantBT from notebooks/services | [Endpoint contract](endpoint.md) |
| Report account periods, executed trades/actions and observed drawdown episodes without changing WFO scores | [Reporting V1](metrics/PUBLIC_REPORTING.md), [metric dictionary](metrics/REPORTING_CONTRACT_V1.md), [1.2.0 cost and artifact qualification](mode5/M5_12_RELEASE120_REPORT.md), historical [copy/cost certification](metrics/MET03_COPY_COST_REPORT.md), [local certification](metrics/MET03_REPORT.md), [owner recheck](metrics/MET03_RECHECK_REPORT.md), [performance follow-up](metrics/MET03_PERFORMANCE_REPORT.md) |
| Choose the correct execution timing contract | [Execution contracts](execution_contracts.md) |
| Migrate SL/TP/trailing alphas to the fast intrabar route | [Fast intrabar](fast_intrabar.md) |
| Run the explicit Rust bounded intrabar authority and inspect its trace contract | [Fast intrabar](fast_intrabar.md#explicit-rust-intrabar-authority) |
| Audit alpha source files before certification | [Alpha certification](alpha_certification.md) |
| Understand vectorized vs event-driven tradeoffs | [Vectorized vs event-driven](vectorized_vs_event_driven.md) |
| Validate leverage, buying power, liquidation, funding | [Margin and leverage](margin_leverage.md) |
| Review current-capability account/configuration/metrics corrections and intentional new errors | [ACC-01 report](portfolio_review/ACC01_REPORT.md), [effective-config and migration matrix](portfolio_review/ACC01_CONFIGURATION_AND_MIGRATION.md) (local source/native proof; not package publication) |
| Understand market/limit/stop fill behavior | [Order fill policies](order_fill_policies.md) |
| Build pair trades or baskets | [Pair and basket guide](pair_basket_guide.md) |
| Understand Portfolio Engine V3 roadmap | [Portfolio Engine V3](portfolio_engine_v3.md) |
| Run two order-driven alphas on one audited native account | [Shared-capital alpha portfolios](alpha_portfolio.md) |
| Use Nautilus as third-party execution validation, reports, and depth preflight | [Nautilus backend](nautilus_backend.md) |
| Choose a strict causal WFO schedule and read its audit metadata | [Causal walk-forward guide](walkforward_causal.md) |
| Understand WFO parameter selection methodology | [Walk-forward methodology](walkforward_methodology_vi.md) |
| Analyze alpha geometry, coverage, activity and recipe options before any WFO mode or meta choice | [Shared alpha diagnostics](diagnostics/SHARED_ALPHA_DIAGNOSTICS.md), [researcher report contract](diagnostics/PRESEARCH_RESEARCHER_REPORT.md), [local source/readback qualification](diagnostics/M5_11_7_1_IMPLEMENTATION_REPORT.md), [synthetic example](../examples/shared_presearch_researcher.py) (feature branch) |
| Read fold consistency, R/Q, model decisions and original continuous-account scope without rerunning WFO | [Decision-report API](diagnostics/FOLD_DECISION_REPORTS.md), [local qualification and costs](diagnostics/M5_11_7_2_IMPLEMENTATION_REPORT.md), [synthetic example](../examples/shared_decision_reporting.py) (feature branch) |
| Access richer reports from completed endpoints/results and review exact mode/route/field boundaries | [Coverage and M5-12 handoff](diagnostics/REPORTING_COVERAGE_AND_HANDOFF.md), [source qualification and reporting cost](diagnostics/M5_11_7_3_IMPLEMENTATION_REPORT.md), [completed-result example](../examples/completed_research_reporting.py) (feature branch; not installed/release proof) |
| Configure feature-branch WFO samplers without changing legacy behavior | [QMS sampler contracts](meta_selection/SAMPLERS.md) |
| Opt into diagnostics-first full-development Mode 5 on the feature branch | [Public calibration contract](mode5/PUBLIC_CALIBRATION_V1.md), [source/installed qualification and timings](mode5/M5_10_PUBLIC_RUNTIME_REPORT.md) (not yet published; no independent OOS claim) |
| Prepare optional sampler-compatible ranges with explicit declarations and overrides | [Sampler-space helper](meta_selection/SAMPLER_SPACE_HELPER.md), [public pct-equity example](../examples/wfo_sampler_space.py) |
| Inspect internal causal history, descriptors, anchor labels and revision retention | [QMS-03 history foundation](meta_selection/HISTORY.md) and [phase evidence](meta_selection/QMS03_REPORT.md) |
| Inspect internal origin-sum Ridge, predicted-Q guard, native blocks and complete model artifacts | [QMS-04 model methodology](meta_selection/MODEL.md) and [phase evidence](meta_selection/QMS04_REPORT.md) |
| Inspect the frozen Ridge V1 comparator and general model/hyperparameter research | [Frozen baseline](meta_selection/RIDGE_V1_FROZEN_BASELINE.md), [ML-01 admission](meta_selection/M4_ML_01_ADMISSION_REPORT.md), [ML-02 comparison](meta_selection/M4_ML_02_CALIBRATION_REPORT.md), [ML-03 family screen](meta_selection/M4_ML_03_FAMILY_REPORT.md), [ML-04 decisions](meta_selection/M4_ML_04_DECISION_REPORT.md), [ML-05 final KEEP_V1 decision](meta_selection/M4_ML_05_FINAL_DECISION.md), [ML-06 decision value](meta_selection/M4_ML_06_DECISION_VALUE_REPORT.md), [interpretation and next actions](meta_selection/M4_ML_06_INTERPRETATION.md), [ML-07 forward target and joint sampler/selection](meta_selection/M4_ML_07_FORWARD_DECISION_REPORT.md), [research guide](../upgrade/QUANTBT_MODE4_META_LEARNER_RESEARCH_GUIDE_V1.md), [seven-phase plan](../upgrade/implement.md#m4-ml-research) |
| Run feature-branch Mode-4 causal meta off/shadow/active with explicit history and honest final-policy claims | [QMS-05 public integration](meta_selection/INTEGRATION.md) and [certification](meta_selection/QMS05_REPORT.md) |
| Qualify meta on prepared scalar W0/W1/W2 or consume a portable reviewed decision | [QMS-06 capability and report](meta_selection/QMS06_REPORT.md), [host handoff](meta_selection/HANDOFF.md) |
| Inspect shared WFO/meta domain admission without activating new routes | [E02 typed adapter contract](meta_selection/DOMAIN_ADAPTER_CONTRACT.md), [local qualification](meta_selection/QMSE02_REPORT.md) |
| Register a new domain's paired real-alpha decay study before outcomes | [Domain empirical registration](meta_selection/DOMAIN_EMPIRICAL_REGISTRATION.md) |
| Tune params across signal, intrabar, portfolio, and generic endpoints | [Domain-agnostic optimization](optimization.md) |
| Package, release, or install QuantBT in Pool Alpha | [Packaging and release](release_packaging.md) |
| Publish the governed native/core pair or inspect a TestPyPI proof | [TestPyPI release checklist](testpypi_release_checklist.md) |
| Understand the Python/Rust execution boundary | [Execution-plan architecture](architecture/execution-plan.md) |
| Inspect the Rust crate map and current promotion state | [Native Rust architecture](architecture/native-rust.md) |
| Establish or inspect the V1.1 Rust-primary evidence baseline | [Rust-primary V1.1 baseline](architecture/rust_primary_v1_1_baseline.md) |
| Review the V1.1 independent oracle, execution-clock, accounting, and trace foundation | [Canonical Trace V2](contracts/v1_1_canonical_trace_v2.md) |
| Understand safe native session reuse, reset scopes, retained outputs, and derived-account invalidation | [PERF-02 session reuse](contracts/perf_02_session_reuse.md) |
| Choose dynamic versus run-stable reactive callback binding and inspect command-boundary telemetry | [PERF-03 reactive boundary](performance/perf_03_reactive_boundary.md) |
| Inspect the current public generic-callback every-bar/sparse performance evidence and its limits | [NEXT-01 reactive runtime closure](performance/next01_reactive_public_runtime.md) |
| Inspect exact native lifecycle matching, scratch reuse, aliases, and certified specialization boundaries | [PERF-04 native matching](performance/perf_04_native_matching.md) |
| Use the explicit Rust same-close target, static-DCA, or prepared target-WFO contract | [V1.1 Direct Target Execution Clock](contracts/v1_1_target_execution_clock.md) |
| Replay supplied fills with Rust-owned linear accounting, funding, margin, and liquidation evidence | [Linear Accounting And FillReplay V2](contracts/v1_1_linear_accounting_fill_replay_v2.md) |
| Understand shared execution costs, online metrics, and lazy native score/compact/audit results | [Execution, Metrics, And Native Result V2](contracts/v1_1_execution_metrics_result.md) |
| Use the explicit certified static command-tape Rust ABI 0.5 route and its ABI 0.4 rollback | [Rust full contract: Phase 61](native_event_rust_full_contract.md#phase-61-static-event-rust-primary-closure) |
| Use the explicit Rust-led numeric every-bar reactive co-runtime | [Rust full contract: Phase 62](native_event_rust_full_contract.md#phase-62-reactive-numeric-co-runtime-r1) |
| Use certified sparse wakes, block intents, or prepared candidate batch work | [Rust full contract: Phase 63](native_event_rust_full_contract.md#phase-63-sparse-wake-block-intent-and-candidate-batch-r2r3r3b) |
| Run a stateful reactive strategy through reset-flat WFO with native scalar scoring | [Reactive WFO (W3)](reactive_wfo.md) |
| Inspect the five-mode public WFO baseline, fallback boundaries, and `%_equity` transition contract before a Rust migration | [Public WFO Baseline V1](performance/public_wfo_baseline_v1.md) |
| Prepare a certified multi-symbol clock and immutable market handle | [Canonical Market And Calendar V2](contracts/v1_1_market_calendar_v2.md) |
| Resolve tick, lot, multiplier, leverage, and fee rules once per market | [Instrument Registry V2](contracts/v1_1_instrument_registry_v2.md) |
| Check exact core/native compatibility or generated maturity claims | [Generated product compatibility](contracts/generated_product_compatibility.md) |
| Build and verify staged core/native wheels | [Native companion installation](native/install.md) |
| Verify canonical `src/quantbt` source ownership and a clean consumer install | [Canonical source layout](architecture/source_layout.md) |
| Inspect the final local package/audit qualification and the remaining versioned-release gate | [Packaging and release](release_packaging.md#next-03-local-product-qualification) |
| Review native release scope, rollback, and release-owner steps | [Native release handoff](migration/native_release_handoff.md) |
| Troubleshoot a native descriptor or wheel mismatch | [Native troubleshooting](native/troubleshooting.md) |
| Reproduce native-event performance claims | [Benchmarking governance](performance/benchmarking.md) |
| Inspect actual-work counters, evidence identity, and promotion freshness | [Native Measurement Contract V1](performance/measurement_contract_v1.md) |
| Configure runtime limits, cancellation, teardown, and shadow safety | [Native runtime governance](native_runtime_governance.md) |
| Review platform wheels, auto-routing evidence, and A5 deletion gates | [Native productization and A5](native_productization_a5.md) |
| Migrate a callback toward a command writer or bounded IR | [Strategy boundary migration](migration/context-writer-ir.md) |
| Inspect the Rust Native Event V2 full contract, bounded target/package routes, and conformance gate | [Rust full contract](native_event_rust_full_contract.md) |
| Understand the pure Rust ABI 0.5 core, arena, and output ownership | [Rust full contract: Phase 53A](native_event_rust_full_contract.md#phase-53a-pure-rust-core) |
| Use the bounded native strategy IR, batch score, or causal fold primitive | [Native strategy IR and batch](native_strategy_ir.md) |
| Run prepared static-IR candidate x fold scoring in a persistent Rust worker pool | [Native WFO Runtime V2](native_wfo_runtime.md) |
| Inspect the shared typed Rust scheduler used by prepared candidate/fold/scenario work | [Shared prepared native evaluation](native_prepared_evaluation.md) |
| Opt into public single-symbol prepared-native WFO scoring and inspect W0/W1/W2 metadata | [Public prepared-native WFO scoring](native_prepared_wfo_public.md) |
| Reproduce fresh cache-cold ordinary and reactive WFO performance, parity, and policy boundaries | [NEXT-02 WFO closure](performance/next02_fresh_wfo_reactive_wfo.md) |
| Inspect run-local exact WFO score reuse, its Optuna safety boundary, and five-mode evidence | [PERF-05 WFO evaluation reuse](performance/perf_05_wfo_evaluation_reuse.md) |
| Retain a bounded immutable WFO trial/selection ledger or selected-execution audit without changing optimizer behavior | [PERF-06 columnar research audit](performance/perf_06_research_audit.md) |
| Review the clean-candidate combined performance, wheel, PGO, regression, route, and rollback handoff before Phase 78 | [PERF-07 performance closure](performance/perf_07_closure.md) |
| Inspect immutable calendar/shard preparation and Mode 4 causal public-WFO evidence | [PERF-08 WFO preparation](performance/perf_08_wfo_preparation.md) |
| Inspect prepared reactive WFO calendar/task binding and same-contract performance evidence | [PERF-09 reactive closure](performance/perf_09_reactive_boundary.md) |
| Use the correctness-contained Python options route and inspect capability/settlement evidence | [Options P0 containment](options_p0_containment.md) |
| Review the contract required before any Rust-primary options promotion | [Options V1.2 Rust handoff](options_v1_2_rust_handoff.md) |
| Certify the external Grid alpha on Python/Rust with 2,000-bar parity, RSS, and optimizer evidence | [Grid Phase 47C/47D](grid_native_event_phase47c.md) |

## Strategy Route Map

| Strategy type | Preferred route | Why |
|---|---|---|
| Single-symbol signal research | `QuantBTEndpoint.signal_notional(...)` or `.pct_equity(...)` | Fast scalar signal backtests with stable notebook API |
| Single-symbol SL/TP/trailing | `QuantBTEndpoint.intrabar_bracket(...)` | Strict next-open entry with high/low intrabar exit semantics |
| Explicit Rust SL/TP/trailing | `QuantBTEndpoint.intrabar_bracket_rust(...)` | Bounded one-symbol typed OHLC execution; no auto promotion |
| Stateful event callback | `QuantBTEndpoint.event_driven(input_mode="strategy", ...)` | Stable callback facade with explicit research/optimize/audit profiles |
| Canonical command tape | `QuantBTEndpoint.event_driven(input_mode="orders", ...)` | Full lifecycle contract with capability-gated Rust/Python routing |
| Existing explicit fill tape | `QuantBTEndpoint.fill_replay(...)` | V1 compatibility replay or explicit Rust V2 linear-accounting audit of supplied fills |
| Explicit orders | `QuantBTEndpoint.orders(...)` | Market/limit/stop order lifecycle and fill reports |
| DCA/grid | `QuantBTEndpoint.dca_ladder(...)` | Structural levels, high/low touch detection, trigger-price fills |
| Portfolio matrix | `QuantBTEndpoint.portfolio(...)` | Multi-symbol positions with portfolio-level accounting |
| Pair/basket | `QuantBTEndpoint.basket(...)` | Frozen hedge-ratio units and package diagnostics |
| Arbitrage | `QuantBTEndpoint.arbitrage(...)` | Domain specs for basis, stat-arb, funding, carry, and index-basket routes |
| Options | `QuantBTEndpoint.options(...)` | Option contracts, multi-leg packages, delta hedging, and gamma-scalping adapters |
| Walk-forward optimization | `QuantBTEndpoint.walk_forward(...)` | Calendar-certified folds, lifecycle-isolated strategy calls, causal schedules, OOS stitching, robust calibration, and opt-in prepared Rust scalar scoring |
| Stateful reactive walk-forward | `endpoint.prepare_reactive_walk_forward(...)` | Explicit reset-flat native account folds for R1/R2/R3/R3B strategies; never fabricates a stitched target/equity curve |
| Single holdout train/test | `QuantBTEndpoint.train_test_split(...)` | One train period and one test period using the same eligible WFO scoring stack |
| Standalone Optuna optimization | `OptunaOptimizer` + evaluator adapters | Prepared signal/intrabar/portfolio tuning or generic endpoint fallback |
| Third-party validation | `QuantBTEndpoint.nautilus_validation(...)` or `backend="nautilus"` | Independent event-driven accounting reports |

## Example Map

Runnable examples live under [`examples/`](../examples/README.md).

Use examples as smoke templates, not as performance benchmarks. For benchmark
numbers and threshold rules, use [`benchmarks/`](../benchmarks/README.md).

## Validation Rule

For production-like research:

1. Prototype with `native_vectorized` when the signal is already known.
2. Move order-sensitive strategies to `native_event`.
3. Validate representative runs with Nautilus when execution/accounting evidence
   is needed.
4. Save `result.metadata`, order/fill reports, config, and benchmark artifacts
   with the strategy output.
5. For execution-sensitive alphas, run the alpha certification scanner and do
   not claim production certification below Level 2.

## Native Product Status

`src/quantbt` is the sole Python source tree. The historical root mirror was
retired in NEXT-03; canonical-origin and clean-consumer checks now protect the
layout. Test bootstrap explicitly prioritizes `src/` so local tests cannot
accidentally exercise a stale installed wheel or a historical mirror instead of
the source under review.
The platform-governed Rust companion exposes explicit certified static command
tapes, bounded Native Strategy IR/batch rows, V2 `target_units`, and same-bar
atomic package market helpers. Phase 78 promotes one deliberately narrow
automatic route: an exact one-symbol Native Strategy IR v1 `score` request at
2,000 or more bars with the matching companion wheel. Static command tapes,
callback/reactive strategies, generic WFO, portfolio/package, options, and
intrabar requests remain Python under `auto` unless their separately documented
explicit contract is selected. The Phase 62 numeric every-bar co-runtime and
Phase 63 sparse/block/candidate-batch reactive contracts remain explicit: Rust
owns simulation/accounting while Python remains the declared strategy-decision
authority. See [Native capabilities](native/capabilities.md) and [Rust full
contract](native_event_rust_full_contract.md).

The release benchmark is summarized in the repository [README](../README.md#release-benchmark).
The current governed evidence reaches 2.70M bars/s for a 2,000-bar Native
Strategy IR score and 11.25M bars/s for a shared 64-scenario batch, after exact
trace/accounting parity. These numbers are workload-scoped; see
[Benchmarking governance](performance/benchmarking.md) before comparing them.
