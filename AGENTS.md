# QuantBT Workspace Rules

- Work only inside this `quantbt` repository unless the user explicitly expands scope.
- Use `dev` for research and implementation work. Do not make code changes or commits on `main`.
- Keep `main` protected with the configured pre-commit hook.
- Before committing, check `git status` and stage only files changed for the current task.
- After each coherent change is implemented and verified, create a commit immediately.
- Preserve unrelated dirty changes; do not revert or include them without explicit user approval.

## Parallel Upgrades And Phase Review

- Before scheduling tests and again after integration, apply the
  [acceptance evidence rules](docs/acceptance_evidence.md). Preserve the
  original PASS and link its verified receipt. Inherit unchanged claims
  without repeating work. Record the dependency and contract comparison,
  candidate identity, roster, reviewer, exclusions and rerun scope in the
  unified plan or linked report. Keep inherited and newly executed counts
  separate. Reopen a claim on contrary evidence. Rerun affected callers if
  inputs change or equivalence is uncertain. Respect mandatory fresh gates.

- When upgrades run in parallel, check Git and the handoff of each relevant
  branch before editing a shared area, syncing the base, or committing. Check
  overlapping files, symbols, and contracts even when the changes live in
  different files. Record the checkpoint and overlap in the plan or phase
  report, agree on who owns the change and the integration order, and rerun
  affected tests on the synchronized base. Continue independent work within
  its approved scope. Use the [Q121, RI and OMA handoff](upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md#5-giao-thức-phối-hợp-ba-nhánh)
  for the three-worktree check and conflict resolution procedure.
- If a detailed guide differs from the codebase, document the actual source
  and behavior, explain the mismatch, and propose a binding or adaptation that
  meets the guide's objective. Reuse an equivalent existing contract when
  verified. Bring changes to approved scope, semantics, defaults, or acceptance
  criteria to the owner before implementing them.
- At each phase review, state whether the phase is complete against its
  approved exit gates and cite actual verification. List remaining technical
  debt and evidence or coverage gaps, or explicitly record when none were
  found. Give each open item's impact, owner, and disposition. State what
  decisions or approvals are needed for the current phase and whether the
  next phase is ready and being submitted for approval. Start the next phase
  only with explicit owner approval for that phase.

## Build And Test Cleanup

- On Bobby's Primus host, run heavy builds and tests under `primus-build`.
  Use main for builds, check for medium suites, probe for small single-worker
  runs and quick only for short fixtures with headroom below 768 MiB.
  Use one launcher per job. Keep existing waiters in place. Report the lane,
  wait time and reason after five minutes. See the
  [local scheduler guide](upgrade/QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#primus-s123).

- Every build/test phase must include a disk budget and an explicit cleanup
  inventory before execution, and a cleanup receipt before its exit gate.
- Read [the cleanup runbook](docs/BUILD_TEST_CLEANUP.md). Check free bytes and
  inodes; do not mistake inode availability for available disk space.
- Preserve source, Git, private data, scientific evidence, sealed receipts,
  logs, exact wheel/sdist artifacts and actively used environments. Failed
  builds do not become PASS receipts when their scratch is removed.
- Delete only reviewed, ignored, inactive and reproducible scratch paths.
  Keep one current test/build environment and the dependency cache needed for
  offline work. Never recursively delete `.maturin`, all caches or `target`.
- Verify preserved artifact/log hashes and source state after cleanup. Report
  actual free-space changes; hard-linked directory sizes are not reclaimable
  bytes. Cleaned consumer environments require fresh installation before rerun.

## Event Execution Clocks

- **RETIRED for new work** — unordered V1/V2 candles, V3, legacy DCA
  ladders and `static_legacy`, legacy portfolio and `portfolio` with
  `native_vectorized`. Use [the strict warning guard and replacements](docs/ohlcv_execution.md#retired-execution-profiles)
  when designing new alphas. Keep historical reproduction explicit.
  Use `native_portfolio` for close target portfolios.

- For new next-open event simulations, use `QuantBTEndpoint.event_driven_chronological`
  with `ChronologicalOHLCV1`, verified UTC opening clocks and an explicit
  `OHLC` or `OLHC` modeled path. New V3 execution, aliases, and code 3 fail
  with `EVENT_V3_RETIRED`. Use archived V3 identifiers only for retained
  receipts or explicit tape migration. Select V2 only when next-close
  economics are intended. See [OHLCV execution](docs/ohlcv_execution.md).
- For strategies that make decisions on a higher timeframe and depend on limit
  touches, supported TP/SL protection, or order revisions, recommend explicit
  BAR1M on the qualified Rust native-currency strategy route when complete
  minute data is available. Keep the parent signal and execution-minute sources
  separate. Label the modeled path and use registered OHLC and OLHC scenarios
  when their order could change the result. See [BAR1M route selection](docs/ohlcv_execution.md#when-to-use-bar1m).
- When binding a new alpha or comparing Paper/venue execution, follow the
  [execution validation checklist](docs/execution_validation.md) for data
  availability, order effects, actual quantities and account reconciliation.

## Shared Architecture And Future WFO Methodology

- These rules govern implementation quality, not the choice of mathematical
  methodology. Future objectives, models, validation designs and sampling
  methods remain open research decisions. Extend shared contracts when a new
  method needs new capabilities; do not distort the method to fit today's
  interfaces or require a separate performance retrofit after implementation.
- Before an approved upgrade phase, read its section in `upgrade/implement.md`
  and every linked detailed guide. Record the agreed scope, tests, exit gates,
  evidence and remaining limitations in that plan; do not silently expand it.
- Keep public endpoints stable. New WFO modes, objectives, selectors and ML
  adapters must integrate through existing preparation, planning, evaluation,
  execution, result and audit contracts. Avoid a new endpoint, account engine,
  prepared cache or Python/Rust bridge for each research method.
- Preserve the ownership rules in `docs/architecture/execution-plan.md`,
  `docs/adr/ADR-RP-002-strategy-engine-boundary.md` and
  `docs/adr/ADR-RP-005-wfo-optimizer-schedules.md`. Extend their contracts
  explicitly when needed; do not infer equivalent economics from similar inputs.
- Separate fold/data-access policy, optimizer scheduling, financial execution,
  metric reduction, objective/selection policy and report rendering. A new
  methodology should declare its required metrics/paths and causal permissions,
  not duplicate simulation or derive its own inconsistent account metrics.
- Share typed, versioned requests/results, immutable market ownership and
  capability metadata across supported workloads. Domain-specific kernels may
  remain specialized; a common interface must not erase their timing, sizing,
  lifecycle, margin, funding or fold-account differences. Unsupported contracts
  must produce the documented explicit error or observable compatible fallback.
- Prefer measured Rust batching for QuantBT-owned numeric hot paths. Keep
  Numba or Python where the matched public workload justifies it or where the
  user strategy/model requires it. Language choice alone is not a performance
  gate, and arbitrary Python/ML callbacks must not be advertised as Rust-owned.
- Prepare immutable market/calendar state once per declared lifetime. Minimize
  Python/Rust transfers and per-bar object construction; declare ownership,
  cancellation, reset and release behavior. Do not reuse mutable strategy/model,
  account, order or RNG state across independent candidates or folds.
- ML adapters must declare fit/transform/predict data roles and availability
  cutoffs, including learned preprocessing and feature/label horizons. Keep
  fitting and selection within the selected schedule's permitted data. Any
  warm start or cache requires explicit model/parameter/data/role/cutoff identity
  and tests that future-data changes cannot affect earlier causal decisions.
- Keep performance-only changes separate from methodology changes. Preserve
  existing RNG draws, optimizer observation order, objective values, tie-breaks,
  selected parameters, accounting and traces under their declared contracts.
  New mathematical behavior requires an explicit version/option, independent
  expected-value tests, metadata and migration documentation.
- Add new responsibilities in focused modules with small typed interfaces;
  use cohesive objects where they own state or lifecycle. Avoid growing a
  monolithic WFO/FFI module or imposing an unrelated codebase-wide OOP rewrite.
- Benchmark full public WFO studies and reactive runs as well as isolated
  kernels: same data, candidates/schedule, CPU budget and retained outputs.
  Measure fresh versus prepared runs and RSS separately. Never claim speedups
  by dropping requested audit data, changing the search, or comparing different
  contracts. Gate all affected mode/schedule/domain paths before promotion.
- Make extensions discoverable through the shared capability surface, endpoint
  docs, methodology docs, runnable examples and audit provenance. Record remaining
  bottlenecks honestly; completing a phase does not mean all possible future
  optimization has been exhausted.
