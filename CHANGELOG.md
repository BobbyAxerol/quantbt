# Changelog

All notable changes to `quantbt-engine` are documented here.

## [Unreleased]

## [1.5.0]

### Core 1.5.0 / Native 0.4.7

See the [test evidence](docs/qualification_1_5_0.md). Read the [migration guide](docs/migration/quantbt_1_5_0.md) for upgrades
from PyPI 1.3.0 and GitHub v1.4.0. The package versions have changed.
Native Event API 0.4 and core ABI 0.5 remain unchanged.

### Execution and account behavior

- Choose explicit V4 next-open or supported V5 close ingress for new candle
  studies. Unordered candle V1/V2, static legacy DCA and legacy vectorized
  portfolio profiles emit retirement warnings. New V3 execution is blocked.
- BAR1M checks effective times and parent receipts. Compare path assumptions
  for partial fills, protective orders and cancellation races.
- Scheduled shared-account replay can release unused reduction rights after
  a received terminal revision with the opt-in `received_release_v2` policy.
- Custom linear spreads validate leg weights, funding controls, multipliers
  and joint admission. A failed leg blocks the modeled IOC update.
- See [profile limits and migration](docs/execution_capabilities.md) before
  comparing historical results or promoting an alpha to paper trading.

- Apply canonical `fee_rate`, `slippage_bps`, and `ExecutionConfig` uniformly
  across all single-symbol legacy `BacktestEngine` routes (`dca_ladder`,
  `pct_equity`, `signal_notional(backend="legacy")`,
  `single_signal(..., backend="legacy")`, `walk_forward` legacy scalar
  targets, and direct `EndpointConfig`). Conflicting legacy and canonical
  cost arguments now raise `ValueError`; omitted cost defaults (`fee=0.0004`,
  `slippage=0.0001`) are unchanged. Native routes that do not convert legacy
  `slippage` (`signal_notional`, `orders`, `basket`, `arbitrage`, `options`,
  and native `walk_forward`) leave execution numbers unchanged and now emit a
  `UserWarning` when a nonzero legacy `slippage` is supplied.
- Warn when `slippage_bps` is given to `fill_replay` or a Nautilus route, which
  use their own fill prices and ignore it. Slippage warnings now point at the
  calling line and no longer recommend `slippage_bps` where it has no effect.
  `fill_replay` metadata reports the applied value, 0. No account value changes.
- Report that Nautilus signal, order, bracket and DCA routes enforce neither
  initial margin nor liquidation. They reject non-unit contract sizes on
  traded symbols. Portfolio, basket and market-IOC arbitrage routes run
  `portfolio_close_admission` for initial margin without maintenance liquidation.
  Bar-close breaches or missing valuations on held positions produce a warning
  and entries in `metadata["nautilus_margin_observation_v1"]`. The observation
  cannot identify intrabar breaches. The recorded configuration no longer
  claims `reject_on_insufficient_margin` on routes that do not enforce it.
  Observation alone does not change fills or equity.
- Keep a maker rebate out of the cash that other orders can reserve until
  its fill posts. A pending rebate no longer admits an order the account
  cannot fund.
- Refuse operation and source IDs already posted by an earlier owner of an
  imported action prefix. Core and native wheels must both advertise
  `financial_imported_spent_identities_v1`.
  [Session checkpoints](docs/native_session_checkpoint.md)
- Reconcile V6 recorded reports whose source event number differs from the
  operation ID, including later corrections of the same fill.
- Size `alloc_per_trade` above one as a percent on the Rust `%_equity` route
  and its walk-forward deployment, as the Numba route does. Rust runs that
  passed 50 for 50% used 50 times equity and must be repeated.
  [Contract](docs/contracts/pct_equity_transition_v1.md)
- Rank packages with one start clock by `package_id` instead of their place in
  the `plans` tuple.
  [Migration](docs/upgrades/q121-16/migration.md#package-priority-at-one-start-clock)
- Decide initial and maintenance margin at one unit of the account currencies.
  Float noise no longer cancels a working close, and a shortage of one unit is
  no longer accepted. A currency without a balance does not affect the decision.
  Atomic packages, package borrows and package recovery follow the same rule.
  Accounts of billions keep the rule: margin is computed again from integer
  balances and decimal prices, and an order is refused by name when an averaged
  price or a venue profile cannot show one unit.
  [Limits](docs/upgrades/q121-16/migration.md#margin-decisions-at-one-currency-unit)
- Make a later addition fund the larger debit it causes for a reduce-only close
  that is already working. The addition is refused when the cash is missing.
  [Migration](docs/upgrades/q121-16/migration.md#additions-after-an-accepted-close)
- Keep an accepted order when only a hypothetical path leaves another order's
  reserve short. A first sale was cancelled with `RESERVATION_BOUND_EXCEEDED`
  when a buy and a second sale arrived in the same nanosecond.
- End the right of a bracket or trailing exit to lots that another order,
  an expiry or a liquidation already closed. It no longer sells inventory opened
  later, even in the same nanosecond. A Client exit for such lots is refused
  with `PROTECTED_LOTS_CLOSED` and not repeated. [Migration](docs/upgrades/q121-16/migration.md#protection-after-an-outside-close)
- Hold a triggered exit during a known market halt and send it at the reopening,
  instead of spending the mandate's order budget on refusals. A Client also
  learns of the halt from the refusal of its own exit.
- Evaluate protection against the latest selected price even when it arrived
  before the mandate's `starts_at`. Such a price was dropped, so a stop that was
  already crossed at the entry fill waited for the next print.
- Count a V4/V5 chronological trade with several exits as a breakeven when its
  exact result is zero. The report added the partial results in a way that left
  about 1e-17, so the win rate could gain a win or a loss. Cash was right.
- Stop repeating an exit that the instrument rules refuse (price band, size
  limits, a market exit without an upper band) until its price, its size or a
  newer definition known to its actor makes it acceptable. With
  zero latency the repeats could end the whole run with
  `generated order causal batch`. A stop refused this way with no other child
  left ends its task with `REFUSED_CHILD_REMAINDER`.
- Refuse bracket or trailing mandates together with the synthetic depth STP
  bundle before anything trades. Their exits were always rejected.
- Cancel an arriving taker that crosses the same account's resting order when
  no outside quote is available, as with an outside quote.
  [Migration](docs/upgrades/q121-16/migration.md#self-trade-prevention-without-an-outside-quote)
- Read closed trades of accounts above about 8 million units whose average entry
  is not exact in binary. The run and its equity were already correct.
- Run [shared NET targets](docs/alpha_portfolio.md#shared-net-targets-across-instruments)
  across linear instruments using delivered NAV and a single native account.
  Reconcile virtual trades, fees and funding against retained physical fills.
  Create a fresh actor per run and replay old netting caller checkpoints
  from their original inputs to establish the stronger account binding.
- Disclose modeled opening-gap priority in V4 and V5 when competing OCO
  levels may be executable at the same quote.

- Document endpoint selection, causal minute inputs, path ambiguity, reserve
  and order-effect assumptions, with a read-only normalized Paper/venue
  receipt comparison. [Execution validation](docs/execution_validation.md)
- Attribute paid funding revisions and actual native maintenance fills to
  virtual sleeves of a linear quote NET cohort using native clocks and postings.
  [Scope and checkpoint](docs/alpha_portfolio.md#allocate-virtual-targets-on-one-instrument)

## [1.4.0]

### Core 1.4.0 / Native 0.4.6

GitHub release dated 2026-12-11. Native 0.4.6 was published on PyPI.
The core publish run was cancelled. See [distribution history](docs/release_packaging.md).

- Added opt-in `QuantBTEndpoint.alpha_portfolio()` for disjoint alpha
  instrument sets, one quote-settled linear account and one native ledger.
  Capital policies use delivered receipts and prices. Strategy and policy
  factories create fresh instances for every run and restore.
  [Supported portfolio contract](docs/alpha_portfolio.md)
- Added audit-mode MAC integrations with causal WFO Mode 1 and Mode 4
  and retained account evidence for APF and RI readback.
  [Research integration](docs/upgrades/mac-v0.5/p13/phase_review.md)
- Clear previous native order-ambiguity evidence when a typed run is refused
  at the ABI preflight.
- Includes the NEXT-07 modeled execution and accounting work for the
  named standalone profiles, including delayed cross-pool maintenance,
  funding and hedge-side accounting, plus three-leg atomic sizing by
  actual net output in native spot packages.
  [NEXT-07 guide](upgrade/QUANTBT_NEXT07_BAR1M_CROSS_POOL_DELAY_GUIDE_VI.md)
- The supported Linux pairing is core `1.4.0` and native `0.4.6`.
  The published rollback baseline is core `1.3.0` and native `0.4.5`.
  [Installation](docs/native/install.md) · [Release scope](docs/upgrades/mac-v0.5/p14/pre_release_audit.md)

## Earlier qualification notes

- Retired `event_lifecycle_v3_next_open` for new SDK execution and planning.
  Requests using V3, its aliases or code 3 fail with `EVENT_V3_RETIRED`
  before starting execution. Use `event_driven_chronological` with
  `ChronologicalOHLCV1`, verified UTC opening clocks and an explicit modeled path.
  Archived V3 identities remain readable. New generic prepared plans label
  the existing V2 next-close default explicitly. [Migration](docs/ohlcv_execution.md).

- Added explicit V5 close ingress and typed causal V2/V3 migration; new commands
  see only the remaining close point after funding/standing orders. Added Rust
  FullSession owner lots, dynamic/partial TP/SL, scenario capacity and actual
  unit/notional/weight portfolio targets+limit. Fixed tiny-quantity FOK/basis/
  margin, remaining-leaves journal, ingress spans and V5 reporting identity.
  Native closed outcomes bind quantity/policy scope through V2; score cannot
  invent omitted outcome facts. Legacy defaults/history remain unchanged.
  [Source/native proof and artifact status](docs/upgrades/q121-16/RUST_OWNED_SOURCE_REPORT.md).

- Corrected `native_portfolio` non-equity `beta_neutral` allocation under explicit
  metadata version `beta_neutral_two_sided_v2`: one-pole beta demand becomes flat;
  zero-beta legs are retained when both beta poles exist, matching the existing
  equity-sizing rule. Two-sided nonzero-beta scaling is unchanged. Quantity and
  margin constraints still require accepted-exposure checks; see
  [portfolio migration](docs/portfolio_execution_upgrade.md).

- Added opt-in Python V4 DCA `cancel_pending_on_exit_v1`: base-fill activation,
  fill-phase symbol/group retirement, future-placement refusal and rejection of
  closed-group replacements before cancelling their old targets. Require an
  explicit predeclared reference and quantities; unsupported backends/clocks
  refuse. Legacy defaults remain explicit. Portfolio capability metadata and
  [general upgrade contract](docs/portfolio_execution_upgrade.md) distinguish
  allocation, close targets and conditional execution.

- Candidate portfolio: `native_vectorized` refuses unsupported allocation modes
  and discloses sequential symbol-order admission before execution and in reports.

### Candidate Core 1.3.0 / Native 0.4.5

- Added explicit financed sequential spot pairs and triangles with per-currency
  borrowing, carry and repayment. In the same native account, three-leg
  fixed-lot atomic execution stages a prefunded package and commits only when
  all legs can fill. See the [FamilyExecutionSpec migration](docs/endpoint.md).
- Added receipt-token rehedging based on actual fills and modeled V4 portfolio
  liquidation with explicit joint OHLC/OLHC paths. The opt-in Rust BAR1M route
  covers the documented isolated delay and same-settlement two-market cross
  profile. See the [modeled accounts and examples](docs/upgrades/oma/NEXT03_MODELED_ACCOUNT_PROFILES.md).
- Added read-only APF diagnostics for correlation, mutual information,
  model covariance and risk contributions. See the
  [release scope and limits](upgrade/QUANTBT_NEXT_RELEASE_QUALIFICATION_PLAN_VI.md#next-06-review-packet).
- The candidate uses native API 0.4 and core ABI 0.5. The published
  core/native pair 1.2.1/0.4.4 is the rollback target. See the
  [native-first release and consumer checks](docs/testpypi_release_checklist.md).

### Prior Candidate Core 1.2.1 / Native 0.4.4

- Exposed legacy OHLCV TP/limit sequence risk and explicit V4 migration.
  Reject ignored conditional inputs/unknown intrabar intent roles, conflicting static order sources and
  V3/V4 clock requests on legacy V1 OrderIntent execution.
  Input ownership also covers fill/funding replay, explicit intrabar funding
  schedules and basket arguments; legacy DCA sizing aliases warn before accounts.
  Portfolio conditional-column/missing-range and target conditional-column
  warnings precede execution.
  Static native DCA safety reopening and legacy ladder assumptions are visible
  in warnings/reports. Matching numerics/defaults stay explicit; see
  [conditional execution](docs/conditional_execution.md) and the
  [current local audit](docs/upgrades/q121-16/PORTFOLIO_CONDITIONAL_AUDIT_REPORT.md).
- Added explicit versioned Q121 native-currency account, valuation,
  reservations, borrowing/carry, product settlement, order/liquidity and
  multi-leg contracts. Synthetic conformance, observed-slice integration
  and empirical calibration remain separate evidence axes; no general
  venue-exact, isolated/hedge-inventory or hidden-queue claim is implied.
- Added read-only APF folder/frame/resolver evidence and exact flow-adjusted
  returns, causal dependence/contribution analysis and explicit replay bridge.
  Unknown flows/FX/revisions fail closed; physical funds and investment unit NAV
  remain distinct. APF does not change capital, scores or default allocation.
- Added opt-in `PackageExecutionBundleV2`, `PackageParentControlPlanV1` and
  `PackageParentCommandV1` for atomic parent `cancel` / `replace_total` (TOTAL,
  not additional units), gated by explicit `package_parent_control_v1`, not
  version alone. Actual matched and actor-known state stay separate; late
  receipts cannot resurrect a parent or reset committed debits/work budgets.
  V1 is unchanged and unsupported profiles reject. Exact artifact/public-route
  qualification is tracked separately; see
  [migration boundaries](docs/upgrades/q121-16/migration.md#atomic-package-parent-controls).
- Added full APF research JSON/Markdown `analysis.allocator.capital_risk`:
  fixed opening capital scales frozen-model variance/components in currency
  squared and volatility/components in currency per interval, not annualized.
  Status/reason and signed components are retained; this is not realized PnL,
  VaR, collateral or guaranteed hedge safety. Original return-risk fields and
  allocation policy are unchanged; installed proof must match the exact source.
- Added opt-in canonical result/endpoint plotting via keyword-only `view`,
  `preset` and `export`, both themes and PNG/SVG/PDF through lazy Matplotlib.
  Rendering consumes retained facts and never reruns execution.
- Improved measured generic callback throughput and prepared APF reuse without
  a blanket speed claim. Q121-15 retains 7 passing and 27 inconclusive warm
  comparisons; its scoped owner disposition does not relabel statistical gates.
  A narrow legacy BarTouch partial reduce-only lifecycle repair is included;
  the candidate is not described as universally financial-source-unchanged.
- Added explicit financial WFO providers with declared account/window clocks,
  daily native-NAV/exact-TWR scoring and separate independent diagnostics versus
  carried deployment. Ordinary financial requests do not activate this route;
  financial Mode 2 and diagnostics-first financial Mode 5 remain unsupported.
  Existing WFO methodology/defaults and legacy APIs are preserved; terminal NAV
  never substitutes for missing history.
- Added opt-in chronological OHLC execution, fill-anchored multi-TP/runner
  contracts, recorded/attached venue subsets and quantity-free account Close-All.
  Generic net/cross and modeled paths are not isolated/hedge inventory, observed
  orderbook or whole-venue certification. Official closed-outcome reporting keeps
  position episodes, actions, account periods and unavailable evidence separate.
  Current-source artifact/installed qualification belongs to Q121-16.8; remote
  matrices, release and publication require separate approval. Historical
  benchmarks, failed receipts and inconclusive support are not relabeled PASS.

## [1.2.0] - 2026-10-23

### Core 1.2.0 / Native 0.4.3

- Retargeted the unreleased core candidate from1.1.2to1.2.0 to reflect the
  diagnostics, Mode4/Mode5, sampler/meta, reporting and account upgrade below.
  Historical1.1.2receipts retain their original scope; they are not renamed
  release evidence. Native version remains0.4.3; generated product metadata
  follows the new pair, requiring fresh matching native artifacts.
- Reduced full Reporting V1 Python scalar-dispatch and metadata overhead;
  closed-ledger reason counting uses one pass instead of one scan per reason.
  Exact before/after output, snapshot/identity and undefined-policy parity are
  tested. Reporting formulas, financial kernels and WFO selection are unchanged;
  timing gains are workload-specific and do not imply a universal speedup.

- Added opt-in `reporting=ReportingRequest(...)` on completed endpoint/result
  reports and quick plots. Account-period, execution, closed-trade/action and
  drawdown episode output has explicit baseline, frequency, currency, coverage
  and unavailable policies. This opt-in does not alter execution or WFO/meta
  objectives; separate account repairs below intentionally correct financial
  edge cases. Read [Reporting V1](docs/metrics/PUBLIC_REPORTING.md).
- Reduced optional reporting copies and duplicate hashing using immutable
  bytes-owned snapshots, a prepared boolean mask and one report/plot snapshot.
  Cache hits still rehash mutable completed input; formulas, exact identities,
  requested episode detail, legacy reports and financial/WFO metrics are unchanged.
- Fixed immutable reporting snapshot reconstruction after copy/deepcopy and
  pickle, including nested execution paths and drawdown episodes. Constructors
  revalidate storage and recompute hashes; changed observations cannot reuse a
  saved identity. Python reporting scans use zero-copy native scalar access
  with preserved numerical overflow policies and exact differential coverage.

- Added opt-in Mode 4 / per-fold causal meta selection and a shared sampler
  bridge for legacy TPE, grouped multivariate TPE, CMA-ES and fixed-space Sobol.
- Qualified causal history, ridge artifacts, reference/prepared selection
  parity, exact reusable calendar/market witnesses, observed thread telemetry
  and bounded sequential W3 meta on the original native accounting pass.
- Enabled the already-qualified QMS native exports in default Cargo builds;
  Linux core dependency is exactly `quantbt-native==0.4.3`. The ABI remains
  versioned; later ACC-01 changes affect both Python and Rust financial source
  and require fresh compatible artifacts. Meta remains disabled unless requested.
- Earlier QMS wheel/sdist, installed-W3 and six-row Ubuntu receipts retain
  their historical source scope. They do not certify the later Mode 5,
  reporting and account repairs. Final M5-12 artifacts, remote qualification
  and public consumers remain separate gates.
- Added diagnostics-first opt-in Mode 5 calibration with versioned objectives,
  selectors, diagnostic evidence/rights, frozen plans, explanation and winner
  qualification. Shared diagnostics/reporting include Mode 4 fold consistency,
  R/Q, decision coverage and explicit cross-mode researcher handoff. No automatic
  sampler/selector router or universal economic improvement is claimed.
- Extended the stable endpoint API additively: optional `execution_endpoint`
  on `walk_forward`, keyword-only `meta_history` on `backtest`, optional
  `reporting` on completed reports/plots, and `research_report(...)`.
- Corrected current-capability account/configuration behavior: financial clocks,
  funding interval coverage, contract multipliers, risk-reducing admission,
  constraints, invalid inputs, actual attribution and reporting horizon/time
  handling. Unsupported non-default options fail explicitly; gross-cross/netting
  is not hedge inventory or isolated liquidation. See
  [ACC-01 migration](docs/portfolio_review/ACC01_CONFIGURATION_AND_MIGRATION.md).
- Refreshed the generated root API inventory to 527 exports (11 additions to
  the stale generated list, no removals), with an exact metadata-only amendment
  that preserves the separate financial source qualification and historical receipts.
- Extracted cold option validation and portfolio report helpers, preserving
  endpoint/private aliases, moved function bodies and retained engine code.
  Exact source qualification is separate from historical financial-invariance
  receipts and still does not certify installed artifacts.
- Added maintained installed-consumer/CI wiring for the Mode 5,
  winner/donor, reporting and account changes. Execution on final wheel/sdist
  artifacts and remote/public qualification remain separate gates.
- Aligned tag/release regression with the qualified CI native-wheel identity
  pin and isolated host-PID tests. Release publication is native-first and
  requires its own artifact and public-consumer gates; this changelog is not
  a publication receipt or a new scientific acceptance claim. See the
  [release checklist](docs/testpypi_release_checklist.md).

## [1.1.1]

### Changed

- Released the completed statistical WFO follow-up: stationary-bootstrap index
  construction now preserves the existing RNG draw sequence while avoiding
  repeated Python work, and report-metric objectives share one report snapshot
  per evaluation.
- Updated the governed wheel-only companion contract to
  `quantbt-native==0.4.2`; `quantbt-engine==1.1.1` keeps the exact
  platform-marked dependency for supported Linux x86_64 CPython 3.11-3.13
  consumers.

### Compatibility And Verification

- No public endpoint, methodology, selection, accounting, trace, or backend
  promotion policy changed. The release remains native-first: publish the
  complete native wheel matrix before publishing the matching core package.

### Changed

- NEXT-01 reduces generic every-bar and declared sparse callback overhead while
  retaining full financial/audit output and dynamic callback compatibility.
- NEXT-02 reuses immutable WFO market/window preparation and native score
  requests while preserving candidate ordering, selection and fresh accounts.
- NEXT-03 makes `src/quantbt` the sole Python package source; the reviewed
  duplicate root modules are retired. Local developers should use an editable
  install rather than a parent-directory import-path override.
- Research audit exposes objective components and eight record-family links
  while preserving existing public trial/candidate tables and legacy exports.

### Compatibility And Qualification

- Endpoint factory signatures are unchanged across NEXT-01 through NEXT-03.
  Reactive WFO adds optional `preparation_policy="prepared"`; numeric reactive
  minimal output omits diagnostic tables while retaining financial paths.
- Local release shards and isolated wheel/sdist/editable consumer checks pass.
  Publication requires new compatible core/native versions and remote matrix
  certification. Performance claims remain limited to the measured workloads.
- CI and release test checkouts retain Git history for qualification ancestry
  verification; the validator continues to reject unverified source ancestry.

## [1.1.0]

### Changed

- Renamed the governed public release line to `1.1.0` and synchronized package
  metadata, runtime version, generated core/native contracts, lockfile, and
  release documentation.
- Prepared the governed public `quantbt-native==0.4.1` companion contract for
  Linux x86_64 / CPython 3.11-3.13. The core declares an exact,
  platform-marked dependency; unsupported platforms keep Python/Numba.
- Added a native-first, wheel-only manylinux OIDC release workflow and a six-row
  Ubuntu 22.04/24.04 Poetry consumer proof. The core release preflights the
  matching public native artifact before it can publish.
- Kept public release certification self-contained by excluding private,
  out-of-tree Grid integration fixtures from its test shard profile.
- Updated release, install, capability, troubleshooting, and handoff docs to
  state that supported users receive a pre-built wheel rather than compiling
  Rust locally.

### Compatibility

- No endpoint signature, execution policy, promotion threshold, or domain
  accounting behavior changes in this packaging-only phase.

## [1.0.9] - 2026-08-21

### Added

- Direct PyPI discovery and installation guidance in the repository README.
- Release-preparation guidance for the governed Rust-first routes, exact
  installed-wheel certification, and the matching core/native compatibility
  contract.

### Changed

- Promoted the bounded Rust-first public policy for certified static command
  tapes, Native Strategy IR, batch, and causal-fold workloads while preserving
  Python authority for callbacks, reactive strategies, generic portfolio,
  basket, arbitrage, and options routes.
- Updated the core product registry to the `1.0.9` release line. The staged
  `quantbt-native` companion remains unpublished and capability-gated.

### Verification

- Source-mirror, generated-product-contract, documentation-link, build, and
  installed-wheel release checks are required from the final tagged commit.

## [1.0.8] - 2026-08-12

### Changed

- Added strict nested causal retraining for
  `mode_1_decay + optimization_schedule="per_fold_causal"`. Mode 1 decay now
  uses inner IS-only folds while each outer OOS segment remains untouched until
  its parameters are frozen.
- Added explicit chronological validation metadata so consumers can distinguish
  retrospective global calibration, selection-adjusted OOS, and strict outer
  OOS evaluation without breaking legacy result fields.
- Added a bounded-RSS release test runner that executes deterministic pytest
  shards in fresh processes; CI and publish workflows use the same selection.

### Verification

- Root/source mirror, prepared/reference WFO parity, nested-fold causality,
  and the full non-real-data release suite passed before this version bump.

## [1.0.7] - 2026-08-04

This is the first independently installable core package release line.

### Release candidate

- `1.0.7rc1` was blocked before publication because its lockfile version was stale.
- `1.0.7rc2` prepared for TestPyPI on 2026-08-03 with immutable lock validation.
- `1.0.7rc2` passed clean TestPyPI installation and functional endpoint smoke.
- Python 3.11-3.13 package validation is required before final publication.
- `backend="auto"` remains Python.
- `backend="rust"` remains explicit and experimental.
- `quantbt-native` is not included in this core release.
- Native crate and Python metadata remain aligned to API version `0.4.0`.

### Added

- Stable `from quantbt import QuantBTEndpoint` import contract.
- NumPy/Numba native vectorized, event-driven, portfolio, arbitrage, options,
  intrabar, and walk-forward research routes.
- Optional extras for optimization, reports, visualization, and NautilusTrader
  validation.
- Prepared service contexts and report levels for repeated research workloads.
- Explicit Python/Rust native-event selector contract with Python as the
  release default and Rust as a capability-gated experimental backend.
- Wheel, sdist, clean-install, source-sync, parity, and RSS release gates.

### Release policy

- The core `quantbt-engine` distribution is the release candidate for PyPI.
- `quantbt-native` is not part of this core release and is not exposed through
  a non-empty `native` extra until its wheel matrix and incremental RSS gates
  pass.
- `native_backend="auto"` remains Python; explicit Rust requests never
  silently fall back to Python.
