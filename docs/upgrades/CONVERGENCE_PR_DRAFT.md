# Converge Q121 Economics/APF, RI V1.2 and OMA for QuantBT 1.2.1

**Gate E approval pending for the modeled scope.** A205 verifies the
pinned Nautilus IOC oracle. A206 extends BAR1M with multi-minute funding,
same-minute delayed maintenance on isolated linear, and a single-market
gross pool with a collateral-only member. The maintainer allows Demo/live
evidence to follow for venue claims. Full BAR1M and release certification
retain their acceptance gates. A202 remains the issue readback of its
recorded artifact pair.
[A206 scope](oma/oma-12-report.md#a206--recommended-bar1m-routes-and-composed-maintenance)

PR base `dev`, head `integration/q121-ri-oma-convergence`. GitHub
reported five open issues (#68–#72), no open PR, default branch `main`
and latest release `v1.2.0` at the A202 readback. The local candidate
declares `quantbt-engine 1.2.1` and `quantbt-native 0.4.4`. The three
handoffs are ancestors of this branch.
[GitHub metadata](https://github.com/BobbyAxerol/quantbt) ·
[Latest GitHub release](https://github.com/BobbyAxerol/quantbt/releases/tag/v1.2.0) ·
[Live readback and installed issue evidence](convergence-a202-github-issue-pr-readback.json)

## Summary

This PR integrates the economics and execution producer, Regime
Intelligence readers and Institutional Exchange Simulation profiles on
one release-candidate branch. The native owner retains admission,
reservation, matching, fills, fees, cash, debt, funding and checkpoint
authority. RI/APF read committed facts at the declared cutoff. OMA adds
opt-in market and policy contracts through the same SDK and ledger.

## Type

- [x] Bug fix
- [x] Feature
- [x] Engine/accounting change
- [x] Nautilus parity change for the registered synthetic IOC overlap
- [x] Documentation
- [x] Tests

## Backtest assumptions

| Area | Candidate behavior |
| --- | --- |
| Signals and sizing | Supplied decisions, explicit quantity and opportunity contracts, and public endpoints. BAR1M uses a qualified parent close, separate trade minutes and opt-in modeled execution. |
| Execution and fill timing | Use V4 and verified opening clocks for new chronological next-open runs. V3 execution fails early. BAR1M keeps the declared OHLC/OLHC order and separate client receipt frontier. A201 qualifies one OHLC isolated-linear maintenance mandate using independent mark/FX and executable quote depth. |
| Fees, funding and borrowing | Post actual modeled fills and fees on the native ledger. Funding binds eligible carried lots and symbol identity. Spot inventory, loan principal, interest and repayment have separate authority. |
| Package and portfolio risk | Executable triangular `FamilyExecutionSpec` spends the actual net output of each leg. Prefunded simulated atomic packages and venue matching are separate contracts. The declared coherent joint-path model and legacy independent-extrema stress retain separate meanings. |
| APF and RI | Read-only qualified return, contribution and risk analysis with explicit roles, membership and cutoffs. Signed production facts and deployment retain owner gates. |

[Q121 guide](../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-02) ·
[BAR1M and V4 contracts](../ohlcv_execution.md) ·
[Three-track plan](../../upgrade/implement.md)

## Issue closure checklist

| GitHub issue | Evidence on the candidate | Disposition and remaining gate |
| --- | --- | --- |
| [#68 Funding on daily data and symbol binding](https://github.com/BobbyAxerol/quantbt/issues/68) | A202/A202D run 24 cases per installed core role. Both public arbitrage backends preserve three funding settlements per day in the fixed-position D1 fixture. The short receives 6 quote units over the two carried daily intervals and terminal equity is 1,006. Wrong or missing enabled-leg aliases fail before silently posting zero. Portfolio and native controls preserve explicit zero, actual carried lots and late entitlement. | **Propose closure after exact CI and the approved default-branch merge.** The causal scope uses declared funding events or bounded daily equivalence. Use true event inputs when exposure changes within a daily bar. Owner Q121 execution. |
| [#69 Margin on two spot legs](https://github.com/BobbyAxerol/quantbt/issues/69) | A202 has 23 cases per role for native financed spot–perp and the legacy LINEAR proxy guard. The native path retains spot balances, borrow principal, interest and repayment. Existing ordinary spot order quota controls supply a separate scoped witness. | **Keep open.** Qualify both financed spot legs in one Arb/TriArb workflow with finite per-asset credit, competing reservations, actual fills/fees, interest, failure or partial fill, remaining debt and repayment. The current ordinary spot quota guard excludes packages. Owners Q121 package/account and OMA policy. |
| [#70 Executable TriangularArbSpec and atomic execution](https://github.com/BobbyAxerol/quantbt/issues/70) | A202 has 13 triangular/net-output cases and two separate simulated two-leg atomic rollback controls per role. The native `FamilyExecutionSpec` fixture posts three fills and the modeled cycle 100 → 198 → 588.06 → 97.0299, including a partial residual oracle. | **Keep open pending scope decision.** The legacy `TriangularArbSpec` remains schema-only. Approve the executable native family as its documented replacement under the guide, or qualify a legacy adapter. A three-leg atomic claim needs a separately declared execution policy, fee and rollback oracle, and venue authority if venue atomicity is claimed. Owners Q121 package/SDK and OMA. |
| [#71 Rebase hedge drift and independent-wick liquidation](https://github.com/BobbyAxerol/quantbt/issues/71) | A202 has 27 receipt/rebase/debt hedge cases and six joint-risk or coherent-path controls per role. The native receipt family measures actual residual exposure and hedge fills. The V4 owner on both paths keeps opposing +10/−10 lots and equity 1,000 with two fills and no liquidation on a shared flat-return path. A201 covers a different, single-instrument maintenance profile. | **Keep open with two acceptance items.** For the reported legacy hedge, bind lawful Original inputs or approve a scoped migration to an explicit rehedge policy. For the legacy portfolio wick case, verify the public migration or fix the exact legacy path with a coherent common-shock and a real basis-breach control. Existing `freeze_on_entry` and independent-extrema behavior are distinct policies. Owners Q121 risk/execution, OMA, and original-data owner when applicable. |
| [#72 Correlation, mutual information and MPT](https://github.com/BobbyAxerol/quantbt/issues/72) | A202 has ten APF cases per role, including signed dependence, MI, cash-aware contribution, PSD covariance, signed risk contributions and shared-account comparisons. APF exposes equal-weight and inverse-volatility research allocations. | **Can close after CI if the maintainer accepts the Diagnostics scope.** The live issue has a title with no body or comments. If the expectation includes constrained minimum-variance, risk-budget or regularized mean–variance optimization, keep that feature open with an explicit separate acceptance case. Owners RI/APF and portfolio research. |

Historical [#30](https://github.com/BobbyAxerol/quantbt/issues/30) and
[#41](https://github.com/BobbyAxerol/quantbt/issues/41) are already closed.
Their 6 and 8 A202 cases supply regression coverage.
[W04 clause register](q121-16/convergence-b6-q121-issue-clause-join.json) ·
[A202 and A202D receipts](convergence-a202-github-issue-pr-readback.json)

## Upgrade status

| Upgrade | Capabilities ready under local qualification | Debt and owner |
| --- | --- | --- |
| Q121 · Economics/APF, 16 phases | Native execution and account lifecycle, strict funding bindings, shared package currency flow, recorded V6 expiry/correction and rollback, named APF/reporting and Mode 4 evidence. | 16.7–16.8 and global ACC-09/12 remain open by clause. R04 historical shadow is `UNKNOWN`, R05 remains `INCONCLUSIVE_BENCHMARK`, and R06/R07 full-result and resource claims retain their gates. Q121, WFO/performance and venue/data own the corresponding exits. |
| RI · Regime Intelligence, 12 tracks | Opt-in causal tapes and cutoff/vintage readers, catalog, dossier, archive and membership checks, synthetic native cash/FX and APF/WFO readback. V11-01 had 9/9 per A198 role. A201 reran the affected RI/APF/V6 subset. | 29 release signoffs remain open. Seven bind CI when applicable (#01/11/12/19/27/28/29). Original A01/A04/A06 and Regime Lab, signed actual cash/FX, and real membership/archive retain claim-specific authority. RI-10 production is `PLAN_ONLY`. RI-F has zero holdout looks. RI-01/12, Q121 and custodians own the handoff. |
| OMA · Institutional simulation, 12 tracks | Dated OKX/Binance policy fixtures, native lifecycle and cash-spot C1.1/COR-12, amend/cancel with ActualFillBracket, modeled partial IOC, both feedback modes and restore. A206 covers multiple funding minutes, one isolated same-minute delayed action and one shared gross collateral pool. A204R/A205 retain the synthetic Nautilus IOC comparison. | BAR1M stays opt-in. Cross-minute arrival, coherent multi-market cross, physical hedge sides and multi-currency funded attribution retain their own oracles. The release registry has 23 evidence IDs plus three group exits. Owners OMA, Q121, RI/APF and the relevant data/venue owners. |

[Q121 handoff](q121-16/Q121_CONVERGENCE_HANDOFF.md) ·
[Q121 pre-CI review](q121-16/CONVERGENCE_PRE_CI_Q121_REVIEW.md) ·
[RI signoffs](ri/CONVERGENCE_SIGNOFF_GATES.md) ·
[OMA authority and A201](oma/oma-12-report.md)

## Tests and custody

A202 called `pytest.main` with `-q --tb=short -p no:cacheprovider`
and the exact node IDs below, one lane at a time on each installed
role. To rerun the combined issue roster from the repository root,
use the Python environment with the selected A201 core and native
wheels installed. The installed receipts record the separate import
origin, wheel RECORD and chronology checks.

```bash
NUMBA_DISABLE_JIT=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 OMP_NUM_THREADS=1 python -B - <<'PYTEST'
import json
from pathlib import Path

import pytest

root = Path("docs/upgrades")
register = json.loads((root / "q121-16/convergence-b6-q121-issue-clause-join.json").read_text())
receipt = json.loads((root / "convergence-a202-github-issue-pr-readback.json").read_text())
selectors = {
    node for issue in register["W04"]["issues"]
    for group in issue["selectors"] for node in group["a166_exact_ids_both_roles"]
}
selectors.update(node for group in receipt["additional_test_selectors"].values() for node in group)
assert len(selectors) == 119
raise SystemExit(pytest.main(["-q", "--tb=short", "-p", "no:cacheprovider", *sorted(selectors)]))
PYTEST
```

- A201 on runtime `8e3c039af5938fd9c4e7f256b21d4d0cd78e9b40`
  passed 1,066 Rust tests with 12 ignored, 578 source cases and 175 cases
  per direct and sdist-rebuilt core role.
- A202 ran the 105 registered A166/W04 cases and 12 selected controls
  per role. A202D ran two additional D1 arbitrage cases per role using
  the same A201 wheels and native ELF. Each role passed 119 scoped issue
  cases across both lanes. The two added regression tests provide direct
  CI coverage for the report's public arbitrage D1 route.
- The test roster, native hashes, installed origins, wheel RECORD checks,
  JUnit and cleanup receipts are sealed. The A202 lanes reclaimed
  177,451,008 bytes and 3,678 inodes. Legacy unordered-OHLC warnings
  remain visible in the test logs.

- A203 on runtime `bc10805868b03e01d8f5e1533c8d6333ce72d88d`
  passed 595 source cases and 192 cases per core role. Legacy isolated
  maintenance and repeat-capability refusal passed with the A201 ELF.
  The A202 issue roster retains its A201 artifact identity.
- A204 passed 210 cases per installed core role on the same native ELF.
  A205 replayed the one-sided IOC control on the A204 direct wheel and
  reproduced the recorded first divergence with Nautilus. A204R retains
  the exact two-sided IOC agreement and ten native cash audit rows.
- A206 passed 169 source checks and 169 on each independently installed
  core role. The rebuilt and direct core wheels are byte-identical. The
  candidate also passed 1,066 Rust tests with 12 ignored and replayed the
  two-sided Nautilus IOC comparison against the installed A206 pair.

[A201 source](oma/convergence-a201-active-bar-maintenance-source.json) ·
[A201 installed](oma/convergence-a201-active-bar-maintenance-installed.json) ·
[A202 issue roster and raw receipts](convergence-a202-github-issue-pr-readback.json) ·
[Installed A203](oma/convergence-a203-repeated-bar-maintenance-installed.json) ·
[Installed A204](oma/convergence-a204-bar1m-funding-installed.json) ·
[A204R Nautilus](oma/convergence-a204r-nautilus-ioc-rebind.json) ·
[A205 oracle and CI preflight](oma/convergence-a205-nautilus-gate-e-readback.json) ·
[A206 installed and oracle receipt](oma/convergence-a206-bar1m-composed-risk.json)

## Checklist

- [x] This integration PR targets `dev`.
- [x] The commits are on the integration branch.
- [x] Issue clauses, scope and reproducible validation are recorded.
- [x] Public migration and execution assumptions are documented.
- [ ] Gate E dispatch approved and exact workflow evidence reviewed.
- [ ] PR checks and maintainer review complete.
- [ ] Issue closure eligibility reviewed before the default-branch merge.

The integration PR references #68–#72. Its base is `dev`, so GitHub
closing keywords take effect on a later PR to the default branch
`main`. After approved CI and review, use `Fixes #68` on that release
PR. Add other closing keywords only after their individual gates above
are satisfied. Creating the PR to `dev` also starts pull-request
workflows, including QMS candidate qualification when its path filters
match. Run the two exact Gate E dispatches on the approved integration
ref first and review their evidence separately from PR checks.
[GitHub issue linking rules](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue) ·
[Gate E and B7](../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b7--quyết-định-của-bobby-và-gói-trình-gate-e)
