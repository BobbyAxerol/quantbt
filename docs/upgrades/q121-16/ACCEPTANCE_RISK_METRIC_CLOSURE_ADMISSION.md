# Capital-Risk And Metric-Status Closure Admission

Continuing Q121-16.8 C/E under the owner-authorized
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and existing
[phase](../../../upgrade/implement.md#q121-16-8). This addresses the concrete
I72-01/API-08/I72-15 gaps in the
[witness reconciliation](ACCEPTANCE_WITNESS_RECONCILIATION_REPORT.md), following
[guide16.A-I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16)
and its risk/units clauses24.8,32.8. No new research method or financial study.

## Frozen Contract Before Tests

The existing APF allocator risk uses train-only simple-return covariance and
frozen weights. Add an explicit `capital_risk` view beside that existing result:
for declared positive fixed opening capital C in the same return/risk numeraire,
variance/components scale by C squared; volatility/Euler components by C.
Preserve signed hedge contributions and their sum. This is model risk per
declared return interval on fixed capital, not realized account PnL, evolving
NAV risk, VaR/ES, an execution/collateral certificate or automatic allocation.
No covariance, shrinkage, fit, weights, selection, return, account or default
estimator changes. Keep the existing dimensionless `risk` result unchanged.

Expose schema, currency, capital basis, fixed capital and interval alongside
units. Missing mandate => explicit unavailable; reporting/risk currency mismatch
=> unavailable pending a qualified risk-numeraire return panel, never implicit
peg/FX. Zero model variance and numeric overflow remain explicit, JSON-safe
statuses rather than invented zero risk or Inf/NaN values. This additive data
closes an existing report omission; it is not a new public endpoint.

I72-15 receives exact tests of the existing status/reason/count contract for
constant-return Sharpe and no-loss PF, including no-gain/empty/insufficient
populations. Do not alter the estimator or reason text to suit a fixture.

## Work And Isolation

Main owns the focused APF capital-risk module, analysis attachment, literal
independent risk oracle and public service scale/missing/currency/zero/overflow
tests, docs and integration. One delegate may write only the new metric-status
test file. A second read-only delegate may prepare hedge/atomic feasibility
findings, without implementing production or running native. Writes are disjoint.

First register/test the missing public data against the unchanged source; only
the specifically expected absent-field RED may proceed into the planned narrow
implementation. Any other failure is retained and diagnosed before a bounded
source successor. All post-patch assertions must pass without tolerance changes.
Source helpers/Python reducers only; no native import, account, optimizer, fit
of a new research study, build, network, benchmark, CI or release. Existing tiny
synthetic APF train fits are explicit analysis-fixture work, not financial runs.

## Budget, Output And Cleanup

Lane `.maturin/q121-16-8/attempt-002/acceptance-risk-metric-01`; persist opening
and90-minute hard stop. Source commands <=600seconds including two delegates
<=90seconds each; total with host custody <=1,800seconds. One source test worker,
each source process RSS<=512MiB, aggregate independent readers<=1.5GiB;
RAM available>=512MiB, one numeric thread. Retained<=16MiB; scratch<=64MiB;
launch disk>=5GiB+96MiB, always>=5GiB. Finite JUnit/log/whole-result captures
are retained before assertions. No output truncation to turn failure green.

Seal inputs/source, record RED and successors, and inspect named tests rather
than counting suites. Current core source changes invalidate affected APF
artifact/installed receipts: preserve their historical scope and register a
separate final producer/affected consumer admission; no rebuild is authorized
here. No native source change or native rebuild is expected.

Retain genuine preimages for authorized source/docs changes. Close delegates;
run architecture/docs; host-check exact inactive pytest scratch, unlink only
reviewed internal symlinks without following them, and fully verify inherited
protected hashes twice, allowing only sealed source/doc transitions. No cache,
environment, evidence, alpha or data purge. The prior latest custody is the
existing-witness reconciliation chain. Commit only this coherent scoped change;
the other behavioral cards/current manifests/handoff remain required.
