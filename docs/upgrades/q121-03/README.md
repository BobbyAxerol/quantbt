# Q121-03 Runtime Foundation

This phase extends the existing FullSession/co-runtime. It does not activate a
new financial endpoint, change WFO methodology or publish a release.

Current status: **CORRECTNESS_QUALIFIED_COST_REVIEW_REQUIRED**. See the
[phase report](phase-report.md), [machine receipt](phase-report.json) and
[cleanup result](evidence/cleanup.json). Two measured latency targets are
NOT_MET; this is not an unconditional phase PASS.

- [Scheduler and commit semantics](scheduler_semantics.md)
- [Actor information frontiers](actor_information_frontier_spec.md)
- [Mutable ownership and lock topology](session_ownership_map.md)
- [FFI view/staging/failure contract](ffi_buffer_contract.md)
- [Failure/recovery matrix](failure_recovery_contract.json)
- [Scoped checkpoint plan](sparse_resume_test_plan.json)
- [Requirement-to-test mapping](acceptance_coverage_matrix.json)
- [Data manifest](acceptance_data_manifest.json)
- [Generic-policy pilot registry](real_strategy_pilot_registry.json)
- [Three-axis scope](certification_scope_matrix.json)
- [Pre-registered test/resource plan](test_execution_plan.json)

## Compatibility

Public endpoint call forms, default execution clocks, account arithmetic,
samplers, selectors, Ridge and existing profile choices remain unchanged.
Generic callback OHLCV arrays are now genuinely immutable visible-row snapshots;
copy an array explicitly when a strategy needs writable local working storage.
This is not a new requirement to rewrite strategies as numeric or Rust code.

Cancellation tokens are run-epoch handles. Reacquire a token after reset;
QuantBT's two Python co-runtime adapters do that automatically. Clearing a stop
request does not make a poisoned strategy/run retryable. Inspect
`quantbt_session_diagnostics` on a native exception where available, or the cold
session diagnostic method. `uncertain_bar` is not a safe resume watermark.
Resetting native account state does not reset an arbitrary Python object;
callers must supply a fresh strategy or their own certified reset lifecycle.

The existing private feedback session adds opaque **in-process** checkpoint
handoff with explicit bounded caller-codec bytes. It refuses dirty targets,
wrong economics/market/codec and portable pickle/durable export. This is not
automatic notebook, arbitrary Python strategy or full-WFO crash recovery.

Local native wheels retain the existing package filename version0.4.3 during
development and are distinguished by exact source/extension hashes. They are
isolated from site-packages and are **not** the owner-approved release0.4.4.
That product version, capability activation, final installed-wheel matrix and
publication belong to their later approved gates. An old published wheel must
not be described as providing new Q121 contracts merely from its version.

## Scope Boundaries

New debt, claims, reservations, settlement, risk and package-parent operations
are not implemented by an event-clock metadata test. Future domains must extend
the same owner/state/checkpoint/error contracts and requalify their affected
requirements. The current bar execution assumption is not an observed tick path.
Observed-data integration, alpha economics and venue calibration are separate
evidence axes, not implied by passing synthetic safety tests.
