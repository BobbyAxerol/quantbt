# Arbitrage Capability And Account-Profile Reconciliation

Prospective 17 November 2026 UTC, Q121-16.7, baseline `39f5bee`.
In-scope under the owner completion contract and guide Q121-15 W01/public result
closure. This is a source/docs correction after actual routed controls, not a
new financial capability, native build or promotion to Q121-16.8.

## Concrete Finding And Scope

`SpotPerpCashCarrySpec` requires a real spot leg; the legacy linear package
validator correctly rejects every such valid spec with
`ARBITRAGE_NATIVE_CURRENCY_REQUIRED`. The public support matrix/docstring and
endpoint guide still label that legacy spec executable through event/vectorized
packages. Correct metadata to schema-only for those legacy paths, explicitly
directing callers to the existing opt-in native-currency `FamilyExecutionSpec`.
Do not translate a legacy spec, mark spot as linear, remove the guard or change
constructor/execution behavior. Other supported legacy rows must state linear
legs and zero borrow/yield scope; Nautilus validation is not venue execution.

Write set: the `arbitrage` docstring and `arbitrage_support_matrix` metadata in
`src/quantbt/endpoint.py`, adjacent README/endpoint documentation, focused public
contract tests, plan/current status and new report/cleanup. Preserve every other
endpoint AST statement/signature, financial source, sampler/selector/Ridge,
fees, clocks, lifecycle, defaults and scientific artifacts. Unrelated owner
plan changes remain excluded from commits.

## Verification And Exit

- Red-first actual public matrix/schema/linear-guard witnesses, with financial
  execution/JIT/native calls forbidden. A valid spot schema must stay valid;
  advertising it as a legacy execution capability must fail the red gate.
- Source-preimage AST proof: only these two declared facade surfaces may differ;
  all other endpoint behavior is identical. Preserve matrix row names and
  unaffected statuses/routes, factory signature/arguments and failure behavior.
- Exact new metadata and docs claims agree with existing core validation;
  mutation of a returned matrix cannot change the next call.
- Run the existing no-finance public matrix tests and focused negative contracts,
  architecture and link checks. Reuse actual 12 routed pilot accounts, 144-cycle
  evidence and 146 guard rejects only after unchanged financial dependency proof;
  no account/optimizer replay or new financial run.
- Host-visible source/artifact/evidence custody, exact scratch cleanup, truthful
  report and coherent local commit. Final installed-core proof remains pending;
  unchanged native Rust/artifact is not rebuilt for strings/docs alone.

## Admission And Resources

Fresh hard stop 22:00 UTC 17 November; source/cold commands <=600 seconds total,
<=120 seconds/command, one worker/numeric thread, RSS<=512 MiB. New retained
<=32 MiB and synthetic test scratch<=16 MiB; disk>=5 GiB plus whole remaining
48 MiB forecast, RAM available>=512 MiB, inodes>=10,000. No build/install/native/
financial/optimizer/fit/network/benchmark/CI/push/release or phase promotion.

Seal original source/docs/plan preimages before edits and final sources after
all writers close. Preserve the red receipt, any unexpected FAILs and all costs;
new unexpected failure stops for documented narrow recovery, never financial
retry. Delete only this lane's ignored inactive pytest/temp scratch after host
PID/FD/maps and protected hashes. Keep all source/Git/artifacts/evidence/data/
alphas/env/offline dependencies, including historical matrices and reports.
