# Outcome Projection Source Admission

18 November 2026 UTC; continuing owner-authorized Q121-16.7 EXM-04/06 work.
Baseline `ecc3261`. The P0--P3 clock/venue proposal remains separate and is not
implemented by this lane. No new clock, fill, fee, sizing, margin, liquidation,
funding, objective, model, sampler or legacy metric estimator.

## Demonstrated Source Gaps And Correction Contract
- `RustFullAuditResult.to_backtest_result` retains command campaign/cycle/level
  attributes in `fills_report` but drops them from actual `Fill.metadata`.
  Preserve supplied command metadata on each retained fill with a fresh outer
  dict; engine-generated backend/bar/liquidity provenance retains precedence.
  Missing IDs remain absent; no inferred campaign, trade closure or PnL ledger.
  This does not introduce recursive copy/immutability for arbitrary user objects.
- `_run_intrabar_bracket_reference` retains oracle liquidation in metadata but
  omits `BacktestResultV2.liquidated/liquidation_bar`. Project the authoritative
  values, including false/-1 when not liquidated. Do not re-execute the oracle
  to derive terminal state or invent fills.

Capture six fresh three-bar public reference controls (long/short x intrabar
liquidation, opening-gap liquidation, calm open position) and four synthetic
audit projections before patch. Save whole oracle/public objects first.
These original counterexamples are retained, not retroactively made PASS.
New tests cover per-fill lineage, external IDs/bar offsets, no-metadata,
compact retention, reserved provenance, independent outer mappings, unchanged
account arrays and actual public liquidation projection. Only invalidated
controls and focused existing source regressions execute after patch.

## Scope, Resources And Cleanup
Interpreted Python only, JIT disabled and native imports forbidden; zero
native/build/optimizer/ML/network/private-alpha/CI/release. At most 128 reference
financial executions, 256 public or synthetic result projections, one worker/
numeric thread; all calls counted and complete outputs saved before assertions.
New tests/architecture/source pins/docs first; current FFI/installed and compiled
Numba qualification are not claimed. Exact core artifact must be requalified in
16.8; raw Rust source/accounting is unchanged by a Python result adapter fix.

Fresh two hours from initialization, 600 command seconds including cleanup,
120 seconds per source/test command, RSS<=512 MiB; retained<=64 MiB,
scratch<=32 MiB, publication<=8 MiB, RAM available>=512 MiB, disk>=5 GiB plus
the full remaining 104 MiB peak. Preserve exact preimages, all original/failure
outputs, source pins and receipts. Parent custody is
`execution-p0-p3-review-01/publication/final-protected-delta.json`.

Disposable inventory: this new lane's exact scratch root only. Host PID/cwd/FD/
maps checks and full protected-file readback precede removal. Preserve all
source, private data, artifacts, environments, dependency caches and evidence.
Report actual free-space change, not directory sizes. Local commit excludes
the owner's unrelated `implement.md` hunk. No full EXM/phase/release PASS from
these two projection fixes; closed-outcome production/default-report migration,
execution clock and original 16.7/16.8 requirements remain open.
